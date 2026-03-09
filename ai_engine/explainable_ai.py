# -*- coding: utf-8 -*-
"""Explainable AI: SHAP-based explanations for ML predictions."""
import logging
import json

from odoo import api, fields, models

_logger = logging.getLogger(__name__)

try:
    import shap
    HAS_SHAP = True
except ImportError:
    HAS_SHAP = False

import numpy as np


class ExplainableAI(models.AbstractModel):
    _name = 'financial.ai.explainable'
    _description = 'Explainable AI Engine'

    @api.model
    def explain_prediction(self, model_name, X, feature_names=None):
        """Generate SHAP-based explanations for predictions."""
        if not HAS_SHAP:
            return self._fallback_explanation(model_name, X, feature_names)

        registry = self.env['financial.ai.model.registry']
        training = self.env['financial.ai.model.training']

        prod_model = registry.get_production_model(model_name)
        if not prod_model:
            return {'error': 'No production model found'}

        model_bundle = training.deserialize_model(prod_model.serialized_model)
        if model_bundle is None:
            return {'error': 'Failed to deserialize model'}

        model = model_bundle.get('model')
        scaler = model_bundle.get('scaler')

        if scaler is not None:
            X_scaled = scaler.transform(X)
        else:
            X_scaled = X

        try:
            explainer = shap.TreeExplainer(model)
            shap_values = explainer.shap_values(X_scaled)
        except Exception:
            try:
                explainer = shap.KernelExplainer(model.predict, X_scaled[:50])
                shap_values = explainer.shap_values(X_scaled)
            except Exception as e:
                _logger.warning('SHAP failed: %s', e)
                return self._fallback_explanation(model_name, X, feature_names)

        if feature_names is None:
            feature_names = [f'feature_{i}' for i in range(X.shape[1])]

        explanations = []
        for i in range(len(X)):
            sv = shap_values[i] if len(shap_values.shape) == 2 else shap_values[0][i]
            sorted_idx = np.argsort(np.abs(sv))[::-1]
            top_features = []
            for idx in sorted_idx[:5]:
                top_features.append({
                    'feature': feature_names[idx],
                    'shap_value': float(sv[idx]),
                    'feature_value': float(X[i][idx]),
                    'direction': 'positive' if sv[idx] > 0 else 'negative',
                })
            explanations.append({
                'sample_index': i,
                'top_features': top_features,
                'base_value': float(explainer.expected_value)
                              if np.isscalar(explainer.expected_value)
                              else float(explainer.expected_value[0]),
            })

        return {'explanations': explanations, 'method': 'shap'}

    @api.model
    def _fallback_explanation(self, model_name, X, feature_names=None):
        """Feature importance-based explanation when SHAP unavailable."""
        registry = self.env['financial.ai.model.registry']
        training = self.env['financial.ai.model.training']

        prod_model = registry.get_production_model(model_name)
        if not prod_model:
            return {'error': 'No production model found'}

        model_bundle = training.deserialize_model(prod_model.serialized_model)
        if model_bundle is None:
            return {'error': 'Failed to deserialize model'}

        model = model_bundle.get('model')
        if feature_names is None:
            feature_names = [f'feature_{i}' for i in range(X.shape[1])]

        importances = []
        if hasattr(model, 'feature_importances_'):
            fi = model.feature_importances_
            sorted_idx = np.argsort(fi)[::-1]
            for idx in sorted_idx[:10]:
                importances.append({
                    'feature': feature_names[idx],
                    'importance': float(fi[idx]),
                })

        return {
            'importances': importances,
            'method': 'feature_importance',
            'model': prod_model.display_name,
        }

    @api.model
    def explain_fraud_alert(self, fraud_id):
        """Generate explanation for a specific fraud detection alert."""
        fraud = self.env['financial.ai.fraud'].browse(fraud_id)
        if not fraud.exists():
            return {'error': 'Fraud alert not found'}

        explanation = {
            'alert': fraud.alert_reference,
            'type': fraud.fraud_type,
            'method': fraud.detection_method,
            'factors': [],
        }

        if fraud.deviation_percentage > 0:
            explanation['factors'].append({
                'factor': 'Amount Deviation',
                'description': f'Transaction deviates by {fraud.deviation_percentage:.1f}% from expected',
                'impact': 'high' if fraud.deviation_percentage > 50 else 'medium',
            })

        if fraud.fraud_type == 'duplicate_payment':
            explanation['factors'].append({
                'factor': 'Duplicate Detection',
                'description': 'Multiple payments with identical amount, partner, and date',
                'impact': 'high',
            })

        if fraud.explanation:
            explanation['ai_narrative'] = fraud.explanation

        return explanation

    @api.model
    def explain_credit_risk(self, partner_id):
        """Generate explanation for a credit risk score."""
        risk = self.env['financial.ai.credit.risk'].search([
            ('partner_id', '=', partner_id),
        ], limit=1)
        if not risk:
            return {'error': 'No risk score found'}

        return {
            'partner': risk.partner_id.name,
            'risk_score': risk.risk_score,
            'tier': risk.risk_tier,
            'factors': risk.risk_factors or 'N/A',
            'recommendation': risk.recommendation,
            'key_metrics': {
                'avg_payment_delay': risk.avg_payment_delay_days,
                'on_time_rate': risk.on_time_payment_rate,
                'overdue_ratio': risk.overdue_ratio,
                'credit_utilization': risk.credit_utilization,
            },
        }
