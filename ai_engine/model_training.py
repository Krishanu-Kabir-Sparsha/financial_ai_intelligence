# -*- coding: utf-8 -*-
"""AutoML training pipeline: train, evaluate, and tune ML models
for financial prediction tasks."""
import logging
import json
import pickle
import base64
from datetime import datetime

from odoo import api, fields, models

_logger = logging.getLogger(__name__)

# Optional ML imports
try:
    from sklearn.ensemble import RandomForestRegressor, RandomForestClassifier
    from sklearn.model_selection import cross_val_score, GridSearchCV
    from sklearn.metrics import (mean_absolute_error, mean_squared_error,
                                 r2_score, accuracy_score, f1_score,
                                 precision_score, recall_score)
    from sklearn.preprocessing import StandardScaler
    HAS_SKLEARN = True
except ImportError:
    HAS_SKLEARN = False

try:
    from xgboost import XGBRegressor, XGBClassifier
    HAS_XGBOOST = True
except ImportError:
    HAS_XGBOOST = False

try:
    from lightgbm import LGBMRegressor, LGBMClassifier
    HAS_LIGHTGBM = True
except ImportError:
    HAS_LIGHTGBM = False

try:
    from catboost import CatBoostRegressor, CatBoostClassifier
    HAS_CATBOOST = True
except ImportError:
    HAS_CATBOOST = False

import numpy as np


class ModelTraining(models.AbstractModel):
    _name = 'financial.ai.model.training'
    _description = 'ML Model Training Pipeline'

    @api.model
    def get_available_models(self, task='regression'):
        """Return dict of available model classes."""
        models_dict = {}
        if HAS_SKLEARN:
            if task == 'regression':
                models_dict['random_forest'] = RandomForestRegressor
            else:
                models_dict['random_forest'] = RandomForestClassifier
        if HAS_XGBOOST:
            if task == 'regression':
                models_dict['xgboost'] = XGBRegressor
            else:
                models_dict['xgboost'] = XGBClassifier
        if HAS_LIGHTGBM:
            if task == 'regression':
                models_dict['lightgbm'] = LGBMRegressor
            else:
                models_dict['lightgbm'] = LGBMClassifier
        if HAS_CATBOOST:
            if task == 'regression':
                models_dict['catboost'] = CatBoostRegressor
            else:
                models_dict['catboost'] = CatBoostClassifier
        return models_dict

    @api.model
    def train_model(self, X, y, model_name='random_forest',
                    task='regression', hyperparams=None):
        """Train a single model with optional hyperparameters."""
        if not HAS_SKLEARN:
            _logger.error('scikit-learn not installed.')
            return None, {}

        available = self.get_available_models(task)
        if model_name not in available:
            _logger.error('Model %s not available.', model_name)
            return None, {}

        model_class = available[model_name]
        params = hyperparams or {}

        # Suppress catboost verbose output
        if model_name == 'catboost' and 'verbose' not in params:
            params['verbose'] = 0

        model = model_class(**params)

        # Scale features
        scaler = StandardScaler()
        X_scaled = scaler.fit_transform(X)

        model.fit(X_scaled, y)

        # Evaluate with cross-validation
        if task == 'regression':
            cv_scores = cross_val_score(model, X_scaled, y, cv=min(5, len(y)),
                                        scoring='r2')
            y_pred = model.predict(X_scaled)
            metrics = {
                'r2': float(r2_score(y, y_pred)),
                'mae': float(mean_absolute_error(y, y_pred)),
                'rmse': float(np.sqrt(mean_squared_error(y, y_pred))),
                'cv_r2_mean': float(np.mean(cv_scores)),
                'cv_r2_std': float(np.std(cv_scores)),
            }
        else:
            cv_scores = cross_val_score(model, X_scaled, y, cv=min(5, len(y)),
                                        scoring='accuracy')
            y_pred = model.predict(X_scaled)
            metrics = {
                'accuracy': float(accuracy_score(y, y_pred)),
                'f1': float(f1_score(y, y_pred, average='weighted')),
                'precision': float(precision_score(y, y_pred, average='weighted')),
                'recall': float(recall_score(y, y_pred, average='weighted')),
                'cv_accuracy_mean': float(np.mean(cv_scores)),
            }

        _logger.info('Trained %s: %s', model_name, metrics)
        return {'model': model, 'scaler': scaler}, metrics

    @api.model
    def auto_train(self, X, y, task='regression'):
        """AutoML: train all available models and return the best."""
        if X is None or y is None or len(X) < 10:
            _logger.warning('Insufficient data for training.')
            return None, {}, ''

        available = self.get_available_models(task)
        if not available:
            _logger.error('No ML models available.')
            return None, {}, ''

        best_model = None
        best_metrics = {}
        best_name = ''
        best_score = -float('inf')

        for name in available:
            try:
                model_bundle, metrics = self.train_model(
                    X, y, model_name=name, task=task)
                score_key = 'cv_r2_mean' if task == 'regression' else 'cv_accuracy_mean'
                score = metrics.get(score_key, 0)
                if score > best_score:
                    best_score = score
                    best_model = model_bundle
                    best_metrics = metrics
                    best_name = name
            except Exception as e:
                _logger.warning('Failed to train %s: %s', name, e)

        _logger.info('Best model: %s with score %.4f', best_name, best_score)
        return best_model, best_metrics, best_name

    @api.model
    def serialize_model(self, model_bundle):
        """Serialize model to base64 string for storage."""
        if model_bundle is None:
            return ''
        return base64.b64encode(pickle.dumps(model_bundle)).decode('utf-8')

    @api.model
    def deserialize_model(self, serialized):
        """Deserialize model from base64 string."""
        if not serialized:
            return None
        return pickle.loads(base64.b64decode(serialized.encode('utf-8')))

    @api.model
    def run_training_pipeline(self, target='revenue_forecast'):
        """End-to-end training pipeline: extract data, build features, train."""
        _logger.info('Running training pipeline for: %s', target)

        pipeline = self.env['financial.ai.data.pipeline']
        registry = self.env['financial.ai.model.registry']

        if target == 'revenue_forecast':
            data = pipeline.extract_financial_data(categories=['revenue'])
        elif target == 'expense_forecast':
            data = pipeline.extract_financial_data(categories=['expense'])
        elif target == 'fraud_detection':
            data = pipeline.extract_financial_data()
        else:
            data = pipeline.extract_financial_data()

        try:
            import pandas as pd
            if not isinstance(data, pd.DataFrame) or data.empty:
                _logger.warning('No data for training target: %s', target)
                return False
        except ImportError:
            _logger.warning('pandas required for training.')
            return False

        task = 'classification' if target == 'fraud_detection' else 'regression'
        target_col = 'is_anomaly' if target == 'fraud_detection' else 'amount'

        X, y = pipeline.build_feature_matrix(data, target_col=target_col)
        if X is None or len(X) < 10:
            _logger.warning('Insufficient features for training.')
            return False

        model_bundle, metrics, model_name = self.auto_train(X, y, task=task)
        if model_bundle is None:
            return False

        serialized = self.serialize_model(model_bundle)
        registry.register_model(
            name=target,
            model_type=model_name,
            task=task,
            serialized_model=serialized,
            metrics=metrics,
        )
        _logger.info('Training pipeline complete for: %s', target)
        return True
