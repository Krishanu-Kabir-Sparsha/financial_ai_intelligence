# -*- coding: utf-8 -*-
"""Recommendation engine: budget reallocation, pricing, credit limits,
cost reduction, and ROI-optimized resource allocation."""
import logging
import json
from datetime import timedelta

from odoo import api, fields, models

_logger = logging.getLogger(__name__)


class RecommendationRecord(models.Model):
    _name = 'financial.ai.recommendation'
    _description = 'AI Recommendation'
    _order = 'create_date desc'
    _rec_name = 'title'

    title = fields.Char(string='Recommendation', required=True)
    category = fields.Selection([
        ('budget_reallocation', 'Budget Reallocation'),
        ('pricing', 'Optimal Pricing'),
        ('credit_limit', 'Credit Limit Adjustment'),
        ('portfolio', 'Portfolio Optimization'),
        ('cost_reduction', 'Cost Reduction'),
        ('cash_reserves', 'Cash Reserves'),
        ('debt_restructuring', 'Debt Restructuring'),
        ('tax_optimization', 'Tax Optimization'),
        ('fraud_prevention', 'Fraud Prevention'),
        ('resource_allocation', 'Resource Allocation'),
    ], string='Category', required=True, index=True)

    priority = fields.Selection([
        ('low', 'Low'), ('medium', 'Medium'),
        ('high', 'High'), ('critical', 'Critical'),
    ], string='Priority', default='medium')

    description = fields.Text(string='Description')
    rationale = fields.Text(string='Rationale')
    expected_impact = fields.Text(string='Expected Impact')
    estimated_savings = fields.Monetary(
        string='Estimated Savings', currency_field='currency_id')
    estimated_roi = fields.Float(string='Estimated ROI (%)', digits=(10, 2))
    confidence = fields.Float(string='Confidence (%)', digits=(5, 2))

    state = fields.Selection([
        ('pending', 'Pending Review'),
        ('accepted', 'Accepted'),
        ('rejected', 'Rejected'),
        ('implemented', 'Implemented'),
    ], string='Status', default='pending')

    target_model = fields.Char(string='Target Model')
    target_record_id = fields.Integer(string='Target Record')
    company_id = fields.Many2one(
        'res.company', string='Company', required=True,
        default=lambda self: self.env.company)
    currency_id = fields.Many2one(
        'res.currency', string='Currency',
        default=lambda self: self.env.company.currency_id)

    def action_accept(self):
        self.write({'state': 'accepted'})

    def action_reject(self):
        self.write({'state': 'rejected'})

    def action_implement(self):
        self.write({'state': 'implemented'})


