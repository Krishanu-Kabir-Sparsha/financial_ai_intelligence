# -*- coding: utf-8 -*-
import logging

from odoo import api, fields, models, _

_logger = logging.getLogger(__name__)


class BiasDetectionModel(models.Model):
    """Bias detection for financial decisions — tracks fairness metrics,
    protected attributes, and generates bias alerts."""
    _name = 'financial.ai.bias'
    _description = 'Bias Detection'
    _order = 'detection_date desc'
    _rec_name = 'alert_reference'

    alert_reference = fields.Char(
        string='Reference', required=True, index=True, copy=False,
        default=lambda self: _('New'))
    detection_date = fields.Date(
        string='Detection Date', default=fields.Date.today, index=True)
    company_id = fields.Many2one(
        'res.company', string='Company', required=True,
        default=lambda self: self.env.company)

    # Domain
    decision_domain = fields.Selection([
        ('credit_approval', 'Credit Approval'),
        ('payment_approval', 'Payment Approval'),
        ('regional_funding', 'Regional Funding'),
        ('budget_allocation', 'Budget Allocation'),
        ('vendor_selection', 'Vendor Selection'),
        ('expense_approval', 'Expense Approval'),
    ], string='Decision Domain', required=True, index=True)

    # Protected attribute
    protected_attribute = fields.Selection([
        ('region', 'Region / Geography'),
        ('department', 'Department'),
        ('partner_type', 'Partner Type'),
        ('company_size', 'Company Size'),
        ('industry', 'Industry Sector'),
    ], string='Protected Attribute', required=True)
    attribute_value_a = fields.Char(string='Group A Value')
    attribute_value_b = fields.Char(string='Group B Value')

    # Fairness metrics
    demographic_parity = fields.Float(
        string='Demographic Parity', digits=(10, 4),
        help='Ratio of positive outcomes between groups (1.0 = perfectly fair)')
    equal_opportunity = fields.Float(
        string='Equal Opportunity', digits=(10, 4),
        help='TPR parity between groups')
    disparate_impact = fields.Float(
        string='Disparate Impact Ratio', digits=(10, 4),
        help='< 0.8 indicates potential bias (four-fifths rule)')
    statistical_parity_diff = fields.Float(
        string='Statistical Parity Difference', digits=(10, 4))

    # Counts
    group_a_total = fields.Integer(string='Group A Total')
    group_a_positive = fields.Integer(string='Group A Positive')
    group_b_total = fields.Integer(string='Group B Total')
    group_b_positive = fields.Integer(string='Group B Positive')

    # Alert thresholds
    is_biased = fields.Boolean(
        string='Bias Detected', compute='_compute_bias_status', store=True)
    bias_severity = fields.Selection([
        ('none', 'No Bias'),
        ('low', 'Low'),
        ('medium', 'Medium'),
        ('high', 'High'),
        ('critical', 'Critical'),
    ], string='Bias Severity', compute='_compute_bias_status', store=True)

    # Details
    analysis_details = fields.Text(string='Analysis Details')
    remediation_suggestion = fields.Text(string='Remediation Suggestion')

    state = fields.Selection([
        ('draft', 'Draft'),
        ('detected', 'Bias Detected'),
        ('reviewed', 'Under Review'),
        ('mitigated', 'Mitigated'),
        ('cleared', 'Cleared — No Bias'),
    ], string='Status', default='draft')

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('alert_reference', _('New')) == _('New'):
                vals['alert_reference'] = self.env['ir.sequence'].next_by_code(
                    'financial.ai.bias') or _('New')
        return super().create(vals_list)

    @api.depends('disparate_impact', 'demographic_parity')
    def _compute_bias_status(self):
        for rec in self:
            di = rec.disparate_impact
            if di and di < 0.8:
                rec.is_biased = True
                if di < 0.5:
                    rec.bias_severity = 'critical'
                elif di < 0.65:
                    rec.bias_severity = 'high'
                elif di < 0.75:
                    rec.bias_severity = 'medium'
                else:
                    rec.bias_severity = 'low'
            else:
                rec.is_biased = False
                rec.bias_severity = 'none'

    def action_mark_reviewed(self):
        self.write({'state': 'reviewed'})

    def action_mark_mitigated(self):
        self.write({'state': 'mitigated'})

    def action_clear(self):
        self.write({'state': 'cleared'})

    @api.model
    def run_bias_monitoring(self):
        """Run bias checks across financial decision domains."""
        _logger.info('Running bias monitoring...')
        self._check_regional_funding_bias()
        self._check_credit_approval_bias()
        _logger.info('Bias monitoring complete.')

    def _check_regional_funding_bias(self):
        """Check for regional bias in funding/payment approvals."""
        dataset = self.env['financial.ai.dataset']
        regions = dataset.read_group(
            [('category', '=', 'revenue'), ('region', '!=', False)],
            ['region', 'amount'], ['region'])
        if len(regions) < 2:
            return
        sorted_regions = sorted(regions, key=lambda r: r['amount'], reverse=True)
        top = sorted_regions[0]
        bottom = sorted_regions[-1]
        top_avg = top['amount'] / max(top['region_count'], 1)
        bottom_avg = bottom['amount'] / max(bottom['region_count'], 1)
        di = bottom_avg / top_avg if top_avg > 0 else 1.0

        vals = {
            'decision_domain': 'regional_funding',
            'protected_attribute': 'region',
            'attribute_value_a': top['region'],
            'attribute_value_b': bottom['region'],
            'disparate_impact': di,
            'demographic_parity': di,
            'group_a_total': top['region_count'],
            'group_a_positive': top['region_count'],
            'group_b_total': bottom['region_count'],
            'group_b_positive': bottom['region_count'],
            'company_id': self.env.company.id,
            'state': 'detected' if di < 0.8 else 'cleared',
            'analysis_details': (
                f'Regional funding comparison: {top["region"]} avg '
                f'{top_avg:,.2f} vs {bottom["region"]} avg '
                f'{bottom_avg:,.2f}. DI ratio: {di:.4f}'),
            'remediation_suggestion': (
                'Review regional allocation policies for equitable '
                'distribution.' if di < 0.8 else 'No remediation needed.'),
        }
        self.create(vals)

    def _check_credit_approval_bias(self):
        """Check for bias in credit risk scoring across partner segments."""
        risk_model = self.env['financial.ai.credit.risk']
        risks = risk_model.search([('company_id', '=', self.env.company.id)])
        if len(risks) < 10:
            return
        high_risk = risks.filtered(lambda r: r.risk_score > 60)
        low_risk = risks.filtered(lambda r: r.risk_score <= 60)
        if not high_risk or not low_risk:
            return
        di = len(low_risk) / len(risks) if risks else 1.0
        vals = {
            'decision_domain': 'credit_approval',
            'protected_attribute': 'partner_type',
            'attribute_value_a': 'Low Risk Group',
            'attribute_value_b': 'High Risk Group',
            'disparate_impact': di,
            'group_a_total': len(low_risk),
            'group_a_positive': len(low_risk),
            'group_b_total': len(high_risk),
            'group_b_positive': 0,
            'company_id': self.env.company.id,
            'state': 'detected' if di < 0.8 else 'cleared',
            'analysis_details': (
                f'Credit approval distribution: {len(low_risk)} low-risk '
                f'vs {len(high_risk)} high-risk customers.'),
        }
        self.create(vals)

    @api.model
    def get_bias_dashboard_data(self):
        records = self.search([('company_id', '=', self.env.company.id)])
        return {
            'total_checks': len(records),
            'bias_detected': len(records.filtered(lambda r: r.is_biased)),
            'by_domain': {
                d[0]: len(records.filtered(lambda r, dd=d[0]: r.decision_domain == dd))
                for d in self._fields['decision_domain'].selection
            },
            'by_severity': {
                'critical': len(records.filtered(lambda r: r.bias_severity == 'critical')),
                'high': len(records.filtered(lambda r: r.bias_severity == 'high')),
                'medium': len(records.filtered(lambda r: r.bias_severity == 'medium')),
                'low': len(records.filtered(lambda r: r.bias_severity == 'low')),
            },
            'recent': [{
                'ref': r.alert_reference,
                'domain': r.decision_domain,
                'severity': r.bias_severity,
                'di': r.disparate_impact,
                'state': r.state,
            } for r in records[:10]],
        }
