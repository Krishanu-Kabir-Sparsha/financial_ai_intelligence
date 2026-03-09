# -*- coding: utf-8 -*-
import logging
from dateutil.relativedelta import relativedelta

from odoo import api, fields, models, _

_logger = logging.getLogger(__name__)


class ProfitabilityAnalysis(models.Model):
    """Profitability analytics: gross margin, contribution margin,
    net profit tracking and breakdown by product/partner/region."""
    _name = 'financial.ai.profitability'
    _description = 'Profitability Analysis'
    _order = 'date desc'
    _rec_name = 'display_name'

    date = fields.Date(string='Date', required=True, index=True)
    period_type = fields.Selection([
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

    # Profitability KPIs
    total_revenue = fields.Monetary(
        string='Total Revenue', currency_field='currency_id')
    cost_of_goods_sold = fields.Monetary(
        string='COGS', currency_field='currency_id')
    gross_profit = fields.Monetary(
        string='Gross Profit', currency_field='currency_id',
        compute='_compute_profitability', store=True)
    gross_margin = fields.Float(
        string='Gross Margin (%)', digits=(10, 2),
        compute='_compute_profitability', store=True)
    operating_expenses = fields.Monetary(
        string='Operating Expenses', currency_field='currency_id')
    operating_profit = fields.Monetary(
        string='Operating Profit (EBIT)', currency_field='currency_id',
        compute='_compute_profitability', store=True)
    operating_margin = fields.Float(
        string='Operating Margin (%)', digits=(10, 2),
        compute='_compute_profitability', store=True)
    net_profit = fields.Monetary(
        string='Net Profit', currency_field='currency_id')
    net_margin = fields.Float(
        string='Net Margin (%)', digits=(10, 2),
        compute='_compute_profitability', store=True)

    # Contribution analysis
    contribution_margin = fields.Monetary(
        string='Contribution Margin', currency_field='currency_id')
    break_even_revenue = fields.Monetary(
        string='Break-Even Revenue', currency_field='currency_id')

    # Dimensions
    product_category_id = fields.Many2one(
        'product.category', string='Product Category')
    partner_id = fields.Many2one('res.partner', string='Customer')
    region = fields.Char(string='Region', index=True)

    # Diagnostic
    margin_trend = fields.Selection([
        ('improving', 'Improving'),
        ('stable', 'Stable'),
        ('declining', 'Declining'),
    ], string='Margin Trend')
    discount_impact = fields.Monetary(
        string='Discount Impact', currency_field='currency_id')
    profitability_drivers = fields.Text(string='Profitability Drivers')

    state = fields.Selection([
        ('draft', 'Draft'),
        ('computed', 'Computed'),
        ('reviewed', 'Reviewed'),
    ], string='Status', default='draft')

    display_name = fields.Char(
        string='Display Name', compute='_compute_display_name', store=True)

    @api.depends('date', 'period_type')
    def _compute_display_name(self):
        for record in self:
            record.display_name = f'{record.date} - {record.period_type}'

    @api.depends('total_revenue', 'cost_of_goods_sold', 'operating_expenses',
                 'net_profit')
    def _compute_profitability(self):
        for record in self:
            record.gross_profit = (
                record.total_revenue - record.cost_of_goods_sold)
            record.gross_margin = (
                (record.gross_profit / record.total_revenue * 100)
                if record.total_revenue else 0.0)
            record.operating_profit = (
                record.gross_profit - record.operating_expenses)
            record.operating_margin = (
                (record.operating_profit / record.total_revenue * 100)
                if record.total_revenue else 0.0)
            record.net_margin = (
                (record.net_profit / record.total_revenue * 100)
                if record.total_revenue else 0.0)

    @api.model
    def compute_profitability_analytics(self, date_from=None, date_to=None):
        """Compute profitability from revenue and expense analytics."""
        if not date_from:
            date_from = fields.Date.today() - relativedelta(months=12)
        if not date_to:
            date_to = fields.Date.today()

        revenue_model = self.env['financial.ai.revenue']
        expense_model = self.env['financial.ai.expense']

        revenues = revenue_model.search([
            ('date', '>=', date_from),
            ('date', '<=', date_to),
            ('period_type', '=', 'monthly'),
        ], order='date asc')

        expenses = expense_model.search([
            ('date', '>=', date_from),
            ('date', '<=', date_to),
            ('period_type', '=', 'monthly'),
        ], order='date asc')

        expense_map = {e.date.strftime('%Y-%m'): e for e in expenses}
        prev_margin = None
        analytics_vals = []

        for rev in revenues:
            key = rev.date.strftime('%Y-%m')
            exp = expense_map.get(key)
            total_exp = exp.total_expenses if exp else 0
            cogs = total_exp * 0.6  # Approximate COGS as 60% of expenses
            opex = total_exp * 0.4

            net = rev.total_revenue - total_exp
            gross_margin = (
                ((rev.total_revenue - cogs) / rev.total_revenue * 100)
                if rev.total_revenue else 0)

            trend = 'stable'
            if prev_margin is not None:
                if gross_margin > prev_margin + 2:
                    trend = 'improving'
                elif gross_margin < prev_margin - 2:
                    trend = 'declining'

            analytics_vals.append({
                'date': rev.date,
                'period_type': 'monthly',
                'total_revenue': rev.total_revenue,
                'cost_of_goods_sold': cogs,
                'operating_expenses': opex,
                'net_profit': net,
                'margin_trend': trend,
                'company_id': self.env.company.id,
                'currency_id': self.env.company.currency_id.id,
                'state': 'computed',
            })
            prev_margin = gross_margin

        if analytics_vals:
            self.create(analytics_vals)
            _logger.info(
                'Computed %d profitability records.', len(analytics_vals))

    @api.model
    def get_profitability_trend_data(self, months=12):
        """Return profitability trend data for charting."""
        date_from = fields.Date.today() - relativedelta(months=months)
        records = self.search([
            ('date', '>=', date_from),
            ('period_type', '=', 'monthly'),
            ('company_id', '=', self.env.company.id),
        ], order='date asc')

        return {
            'labels': [r.date.strftime('%b %Y') for r in records],
            'gross_margin': [r.gross_margin for r in records],
            'operating_margin': [r.operating_margin for r in records],
            'net_margin': [r.net_margin for r in records],
            'net_profit': [r.net_profit for r in records],
        }
