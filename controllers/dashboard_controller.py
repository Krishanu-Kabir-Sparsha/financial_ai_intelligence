# -*- coding: utf-8 -*-
"""Dashboard controller: serves dashboard pages."""
import json
import logging

from odoo import http
from odoo.http import request

_logger = logging.getLogger(__name__)


class DashboardController(http.Controller):

    @http.route('/financial_ai/dashboard', type='http', auth='user',
                website=False)
    def financial_dashboard(self, **kwargs):
        """Main financial dashboard page."""
        revenue_data = request.env['financial.ai.revenue'].get_revenue_trend_data()
        expense_data = request.env['financial.ai.expense'].get_expense_trend_data()
        profit_data = request.env['financial.ai.profitability'].get_profitability_trend_data()
        cashflow_data = request.env['financial.ai.cashflow'].get_cashflow_trend_data()

        return request.render(
            'financial_ai_intelligence.financial_dashboard_template', {
                'revenue_data': json.dumps(revenue_data, default=str),
                'expense_data': json.dumps(expense_data, default=str),
                'profit_data': json.dumps(profit_data, default=str),
                'cashflow_data': json.dumps(cashflow_data, default=str),
            })

    @http.route('/financial_ai/predictive', type='http', auth='user',
                website=False)
    def predictive_dashboard(self, **kwargs):
        """Predictive analytics dashboard page."""
        forecast = request.env['financial.ai.forecasting.service'].get_forecast_summary()
        registry = request.env['financial.ai.model.registry'].get_registry_summary()

        return request.render(
            'financial_ai_intelligence.predictive_dashboard_template', {
                'forecast_data': json.dumps(forecast, default=str),
                'model_registry': json.dumps(registry, default=str),
            })

    @http.route('/financial_ai/fraud', type='http', auth='user',
                website=False)
    def fraud_dashboard(self, **kwargs):
        """Fraud detection dashboard page."""
        fraud_data = request.env['financial.ai.fraud'].get_fraud_dashboard_data()

        return request.render(
            'financial_ai_intelligence.fraud_dashboard_template', {
                'fraud_data': json.dumps(fraud_data, default=str),
            })

    @http.route('/financial_ai/risk', type='http', auth='user',
                website=False)
    def risk_dashboard(self, **kwargs):
        """Risk assessment dashboard page."""
        risk_data = request.env['financial.ai.credit.risk'].get_risk_heatmap_data()

        return request.render(
            'financial_ai_intelligence.risk_dashboard_template', {
                'risk_data': json.dumps(risk_data, default=str),
            })

    @http.route('/financial_ai/bias', type='http', auth='user',
                website=False)
    def bias_dashboard(self, **kwargs):
        """Bias monitoring dashboard page."""
        bias_data = request.env['financial.ai.bias'].get_bias_dashboard_data()

        return request.render(
            'financial_ai_intelligence.bias_dashboard_template', {
                'bias_data': json.dumps(bias_data, default=str),
            })

    @http.route('/financial_ai/recommendations', type='http', auth='user',
                website=False)
    def recommendation_dashboard(self, **kwargs):
        """AI recommendations dashboard page."""
        rec_data = request.env[
            'financial.ai.recommendation.engine'].get_recommendation_dashboard_data()

        return request.render(
            'financial_ai_intelligence.recommendation_dashboard_template', {
                'rec_data': json.dumps(rec_data, default=str),
            })
