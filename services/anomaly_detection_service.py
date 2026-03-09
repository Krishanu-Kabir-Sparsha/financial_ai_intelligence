# -*- coding: utf-8 -*-
"""Anomaly detection service: general-purpose anomaly detection across
all financial data types."""
import logging
import numpy as np

from odoo import api, models

_logger = logging.getLogger(__name__)

try:
    from sklearn.ensemble import IsolationForest
    HAS_SKLEARN = True
except ImportError:
    HAS_SKLEARN = False


class AnomalyDetectionService(models.AbstractModel):
    _name = 'financial.ai.anomaly.detection.service'
    _description = 'Anomaly Detection Service'

    @api.model
    def run_anomaly_detection(self):
        """Run anomaly detection and flag records in the dataset."""
        _logger.info('Running anomaly detection...')
        dataset = self.env['financial.ai.dataset']
        records = dataset.search([
            ('state', 'in', ('validated', 'processed')),
            ('is_anomaly', '=', False),
        ], limit=50000)

        if not records or len(records) < 20:
            _logger.info('Insufficient data for anomaly detection.')
            return 0

        amounts = np.array([r.amount for r in records]).reshape(-1, 1)

        if HAS_SKLEARN:
            return self._detect_with_isolation_forest(records, amounts)
        else:
            return self._detect_with_statistics(records, amounts)

    @api.model
    def _detect_with_isolation_forest(self, records, amounts):
        """Use Isolation Forest for anomaly detection."""
        model = IsolationForest(contamination=0.02, random_state=42)
        preds = model.fit_predict(amounts)
        scores = model.decision_function(amounts)

        flagged = 0
        for i, rec in enumerate(records):
            if preds[i] == -1:
                rec.write({
                    'is_anomaly': True,
                    'anomaly_score': abs(float(scores[i])),
                })
                flagged += 1

        _logger.info('Flagged %d anomalies via Isolation Forest.', flagged)
        return flagged

    @api.model
    def _detect_with_statistics(self, records, amounts):
        """Statistical anomaly detection fallback (Z-score method)."""
        mean = float(np.mean(amounts))
        std = float(np.std(amounts))
        if std == 0:
            return 0

        flagged = 0
        for i, rec in enumerate(records):
            z_score = abs((rec.amount - mean) / std)
            if z_score > 3:
                rec.write({
                    'is_anomaly': True,
                    'anomaly_score': z_score,
                })
                flagged += 1

        _logger.info('Flagged %d anomalies via Z-score.', flagged)
        return flagged

    @api.model
    def get_anomaly_summary(self):
        """Get summary of detected anomalies."""
        anomalies = self.env['financial.ai.dataset'].search([
            ('is_anomaly', '=', True),
            ('company_id', '=', self.env.company.id),
        ])
        return {
            'total_anomalies': len(anomalies),
            'by_category': {
                cat: len(anomalies.filtered(lambda r, c=cat: r.category == c))
                for cat in ('revenue', 'expense', 'asset', 'liability')
            },
            'total_amount': sum(abs(a.amount) for a in anomalies),
            'recent': [{
                'ref': a.reference,
                'category': a.category,
                'amount': a.amount,
                'score': a.anomaly_score,
                'date': str(a.date),
            } for a in anomalies[:10]],
        }
