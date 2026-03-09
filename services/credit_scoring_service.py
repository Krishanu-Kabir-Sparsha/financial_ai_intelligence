# -*- coding: utf-8 -*-
"""Credit scoring service: orchestrates credit risk scoring and predictions."""
import logging

from odoo import api, models

_logger = logging.getLogger(__name__)


class CreditScoringService(models.AbstractModel):
    _name = 'financial.ai.credit.scoring.service'
    _description = 'Credit Scoring Service'

    @api.model
    def run_scoring(self):
        """Run credit risk scoring for all customers."""
        _logger.info('Running credit scoring...')
        self.env['financial.ai.credit.risk'].compute_credit_risk_scores()
        _logger.info('Credit scoring complete.')

    @api.model
    def get_partner_risk_profile(self, partner_id):
        """Get comprehensive risk profile for a partner."""
        risk = self.env['financial.ai.credit.risk'].search([
            ('partner_id', '=', partner_id),
            ('company_id', '=', self.env.company.id),
        ], limit=1)

        if not risk:
            return {'error': 'No risk profile found. Run scoring first.'}

        explainer = self.env['financial.ai.explainable']
        explanation = explainer.explain_credit_risk(partner_id)

        return {
            'partner_id': partner_id,
            'partner_name': risk.partner_id.name,
            'risk_score': risk.risk_score,
            'risk_tier': risk.risk_tier,
            'risk_trend': risk.risk_trend,
            'default_probability': risk.default_probability,
            'payment_metrics': {
                'avg_delay_days': risk.avg_payment_delay_days,
                'on_time_rate': risk.on_time_payment_rate,
                'total_outstanding': risk.total_outstanding,
                'total_overdue': risk.total_overdue,
                'credit_utilization': risk.credit_utilization,
            },
            'credit_limits': {
                'current': risk.current_credit_limit,
                'recommended': risk.recommended_credit_limit,
            },
            'explanation': explanation,
            'recommendation': risk.recommendation,
        }

    @api.model
    def get_portfolio_risk_summary(self):
        """Get portfolio-level risk summary."""
        risk_data = self.env['financial.ai.credit.risk'].get_risk_heatmap_data()
        return risk_data
