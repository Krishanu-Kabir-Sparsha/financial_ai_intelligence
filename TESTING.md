# Financial AI Intelligence — Testing Guide

## Module Installation Test

```bash
# From Odoo shell
./odoo-bin -d your_database -i financial_ai_intelligence --stop-after-init
```

Expected: No errors during installation, all models and views created.

## Functional Tests

### 1. Data Ingestion

```python
# Odoo Shell
env['financial.ai.dataset'].run_daily_ingestion()
records = env['financial.ai.dataset'].search_count([])
print(f"Ingested {records} records")
assert records > 0, "No records ingested"
```

### 2. Revenue Analytics

```python
env['financial.ai.revenue'].compute_revenue_analytics()
analytics = env['financial.ai.revenue'].search_count([])
print(f"Generated {analytics} revenue analytics records")
trend = env['financial.ai.revenue'].get_revenue_trend_data(months=6)
print(f"Trend data: {trend}")
```

### 3. Expense Analytics

```python
env['financial.ai.expense'].compute_expense_analytics()
analytics = env['financial.ai.expense'].search_count([])
print(f"Generated {analytics} expense analytics records")
```

### 4. Profitability Analysis

```python
env['financial.ai.profitability'].compute_profitability_analytics()
records = env['financial.ai.profitability'].search_count([])
print(f"Generated {records} profitability records")
```

### 5. Cash Flow Analysis

```python
env['financial.ai.cashflow'].compute_cashflow_analytics()
records = env['financial.ai.cashflow'].search_count([])
print(f"Generated {records} cashflow records")
```

### 6. Credit Risk Scoring

```python
env['financial.ai.credit.risk'].compute_credit_risk_scores()
risks = env['financial.ai.credit.risk'].search([])
for r in risks[:5]:
    print(f"{r.partner_id.name}: Score={r.risk_score:.0f}, Tier={r.risk_tier}")
```

### 7. Fraud Detection

```python
count = env['financial.ai.fraud'].run_rule_based_detection()
print(f"Created {count} fraud alerts")
alerts = env['financial.ai.fraud'].search([('state', '=', 'new')])
for a in alerts[:5]:
    print(f"{a.alert_reference}: {a.fraud_type} - Score {a.severity_score:.0f}")
```

### 8. Bias Monitoring

```python
env['financial.ai.bias'].run_bias_monitoring()
bias = env['financial.ai.bias'].search([])
for b in bias:
    print(f"{b.alert_reference}: DI={b.disparate_impact:.3f}, Biased={b.is_biased}")
```

### 9. AI Recommendations

```python
env['financial.ai.recommendation.engine'].generate_all_recommendations()
recs = env['financial.ai.recommendation'].search([('state', '=', 'pending')])
for r in recs[:5]:
    print(f"{r.title}: Savings={r.estimated_savings:,.2f}")
```

### 10. Revenue Forecast

```python
result = env['financial.ai.prediction.engine'].forecast_revenue(3)
print(f"Forecast: {result}")
```

### 11. AI Assistant

```bash
curl -X POST http://localhost:8069/api/financial/assistant \
  -H "Content-Type: application/json" \
  -b "session_id=YOUR_SESSION" \
  -d '{"question": "What is our revenue trend?"}'
```

## API Tests

```bash
# Dashboard API
curl http://localhost:8069/api/financial/dashboard -b "session_id=YOUR_SESSION"

# Forecast API
curl "http://localhost:8069/api/financial/forecast?months=3" -b "session_id=YOUR_SESSION"

# Risk API
curl http://localhost:8069/api/financial/risk -b "session_id=YOUR_SESSION"

# Fraud API
curl http://localhost:8069/api/financial/fraud -b "session_id=YOUR_SESSION"
```

## Security Tests

1. Log in as **Financial Analyst** → Verify read-only access to dashboards
2. Log in as **Finance Manager** → Verify write access to analytics
3. Log in as **Risk Officer** → Verify fraud/bias management access
4. Log in as **Auditor** → Verify read-only on all models
5. Test multi-company isolation → Records from Company A invisible to Company B

## Performance Notes

- First-time data ingestion may take a few minutes for large databases
- ML model training performance scales with data volume
- Dashboard queries are optimized with database indexes
