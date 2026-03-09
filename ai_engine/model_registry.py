# -*- coding: utf-8 -*-
"""Model registry: versioned model storage with staging/production promotion."""
import logging
import json

from odoo import api, fields, models

_logger = logging.getLogger(__name__)


class ModelRegistry(models.Model):
    _name = 'financial.ai.model.registry'
    _description = 'AI Model Registry'
    _order = 'create_date desc'
    _rec_name = 'display_name'

    name = fields.Char(string='Model Name', required=True, index=True)
    model_type = fields.Char(string='Algorithm', index=True)
    task = fields.Selection([
        ('regression', 'Regression'),
        ('classification', 'Classification'),
        ('clustering', 'Clustering'),
        ('anomaly_detection', 'Anomaly Detection'),
        ('time_series', 'Time Series'),
    ], string='Task Type', required=True)

    version = fields.Integer(string='Version', default=1)
    display_name = fields.Char(
        string='Display Name', compute='_compute_display_name', store=True)

    # Model storage
    serialized_model = fields.Text(string='Serialized Model (base64)')
    model_size_kb = fields.Float(string='Model Size (KB)')

    # Metrics
    metrics_json = fields.Text(string='Metrics (JSON)')
    primary_metric = fields.Float(string='Primary Metric', digits=(10, 6))
    primary_metric_name = fields.Char(string='Primary Metric Name')

    # Lifecycle
    stage = fields.Selection([
        ('development', 'Development'),
        ('staging', 'Staging'),
        ('production', 'Production'),
        ('archived', 'Archived'),
    ], string='Stage', default='development', index=True)

    training_date = fields.Datetime(string='Training Date',
                                    default=fields.Datetime.now)
    promoted_date = fields.Datetime(string='Promoted Date')
    training_samples = fields.Integer(string='Training Samples')
    training_duration_sec = fields.Float(string='Training Duration (s)')

    # Metadata
    company_id = fields.Many2one(
        'res.company', string='Company', required=True,
        default=lambda self: self.env.company)
    notes = fields.Text(string='Notes')

    @api.depends('name', 'version', 'stage')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f'{rec.name} v{rec.version} [{rec.stage}]'

    @api.model
    def register_model(self, name, model_type, task, serialized_model,
                       metrics, notes=None):
        """Register a new model version."""
        existing = self.search([
            ('name', '=', name),
            ('company_id', '=', self.env.company.id),
        ], order='version desc', limit=1)

        version = (existing.version + 1) if existing else 1

        primary_key = 'cv_r2_mean' if task == 'regression' else 'cv_accuracy_mean'
        primary_val = metrics.get(primary_key, 0)

        rec = self.create({
            'name': name,
            'model_type': model_type,
            'task': task,
            'version': version,
            'serialized_model': serialized_model,
            'model_size_kb': len(serialized_model) / 1024 if serialized_model else 0,
            'metrics_json': json.dumps(metrics),
            'primary_metric': primary_val,
            'primary_metric_name': primary_key,
            'stage': 'staging',
            'company_id': self.env.company.id,
            'notes': notes,
        })
        _logger.info('Registered model %s v%d (score: %.4f)',
                     name, version, primary_val)
        return rec

    @api.model
    def get_production_model(self, name):
        """Get the current production model."""
        return self.search([
            ('name', '=', name),
            ('stage', '=', 'production'),
            ('company_id', '=', self.env.company.id),
        ], order='version desc', limit=1)

    def action_promote_to_production(self):
        """Promote model to production, demoting previous production model."""
        for rec in self:
            current_prod = self.search([
                ('name', '=', rec.name),
                ('stage', '=', 'production'),
                ('company_id', '=', rec.company_id.id),
                ('id', '!=', rec.id),
            ])
            current_prod.write({'stage': 'archived'})
            rec.write({
                'stage': 'production',
                'promoted_date': fields.Datetime.now(),
            })
            _logger.info('Promoted %s v%d to production.', rec.name, rec.version)

    def action_archive(self):
        self.write({'stage': 'archived'})

    @api.model
    def get_registry_summary(self):
        """Return registry overview for dashboards."""
        all_models = self.search([
            ('company_id', '=', self.env.company.id)])
        return {
            'total_models': len(all_models),
            'production': len(all_models.filtered(lambda m: m.stage == 'production')),
            'staging': len(all_models.filtered(lambda m: m.stage == 'staging')),
            'models': [{
                'name': m.display_name,
                'type': m.model_type,
                'stage': m.stage,
                'metric': m.primary_metric,
                'date': str(m.training_date),
            } for m in all_models[:20]],
        }
