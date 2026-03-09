# -*- coding: utf-8 -*-
import logging

from odoo import api, fields, models, _

_logger = logging.getLogger(__name__)


class CreditRiskModel(models.Model):
    """Customer credit risk scoring with risk tier classification,
    payment behavior analysis, and credit limit recommendations."""
    _name = 'financial.ai.credit.risk'
    _description = 'Credit Risk Model'
    _order = 'risk_score desc'
    _rec_name = 'partner_id'

    partner_id = fields.Many2one(
        'res.partner', string='Customer', required=True, index=True)
    company_id = fields.Many2one(
        'res.company', string='Company', required=True,
        default=lambda self: self.env.company)
    currency_id = fields.Many2one(
        'res.currency', string='Currency',
        default=lambda self: self.env.company.currency_id)

    # Risk scoring
    risk_score = fields.Float(
        string='Risk Score', digits=(10, 2),
        help='Risk score from 0 (lowest risk) to 100 (highest risk)')
    risk_tier = fields.Selection([
        ('very_low', 'Very Low Risk'),
        ('low', 'Low Risk'),
        ('medium', 'Medium Risk'),
        ('high', 'High Risk'),
        ('very_high', 'Very High Risk'),
    ], string='Risk Tier', compute='_compute_risk_tier', store=True)
    risk_trend = fields.Selection([
        ('improving', 'Improving'),
        ('stable', 'Stable'),
        ('deteriorating', 'Deteriorating'),
    ], string='Risk Trend', default='stable')

    # Payment behavior
    avg_payment_delay_days = fields.Float(
        string='Avg Payment Delay (days)', digits=(10, 1))
    max_payment_delay_days = fields.Integer(
        string='Max Payment Delay (days)')
    on_time_payment_rate = fields.Float(
        string='On-Time Payment Rate (%)', digits=(5, 2))
    total_invoiced = fields.Monetary(
        string='Total Invoiced', currency_field='currency_id')
    total_outstanding = fields.Monetary(
        string='Total Outstanding', currency_field='currency_id')
    total_overdue = fields.Monetary(
        string='Total Overdue', currency_field='currency_id')
    overdue_ratio = fields.Float(
        string='Overdue Ratio (%)', digits=(5, 2))

    # Credit limits
    current_credit_limit = fields.Monetary(
        string='Current Credit Limit', currency_field='currency_id')
    recommended_credit_limit = fields.Monetary(
        string='Recommended Credit Limit', currency_field='currency_id')
    credit_utilization = fields.Float(
        string='Credit Utilization (%)', digits=(5, 2))

    # Predictions
    default_probability = fields.Float(
        string='Default Probability (%)', digits=(10, 4))
    expected_loss = fields.Monetary(
        string='Expected Loss', currency_field='currency_id')
    predicted_payment_delay = fields.Float(
        string='Predicted Next Payment Delay (days)', digits=(10, 1))

    # Model info
    model_version = fields.Char(string='Model Version')
    last_scored_date = fields.Datetime(string='Last Scored')
    scoring_method = fields.Selection([
        ('rule_based', 'Rule-Based'),
        ('ml_model', 'ML Model'),
        ('hybrid', 'Hybrid'),
    ], string='Scoring Method', default='rule_based')

    # Explanation
    risk_factors = fields.Text(
        string='Risk Factors',
        help='JSON: top factors contributing to the risk score')
    recommendation = fields.Text(string='Recommendation')

    assessment_date = fields.Date(
        string='Assessment Date', default=fields.Date.today)

    @api.depends('risk_score')
    def _compute_risk_tier(self):
        for record in self:
            if record.risk_score <= 20:
                record.risk_tier = 'very_low'
            elif record.risk_score <= 40:
                record.risk_tier = 'low'
            elif record.risk_score <= 60:
                record.risk_tier = 'medium'
            elif record.risk_score <= 80:
                record.risk_tier = 'high'
            else:
                record.risk_tier = 'very_high'

    @api.model
    def compute_credit_risk_scores(self):
        """Compute credit risk scores for all customers with transactions."""
        partners = self.env['res.partner'].search([
            ('customer_rank', '>', 0),
        ])

        for partner in partners:
            # Get invoices
            invoices = self.env['account.move'].search([
                ('partner_id', '=', partner.id),
                ('move_type', 'in', ('out_invoice', 'out_refund')),
                ('state', '=', 'posted'),
            ])

            if not invoices:
                continue

            total_invoiced = sum(
                inv.amount_total for inv in invoices
                if inv.move_type == 'out_invoice')
            total_outstanding = sum(
                inv.amount_residual for inv in invoices
                if inv.move_type == 'out_invoice')
            total_overdue = sum(
                inv.amount_residual for inv in invoices
                if inv.move_type == 'out_invoice' and
                inv.invoice_date_due and
                inv.invoice_date_due < fields.Date.today())

            # Compute payment delays
            paid_invoices = invoices.filtered(
                lambda i: i.payment_state == 'paid' and
                i.move_type == 'out_invoice')
            delays = []
            for inv in paid_invoices:
                if inv.invoice_date_due:
                    last_payment = self.env['account.payment'].search([
                        ('partner_id', '=', partner.id),
                        ('state', '=', 'posted'),
                        ('date', '>=', inv.invoice_date),
                    ], order='date desc', limit=1)
                    if last_payment:
                        delay = (
                            last_payment.date - inv.invoice_date_due).days
                        delays.append(max(delay, 0))

            avg_delay = sum(delays) / len(delays) if delays else 0
            max_delay = max(delays) if delays else 0
            on_time_rate = (
                len([d for d in delays if d <= 0]) / len(delays) * 100
                if delays else 100)

            # Rule-based risk score
            risk_score = 0
            risk_factors = []

            # Payment delay factor (0-30 points)
            if avg_delay > 90:
                risk_score += 30
                risk_factors.append('Severe payment delays (>90 days)')
            elif avg_delay > 60:
                risk_score += 25
                risk_factors.append('Significant payment delays (>60 days)')
            elif avg_delay > 30:
                risk_score += 15
                risk_factors.append('Moderate payment delays (>30 days)')
            elif avg_delay > 7:
                risk_score += 5
                risk_factors.append('Minor payment delays')

            # Overdue ratio factor (0-30 points)
            overdue_ratio = (
                total_overdue / total_invoiced * 100
                if total_invoiced > 0 else 0)
            if overdue_ratio > 50:
                risk_score += 30
                risk_factors.append(
                    f'High overdue ratio: {overdue_ratio:.1f}%')
            elif overdue_ratio > 25:
                risk_score += 20
                risk_factors.append(
                    f'Moderate overdue ratio: {overdue_ratio:.1f}%')
            elif overdue_ratio > 10:
                risk_score += 10
                risk_factors.append(
                    f'Some overdue: {overdue_ratio:.1f}%')

            # On-time payment factor (0-20 points)
            if on_time_rate < 50:
                risk_score += 20
                risk_factors.append(
                    f'Low on-time rate: {on_time_rate:.1f}%')
            elif on_time_rate < 70:
                risk_score += 10
                risk_factors.append(
                    f'Below-average on-time rate: {on_time_rate:.1f}%')

            # Outstanding concentration (0-20 points)
            credit_util = (
                total_outstanding / partner.credit_limit * 100
                if partner.credit_limit > 0 else 0)
            if credit_util > 90:
                risk_score += 20
                risk_factors.append('Near credit limit')
            elif credit_util > 70:
                risk_score += 10
                risk_factors.append('High credit utilization')

            risk_score = min(risk_score, 100)

            # Recommendation
            if risk_score > 60:
                recommendation = (
                    'Consider reducing credit limit and requiring '
                    'advance payments. Monitor closely.')
            elif risk_score > 40:
                recommendation = (
                    'Review payment terms. Consider shorter payment '
                    'periods or partial prepayment.')
            else:
                recommendation = (
                    'Customer in good standing. Current credit terms '
                    'are appropriate.')

            # Default probability estimate
            default_prob = min(risk_score * 0.8, 100)
            expected_loss = total_outstanding * (default_prob / 100)

            # Recommended credit limit
            if risk_score > 60:
                rec_limit = total_invoiced * 0.1
            elif risk_score > 40:
                rec_limit = total_invoiced * 0.25
            else:
                rec_limit = total_invoiced * 0.5

            existing = self.search([
                ('partner_id', '=', partner.id),
                ('company_id', '=', self.env.company.id),
            ], limit=1)

            vals = {
                'risk_score': risk_score,
                'avg_payment_delay_days': avg_delay,
                'max_payment_delay_days': max_delay,
                'on_time_payment_rate': on_time_rate,
                'total_invoiced': total_invoiced,
                'total_outstanding': total_outstanding,
                'total_overdue': total_overdue,
                'overdue_ratio': overdue_ratio,
                'current_credit_limit': partner.credit_limit,
                'recommended_credit_limit': rec_limit,
                'credit_utilization': credit_util,
                'default_probability': default_prob,
                'expected_loss': expected_loss,
                'risk_factors': '\n'.join(risk_factors),
                'recommendation': recommendation,
                'scoring_method': 'rule_based',
                'last_scored_date': fields.Datetime.now(),
                'assessment_date': fields.Date.today(),
            }

            if existing:
                existing.write(vals)
            else:
                vals.update({
                    'partner_id': partner.id,
                    'company_id': self.env.company.id,
                    'currency_id': self.env.company.currency_id.id,
                })
                self.create(vals)

        _logger.info('Credit risk scoring complete for %d customers.',
                     len(partners))

    @api.model
    def get_risk_heatmap_data(self):
        """Return risk distribution data for heatmap visualization."""
        records = self.search([
            ('company_id', '=', self.env.company.id),
        ])
        tiers = {
            'very_low': 0, 'low': 0, 'medium': 0,
            'high': 0, 'very_high': 0
        }
        for r in records:
            if r.risk_tier in tiers:
                tiers[r.risk_tier] += 1

        top_risks = self.search([
            ('company_id', '=', self.env.company.id),
            ('risk_score', '>', 60),
        ], order='risk_score desc', limit=10)

        return {
            'distribution': tiers,
            'top_risks': [{
                'partner': r.partner_id.name,
                'score': r.risk_score,
                'tier': r.risk_tier,
                'outstanding': r.total_outstanding,
                'default_prob': r.default_probability,
            } for r in top_risks],
            'total_exposure': sum(r.total_outstanding for r in records),
            'total_expected_loss': sum(r.expected_loss for r in records),
        }
