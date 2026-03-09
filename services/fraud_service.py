# -*- coding: utf-8 -*-
"""Fraud service: orchestrates fraud scanning using rule-based and ML methods."""
import logging

from odoo import api, models

_logger = logging.getLogger(__name__)

try:
    from sklearn.ensemble import IsolationForest
    from sklearn.neighbors import LocalOutlierFactor
    HAS_SKLEARN = True
except ImportError:
    HAS_SKLEARN = False

import numpy as np


class FraudService(models.AbstractModel):
    _name = 'financial.ai.fraud.service'
    _description = 'Fraud Detection Service'

    @api.model
    def run_full_scan(self):
        """Run complete fraud detection pipeline."""
        _logger.info('Running full fraud scan...')
        total = 0

        # Rule-based detection
        total += self.env['financial.ai.fraud'].run_rule_based_detection()

        # ML-based detection
        if HAS_SKLEARN:
            total += self._run_isolation_forest()
            total += self._run_local_outlier_factor()

        _logger.info('Fraud scan complete. %d total alerts.', total)
        return total

    @api.model
    def _run_isolation_forest(self):
        """Detect anomalies using Isolation Forest."""
        pipeline = self.env['financial.ai.data.pipeline']
        data = pipeline.extract_financial_data()

        try:
            import pandas as pd
            if not isinstance(data, pd.DataFrame) or data.empty:
                return 0
        except ImportError:
            return 0

        X, _ = pipeline.build_feature_matrix(data)
        if X is None or len(X) < 20:
            return 0

        model = IsolationForest(contamination=0.05, random_state=42, n_jobs=-1)
        preds = model.fit_predict(X)
        scores = model.decision_function(X)

        anomaly_indices = np.where(preds == -1)[0]
        alerts_created = 0

        for idx in anomaly_indices[:50]:  # Limit to 50 alerts per scan
            row = data.iloc[idx]
            existing = self.env['financial.ai.fraud'].search([
                ('source_model', '=', 'financial.ai.dataset'),
                ('source_record_id', '=', int(row.get('id', 0))),
                ('detection_method', '=', 'isolation_forest'),
                ('state', '!=', 'false_positive'),
            ], limit=1)
            if existing:
                continue

            self.env['financial.ai.fraud'].create({
                'fraud_type': 'irregular_transaction',
                'source_model': 'financial.ai.dataset',
                'source_record_id': int(row.get('id', 0)),
                'transaction_amount': float(row.get('amount', 0)),
                'anomaly_score': float(scores[idx]),
                'severity_score': min(abs(float(scores[idx])) * 100, 100),
                'confidence': 70.0,
                'detection_method': 'isolation_forest',
                'explanation': f'Isolation Forest anomaly score: {scores[idx]:.4f}',
                'company_id': self.env.company.id,
            })
            alerts_created += 1

        return alerts_created

    @api.model
    def _run_local_outlier_factor(self):
        """Detect anomalies using Local Outlier Factor."""
        pipeline = self.env['financial.ai.data.pipeline']
        data = pipeline.extract_financial_data()

        try:
            import pandas as pd
            if not isinstance(data, pd.DataFrame) or data.empty:
                return 0
        except ImportError:
            return 0

        X, _ = pipeline.build_feature_matrix(data)
        if X is None or len(X) < 20:
            return 0

        model = LocalOutlierFactor(n_neighbors=20, contamination=0.05)
        preds = model.fit_predict(X)
        scores = model.negative_outlier_factor_

        anomaly_indices = np.where(preds == -1)[0]
        alerts_created = 0

        for idx in anomaly_indices[:30]:
            row = data.iloc[idx]
            existing = self.env['financial.ai.fraud'].search([
                ('source_model', '=', 'financial.ai.dataset'),
                ('source_record_id', '=', int(row.get('id', 0))),
                ('detection_method', '=', 'lof'),
                ('state', '!=', 'false_positive'),
            ], limit=1)
            if existing:
                continue

            self.env['financial.ai.fraud'].create({
                'fraud_type': 'irregular_transaction',
                'source_model': 'financial.ai.dataset',
                'source_record_id': int(row.get('id', 0)),
                'transaction_amount': float(row.get('amount', 0)),
                'anomaly_score': float(scores[idx]),
                'severity_score': min(abs(float(scores[idx]) + 1) * 50, 100),
                'confidence': 65.0,
                'detection_method': 'lof',
                'explanation': f'LOF outlier score: {scores[idx]:.4f}',
                'company_id': self.env.company.id,
            })
            alerts_created += 1

        return alerts_created
