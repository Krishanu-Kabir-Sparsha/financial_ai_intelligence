# -*- coding: utf-8 -*-
import logging
import math

from odoo import api, fields, models, _

_logger = logging.getLogger(__name__)


class FraudDetectionModel(models.Model):
    _name = 'financial.ai.fraud'
    _description = 'Fraud Detection'
    _order = 'detection_date desc, severity_score desc'
    _rec_name = 'alert_reference'

    alert_reference = fields.Char(
        string='Alert Reference', required=True, index=True, copy=False,
        default=lambda self: _('New'))
    detection_date = fields.Datetime(
        string='Detection Date', default=fields.Datetime.now, index=True)
    company_id = fields.Many2one(
        'res.company', string='Company', required=True,
        default=lambda self: self.env.company)
    currency_id = fields.Many2one(
        'res.currency', string='Currency',
        default=lambda self: self.env.company.currency_id)

    fraud_type = fields.Selection([
        ('duplicate_payment', 'Duplicate Payment'),
        ('suspicious_refund', 'Suspicious Refund'),
        ('abnormal_expense', 'Abnormal Expense Spike'),
        ('irregular_transaction', 'Irregular Transaction'),
        ('phantom_vendor', 'Phantom Vendor'),
        ('round_amount', 'Suspicious Round Amounts'),
        ('split_transaction', 'Split Transactions'),
        ('timing_anomaly', 'Timing Anomaly'),
        ('other', 'Other'),
    ], string='Fraud Type', required=True, index=True)

    severity_score = fields.Float(string='Severity Score', digits=(10, 2))
    severity_level = fields.Selection([
        ('low', 'Low'), ('medium', 'Medium'),
        ('high', 'High'), ('critical', 'Critical'),
    ], string='Severity Level', compute='_compute_severity', store=True)

    detection_method = fields.Selection([
        ('isolation_forest', 'Isolation Forest'),
        ('autoencoder', 'Autoencoder'),
        ('lof', 'Local Outlier Factor'),
        ('rule_based', 'Rule-Based'),
        ('statistical', 'Statistical'),
        ('ensemble', 'Ensemble'),
    ], string='Detection Method')
    anomaly_score = fields.Float(string='Anomaly Score', digits=(10, 6))
    confidence = fields.Float(string='Confidence (%)', digits=(5, 2))
    model_version = fields.Char(string='Model Version')

    source_model = fields.Char(string='Source Model')
    source_record_id = fields.Integer(string='Source Record ID')
    transaction_amount = fields.Monetary(
        string='Transaction Amount', currency_field='currency_id')
    expected_amount = fields.Monetary(
        string='Expected Amount', currency_field='currency_id')
    deviation_amount = fields.Monetary(
        string='Deviation', currency_field='currency_id',
        compute='_compute_deviation', store=True)
    deviation_percentage = fields.Float(
        string='Deviation (%)', compute='_compute_deviation', store=True)

    partner_id = fields.Many2one('res.partner', string='Related Partner')
    user_id = fields.Many2one('res.users', string='Transaction User')
    transaction_date = fields.Date(string='Transaction Date')

    state = fields.Selection([
        ('new', 'New Alert'),
        ('investigating', 'Under Investigation'),
        ('confirmed', 'Confirmed Fraud'),
        ('false_positive', 'False Positive'),
        ('resolved', 'Resolved'),
    ], string='Status', default='new', index=True)

    investigator_id = fields.Many2one('res.users', string='Investigator')
    investigation_notes = fields.Text(string='Investigation Notes')
    resolution_notes = fields.Text(string='Resolution Notes')
    resolution_date = fields.Datetime(string='Resolution Date')
    financial_impact = fields.Monetary(
        string='Financial Impact', currency_field='currency_id')

    explanation = fields.Text(string='AI Explanation')
    top_features = fields.Text(string='Top Features (JSON)')
    prevention_action = fields.Text(string='Prevention Action')

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('alert_reference', _('New')) == _('New'):
                vals['alert_reference'] = self.env['ir.sequence'].next_by_code(
                    'financial.ai.fraud') or _('New')
        return super().create(vals_list)

    @api.depends('severity_score')
    def _compute_severity(self):
        for rec in self:
            if rec.severity_score >= 80:
                rec.severity_level = 'critical'
            elif rec.severity_score >= 60:
                rec.severity_level = 'high'
            elif rec.severity_score >= 40:
                rec.severity_level = 'medium'
            else:
                rec.severity_level = 'low'

    @api.depends('transaction_amount', 'expected_amount')
    def _compute_deviation(self):
        for rec in self:
            rec.deviation_amount = abs(
                rec.transaction_amount - rec.expected_amount)
            rec.deviation_percentage = (
                (rec.deviation_amount / rec.expected_amount * 100)
                if rec.expected_amount else 0.0)

    def action_start_investigation(self):
        self.write({'state': 'investigating', 'investigator_id': self.env.uid})

    def action_confirm_fraud(self):
        self.write({'state': 'confirmed',
                    'resolution_date': fields.Datetime.now()})

    def action_mark_false_positive(self):
        self.write({'state': 'false_positive',
                    'resolution_date': fields.Datetime.now()})

    def action_resolve(self):
        self.write({'state': 'resolved',
                    'resolution_date': fields.Datetime.now()})

    @api.model
    def run_rule_based_detection(self):
        _logger.info('Running rule-based fraud detection...')
        total = 0
        total += self._detect_duplicate_payments()
        total += self._detect_suspicious_refunds()
        total += self._detect_abnormal_expenses()
        total += self._detect_round_amounts()
        _logger.info('Rule-based detection: %d alerts.', total)
        return total

    def _detect_duplicate_payments(self):
        payments = self.env['account.payment'].search([
            ('state', '=', 'posted'), ('payment_type', '=', 'outbound'),
            ('date', '>=', fields.Date.today().replace(day=1)),
        ])
        alerts, seen = [], {}
        for p in payments:
            key = (p.partner_id.id, float(p.amount), str(p.date))
            if key in seen:
                if not self.search([
                    ('fraud_type', '=', 'duplicate_payment'),
                    ('source_model', '=', 'account.payment'),
                    ('source_record_id', '=', p.id),
                    ('state', '!=', 'false_positive'),
                ], limit=1):
                    alerts.append({
                        'fraud_type': 'duplicate_payment',
                        'source_model': 'account.payment',
                        'source_record_id': p.id,
                        'transaction_amount': p.amount,
                        'expected_amount': 0,
                        'partner_id': p.partner_id.id,
                        'transaction_date': p.date,
                        'severity_score': 70.0, 'confidence': 85.0,
                        'detection_method': 'rule_based',
                        'explanation': f'Duplicate payment: {p.amount} to {p.partner_id.name}',
                        'prevention_action': 'Review both payments.',
                        'company_id': self.env.company.id,
                        'currency_id': p.currency_id.id,
                    })
            else:
                seen[key] = p.id
        if alerts:
            self.create(alerts)
        return len(alerts)

    def _detect_suspicious_refunds(self):
        refunds = self.env['account.move'].search([
            ('move_type', '=', 'out_refund'), ('state', '=', 'posted'),
            ('date', '>=', fields.Date.today().replace(day=1)),
        ])
        if not refunds:
            return 0
        amounts = [r.amount_total for r in refunds]
        avg = sum(amounts) / len(amounts)
        std = math.sqrt(sum((x - avg) ** 2 for x in amounts) / len(amounts))
        alerts = []
        for r in refunds:
            if std > 0 and r.amount_total > avg + 2 * std:
                if not self.search([
                    ('fraud_type', '=', 'suspicious_refund'),
                    ('source_record_id', '=', r.id),
                    ('state', '!=', 'false_positive'),
                ], limit=1):
                    alerts.append({
                        'fraud_type': 'suspicious_refund',
                        'source_model': 'account.move',
                        'source_record_id': r.id,
                        'transaction_amount': r.amount_total,
                        'expected_amount': avg,
                        'partner_id': r.partner_id.id,
                        'transaction_date': r.date,
                        'severity_score': 65.0, 'confidence': 75.0,
                        'detection_method': 'statistical',
                        'explanation': f'Refund {r.amount_total:,.2f} exceeds 2-sigma.',
                        'company_id': self.env.company.id,
                        'currency_id': r.currency_id.id,
                    })
        if alerts:
            self.create(alerts)
        return len(alerts)

    def _detect_abnormal_expenses(self):
        try:
            expenses = self.env['hr.expense'].search([
                ('state', '=', 'done'),
                ('date', '>=', fields.Date.today().replace(day=1)),
            ])
        except Exception:
            return 0
        if not expenses:
            return 0
        amounts = [e.total_amount for e in expenses]
        avg = sum(amounts) / len(amounts)
        std = math.sqrt(sum((x - avg) ** 2 for x in amounts) / len(amounts))
        alerts = []
        for e in expenses:
            if std > 0 and e.total_amount > avg + 3 * std:
                if not self.search([
                    ('fraud_type', '=', 'abnormal_expense'),
                    ('source_record_id', '=', e.id),
                    ('state', '!=', 'false_positive'),
                ], limit=1):
                    alerts.append({
                        'fraud_type': 'abnormal_expense',
                        'source_model': 'hr.expense',
                        'source_record_id': e.id,
                        'transaction_amount': e.total_amount,
                        'expected_amount': avg,
                        'transaction_date': e.date,
                        'severity_score': 55.0, 'confidence': 70.0,
                        'detection_method': 'statistical',
                        'explanation': f'Expense {e.total_amount:,.2f} exceeds 3-sigma.',
                        'company_id': self.env.company.id,
                        'currency_id': e.currency_id.id,
                    })
        if alerts:
            self.create(alerts)
        return len(alerts)

    def _detect_round_amounts(self):
        payments = self.env['account.payment'].search([
            ('state', '=', 'posted'), ('amount', '>=', 50000),
            ('date', '>=', fields.Date.today().replace(day=1)),
        ])
        alerts = []
        for p in payments:
            if p.amount % 1000 == 0:
                if not self.search([
                    ('fraud_type', '=', 'round_amount'),
                    ('source_record_id', '=', p.id),
                    ('state', '!=', 'false_positive'),
                ], limit=1):
                    alerts.append({
                        'fraud_type': 'round_amount',
                        'source_model': 'account.payment',
                        'source_record_id': p.id,
                        'transaction_amount': p.amount,
                        'expected_amount': 0,
                        'partner_id': p.partner_id.id,
                        'transaction_date': p.date,
                        'severity_score': 35.0, 'confidence': 50.0,
                        'detection_method': 'rule_based',
                        'explanation': f'Large round payment: {p.amount:,.0f}',
                        'company_id': self.env.company.id,
                        'currency_id': p.currency_id.id,
                    })
        if alerts:
            self.create(alerts)
        return len(alerts)

    @api.model
    def get_fraud_dashboard_data(self):
        alerts = self.search([('company_id', '=', self.env.company.id)])
        return {
            'total_alerts': len(alerts),
            'new_alerts': len(alerts.filtered(lambda a: a.state == 'new')),
            'investigating': len(alerts.filtered(lambda a: a.state == 'investigating')),
            'confirmed': len(alerts.filtered(lambda a: a.state == 'confirmed')),
            'by_severity': {
                'critical': len(alerts.filtered(lambda a: a.severity_level == 'critical')),
                'high': len(alerts.filtered(lambda a: a.severity_level == 'high')),
                'medium': len(alerts.filtered(lambda a: a.severity_level == 'medium')),
                'low': len(alerts.filtered(lambda a: a.severity_level == 'low')),
            },
            'total_impact': sum(a.financial_impact for a in alerts if a.state == 'confirmed'),
            'recent': [{'ref': a.alert_reference, 'type': a.fraud_type,
                        'severity': a.severity_level, 'amount': a.transaction_amount,
                        'state': a.state} for a in alerts[:10]],
        }
