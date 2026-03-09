# -*- coding: utf-8 -*-
import logging
from dateutil.relativedelta import relativedelta

from odoo import api, fields, models, _

_logger = logging.getLogger(__name__)


class RevenueAnalytics(models.Model):
    """Revenue analytics with KPI tracking, product line breakdowns,
    and trend storage for descriptive and diagnostic analytics."""
    _name = 'financial.ai.revenue'
    _description = 'Revenue Analytics'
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

    # Revenue KPIs
    total_revenue = fields.Monetary(
        string='Total Revenue', currency_field='currency_id')
    recurring_revenue = fields.Monetary(
        string='Recurring Revenue', currency_field='currency_id')
    non_recurring_revenue = fields.Monetary(
        string='Non-Recurring Revenue', currency_field='currency_id')
    revenue_growth_rate = fields.Float(
        string='Revenue Growth Rate (%)', digits=(10, 2))
    average_order_value = fields.Monetary(
        string='Avg Order Value', currency_field='currency_id')
    revenue_per_customer = fields.Monetary(
        string='Revenue per Customer', currency_field='currency_id')

    # Dimensions
    product_category_id = fields.Many2one(
        'product.category', string='Product Category')
    partner_id = fields.Many2one('res.partner', string='Customer')
    region = fields.Char(string='Region', index=True)
    sales_team = fields.Char(string='Sales Team')

    # Diagnostic fields
    revenue_variance = fields.Float(
        string='Revenue Variance (%)', digits=(10, 2),
        help='Variance from budget or previous period')
    variance_reason = fields.Text(string='Variance Analysis')
    top_contributing_products = fields.Text(string='Top Contributing Products')
    customer_churn_impact = fields.Monetary(
        string='Churn Impact', currency_field='currency_id')

    # AI predictions
    predicted_revenue = fields.Monetary(
        string='Predicted Revenue', currency_field='currency_id')
    prediction_confidence = fields.Float(
        string='Prediction Confidence (%)', digits=(5, 2))
    forecast_horizon_days = fields.Integer(string='Forecast Horizon (days)')

    # Status
    state = fields.Selection([
        ('draft', 'Draft'),
        ('computed', 'Computed'),
        ('reviewed', 'Reviewed'),
    ], string='Status', default='draft')

    display_name = fields.Char(
        string='Display Name', compute='_compute_display_name', store=True)

    @api.depends('date', 'period_type', 'region')
    def _compute_display_name(self):
        for record in self:
            parts = [str(record.date or ''), record.period_type or '']
            if record.region:
                parts.append(record.region)
            record.display_name = ' - '.join(parts)

    @api.model
    def compute_revenue_analytics(self, date_from=None, date_to=None,
                                  period_type='monthly'):
        """Compute revenue analytics from the financial dataset."""
        dataset_model = self.env['financial.ai.dataset']

        if not date_from:
            date_from = fields.Date.today() - relativedelta(months=12)
        if not date_to:
            date_to = fields.Date.today()

        domain = [
            ('category', '=', 'revenue'),
            ('date', '>=', date_from),
            ('date', '<=', date_to),
            ('state', 'in', ('validated', 'processed')),
        ]

        records = dataset_model.search(domain)
        if not records:
            return

        # Group by month
        monthly_data = {}
        for rec in records:
            if period_type == 'monthly':
                key = rec.date.strftime('%Y-%m')
            elif period_type == 'quarterly':
                quarter = (rec.date.month - 1) // 3 + 1
                key = f'{rec.date.year}-Q{quarter}'
            else:
                key = rec.date.strftime('%Y-%m-%d')

            if key not in monthly_data:
                monthly_data[key] = {
                    'amount': 0.0, 'count': 0,
                    'partners': set(), 'date': rec.date
                }
            monthly_data[key]['amount'] += rec.amount
            monthly_data[key]['count'] += 1
            if rec.partner_id:
                monthly_data[key]['partners'].add(rec.partner_id.id)

        prev_revenue = 0
        analytics_vals = []
        for period_key in sorted(monthly_data.keys()):
            data = monthly_data[period_key]
            growth_rate = 0.0
            if prev_revenue > 0:
                growth_rate = (
                    (data['amount'] - prev_revenue) / prev_revenue) * 100

            num_customers = len(data['partners']) or 1
            analytics_vals.append({
                'date': data['date'],
                'period_type': period_type,
                'total_revenue': data['amount'],
                'revenue_growth_rate': growth_rate,
                'average_order_value': data['amount'] / max(
                    data['count'], 1),
                'revenue_per_customer': data['amount'] / num_customers,
                'company_id': self.env.company.id,
                'currency_id': self.env.company.currency_id.id,
                'state': 'computed',
            })
            prev_revenue = data['amount']

        if analytics_vals:
            self.create(analytics_vals)
            _logger.info(
                'Computed %d revenue analytics records.', len(analytics_vals))

    @api.model
    def get_revenue_trend_data(self, months=12):
        """Return revenue trend data for charting."""
        date_from = fields.Date.today() - relativedelta(months=months)
        records = self.search([
            ('date', '>=', date_from),
            ('period_type', '=', 'monthly'),
            ('company_id', '=', self.env.company.id),
        ], order='date asc')

        return {
            'labels': [r.date.strftime('%b %Y') for r in records],
            'revenue': [r.total_revenue for r in records],
            'growth_rate': [r.revenue_growth_rate for r in records],
            'avg_order_value': [r.average_order_value for r in records],
        }
