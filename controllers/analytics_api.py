# -*- coding: utf-8 -*-
"""REST API endpoints for financial analytics."""
import json
import logging

from odoo import http
from odoo.http import request, Response

_logger = logging.getLogger(__name__)


class FinancialAnalyticsAPI(http.Controller):

    def _json_response(self, data, status=200):
        return Response(
            json.dumps(data, default=str),
            content_type='application/json',
            status=status,
        )

    @http.route('/api/financial/forecast', type='http', auth='user',
                methods=['GET'], csrf=False)
    def get_forecast(self, **kwargs):
        """Revenue and cash flow forecast endpoint."""
        try:
            months = int(kwargs.get('months', 3))
            forecast_type = kwargs.get('type', 'all')

            service = request.env['financial.ai.forecasting.service']
            result = {}

            if forecast_type in ('revenue', 'all'):
                result['revenue'] = service.run_revenue_forecast(months)
            if forecast_type in ('cashflow', 'all'):
                result['cashflow'] = service.run_cashflow_forecast(months)

            return self._json_response({'status': 'success', 'data': result})
        except Exception as e:
            _logger.exception('Forecast API error')
            return self._json_response(
                {'status': 'error', 'message': str(e)}, 500)

    @http.route('/api/financial/risk', type='http', auth='user',
                methods=['GET'], csrf=False)
    def get_risk(self, **kwargs):
        """Credit risk assessment endpoint."""
        try:
            partner_id = kwargs.get('partner_id')
            service = request.env['financial.ai.credit.scoring.service']

            if partner_id:
                result = service.get_partner_risk_profile(int(partner_id))
            else:
                result = service.get_portfolio_risk_summary()

            return self._json_response({'status': 'success', 'data': result})
        except Exception as e:
            _logger.exception('Risk API error')
            return self._json_response(
                {'status': 'error', 'message': str(e)}, 500)

    @http.route('/api/financial/fraud', type='http', auth='user',
                methods=['GET'], csrf=False)
    def get_fraud(self, **kwargs):
        """Fraud detection summary endpoint."""
        try:
            result = request.env['financial.ai.fraud'].get_fraud_dashboard_data()
            return self._json_response({'status': 'success', 'data': result})
        except Exception as e:
            _logger.exception('Fraud API error')
            return self._json_response(
                {'status': 'error', 'message': str(e)}, 500)

    @http.route('/api/financial/recommendation', type='http', auth='user',
                methods=['GET'], csrf=False)
    def get_recommendations(self, **kwargs):
        """AI recommendations endpoint."""
        try:
            engine = request.env['financial.ai.recommendation.engine']
            result = engine.get_recommendation_dashboard_data()
            return self._json_response({'status': 'success', 'data': result})
        except Exception as e:
            _logger.exception('Recommendation API error')
            return self._json_response(
                {'status': 'error', 'message': str(e)}, 500)

    @http.route('/api/financial/bias', type='http', auth='user',
                methods=['GET'], csrf=False)
    def get_bias(self, **kwargs):
        """Bias monitoring endpoint."""
        try:
            service = request.env['financial.ai.bias.monitoring.service']
            result = service.get_bias_report()
            return self._json_response({'status': 'success', 'data': result})
        except Exception as e:
            _logger.exception('Bias API error')
            return self._json_response(
                {'status': 'error', 'message': str(e)}, 500)

    @http.route('/api/financial/anomaly', type='http', auth='user',
                methods=['GET'], csrf=False)
    def get_anomalies(self, **kwargs):
        """Anomaly detection summary endpoint."""
        try:
            service = request.env['financial.ai.anomaly.detection.service']
            result = service.get_anomaly_summary()
            return self._json_response({'status': 'success', 'data': result})
        except Exception as e:
            _logger.exception('Anomaly API error')
            return self._json_response(
                {'status': 'error', 'message': str(e)}, 500)

    @http.route('/api/financial/dashboard', type='http', auth='user',
                methods=['GET'], csrf=False)
    def get_dashboard_data(self, **kwargs):
        """Combined dashboard data endpoint."""
        try:
            revenue = request.env['financial.ai.revenue'].get_revenue_trend_data()
            expense = request.env['financial.ai.expense'].get_expense_trend_data()
            profit = request.env['financial.ai.profitability'].get_profitability_trend_data()
            cashflow = request.env['financial.ai.cashflow'].get_cashflow_trend_data()

            return self._json_response({
                'status': 'success',
                'data': {
                    'revenue': revenue,
                    'expense': expense,
                    'profitability': profit,
                    'cashflow': cashflow,
                }
            })
        except Exception as e:
            _logger.exception('Dashboard API error')
            return self._json_response(
                {'status': 'error', 'message': str(e)}, 500)
