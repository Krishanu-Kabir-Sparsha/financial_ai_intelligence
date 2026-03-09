# -*- coding: utf-8 -*-
"""Forecasting service: orchestrates cash flow and revenue forecasts."""
import logging

from odoo import api, models

_logger = logging.getLogger(__name__)


class ForecastingService(models.AbstractModel):
    _name = 'financial.ai.forecasting.service'
    _description = 'Forecasting Service'

    @api.model
    def run_revenue_forecast(self, months_ahead=3):
        """Execute revenue forecasting pipeline."""
        _logger.info('Running revenue forecast...')
        engine = self.env['financial.ai.prediction.engine']
        result = engine.forecast_revenue(months_ahead=months_ahead)
        _logger.info('Revenue forecast generated: %d periods.',
                     len(result.get('forecasts', [])))
        return result

    @api.model
    def run_cashflow_forecast(self, months_ahead=3):
        """Execute cash flow forecasting pipeline."""
        _logger.info('Running cash flow forecast...')
        engine = self.env['financial.ai.prediction.engine']
        result = engine.forecast_cashflow(months_ahead=months_ahead)
        _logger.info('Cash flow forecast generated.')
        return result

    @api.model
    def run_all_forecasts(self):
        """Cron: run all forecast models."""
        _logger.info('Running all forecasts...')
        self.run_revenue_forecast(months_ahead=6)
        self.run_cashflow_forecast(months_ahead=6)

        # Compute analytics
        self.env['financial.ai.revenue'].compute_revenue_analytics()
        self.env['financial.ai.expense'].compute_expense_analytics()
        self.env['financial.ai.profitability'].compute_profitability_analytics()
        self.env['financial.ai.cashflow'].compute_cashflow_analytics()
        self.env['financial.ai.tax'].compute_tax_analytics()
        _logger.info('All forecasts complete.')

    @api.model
    def get_forecast_summary(self):
        """Get combined forecast summary for dashboards."""
        revenue = self.run_revenue_forecast(months_ahead=3)
        cashflow = self.run_cashflow_forecast(months_ahead=3)

        return {
            'revenue_forecast': revenue,
            'cashflow_forecast': cashflow,
        }
