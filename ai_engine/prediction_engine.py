# -*- coding: utf-8 -*-
"""Prediction engine: batch and real-time inference against registered models."""
import logging
import json

import numpy as np

from odoo import api, fields, models

_logger = logging.getLogger(__name__)

try:
    from sklearn.preprocessing import StandardScaler
    HAS_SKLEARN = True
except ImportError:
    HAS_SKLEARN = False


class PredictionEngine(models.AbstractModel):
    _name = 'financial.ai.prediction.engine'
    _description = 'AI Prediction Engine'

    @api.model
    def predict(self, model_name, X):
        """Run prediction using the production model."""
        registry = self.env['financial.ai.model.registry']
        training = self.env['financial.ai.model.training']

        prod_model = registry.get_production_model(model_name)
        if not prod_model:
            prod_model = registry.search([
                ('name', '=', model_name),
                ('stage', '=', 'staging'),
            ], order='version desc', limit=1)

        if not prod_model or not prod_model.serialized_model:
            _logger.warning('No model found for: %s', model_name)
            return []

        model_bundle = training.deserialize_model(prod_model.serialized_model)
        if model_bundle is None:
            return []

        model = model_bundle.get('model')
        scaler = model_bundle.get('scaler')

        if scaler is not None:
            X = scaler.transform(X)

        predictions = model.predict(X)
        return predictions.tolist()

    @api.model
    def predict_with_confidence(self, model_name, X):
        """Run prediction and return confidence/probability if available."""
        registry = self.env['financial.ai.model.registry']
        training = self.env['financial.ai.model.training']

        prod_model = registry.get_production_model(model_name)
        if not prod_model:
            return {'predictions': [], 'confidence': []}

        model_bundle = training.deserialize_model(prod_model.serialized_model)
        if model_bundle is None:
            return {'predictions': [], 'confidence': []}

        model = model_bundle.get('model')
        scaler = model_bundle.get('scaler')

        if scaler is not None:
            X = scaler.transform(X)

        predictions = model.predict(X).tolist()
        confidence = []
        if hasattr(model, 'predict_proba'):
            proba = model.predict_proba(X)
            confidence = [float(max(p)) * 100 for p in proba]
        else:
            confidence = [80.0] * len(predictions)  # Default

        return {
            'predictions': predictions,
            'confidence': confidence,
            'model': prod_model.display_name,
        }

    @api.model
    def batch_predict(self, model_name, data_source='revenue',
                      date_from=None, date_to=None):
        """Batch prediction pipeline: extract → featurize → predict."""
        pipeline = self.env['financial.ai.data.pipeline']
        data = pipeline.extract_financial_data(
            date_from=date_from, date_to=date_to, categories=[data_source])

        try:
            import pandas as pd
            if not isinstance(data, pd.DataFrame) or data.empty:
                return []
        except ImportError:
            return []

        X, _ = pipeline.build_feature_matrix(data)
        if X is None:
            return []

        return self.predict(model_name, X)

    @api.model
    def forecast_revenue(self, months_ahead=3):
        """Generate revenue forecast using the trained model."""
        revenue_model = self.env['financial.ai.revenue']
        trend = revenue_model.get_revenue_trend_data(months=12)
        if not trend or not trend.get('revenue'):
            return {'forecasts': [], 'message': 'Insufficient data'}

        values = trend['revenue']
        # Simple trend continuation if no ML model available
        if len(values) < 3:
            return {'forecasts': [], 'message': 'Need at least 3 months'}

        avg_growth = np.mean(np.diff(values)) if len(values) > 1 else 0
        forecasts = []
        last_val = values[-1]
        for i in range(months_ahead):
            forecast_val = last_val + avg_growth * (i + 1)
            forecasts.append({
                'month_offset': i + 1,
                'predicted': round(float(forecast_val), 2),
                'lower': round(float(forecast_val * 0.9), 2),
                'upper': round(float(forecast_val * 1.1), 2),
            })

        return {
            'forecasts': forecasts,
            'base_revenue': float(last_val),
            'avg_growth': float(avg_growth),
            'method': 'trend_continuation',
        }

    @api.model
    def forecast_cashflow(self, months_ahead=3):
        """Generate cash flow forecast."""
        cashflow_model = self.env['financial.ai.cashflow']
        trend = cashflow_model.get_cashflow_trend_data(months=12)
        if not trend or not trend.get('net_cashflow'):
            return {'forecasts': [], 'message': 'Insufficient data'}

        values = trend['net_cashflow']
        if len(values) < 3:
            return {'forecasts': [], 'message': 'Need at least 3 months'}

        avg_cf = np.mean(values)
        last_balance = trend['closing_balance'][-1] if trend.get('closing_balance') else 0
        forecasts = []
        balance = last_balance
        for i in range(months_ahead):
            balance += avg_cf
            forecasts.append({
                'month_offset': i + 1,
                'predicted_balance': round(float(balance), 2),
                'predicted_net_cf': round(float(avg_cf), 2),
            })

        return {
            'forecasts': forecasts,
            'method': 'moving_average',
        }
