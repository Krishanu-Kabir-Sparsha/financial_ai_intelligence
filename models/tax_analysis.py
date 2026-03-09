# -*- coding: utf-8 -*-
import logging
from dateutil.relativedelta import relativedelta

from odoo import api, fields, models, _

_logger = logging.getLogger(__name__)


class TaxAnalysis(models.Model):
    """Tax liability computation, history tracking, and optimization."""
    _name = 'financial.ai.tax'
    _description = 'Tax Analysis'
    _order = 'date desc'
    _rec_name = 'display_name'

    date = fields.Date(string='Date', required=True, index=True)
    period_type = fields.Selection([
        ('monthly', 'Monthly'),
        ('quarterly', 'Quarterly'),
        ('yearly', 'Yearly'),
    ], string='Period Type', default='quarterly', required=True)
    company_id = fields.Many2one(
        'res.company', string='Company', required=True,
        default=lambda self: self.env.company)
    currency_id = fields.Many2one(
        'res.currency', string='Currency',
        default=lambda self: self.env.company.currency_id)

    # Tax components
    tax_type = fields.Selection([
        ('income', 'Income Tax'),
        ('sales', 'Sales Tax / VAT'),
        ('payroll', 'Payroll Tax'),
        ('property', 'Property Tax'),
        ('excise', 'Excise Tax'),
        ('other', 'Other'),
    ], string='Tax Type', required=True)

    taxable_income = fields.Monetary(
        string='Taxable Income', currency_field='currency_id')
    tax_rate = fields.Float(string='Effective Tax Rate (%)', digits=(10, 4))
    tax_liability = fields.Monetary(
        string='Tax Liability', currency_field='currency_id')
    tax_paid = fields.Monetary(
        string='Tax Paid', currency_field='currency_id')
    tax_outstanding = fields.Monetary(
        string='Tax Outstanding', currency_field='currency_id',
        compute='_compute_outstanding', store=True)

    # Deductions and credits
    deductions = fields.Monetary(
        string='Deductions', currency_field='currency_id')
    tax_credits = fields.Monetary(
        string='Tax Credits', currency_field='currency_id')
    effective_liability = fields.Monetary(
        string='Effective Liability', currency_field='currency_id',
        compute='_compute_effective', store=True)

    # Predictions
    predicted_liability = fields.Monetary(
        string='Predicted Liability', currency_field='currency_id')
    optimization_potential = fields.Monetary(
        string='Optimization Potential', currency_field='currency_id',
        help='Estimated savings through tax optimization')
    optimization_suggestions = fields.Text(
        string='Optimization Suggestions')

    # Compliance
    filing_deadline = fields.Date(string='Filing Deadline')
    is_filed = fields.Boolean(string='Filed', default=False)
    compliance_status = fields.Selection([
        ('compliant', 'Compliant'),
        ('pending', 'Pending'),
        ('overdue', 'Overdue'),
        ('at_risk', 'At Risk'),
    ], string='Compliance Status', compute='_compute_compliance', store=True)

    state = fields.Selection([
        ('draft', 'Draft'),
        ('computed', 'Computed'),
        ('filed', 'Filed'),
    ], string='Status', default='draft')

    display_name = fields.Char(
        string='Display Name', compute='_compute_display_name', store=True)

    @api.depends('date', 'tax_type')
    def _compute_display_name(self):
        for record in self:
            record.display_name = f'{record.date} - {record.tax_type}'

    @api.depends('tax_liability', 'tax_paid')
    def _compute_outstanding(self):
        for record in self:
            record.tax_outstanding = (
                record.tax_liability - record.tax_paid)

    @api.depends('tax_liability', 'deductions', 'tax_credits')
    def _compute_effective(self):
        for record in self:
            record.effective_liability = (
                record.tax_liability - record.deductions -
                record.tax_credits)

    @api.depends('filing_deadline', 'is_filed')
    def _compute_compliance(self):
        today = fields.Date.today()
        for record in self:
            if record.is_filed:
                record.compliance_status = 'compliant'
            elif not record.filing_deadline:
                record.compliance_status = 'pending'
            elif record.filing_deadline < today:
                record.compliance_status = 'overdue'
            elif (record.filing_deadline - today).days <= 15:
                record.compliance_status = 'at_risk'
            else:
                record.compliance_status = 'pending'

    @api.model
    def compute_tax_analytics(self, date_from=None, date_to=None):
        """Compute tax analytics from account move lines with tax."""
        if not date_from:
            date_from = fields.Date.today() - relativedelta(years=1)
        if not date_to:
            date_to = fields.Date.today()

        tax_lines = self.env['account.move.line'].search([
            ('move_id.state', '=', 'posted'),
            ('tax_line_id', '!=', False),
            ('date', '>=', date_from),
            ('date', '<=', date_to),
        ])

        quarterly_data = {}
        for line in tax_lines:
            quarter = (line.date.month - 1) // 3 + 1
            key = f'{line.date.year}-Q{quarter}'
            if key not in quarterly_data:
                quarterly_data[key] = {
                    'amount': 0, 'date': line.date
                }
            quarterly_data[key]['amount'] += abs(line.balance)

        analytics_vals = []
        for period_key in sorted(quarterly_data.keys()):
            data = quarterly_data[period_key]
            analytics_vals.append({
                'date': data['date'],
                'period_type': 'quarterly',
                'tax_type': 'sales',
                'tax_liability': data['amount'],
                'company_id': self.env.company.id,
                'currency_id': self.env.company.currency_id.id,
                'state': 'computed',
            })

        if analytics_vals:
            self.create(analytics_vals)
            _logger.info(
                'Computed %d tax analytics records.', len(analytics_vals))

    @api.model
    def get_tax_summary_data(self):
        """Return tax summary for dashboards."""
        current_year = fields.Date.today().year
        records = self.search([
            ('date', '>=', f'{current_year}-01-01'),
            ('company_id', '=', self.env.company.id),
        ], order='date asc')

        return {
            'total_liability': sum(r.tax_liability for r in records),
            'total_paid': sum(r.tax_paid for r in records),
            'total_outstanding': sum(r.tax_outstanding for r in records),
            'optimization_potential': sum(
                r.optimization_potential for r in records),
            'compliance': [
                {'period': r.display_name,
                 'status': r.compliance_status} for r in records
            ],
        }
