# -*- coding: utf-8 -*-
"""Bias monitoring service: orchestrates fairness metric computation
and bias alert generation."""
import logging

from odoo import api, models

_logger = logging.getLogger(__name__)


class BiasMonitoringService(models.AbstractModel):
    _name = 'financial.ai.bias.monitoring.service'
    _description = 'Bias Monitoring Service'

    @api.model
    def run_bias_monitoring(self):
        """Run all bias monitoring checks."""
        _logger.info('Running bias monitoring...')
        self.env['financial.ai.bias'].run_bias_monitoring()
        _logger.info('Bias monitoring complete.')

    @api.model
    def get_bias_report(self):
        """Generate comprehensive bias report."""
        bias_model = self.env['financial.ai.bias']
        dashboard = bias_model.get_bias_dashboard_data()

        biased = bias_model.search([
            ('is_biased', '=', True),
            ('state', 'not in', ('mitigated', 'cleared')),
            ('company_id', '=', self.env.company.id),
        ])

        report = {
            'summary': dashboard,
            'active_bias_alerts': [{
                'ref': b.alert_reference,
                'domain': b.decision_domain,
                'attribute': b.protected_attribute,
                'di_ratio': b.disparate_impact,
                'severity': b.bias_severity,
                'groups': {
                    'a': {'label': b.attribute_value_a, 'total': b.group_a_total,
                          'positive': b.group_a_positive},
                    'b': {'label': b.attribute_value_b, 'total': b.group_b_total,
                          'positive': b.group_b_positive},
                },
                'remediation': b.remediation_suggestion,
            } for b in biased],
            'fairness_metrics': {
                'avg_disparate_impact': sum(b.disparate_impact for b in biased) / max(len(biased), 1),
                'domains_affected': list(set(b.decision_domain for b in biased)),
            },
        }
        return report
