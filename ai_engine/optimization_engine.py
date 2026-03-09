# -*- coding: utf-8 -*-
"""Optimization engine: portfolio optimization, debt restructuring,
cost reduction via scipy linear programming."""
import logging

import numpy as np

from odoo import api, models

_logger = logging.getLogger(__name__)

try:
    from scipy.optimize import linprog, minimize
    HAS_SCIPY = True
except ImportError:
    HAS_SCIPY = False


class OptimizationEngine(models.AbstractModel):
    _name = 'financial.ai.optimization.engine'
    _description = 'Financial Optimization Engine'

    @api.model
    def optimize_budget_allocation(self, departments, budgets,
                                   expected_returns, total_budget):
        """Optimize budget allocation across departments to maximize ROI.

        Uses linear programming to find optimal allocation within constraints.
        """
        if not HAS_SCIPY:
            return self._fallback_budget_allocation(
                departments, budgets, expected_returns, total_budget)

        n = len(departments)
        if n == 0:
            return {'error': 'No departments provided'}

        # Maximize returns = minimize negative returns
        c = [-r for r in expected_returns]

        # Inequality: sum of allocations <= total_budget
        A_ub = [np.ones(n).tolist()]
        b_ub = [total_budget]

        # Bounds: each allocation between 0 and its current budget * 1.5
        bounds = [(0, b * 1.5) for b in budgets]

        result = linprog(c, A_ub=A_ub, b_ub=b_ub, bounds=bounds,
                         method='highs')

        if result.success:
            allocations = result.x.tolist()
            total_return = -result.fun
            return {
                'optimal_allocations': {
                    departments[i]: {
                        'current': budgets[i],
                        'optimal': round(allocations[i], 2),
                        'change': round(allocations[i] - budgets[i], 2),
                        'expected_return': round(
                            expected_returns[i] * allocations[i] / max(budgets[i], 1), 2),
                    }
                    for i in range(n)
                },
                'total_budget_used': round(sum(allocations), 2),
                'total_expected_return': round(total_return, 2),
                'optimization_gain': round(
                    total_return - sum(expected_returns), 2),
                'method': 'linear_programming',
            }
        else:
            return self._fallback_budget_allocation(
                departments, budgets, expected_returns, total_budget)

    @api.model
    def _fallback_budget_allocation(self, departments, budgets,
                                    expected_returns, total_budget):
        """Simple proportional allocation fallback."""
        total_return = sum(expected_returns)
        if total_return == 0:
            shares = [1.0 / len(departments)] * len(departments)
        else:
            shares = [r / total_return for r in expected_returns]

        allocations = [s * total_budget for s in shares]
        return {
            'optimal_allocations': {
                departments[i]: {
                    'current': budgets[i],
                    'optimal': round(allocations[i], 2),
                    'change': round(allocations[i] - budgets[i], 2),
                }
                for i in range(len(departments))
            },
            'total_budget_used': round(sum(allocations), 2),
            'method': 'proportional',
        }

    @api.model
    def optimize_pricing(self, current_prices, demand_elasticities,
                         costs, min_margins=None):
        """Optimize product pricing given demand elasticity and costs."""
        n = len(current_prices)
        if n == 0:
            return {'error': 'No products provided'}

        if min_margins is None:
            min_margins = [0.1] * n  # Default 10% minimum margin

        optimized = []
        total_revenue_change = 0

        for i in range(n):
            price = current_prices[i]
            elast = demand_elasticities[i]
            cost = costs[i]
            min_margin = min_margins[i]

            # Optimal price = cost / (1 + 1/elasticity)
            if abs(elast) > 1:
                optimal = cost / (1 + 1 / elast)
            else:
                optimal = price  # Inelastic, keep current

            # Apply minimum margin constraint
            min_price = cost * (1 + min_margin)
            optimal = max(optimal, min_price)

            # Estimate revenue change
            price_change_pct = (optimal - price) / price if price > 0 else 0
            demand_change_pct = price_change_pct * elast
            rev_change = price * demand_change_pct

            optimized.append({
                'current_price': price,
                'optimal_price': round(optimal, 2),
                'price_change_pct': round(price_change_pct * 100, 2),
                'estimated_demand_change_pct': round(demand_change_pct * 100, 2),
                'estimated_revenue_impact': round(rev_change, 2),
                'margin': round((optimal - cost) / optimal * 100, 2) if optimal > 0 else 0,
            })
            total_revenue_change += rev_change

        return {
            'optimized_prices': optimized,
            'total_revenue_impact': round(total_revenue_change, 2),
            'method': 'elasticity_optimization',
        }

    @api.model
    def optimize_debt_restructuring(self, debts):
        """Optimize debt repayment schedule.

        debts: list of dicts with 'name', 'principal', 'rate', 'min_payment'
        """
        if not debts:
            return {'error': 'No debts provided'}

        # Avalanche method: pay highest interest first
        sorted_debts = sorted(debts, key=lambda d: d.get('rate', 0),
                              reverse=True)

        total_principal = sum(d['principal'] for d in sorted_debts)
        total_interest = sum(
            d['principal'] * d.get('rate', 0) / 100 for d in sorted_debts)

        schedule = []
        for i, debt in enumerate(sorted_debts):
            schedule.append({
                'name': debt['name'],
                'principal': debt['principal'],
                'rate': debt.get('rate', 0),
                'priority': i + 1,
                'strategy': 'Pay off first' if i == 0 else 'Minimum payments',
                'monthly_interest': round(
                    debt['principal'] * debt.get('rate', 0) / 100 / 12, 2),
            })

        return {
            'schedule': schedule,
            'total_debt': total_principal,
            'annual_interest': round(total_interest, 2),
            'strategy': 'debt_avalanche',
            'recommendation': (
                f'Focus extra payments on {sorted_debts[0]["name"]} '
                f'({sorted_debts[0].get("rate", 0)}% rate) first.'
                if sorted_debts else 'No debts to restructure.'
            ),
        }

    @api.model
    def optimize_cash_reserves(self):
        """Calculate optimal cash reserve levels."""
        cashflow = self.env['financial.ai.cashflow'].search([
            ('company_id', '=', self.env.company.id),
            ('is_forecast', '=', False),
        ], order='date desc', limit=6)

        if len(cashflow) < 3:
            return {'recommendation': 'Insufficient data for optimization'}

        outflows = [cf.operating_cash_out for cf in cashflow]
        avg_outflow = sum(outflows) / len(outflows)
        volatility = float(np.std(outflows)) if len(outflows) > 1 else 0

        # Reserve = 3 months average + 2 * volatility buffer
        optimal = (avg_outflow * 3) + (volatility * 2)
        minimum = avg_outflow * 1.5
        maximum = avg_outflow * 6

        current_balance = cashflow[0].closing_balance if cashflow else 0
        gap = optimal - current_balance

        return {
            'optimal_reserve': round(optimal, 2),
            'minimum_reserve': round(minimum, 2),
            'maximum_reserve': round(maximum, 2),
            'current_balance': round(current_balance, 2),
            'gap': round(gap, 2),
            'avg_monthly_outflow': round(avg_outflow, 2),
            'outflow_volatility': round(volatility, 2),
            'status': 'adequate' if current_balance >= minimum else 'below_minimum',
        }
