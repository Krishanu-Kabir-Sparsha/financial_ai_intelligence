/** @odoo-module **/
/**
 * Financial AI Intelligence — Dashboard Charts
 *
 * OWL component providing interactive Chart.js charts
 * for the financial dashboards.
 */

import { Component, onMounted, onWillUnmount, useRef, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { loadJS } from "@web/core/assets";

export class FinancialDashboardCharts extends Component {
    static template = "financial_ai_intelligence.DashboardCharts";
    static props = { "*": true };

    setup() {
        this.actionService = useService("action");
        this.orm = useService("orm");

        this.canvasRef = useRef("revenueChart");
        this.expenseCanvasRef = useRef("expenseChart");
        this.profitCanvasRef = useRef("profitChart");
        this.cashflowCanvasRef = useRef("cashflowChart");

        this.charts = [];

        this.state = useState({
            kpi: {
                totalRevenue: "—",
                totalExpense: "—",
                netMargin: "—",
                cashPosition: "—",
                revenueGrowth: null,
                expenseGrowth: null,
            },
            loaded: false,
            error: null,
        });

        onMounted(async () => {
            await this.loadDashboardData();
        });

        onWillUnmount(() => {
            for (const chart of this.charts) {
                chart.destroy();
            }
            this.charts = [];
        });
    }

    async loadDashboardData() {
        try {
            // Load Chart.js if not available
            if (typeof Chart === "undefined") {
                await loadJS("https://cdn.jsdelivr.net/npm/chart.js@4/dist/chart.umd.min.js");
            }

            // Fetch dashboard data using Odoo's ORM for revenue, expense, profitability, cashflow
            const [revenueData, expenseData, profitData, cashflowData] = await Promise.all([
                this.orm.call("financial.ai.revenue", "get_revenue_trend_data", [12]),
                this.orm.call("financial.ai.expense", "get_expense_trend_data", [12]),
                this.orm.call("financial.ai.profitability", "get_profitability_trend_data", [12]),
                this.orm.call("financial.ai.cashflow", "get_cashflow_trend_data", [12]),
            ]);

            this.updateKPIs(revenueData, expenseData, profitData, cashflowData);
            this.renderCharts({
                revenue: revenueData,
                expense: expenseData,
                profitability: profitData,
                cashflow: cashflowData,
            });
            this.state.loaded = true;
        } catch (error) {
            console.warn("Financial AI: Dashboard data not available yet.", error);
            this.state.error = "Dashboard data is not available yet. Run the data ingestion first.";
        }
    }

    updateKPIs(revenue, expense, profit, cashflow) {
        const fmt = (v) => {
            if (v === null || v === undefined) return "—";
            return Number(v).toLocaleString(undefined, { minimumFractionDigits: 0, maximumFractionDigits: 0 });
        };

        if (revenue.revenue && revenue.revenue.length > 0) {
            const vals = revenue.revenue;
            this.state.kpi.totalRevenue = fmt(vals[vals.length - 1]);
            if (vals.length >= 2 && vals[vals.length - 2] !== 0) {
                this.state.kpi.revenueGrowth = ((vals[vals.length - 1] - vals[vals.length - 2]) / vals[vals.length - 2] * 100).toFixed(1);
            }
        }
        if (expense.expenses && expense.expenses.length > 0) {
            const vals = expense.expenses;
            this.state.kpi.totalExpense = fmt(vals[vals.length - 1]);
            if (vals.length >= 2 && vals[vals.length - 2] !== 0) {
                this.state.kpi.expenseGrowth = ((vals[vals.length - 1] - vals[vals.length - 2]) / vals[vals.length - 2] * 100).toFixed(1);
            }
        }
        if (profit.net_margin && profit.net_margin.length > 0) {
            this.state.kpi.netMargin = profit.net_margin[profit.net_margin.length - 1].toFixed(1) + "%";
        }
        if (cashflow.closing_balance && cashflow.closing_balance.length > 0) {
            this.state.kpi.cashPosition = fmt(cashflow.closing_balance[cashflow.closing_balance.length - 1]);
        }
    }

    renderCharts(data) {
        if (typeof Chart === "undefined") {
            console.warn("Chart.js not loaded.");
            return;
        }

        // Revenue chart
        if (data.revenue && data.revenue.labels && data.revenue.labels.length && this.canvasRef.el) {
            this.charts.push(new Chart(this.canvasRef.el.getContext("2d"), {
                type: "line",
                data: {
                    labels: data.revenue.labels,
                    datasets: [{
                        label: "Revenue",
                        data: data.revenue.revenue,
                        borderColor: "#4CAF50",
                        backgroundColor: "rgba(76, 175, 80, 0.1)",
                        tension: 0.4,
                        fill: true,
                    }],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: { legend: { position: "top" } },
                    scales: {
                        y: { beginAtZero: true, ticks: { callback: (v) => v.toLocaleString() } },
                    },
                },
            }));
        }

        // Expense chart
        if (data.expense && data.expense.labels && data.expense.labels.length && this.expenseCanvasRef.el) {
            this.charts.push(new Chart(this.expenseCanvasRef.el.getContext("2d"), {
                type: "bar",
                data: {
                    labels: data.expense.labels,
                    datasets: [{
                        label: "Expenses",
                        data: data.expense.expenses,
                        backgroundColor: "rgba(244, 67, 54, 0.7)",
                        borderColor: "#F44336",
                        borderWidth: 1,
                    }],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: { legend: { position: "top" } },
                    scales: { y: { beginAtZero: true } },
                },
            }));
        }

        // Profitability chart
        if (data.profitability && data.profitability.labels && data.profitability.labels.length && this.profitCanvasRef.el) {
            this.charts.push(new Chart(this.profitCanvasRef.el.getContext("2d"), {
                type: "line",
                data: {
                    labels: data.profitability.labels,
                    datasets: [
                        {
                            label: "Gross Margin %",
                            data: data.profitability.gross_margin,
                            borderColor: "#2196F3",
                            tension: 0.4,
                        },
                        {
                            label: "Net Margin %",
                            data: data.profitability.net_margin,
                            borderColor: "#FF9800",
                            tension: 0.4,
                        },
                    ],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: { legend: { position: "top" } },
                },
            }));
        }

        // Cash flow chart
        if (data.cashflow && data.cashflow.labels && data.cashflow.labels.length && this.cashflowCanvasRef.el) {
            this.charts.push(new Chart(this.cashflowCanvasRef.el.getContext("2d"), {
                type: "bar",
                data: {
                    labels: data.cashflow.labels,
                    datasets: [
                        {
                            label: "Cash In",
                            data: data.cashflow.cash_in,
                            backgroundColor: "rgba(76, 175, 80, 0.7)",
                        },
                        {
                            label: "Cash Out",
                            data: data.cashflow.cash_out,
                            backgroundColor: "rgba(244, 67, 54, 0.7)",
                        },
                    ],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: { legend: { position: "top" } },
                    scales: { y: { beginAtZero: true } },
                },
            }));
        }
    }

    onNavClick(action) {
        this.actionService.doAction(action);
    }
}

// Register the component as a client action
registry.category("actions").add("financial_ai_dashboard", FinancialDashboardCharts);