class RecommendationEngine(models.AbstractModel):
    _name = 'financial.ai.recommendation.engine'
    _description = 'AI Recommendation Engine'

    @api.model
    def generate_all_recommendations(self):
        """Run all recommendation generators."""
        _logger.info('Generating AI recommendations...')
        self._recommend_cost_reductions()
        self._recommend_credit_adjustments()
        self._recommend_fraud_prevention()
        self._recommend_cash_reserves()
        _logger.info('Recommendations generated.')

    @api.model
    def _recommend_cost_reductions(self):
        """Generate cost reduction recommendations from expense analytics."""
        expenses = self.env['financial.ai.expense'].search([
            ('spike_detected', '=', True),
            ('company_id', '=', self.env.company.id),
        ], order='date desc', limit=5)

        rec_model = self.env['financial.ai.recommendation']
        for exp in expenses:
            existing = rec_model.search([
                ('category', '=', 'cost_reduction'),
                ('target_model', '=', 'financial.ai.expense'),
                ('target_record_id', '=', exp.id),
            ], limit=1)
            if existing:
                continue
            savings = exp.total_expenses * 0.15  # Target 15% reduction
            rec_model.create({
                'title': f'Cost Reduction: {exp.expense_category or "General"} ({exp.date})',
                'category': 'cost_reduction',
                'priority': 'high' if exp.spike_severity in ('high', 'critical') else 'medium',
                'description': f'Expense spike detected in {exp.expense_category or "general"} category.',
                'rationale': exp.cost_drivers or 'Expense growth exceeds normal thresholds.',
                'expected_impact': f'Potential savings of {savings:,.2f}',
                'estimated_savings': savings,
                'estimated_roi': 150.0,
                'confidence': 70.0,
                'target_model': 'financial.ai.expense',
                'target_record_id': exp.id,
                'company_id': self.env.company.id,
            })

    @api.model
    def _recommend_credit_adjustments(self):
        """Generate credit limit adjustment recommendations."""
        risks = self.env['financial.ai.credit.risk'].search([
            ('company_id', '=', self.env.company.id),
            ('risk_tier', 'in', ('high', 'very_high')),
        ])
        rec_model = self.env['financial.ai.recommendation']
        for risk in risks:
            existing = rec_model.search([
                ('category', '=', 'credit_limit'),
                ('target_model', '=', 'financial.ai.credit.risk'),
                ('target_record_id', '=', risk.id),
            ], limit=1)
            if existing:
                continue
            savings = risk.expected_loss * 0.5
            rec_model.create({
                'title': f'Reduce Credit: {risk.partner_id.name}',
                'category': 'credit_limit',
                'priority': 'high',
                'description': f'Partner {risk.partner_id.name} has risk score {risk.risk_score:.0f}.',
                'rationale': risk.risk_factors or risk.recommendation,
                'expected_impact': f'Reduce exposure by adjusting credit from {risk.current_credit_limit:,.2f} to {risk.recommended_credit_limit:,.2f}',
                'estimated_savings': savings,
                'confidence': 75.0,
                'target_model': 'financial.ai.credit.risk',
                'target_record_id': risk.id,
                'company_id': self.env.company.id,
            })

    @api.model
    def _recommend_fraud_prevention(self):
        """Generate fraud prevention recommendations from confirmed fraud."""
        confirmed = self.env['financial.ai.fraud'].search([
            ('state', '=', 'confirmed'),
            ('company_id', '=', self.env.company.id),
        ], limit=10)
        rec_model = self.env['financial.ai.recommendation']
        for fraud in confirmed:
            existing = rec_model.search([
                ('category', '=', 'fraud_prevention'),
                ('target_model', '=', 'financial.ai.fraud'),
                ('target_record_id', '=', fraud.id),
            ], limit=1)
            if existing:
                continue
            rec_model.create({
                'title': f'Fraud Prevention: {fraud.fraud_type}',
                'category': 'fraud_prevention',
                'priority': 'critical',
                'description': fraud.explanation or f'Confirmed fraud: {fraud.alert_reference}',
                'rationale': fraud.prevention_action or 'Implement controls to prevent recurrence.',
                'expected_impact': f'Prevent future losses of {fraud.financial_impact:,.2f}+',
                'estimated_savings': fraud.financial_impact,
                'confidence': 90.0,
                'target_model': 'financial.ai.fraud',
                'target_record_id': fraud.id,
                'company_id': self.env.company.id,
            })

    @api.model
    def _recommend_cash_reserves(self):
        """Recommend optimal cash reserves from cashflow analysis."""
        cashflow = self.env['financial.ai.cashflow'].search([
            ('company_id', '=', self.env.company.id),
            ('liquidity_alert', '=', True),
        ], limit=5)
        rec_model = self.env['financial.ai.recommendation']
        for cf in cashflow:
            existing = rec_model.search([
                ('category', '=', 'cash_reserves'),
                ('target_model', '=', 'financial.ai.cashflow'),
                ('target_record_id', '=', cf.id),
            ], limit=1)
            if existing:
                continue
            optimal = cf.operating_cash_out * 0.2
            rec_model.create({
                'title': f'Cash Reserve Alert ({cf.date})',
                'category': 'cash_reserves',
                'priority': 'high',
                'description': cf.alert_message or 'Liquidity below threshold.',
                'rationale': 'Maintain minimum 20% of monthly outflows as reserve.',
                'expected_impact': f'Target reserve: {optimal:,.2f}',
                'estimated_savings': optimal,
                'confidence': 85.0,
                'target_model': 'financial.ai.cashflow',
                'target_record_id': cf.id,
                'company_id': self.env.company.id,
            })

    @api.model
    def get_recommendation_dashboard_data(self):
        recs = self.env['financial.ai.recommendation'].search([
            ('company_id', '=', self.env.company.id)])
        return {
            'total': len(recs),
            'pending': len(recs.filtered(lambda r: r.state == 'pending')),
            'total_savings': sum(r.estimated_savings for r in recs if r.state in ('accepted', 'implemented')),
            'by_category': {
                c[0]: len(recs.filtered(lambda r, cc=c[0]: r.category == cc))
                for c in self.env['financial.ai.recommendation']._fields['category'].selection
            },
            'top': [{
                'title': r.title, 'category': r.category,
                'priority': r.priority, 'savings': r.estimated_savings,
                'state': r.state,
            } for r in recs.filtered(lambda r: r.state == 'pending')[:10]],
        }
