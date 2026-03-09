# Financial AI Intelligence — Installation Guide

## Prerequisites

- **Odoo Community Edition v18** installed and running
- **Python 3.10+** (ships with Odoo v18)
- PostgreSQL database

## Step 1 — Install Python Dependencies

Install the required ML libraries into Odoo's Python environment:

```bash
pip install numpy pandas scikit-learn scipy
```

Optional (enhanced ML performance):

```bash
pip install xgboost lightgbm catboost shap
```

> **Note:** The module works without optional libraries using fallback algorithms.

## Step 2 — Deploy the Module

Copy the `financial_ai_intelligence` directory to your Odoo addons path:

```bash
cp -r financial_ai_intelligence /path/to/odoo/addons/
```

Or add the parent directory to your Odoo config:

```ini
[options]
addons_path = /path/to/odoo/addons,/path/to/custom/addons
```

## Step 3 — Update Module List

1. Activate **Developer Mode** in Odoo (Settings → General Settings → Developer Mode)
2. Navigate to **Apps** → **Update Apps List**
3. Click **Update**

## Step 4 — Install the Module

1. Go to **Apps**
2. Search for **Financial AI Intelligence**
3. Click **Install**

## Step 5 — Assign Security Groups

Navigate to **Settings → Users & Companies → Users** and assign roles:

| Role | Access Level |
|------|-------------|
| Financial Analyst | Read-only dashboards and reports |
| Finance Manager | Read/write analytics, approve recommendations |
| Risk Officer | Manage fraud, credit risk, bias detection |
| Auditor | Read-only access for compliance |
| AI System Admin | Full access including model management |

## Step 6 — Initial Data Ingestion

After installation, run data ingestion to populate analytics:

1. Navigate to **Financial AI → Configuration**
2. Or trigger via cron: the daily ingestion job will run automatically
3. For manual first-time setup, run from shell:

```python
env['financial.ai.dataset'].run_daily_ingestion()
env['financial.ai.revenue'].compute_revenue_analytics()
env['financial.ai.expense'].compute_expense_analytics()
env['financial.ai.profitability'].compute_profitability_analytics()
env['financial.ai.cashflow'].compute_cashflow_analytics()
env['financial.ai.credit.risk'].compute_credit_risk_scores()
env['financial.ai.fraud'].run_rule_based_detection()
env['financial.ai.bias'].run_bias_monitoring()
```

## Scheduled Jobs

The module registers the following automated jobs:

| Job | Frequency |
|-----|-----------|
| Data Ingestion | Daily |
| Fraud Scan | Daily |
| Anomaly Detection | Daily |
| Forecast Update | Daily |
| Model Retraining | Weekly |
| Credit Risk Scoring | Weekly |
| Bias Monitoring | Weekly |
| AI Recommendations | Weekly |
| Feature Store Update | Weekly |

## REST API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/financial/dashboard` | GET | Combined dashboard data |
| `/api/financial/forecast` | GET | Revenue & cashflow forecasts |
| `/api/financial/risk` | GET | Credit risk assessments |
| `/api/financial/fraud` | GET | Fraud detection summary |
| `/api/financial/recommendation` | GET | AI recommendations |
| `/api/financial/bias` | GET | Bias monitoring report |
| `/api/financial/anomaly` | GET | Anomaly detection summary |
| `/api/financial/assistant` | POST | AI natural language queries |

## Troubleshooting

- **Module not found:** Ensure the addons path includes the module directory
- **Python import errors:** Install missing packages in **Odoo's virtual environment**
- **Empty dashboards:** Run data ingestion first; ensure accounting data exists
- **Permission denied:** Verify user has appropriate security group assigned
