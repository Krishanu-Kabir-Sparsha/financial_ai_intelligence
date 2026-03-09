# -*- coding: utf-8 -*-
{
    'name': 'Financial AI Intelligence',
    'version': '18.0.1.0.0',
    'category': 'Accounting/Finance',
    'summary': 'AI-Powered Financial Analytics with Predictive, Prescriptive, '
               'Fraud Detection, Bias Monitoring, and Decision Intelligence',
    'description': """
Financial AI Intelligence Platform
====================================
Enterprise-grade AI Financial Analytics for Odoo CE v18.

Features:
- Descriptive Analytics: Revenue, expense, profitability dashboards
- Diagnostic Analytics: Root cause analysis, variance investigation
- Predictive Analytics: Cash flow forecasts, credit risk, fraud probability
- Prescriptive Analytics: Budget optimization, pricing, debt restructuring
- Fraud & Anomaly Detection: Isolation Forest, Autoencoder, LOF
- Bias Detection: Demographic parity, equal opportunity, disparate impact
- Explainable AI: SHAP-based decision explanations
- Financial AI Assistant: Natural language queries
- REST API: Forecast, risk, fraud, recommendation, bias endpoints
    """,
    'author': 'Financial AI Intelligence',
    'website': 'https://github.com/financial-ai-intelligence',
    'license': 'LGPL-3',
    'depends': [
        'base',
        'account',
        'sale_management',
        'purchase',
        'hr_expense',
        'web',
    ],
    'data': [
        # Security
        'security/security_rules.xml',
        'security/ir.model.access.csv',
        # Data
        'data/sequences.xml',
        'data/cron_jobs.xml',
        # Views
        'views/financial_dashboard.xml',
        'views/predictive_dashboard.xml',
        'views/fraud_dashboard.xml',
        'views/risk_dashboard.xml',
        'views/bias_monitor_dashboard.xml',
        'views/recommendation_dashboard.xml',
        'views/dashboard_templates.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'financial_ai_intelligence/static/src/css/financial_dashboard.css',
            'financial_ai_intelligence/static/src/js/financial_dashboard.js',
            'financial_ai_intelligence/static/src/xml/financial_dashboard.xml',
        ],
    },
    'external_dependencies': {
        'python': [
            'numpy',
            'pandas',
            'scikit-learn',
            'scipy',
        ],
    },
    'installable': True,
    'application': True,
    'auto_install': False,
    'images': ['static/description/icon.png'],
}
