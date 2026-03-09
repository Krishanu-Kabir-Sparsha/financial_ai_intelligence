# -*- coding: utf-8 -*-
"""Versioned feature store for ML features: payment behavior,
revenue trends, expense growth, risk indicators, volatility."""
import logging
import json

from odoo import api, fields, models

_logger = logging.getLogger(__name__)


class FeatureStore(models.Model):
    _name = 'financial.ai.feature.store'
    _description = 'Financial Feature Store'
    _order = 'computed_date desc'
    _rec_name = 'feature_name'

    feature_name = fields.Char(string='Feature Name', required=True, index=True)
    feature_group = fields.Selection([
        ('payment_behavior', 'Payment Behavior'),
        ('revenue_trends', 'Revenue Trends'),
        ('expense_growth', 'Expense Growth'),
        ('customer_risk', 'Customer Risk Indicators'),
        ('volatility', 'Financial Volatility'),
        ('cashflow', 'Cash Flow Metrics'),
        ('profitability', 'Profitability Metrics'),
    ], string='Feature Group', required=True, index=True)

    entity_model = fields.Char(string='Entity Model', index=True,
                               help='e.g. res.partner, res.company')
    entity_id = fields.Integer(string='Entity ID', index=True)
    computed_date = fields.Date(string='Computed Date', default=fields.Date.today)
    version = fields.Integer(string='Version', default=1)

    # Feature values (stored as JSON for flexibility)
    feature_values = fields.Text(string='Feature Values (JSON)')
    feature_vector = fields.Text(string='Feature Vector (JSON)',
                                 help='Numeric array for ML input')

    # Metadata
    company_id = fields.Many2one(
        'res.company', string='Company', required=True,
        default=lambda self: self.env.company)
    is_current = fields.Boolean(string='Is Current', default=True, index=True)
    ttl_days = fields.Integer(string='TTL (days)', default=30)
    is_expired = fields.Boolean(string='Is Expired',
                                compute='_compute_expired')

    @api.depends('computed_date', 'ttl_days')
    def _compute_expired(self):
        today = fields.Date.today()
        for rec in self:
            if rec.computed_date and rec.ttl_days:
                from datetime import timedelta
                rec.is_expired = (
                    today > rec.computed_date + timedelta(days=rec.ttl_days))
            else:
                rec.is_expired = False

    @api.model
    def store_features(self, feature_name, feature_group, entity_model,
                       entity_id, values, vector=None):
        """Store or update a feature for a given entity."""
        existing = self.search([
            ('feature_name', '=', feature_name),
            ('entity_model', '=', entity_model),
            ('entity_id', '=', entity_id),
            ('is_current', '=', True),
        ], limit=1)

        vals = {
            'feature_name': feature_name,
            'feature_group': feature_group,
            'entity_model': entity_model,
            'entity_id': entity_id,
            'feature_values': json.dumps(values),
            'feature_vector': json.dumps(vector) if vector else False,
            'computed_date': fields.Date.today(),
            'is_current': True,
            'company_id': self.env.company.id,
        }

        if existing:
            existing.write({'is_current': False})
            vals['version'] = existing.version + 1

        return self.create(vals)

    @api.model
    def get_features(self, feature_name, entity_model, entity_id):
        """Retrieve current features for a given entity."""
        rec = self.search([
            ('feature_name', '=', feature_name),
            ('entity_model', '=', entity_model),
            ('entity_id', '=', entity_id),
            ('is_current', '=', True),
        ], limit=1)
        if rec and rec.feature_values:
            return json.loads(rec.feature_values)
        return {}

    @api.model
    def get_feature_vector(self, feature_name, entity_model, entity_id):
        """Retrieve current feature vector for ML input."""
        rec = self.search([
            ('feature_name', '=', feature_name),
            ('entity_model', '=', entity_model),
            ('entity_id', '=', entity_id),
            ('is_current', '=', True),
        ], limit=1)
        if rec and rec.feature_vector:
            return json.loads(rec.feature_vector)
        return []

    @api.model
    def compute_payment_features(self):
        """Compute payment behavior features for all partners."""
        _logger.info('Computing payment behavior features...')
        pipeline = self.env['financial.ai.data.pipeline']
        partners = self.env['res.partner'].search([
            ('customer_rank', '>', 0)])

        for partner in partners:
            features = pipeline.get_partner_features(partner.id)
            if features:
                self.store_features(
                    feature_name='payment_behavior',
                    feature_group='payment_behavior',
                    entity_model='res.partner',
                    entity_id=partner.id,
                    values=features,
                    vector=list(features.values()),
                )
        _logger.info('Payment features computed for %d partners.', len(partners))

    @api.model
    def compute_revenue_features(self):
        """Compute revenue trend features at company level."""
        _logger.info('Computing revenue trend features...')
        revenue_model = self.env['financial.ai.revenue']
        trend_data = revenue_model.get_revenue_trend_data(months=12)
        if trend_data and trend_data.get('revenue'):
            values = trend_data['revenue']
            avg_revenue = sum(values) / len(values) if values else 0
            growth_rates = trend_data.get('growth_rate', [])
            avg_growth = sum(growth_rates) / len(growth_rates) if growth_rates else 0

            features = {
                'avg_monthly_revenue': avg_revenue,
                'avg_growth_rate': avg_growth,
                'months_tracked': len(values),
                'latest_revenue': values[-1] if values else 0,
                'max_revenue': max(values) if values else 0,
                'min_revenue': min(values) if values else 0,
            }
            self.store_features(
                feature_name='revenue_trends',
                feature_group='revenue_trends',
                entity_model='res.company',
                entity_id=self.env.company.id,
                values=features,
            )

    @api.model
    def cleanup_expired(self):
        """Remove expired, non-current features."""
        expired = self.search([
            ('is_current', '=', False),
            ('is_expired', '=', True),
        ])
        count = len(expired)
        expired.unlink()
        _logger.info('Cleaned up %d expired features.', count)
