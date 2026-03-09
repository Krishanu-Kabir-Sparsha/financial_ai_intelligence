# -*- coding: utf-8 -*-
import logging
from dateutil.relativedelta import relativedelta

from odoo import api, fields, models, _

_logger = logging.getLogger(__name__)


class CashflowAnalysis(models.Model):
    """Cash flow analysis: operating, investing, and financing activities
    with liquidity metrics and forecasting support."""
    _name = 'financial.ai.cashflow'
    _description = 'Cash Flow Analysis'
    _order = 'date desc'
    _rec_name = 'display_name'

    date = fields.Date(string='Date', required=True, index=True)
    period_type = fields.Selection([
        ('daily', 'Daily'),
        ('weekly', 'Weekly'),
        ('monthly', 'Monthly'),
        ('quarterly', 'Quarterly'),
    ], string='Period Type', default='monthly', required=True)
    company_id = fields.Many2one(
        'res.company', string='Company', required=True,
        default=lambda self: self.env.company)
    currency_id = fields.Many2one(
        'res.currency', string='Currency',
        default=lambda self: self.env.company.currency_id)

    # Cash flow components
    operating_cash_in = fields.Monetary(
        string='Operating Cash In', currency_field='currency_id')
    operating_cash_out = fields.Monetary(
        string='Operating Cash Out', currency_field='currency_id')
    operating_net = fields.Monetary(
        string='Net Operating Cash Flow', currency_field='currency_id',
        compute='_compute_cashflows', store=True)

    investing_cash_in = fields.Monetary(
        string='Investing Cash In', currency_field='currency_id')
    investing_cash_out = fields.Monetary(
        string='Investing Cash Out', currency_field='currency_id')
    investing_net = fields.Monetary(
        string='Net Investing Cash Flow', currency_field='currency_id',
        compute='_compute_cashflows', store=True)

    financing_cash_in = fields.Monetary(
        string='Financing Cash In', currency_field='currency_id')
    financing_cash_out = fields.Monetary(
        string='Financing Cash Out', currency_field='currency_id')
    financing_net = fields.Monetary(
        string='Net Financing Cash Flow', currency_field='currency_id',
        compute='_compute_cashflows', store=True)

    total_net_cashflow = fields.Monetary(
        string='Total Net Cash Flow', currency_field='currency_id',
        compute='_compute_cashflows', store=True)

    # Liquidity metrics
    opening_balance = fields.Monetary(
        string='Opening Balance', currency_field='currency_id')
    closing_balance = fields.Monetary(
        string='Closing Balance', currency_field='currency_id',
        compute='_compute_cashflows', store=True)

    # AR/AP aging
    receivables_current = fields.Monetary(
        string='Receivables (Current)', currency_field='currency_id')
    receivables_30_days = fields.Monetary(
        string='Receivables (30 days)', currency_field='currency_id')
    receivables_60_days = fields.Monetary(
        string='Receivables (60 days)', currency_field='currency_id')
    receivables_90_plus = fields.Monetary(
        string='Receivables (90+ days)', currency_field='currency_id')

    payables_current = fields.Monetary(
        string='Payables (Current)', currency_field='currency_id')
    payables_30_days = fields.Monetary(
        string='Payables (30 days)', currency_field='currency_id')
    payables_60_days = fields.Monetary(
        string='Payables (60 days)', currency_field='currency_id')
    payables_90_plus = fields.Monetary(
        string='Payables (90+ days)', currency_field='currency_id')

    # Liquidity ratios
    current_ratio = fields.Float(
        string='Current Ratio', digits=(10, 2))
    quick_ratio = fields.Float(
        string='Quick Ratio', digits=(10, 2))
    cash_burn_rate = fields.Monetary(
        string='Cash Burn Rate', currency_field='currency_id')
    runway_days = fields.Integer(string='Runway (days)')

    # Forecast
    predicted_cash_balance = fields.Monetary(
        string='Predicted Cash Balance', currency_field='currency_id')
    prediction_confidence = fields.Float(
        string='Forecast Confidence (%)', digits=(5, 2))
    is_forecast = fields.Boolean(string='Is Forecast', default=False)

    # Alerts
    liquidity_alert = fields.Boolean(
        string='Liquidity Alert', default=False)
    alert_message = fields.Text(string='Alert Message')

    state = fields.Selection([
        ('draft', 'Draft'),
        ('computed', 'Computed'),
        ('forecast', 'Forecast'),
    ], string='Status', default='draft')

    display_name = fields.Char(
        string='Display Name', compute='_compute_display_name', store=True)

    @api.depends('date', 'period_type', 'is_forecast')
    def _compute_display_name(self):
        for record in self:
            prefix = '[F] ' if record.is_forecast else ''
            record.display_name = (
                f'{prefix}{record.date} - {record.period_type}')

    @api.depends('operating_cash_in', 'operating_cash_out',
                 'investing_cash_in', 'investing_cash_out',
                 'financing_cash_in', 'financing_cash_out',
                 'opening_balance')
    def _compute_cashflows(self):
        for record in self:
            record.operating_net = (
                record.operating_cash_in - record.operating_cash_out)
            record.investing_net = (
                record.investing_cash_in - record.investing_cash_out)
            record.financing_net = (
                record.financing_cash_in - record.financing_cash_out)
            record.total_net_cashflow = (
                record.operating_net + record.investing_net +
                record.financing_net)
            record.closing_balance = (
                record.opening_balance + record.total_net_cashflow)

    @api.model
    def compute_cashflow_analytics(self, date_from=None, date_to=None):
        """Compute cash flow analytics from payment records."""
        if not date_from:
            date_from = fields.Date.today() - relativedelta(months=12)
        if not date_to:
            date_to = fields.Date.today()

        payments = self.env['account.payment'].search([
            ('state', '=', 'posted'),
            ('date', '>=', date_from),
            ('date', '<=', date_to),
        ])

        monthly_data = {}
        for payment in payments:
            key = payment.date.strftime('%Y-%m')
            if key not in monthly_data:
                monthly_data[key] = {
                    'cash_in': 0, 'cash_out': 0, 'date': payment.date
                }
            if payment.payment_type == 'inbound':
                monthly_data[key]['cash_in'] += payment.amount
            else:
                monthly_data[key]['cash_out'] += payment.amount

        running_balance = 0
        analytics_vals = []
        for period_key in sorted(monthly_data.keys()):
            data = monthly_data[period_key]
            net = data['cash_in'] - data['cash_out']
            opening = running_balance
            closing = opening + net

            # Liquidity alert if closing balance < 10% of outflows
            alert = closing < (data['cash_out'] * 0.1) if data[
                'cash_out'] > 0 else False
            alert_msg = ''
            if alert:
                alert_msg = (
                    f'Low liquidity warning: closing balance '
                    f'{closing:,.2f} is below 10% of outflows.')

            analytics_vals.append({
                'date': data['date'],
                'period_type': 'monthly',
                'operating_cash_in': data['cash_in'],
                'operating_cash_out': data['cash_out'],
                'opening_balance': opening,
                'liquidity_alert': alert,
                'alert_message': alert_msg if alert else False,
                'company_id': self.env.company.id,
                'currency_id': self.env.company.currency_id.id,
                'state': 'computed',
            })
            running_balance = closing

        if analytics_vals:
            self.create(analytics_vals)
            _logger.info(
                'Computed %d cashflow analytics records.',
                len(analytics_vals))

    @api.model
    def get_cashflow_trend_data(self, months=12):
        """Return cash flow trend data for charting."""
        date_from = fields.Date.today() - relativedelta(months=months)
        records = self.search([
            ('date', '>=', date_from),
            ('period_type', '=', 'monthly'),
            ('is_forecast', '=', False),
            ('company_id', '=', self.env.company.id),
        ], order='date asc')

        return {
            'labels': [r.date.strftime('%b %Y') for r in records],
            'cash_in': [r.operating_cash_in for r in records],
            'cash_out': [r.operating_cash_out for r in records],
            'net_cashflow': [r.total_net_cashflow for r in records],
            'closing_balance': [r.closing_balance for r in records],
        }
