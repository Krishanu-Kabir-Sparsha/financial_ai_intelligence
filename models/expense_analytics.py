# -*- coding: utf-8 -*-
import logging
from dateutil.relativedelta import relativedelta

from odoo import api, fields, models, _

_logger = logging.getLogger(__name__)


class ExpenseAnalytics(models.Model):
    """Expense analytics by department, category, and vendor with
    variance analysis and cost driver identification."""
    _name = 'financial.ai.expense'
    _description = 'Expense Analytics'
    _order = 'date desc'
    _rec_name = 'display_name'

    date = fields.Date(string='Date', required=True, index=True)
    period_type = fields.Selection([
        ('daily', 'Daily'),
        ('weekly', 'Weekly'),
        ('monthly', 'Monthly'),
        ('quarterly', 'Quarterly'),
        ('yearly', 'Yearly'),
    ], string='Period Type', default='monthly', required=True)
    company_id = fields.Many2one(
        'res.company', string='Company', required=True,
        default=lambda self: self.env.company)
    currency_id = fields.Many2one(
        'res.currency', string='Currency',
        default=lambda self: self.env.company.currency_id)

    # Expense KPIs
    total_expenses = fields.Monetary(
        string='Total Expenses', currency_field='currency_id')
    operating_expenses = fields.Monetary(
        string='Operating Expenses', currency_field='currency_id')
    non_operating_expenses = fields.Monetary(
        string='Non-Operating Expenses', currency_field='currency_id')
    expense_growth_rate = fields.Float(
        string='Expense Growth Rate (%)', digits=(10, 2))
    expense_ratio = fields.Float(
        string='Expense-to-Revenue Ratio', digits=(10, 4))

    # Dimensions
    department_id = fields.Many2one('hr.department', string='Department')
    expense_category = fields.Char(string='Expense Category', index=True)
    vendor_id = fields.Many2one('res.partner', string='Vendor')
    region = fields.Char(string='Region', index=True)

    # Budget vs Actual
    budgeted_amount = fields.Monetary(
        string='Budgeted Amount', currency_field='currency_id')
    variance_amount = fields.Monetary(
        string='Variance Amount', currency_field='currency_id',
        compute='_compute_variance', store=True)
    variance_percentage = fields.Float(
        string='Variance (%)', digits=(10, 2),
        compute='_compute_variance', store=True)
    variance_type = fields.Selection([
        ('favorable', 'Favorable'),
        ('unfavorable', 'Unfavorable'),
        ('neutral', 'Neutral'),
    ], string='Variance Type', compute='_compute_variance', store=True)

    # Diagnostic
    cost_drivers = fields.Text(string='Cost Drivers')
    spike_detected = fields.Boolean(
        string='Expense Spike Detected', default=False)
    spike_severity = fields.Selection([
        ('low', 'Low'),
        ('medium', 'Medium'),
        ('high', 'High'),
        ('critical', 'Critical'),
    ], string='Spike Severity')
    root_cause_analysis = fields.Text(string='Root Cause Analysis')

    # Predictions
    predicted_expenses = fields.Monetary(
        string='Predicted Expenses', currency_field='currency_id')
    prediction_confidence = fields.Float(
        string='Prediction Confidence (%)', digits=(5, 2))

    state = fields.Selection([
        ('draft', 'Draft'),
        ('computed', 'Computed'),
        ('reviewed', 'Reviewed'),
    ], string='Status', default='draft')

    display_name = fields.Char(
        string='Display Name', compute='_compute_display_name', store=True)

    @api.depends('date', 'period_type', 'expense_category')
    def _compute_display_name(self):
        for record in self:
            parts = [str(record.date or ''), record.period_type or '']
            if record.expense_category:
                parts.append(record.expense_category)
            record.display_name = ' - '.join(parts)

    @api.depends('total_expenses', 'budgeted_amount')
    def _compute_variance(self):
        for record in self:
            if record.budgeted_amount:
                record.variance_amount = (
                    record.budgeted_amount - record.total_expenses)
                record.variance_percentage = (
                    record.variance_amount / record.budgeted_amount) * 100
                if record.variance_amount > 0:
                    record.variance_type = 'favorable'
                elif record.variance_amount < 0:
                    record.variance_type = 'unfavorable'
                else:
                    record.variance_type = 'neutral'
            else:
                record.variance_amount = 0.0
                record.variance_percentage = 0.0
                record.variance_type = 'neutral'

    @api.model
    def compute_expense_analytics(self, date_from=None, date_to=None,
                                  period_type='monthly'):
        """Compute expense analytics from the financial dataset."""
        dataset_model = self.env['financial.ai.dataset']

        if not date_from:
            date_from = fields.Date.today() - relativedelta(months=12)
        if not date_to:
            date_to = fields.Date.today()

        domain = [
            ('category', '=', 'expense'),
            ('date', '>=', date_from),
            ('date', '<=', date_to),
            ('state', 'in', ('validated', 'processed')),
        ]

        records = dataset_model.search(domain)
        if not records:
            return

        monthly_data = {}
        for rec in records:
            key = rec.date.strftime('%Y-%m')
            if key not in monthly_data:
                monthly_data[key] = {
                    'amount': 0.0, 'count': 0,
                    'categories': {}, 'date': rec.date
                }
            monthly_data[key]['amount'] += rec.amount
            monthly_data[key]['count'] += 1
            cat = rec.subcategory or 'General'
            monthly_data[key]['categories'][cat] = (
                monthly_data[key]['categories'].get(cat, 0) + rec.amount)

        prev_expense = 0
        analytics_vals = []
        for period_key in sorted(monthly_data.keys()):
            data = monthly_data[period_key]
            growth_rate = 0.0
            if prev_expense > 0:
                growth_rate = (
                    (data['amount'] - prev_expense) / prev_expense) * 100

            # Detect spikes (> 30% increase)
            spike = abs(growth_rate) > 30
            severity = 'low'
            if abs(growth_rate) > 50:
                severity = 'medium'
            if abs(growth_rate) > 80:
                severity = 'high'
            if abs(growth_rate) > 100:
                severity = 'critical'

            # Find top cost drivers
            sorted_cats = sorted(
                data['categories'].items(), key=lambda x: x[1], reverse=True)
            top_drivers = ', '.join(
                [f'{c}: {a:,.2f}' for c, a in sorted_cats[:5]])

            analytics_vals.append({
                'date': data['date'],
                'period_type': period_type,
                'total_expenses': data['amount'],
                'expense_growth_rate': growth_rate,
                'spike_detected': spike,
                'spike_severity': severity if spike else False,
                'cost_drivers': top_drivers,
                'company_id': self.env.company.id,
                'currency_id': self.env.company.currency_id.id,
                'state': 'computed',
            })
            prev_expense = data['amount']

        if analytics_vals:
            self.create(analytics_vals)
            _logger.info(
                'Computed %d expense analytics records.', len(analytics_vals))

    @api.model
    def get_expense_trend_data(self, months=12):
        """Return expense trend data for charting."""
        date_from = fields.Date.today() - relativedelta(months=months)
        records = self.search([
            ('date', '>=', date_from),
            ('period_type', '=', 'monthly'),
            ('company_id', '=', self.env.company.id),
        ], order='date asc')

        return {
            'labels': [r.date.strftime('%b %Y') for r in records],
            'expenses': [r.total_expenses for r in records],
            'growth_rate': [r.expense_growth_rate for r in records],
        }
