# -*- coding: utf-8 -*-
import logging
from datetime import timedelta

from odoo import api, fields, models, _
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class FinancialDataset(models.Model):
    """Central financial dataset aggregating data from multiple Odoo sources."""
    _name = 'financial.ai.dataset'
    _description = 'Financial AI Dataset'
    _order = 'date desc, id desc'
    _rec_name = 'reference'

    reference = fields.Char(
        string='Reference', required=True, index=True, copy=False,
        default=lambda self: _('New'))
    date = fields.Date(string='Date', required=True, index=True)
    period_start = fields.Date(string='Period Start')
    period_end = fields.Date(string='Period End')
    company_id = fields.Many2one(
        'res.company', string='Company', required=True,
        default=lambda self: self.env.company)
    currency_id = fields.Many2one(
        'res.currency', string='Currency',
        default=lambda self: self.env.company.currency_id)

    # Source references
    source_model = fields.Selection([
        ('account.move', 'Journal Entry'),
        ('account.move.line', 'Journal Item'),
        ('account.payment', 'Payment'),
        ('sale.order', 'Sale Order'),
        ('purchase.order', 'Purchase Order'),
        ('hr.expense', 'Expense'),
        ('external', 'External Source'),
    ], string='Source Model', index=True)
    source_record_id = fields.Integer(string='Source Record ID')

    # Financial data
    category = fields.Selection([
        ('revenue', 'Revenue'),
        ('expense', 'Expense'),
        ('asset', 'Asset'),
        ('liability', 'Liability'),
        ('equity', 'Equity'),
        ('cashflow', 'Cash Flow'),
        ('tax', 'Tax'),
    ], string='Category', required=True, index=True)

    subcategory = fields.Char(string='Sub-Category', index=True)
    amount = fields.Monetary(string='Amount', currency_field='currency_id')
    quantity = fields.Float(string='Quantity', digits='Product Unit of Measure')

    # Dimensions
    partner_id = fields.Many2one('res.partner', string='Partner', index=True)
    product_id = fields.Many2one('product.product', string='Product')
    department_id = fields.Many2one('hr.department', string='Department')
    analytic_account_id = fields.Many2one(
        'account.analytic.account', string='Analytic Account')
    region = fields.Char(string='Region', index=True)
    country_id = fields.Many2one('res.country', string='Country')

    # Status
    state = fields.Selection([
        ('draft', 'Draft'),
        ('validated', 'Validated'),
        ('processed', 'Processed'),
        ('archived', 'Archived'),
    ], string='Status', default='draft', index=True)

    # Metadata
    data_quality_score = fields.Float(
        string='Data Quality Score', digits=(5, 2),
        help='Score from 0 to 100 indicating data quality')
    is_anomaly = fields.Boolean(string='Is Anomaly', default=False, index=True)
    anomaly_score = fields.Float(string='Anomaly Score', digits=(10, 6))
    notes = fields.Text(string='Notes')

    # Tags
    tag_ids = fields.Many2many(
        'financial.ai.dataset.tag', string='Tags')

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('reference', _('New')) == _('New'):
                vals['reference'] = self.env['ir.sequence'].next_by_code(
                    'financial.ai.dataset') or _('New')
        return super().create(vals_list)

    def action_validate(self):
        """Validate dataset records."""
        for record in self:
            if not record.amount:
                raise UserError(_('Amount is required for validation.'))
            record.state = 'validated'

    def action_process(self):
        """Mark records as processed by the AI pipeline."""
        self.filtered(lambda r: r.state == 'validated').write(
            {'state': 'processed'})

    @api.model
    def ingest_from_account_moves(self, date_from=None, date_to=None,
                                  company_id=None):
        """Ingest data from account.move records."""
        domain = [('state', '=', 'posted')]
        if date_from:
            domain.append(('date', '>=', date_from))
        if date_to:
            domain.append(('date', '<=', date_to))
        if company_id:
            domain.append(('company_id', '=', company_id))

        moves = self.env['account.move'].search(domain)
        dataset_vals = []
        for move in moves:
            for line in move.line_ids:
                category = 'revenue'
                amount = line.credit - line.debit
                if line.account_id.account_type in (
                        'expense', 'expense_direct_cost',
                        'expense_depreciation'):
                    category = 'expense'
                    amount = line.debit - line.credit
                elif line.account_id.account_type in (
                        'asset_receivable', 'asset_current',
                        'asset_non_current', 'asset_fixed',
                        'asset_prepayments', 'asset_cash'):
                    category = 'asset'
                    amount = line.debit - line.credit
                elif line.account_id.account_type in (
                        'liability_current', 'liability_non_current',
                        'liability_payable'):
                    category = 'liability'
                    amount = line.credit - line.debit
                elif line.account_id.account_type in (
                        'equity', 'equity_unaffected'):
                    category = 'equity'
                    amount = line.credit - line.debit
                elif line.account_id.account_type in (
                        'income', 'income_other'):
                    category = 'revenue'
                    amount = line.credit - line.debit

                existing = self.search([
                    ('source_model', '=', 'account.move.line'),
                    ('source_record_id', '=', line.id),
                ], limit=1)
                if existing:
                    continue

                dataset_vals.append({
                    'date': move.date,
                    'source_model': 'account.move.line',
                    'source_record_id': line.id,
                    'category': category,
                    'subcategory': line.account_id.name,
                    'amount': amount,
                    'partner_id': line.partner_id.id or False,
                    'product_id': line.product_id.id or False,
                    'company_id': move.company_id.id,
                    'currency_id': line.currency_id.id or
                                   move.company_id.currency_id.id,
                    'state': 'validated',
                    'data_quality_score': 95.0,
                })
        if dataset_vals:
            self.create(dataset_vals)
            _logger.info(
                'Ingested %d records from account moves.', len(dataset_vals))
        return len(dataset_vals)

    @api.model
    def ingest_from_sale_orders(self, date_from=None, date_to=None,
                                company_id=None):
        """Ingest data from sale.order records."""
        domain = [('state', 'in', ('sale', 'done'))]
        if date_from:
            domain.append(('date_order', '>=', date_from))
        if date_to:
            domain.append(('date_order', '<=', date_to))
        if company_id:
            domain.append(('company_id', '=', company_id))

        orders = self.env['sale.order'].search(domain)
        dataset_vals = []
        for order in orders:
            existing = self.search([
                ('source_model', '=', 'sale.order'),
                ('source_record_id', '=', order.id),
            ], limit=1)
            if existing:
                continue
            dataset_vals.append({
                'date': order.date_order.date() if order.date_order else
                        fields.Date.today(),
                'source_model': 'sale.order',
                'source_record_id': order.id,
                'category': 'revenue',
                'subcategory': 'Sales',
                'amount': order.amount_total,
                'partner_id': order.partner_id.id,
                'company_id': order.company_id.id,
                'currency_id': order.currency_id.id,
                'state': 'validated',
                'data_quality_score': 90.0,
            })
        if dataset_vals:
            self.create(dataset_vals)
        return len(dataset_vals)

    @api.model
    def ingest_from_purchase_orders(self, date_from=None, date_to=None,
                                    company_id=None):
        """Ingest data from purchase.order records."""
        domain = [('state', 'in', ('purchase', 'done'))]
        if date_from:
            domain.append(('date_order', '>=', date_from))
        if date_to:
            domain.append(('date_order', '<=', date_to))
        if company_id:
            domain.append(('company_id', '=', company_id))

        orders = self.env['purchase.order'].search(domain)
        dataset_vals = []
        for order in orders:
            existing = self.search([
                ('source_model', '=', 'purchase.order'),
                ('source_record_id', '=', order.id),
            ], limit=1)
            if existing:
                continue
            dataset_vals.append({
                'date': order.date_order.date() if order.date_order else
                        fields.Date.today(),
                'source_model': 'purchase.order',
                'source_record_id': order.id,
                'category': 'expense',
                'subcategory': 'Purchases',
                'amount': order.amount_total,
                'partner_id': order.partner_id.id,
                'company_id': order.company_id.id,
                'currency_id': order.currency_id.id,
                'state': 'validated',
                'data_quality_score': 90.0,
            })
        if dataset_vals:
            self.create(dataset_vals)
        return len(dataset_vals)

    @api.model
    def ingest_from_expenses(self, date_from=None, date_to=None,
                             company_id=None):
        """Ingest data from hr.expense records."""
        domain = [('state', '=', 'done')]
        if date_from:
            domain.append(('date', '>=', date_from))
        if date_to:
            domain.append(('date', '<=', date_to))
        if company_id:
            domain.append(('company_id', '=', company_id))

        expenses = self.env['hr.expense'].search(domain)
        dataset_vals = []
        for expense in expenses:
            existing = self.search([
                ('source_model', '=', 'hr.expense'),
                ('source_record_id', '=', expense.id),
            ], limit=1)
            if existing:
                continue
            dataset_vals.append({
                'date': expense.date,
                'source_model': 'hr.expense',
                'source_record_id': expense.id,
                'category': 'expense',
                'subcategory': expense.product_id.name if
                               expense.product_id else 'General Expense',
                'amount': expense.total_amount,
                'partner_id': expense.employee_id.work_contact_id.id
                              if expense.employee_id else False,
                'product_id': expense.product_id.id or False,
                'company_id': expense.company_id.id,
                'currency_id': expense.currency_id.id,
                'state': 'validated',
                'data_quality_score': 85.0,
            })
        if dataset_vals:
            self.create(dataset_vals)
        return len(dataset_vals)

    @api.model
    def run_daily_ingestion(self):
        """Cron job: Daily data ingestion from all sources."""
        _logger.info('Starting daily financial data ingestion...')
        date_from = fields.Date.today() - timedelta(days=7)
        date_to = fields.Date.today()
        total = 0
        total += self.ingest_from_account_moves(date_from, date_to)
        total += self.ingest_from_sale_orders(date_from, date_to)
        total += self.ingest_from_purchase_orders(date_from, date_to)
        total += self.ingest_from_expenses(date_from, date_to)
        _logger.info('Daily ingestion complete. Total records: %d', total)
        return total


class FinancialDatasetTag(models.Model):
    _name = 'financial.ai.dataset.tag'
    _description = 'Financial Dataset Tag'

    name = fields.Char(string='Tag Name', required=True)
    color = fields.Integer(string='Color Index')
