# -*- coding: utf-8 -*-
"""Data pipeline for ETL from Odoo financial data into ML-ready matrices.
Supports chunked processing for large datasets (100M+ records)."""
import logging
from datetime import timedelta

import numpy as np

try:
    import pandas as pd
except ImportError:
    pd = None

from odoo import api, fields, models

_logger = logging.getLogger(__name__)

CHUNK_SIZE = 10000


class FinancialDataPipeline(models.AbstractModel):
    _name = 'financial.ai.data.pipeline'
    _description = 'Financial Data Pipeline'

    @api.model
    def extract_financial_data(self, date_from=None, date_to=None,
                               categories=None, chunk_size=CHUNK_SIZE):
        """Extract financial data in chunks for memory efficiency."""
        if pd is None:
            _logger.warning('pandas not installed. Falling back to dicts.')
            return self._extract_as_dicts(date_from, date_to, categories)

        domain = [('state', 'in', ('validated', 'processed'))]
        if date_from:
            domain.append(('date', '>=', date_from))
        if date_to:
            domain.append(('date', '<=', date_to))
        if categories:
            domain.append(('category', 'in', categories))

        dataset = self.env['financial.ai.dataset']
        total = dataset.search_count(domain)
        _logger.info('Extracting %d records...', total)

        all_frames = []
        for offset in range(0, total, chunk_size):
            records = dataset.search(domain, limit=chunk_size, offset=offset)
            chunk_data = [{
                'id': r.id, 'date': r.date, 'category': r.category,
                'subcategory': r.subcategory, 'amount': r.amount,
                'partner_id': r.partner_id.id if r.partner_id else 0,
                'product_id': r.product_id.id if r.product_id else 0,
                'region': r.region or 'Unknown',
                'source_model': r.source_model,
                'is_anomaly': r.is_anomaly,
                'anomaly_score': r.anomaly_score,
            } for r in records]
            all_frames.append(pd.DataFrame(chunk_data))

        if not all_frames:
            return pd.DataFrame()
        return pd.concat(all_frames, ignore_index=True)

    @api.model
    def _extract_as_dicts(self, date_from=None, date_to=None, categories=None):
        """Fallback extraction to list of dicts when pandas unavailable."""
        domain = [('state', 'in', ('validated', 'processed'))]
        if date_from:
            domain.append(('date', '>=', date_from))
        if date_to:
            domain.append(('date', '<=', date_to))
        if categories:
            domain.append(('category', 'in', categories))

        records = self.env['financial.ai.dataset'].search(domain)
        return [{
            'id': r.id, 'date': str(r.date), 'category': r.category,
            'subcategory': r.subcategory, 'amount': r.amount,
            'partner_id': r.partner_id.id if r.partner_id else 0,
            'region': r.region or 'Unknown',
        } for r in records]

    @api.model
    def build_feature_matrix(self, data, target_col='amount'):
        """Transform extracted data into a feature matrix for ML models."""
        if pd is None or not isinstance(data, pd.DataFrame) or data.empty:
            return None, None

        df = data.copy()

        # Date features
        if 'date' in df.columns:
            df['date'] = pd.to_datetime(df['date'])
            df['month'] = df['date'].dt.month
            df['quarter'] = df['date'].dt.quarter
            df['day_of_week'] = df['date'].dt.dayofweek
            df['day_of_year'] = df['date'].dt.dayofyear
            df['is_month_end'] = df['date'].dt.is_month_end.astype(int)
            df['is_quarter_end'] = df['date'].dt.is_quarter_end.astype(int)

        # Encode categoricals
        cat_cols = ['category', 'subcategory', 'source_model', 'region']
        for col in cat_cols:
            if col in df.columns:
                df[col] = df[col].astype('category').cat.codes

        # Select features
        feature_cols = [
            c for c in df.columns
            if c not in ('id', 'date', target_col, 'is_anomaly')
            and df[c].dtype in ('int64', 'float64', 'int32', 'int8')
        ]

        X = df[feature_cols].fillna(0).values
        y = df[target_col].values if target_col in df.columns else None
        return X, y

    @api.model
    def build_time_series(self, category='revenue', freq='M', months=24):
        """Build a time series DataFrame for forecasting."""
        if pd is None:
            return None

        date_from = fields.Date.today() - timedelta(days=months * 30)
        data = self.extract_financial_data(
            date_from=date_from, categories=[category])

        if data.empty:
            return None

        data['date'] = pd.to_datetime(data['date'])
        ts = data.groupby(pd.Grouper(key='date', freq=freq))[
            'amount'].sum().reset_index()
        ts.columns = ['ds', 'y']
        return ts

    @api.model
    def get_partner_features(self, partner_id):
        """Build feature vector for a single partner (credit scoring)."""
        dataset = self.env['financial.ai.dataset']
        records = dataset.search([
            ('partner_id', '=', partner_id),
            ('state', 'in', ('validated', 'processed')),
        ])
        if not records:
            return {}

        amounts = [r.amount for r in records]
        return {
            'total_transactions': len(records),
            'total_amount': sum(amounts),
            'avg_amount': sum(amounts) / len(amounts),
            'max_amount': max(amounts),
            'min_amount': min(amounts),
            'std_amount': float(np.std(amounts)) if len(amounts) > 1 else 0,
            'revenue_count': len([r for r in records if r.category == 'revenue']),
            'expense_count': len([r for r in records if r.category == 'expense']),
        }
