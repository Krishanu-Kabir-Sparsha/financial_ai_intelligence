# -*- coding: utf-8 -*-
"""AI Assistant controller: natural language financial queries."""
import json
import logging
import re

from odoo import http
from odoo.http import request, Response

_logger = logging.getLogger(__name__)


class AIAssistantController(http.Controller):

    @http.route('/api/financial/assistant', type='http', auth='user',
                methods=['POST'], csrf=False)
    def ask_assistant(self, **kwargs):
        """Process natural language financial queries."""
        try:
            body = json.loads(request.httprequest.data or '{}')
            question = body.get('question', '').strip()
            if not question:
                return self._json_response(
                    {'status': 'error', 'message': 'No question provided'}, 400)

            answer = self._process_question(question)
            return self._json_response({
                'status': 'success',
                'data': {
                    'question': question,
                    'answer': answer['text'],
                    'data': answer.get('data'),
                    'source': answer.get('source', 'analytics_engine'),
                }
            })
        except Exception as e:
            _logger.exception('AI Assistant error')
            return self._json_response(
                {'status': 'error', 'message': str(e)}, 500)

    def _json_response(self, data, status=200):
        return Response(
            json.dumps(data, default=str),
            content_type='application/json',
            status=status,
        )

    def _process_question(self, question):
        """Route question to appropriate analytics handler."""
        q = question.lower()

        # Revenue queries
        if any(w in q for w in ['revenue', 'sales', 'income']):
            if any(w in q for w in ['drop', 'decline', 'decrease', 'fell', 'down']):
                return self._analyze_revenue_decline()
            if any(w in q for w in ['forecast', 'predict', 'next', 'future']):
                return self._forecast_revenue()
            return self._get_revenue_summary()

        # Cash flow queries
        if any(w in q for w in ['cash flow', 'cashflow', 'liquidity', 'cash']):
            if any(w in q for w in ['forecast', 'predict', 'next']):
                return self._forecast_cashflow()
            return self._get_cashflow_summary()

        # Risk queries
        if any(w in q for w in ['risk', 'credit', 'default']):
            if 'high risk' in q or 'risky' in q:
                return self._get_high_risk_customers()
            return self._get_risk_summary()

        # Expense queries
        if any(w in q for w in ['expense', 'cost', 'spending']):
            return self._get_expense_summary()

        # Fraud queries
        if any(w in q for w in ['fraud', 'anomaly', 'suspicious']):
            return self._get_fraud_summary()

        # Bias queries
        if any(w in q for w in ['bias', 'fairness', 'discrimination']):
            return self._get_bias_summary()

        # Profit queries
        if any(w in q for w in ['profit', 'margin', 'profitability']):
            return self._get_profitability_summary()

        # Recommendation queries
        if any(w in q for w in ['recommend', 'suggest', 'should', 'optimize']):
            return self._get_recommendations()

        return {
            'text': (
                'I can help with: revenue analysis, expense tracking, '
                'cash flow forecasts, credit risk, fraud detection, '
                'bias monitoring, profitability analysis, and AI recommendations. '
                'Try asking: "What is our revenue trend?" or "Which customers are high risk?"'
            ),
            'source': 'faq',
        }

    def _analyze_revenue_decline(self):
        data = request.env['financial.ai.revenue'].get_revenue_trend_data(6)
        if not data.get('revenue') or len(data['revenue']) < 2:
            return {'text': 'Insufficient revenue data for decline analysis.'}

        latest = data['revenue'][-1]
        prev = data['revenue'][-2]
        change = ((latest - prev) / prev * 100) if prev else 0

        text = f"Revenue this period: {latest:,.2f}. "
        if change < 0:
            text += f"That's a {abs(change):.1f}% decline from the previous period ({prev:,.2f}). "
            text += "I recommend reviewing customer churn rates, pipeline health, and market conditions."
        else:
            text += f"Revenue actually grew by {change:.1f}%. No decline detected."

        return {'text': text, 'data': data, 'source': 'revenue_analytics'}

    def _forecast_revenue(self):
        forecast = request.env['financial.ai.prediction.engine'].forecast_revenue(3)
        if not forecast.get('forecasts'):
            return {'text': 'Insufficient data for revenue forecast.'}

        lines = ['Revenue forecast for next 3 months:']
        for f in forecast['forecasts']:
            lines.append(f"  Month +{f['month_offset']}: {f['predicted']:,.2f} "
                         f"(range: {f['lower']:,.2f} - {f['upper']:,.2f})")

        return {'text': '\n'.join(lines), 'data': forecast, 'source': 'prediction_engine'}

    def _get_revenue_summary(self):
        data = request.env['financial.ai.revenue'].get_revenue_trend_data(6)
        if not data.get('revenue'):
            return {'text': 'No revenue data available. Run data ingestion first.'}

        total = sum(data['revenue'])
        avg = total / len(data['revenue'])
        return {
            'text': f"Revenue over last 6 months: {total:,.2f} total, {avg:,.2f} monthly average.",
            'data': data, 'source': 'revenue_analytics',
        }

    def _forecast_cashflow(self):
        forecast = request.env['financial.ai.prediction.engine'].forecast_cashflow(3)
        if not forecast.get('forecasts'):
            return {'text': 'Insufficient data for cash flow forecast.'}

        lines = ['Cash flow forecast:']
        for f in forecast['forecasts']:
            lines.append(f"  Month +{f['month_offset']}: balance {f['predicted_balance']:,.2f}")
        return {'text': '\n'.join(lines), 'data': forecast, 'source': 'prediction_engine'}

    def _get_cashflow_summary(self):
        data = request.env['financial.ai.cashflow'].get_cashflow_trend_data(6)
        if not data.get('net_cashflow'):
            return {'text': 'No cash flow data available.'}
        latest = data['closing_balance'][-1] if data.get('closing_balance') else 0
        return {
            'text': f'Current cash position: {latest:,.2f}.',
            'data': data, 'source': 'cashflow_analytics',
        }

    def _get_high_risk_customers(self):
        risk_data = request.env['financial.ai.credit.risk'].get_risk_heatmap_data()
        top = risk_data.get('top_risks', [])
        if not top:
            return {'text': 'No high-risk customers found.'}

        lines = ['High-risk customers:']
        for r in top[:5]:
            lines.append(f"  • {r['partner']}: score {r['score']:.0f}, "
                         f"outstanding {r['outstanding']:,.2f}")
        return {'text': '\n'.join(lines), 'data': risk_data, 'source': 'credit_risk'}

    def _get_risk_summary(self):
        data = request.env['financial.ai.credit.risk'].get_risk_heatmap_data()
        return {
            'text': f"Total exposure: {data.get('total_exposure', 0):,.2f}. "
                    f"Expected loss: {data.get('total_expected_loss', 0):,.2f}.",
            'data': data, 'source': 'credit_risk',
        }

    def _get_expense_summary(self):
        data = request.env['financial.ai.expense'].get_expense_trend_data(6)
        if not data.get('expenses'):
            return {'text': 'No expense data available.'}
        total = sum(data['expenses'])
        return {
            'text': f'Total expenses over 6 months: {total:,.2f}.',
            'data': data, 'source': 'expense_analytics',
        }

    def _get_fraud_summary(self):
        data = request.env['financial.ai.fraud'].get_fraud_dashboard_data()
        return {
            'text': f"{data.get('total_alerts', 0)} fraud alerts. "
                    f"{data.get('new_alerts', 0)} new, "
                    f"{data.get('confirmed', 0)} confirmed.",
            'data': data, 'source': 'fraud_detection',
        }

    def _get_bias_summary(self):
        data = request.env['financial.ai.bias'].get_bias_dashboard_data()
        return {
            'text': f"{data.get('bias_detected', 0)} bias issues detected "
                    f"across {data.get('total_checks', 0)} checks.",
            'data': data, 'source': 'bias_detection',
        }

    def _get_profitability_summary(self):
        data = request.env['financial.ai.profitability'].get_profitability_trend_data(6)
        if not data.get('net_margin'):
            return {'text': 'No profitability data available.'}
        latest_margin = data['net_margin'][-1] if data['net_margin'] else 0
        return {
            'text': f'Latest net margin: {latest_margin:.1f}%.',
            'data': data, 'source': 'profitability_analytics',
        }

    def _get_recommendations(self):
        data = request.env[
            'financial.ai.recommendation.engine'].get_recommendation_dashboard_data()
        pending = data.get('pending', 0)
        savings = data.get('total_savings', 0)
        return {
            'text': f'{pending} pending recommendations. '
                    f'Total savings from implemented: {savings:,.2f}.',
            'data': data, 'source': 'recommendation_engine',
        }
