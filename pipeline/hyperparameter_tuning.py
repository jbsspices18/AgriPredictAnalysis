import xgboost as xgb
import numpy as np
import logging
import pandas as pd
from sklearn.model_selection import TimeSeriesSplit, ParameterSampler
from sklearn.metrics import mean_absolute_error

logger = logging.getLogger(__name__)

# Base parameters requested by the user for a "Warm Start" region
BASE_PARAMS = {
    "n_estimators": 500,
    "learning_rate": 0.03,
    "max_depth": 4,
    "min_child_weight": 5,
    "subsample": 0.8,
    "colsample_bytree": 0.7,
    "gamma": 0,
    "reg_alpha": 0.01,
    "reg_lambda": 1,
}

def run_optimized_timeseries_training(name, X, y, splits=3):
    """
    Refactored training pipeline:
    - Manual CV loop to support XGBoost Early Stopping.
    - Reduced 3-fold TimeSeriesSplit for speed.
    - Focused search space.
    - Detects and logs high variance across folds.
    """
    logger.info(f"🚀 Optimized Tuning (TimeSeries) → {name}")

    # Focused, high-quality search space
    param_grid = {
        "n_estimators": [300, 500, 700],
        "learning_rate": [0.02, 0.03, 0.05],
        "max_depth": [3, 4, 5],
        "min_child_weight": [3, 5, 7],
        "subsample": [0.7, 0.85],
        "colsample_bytree": [0.7, 0.85],
        "gamma": [0, 0.1],
        "reg_alpha": [0, 0.1],
        "reg_lambda": [1, 5],
    }

    # Use 15 iterations (fast but Bayesian-adjacent if random seed is good)
    n_iter = 15
    sampler = ParameterSampler(param_grid, n_iter=n_iter, random_state=42)
    
    tscv = TimeSeriesSplit(n_splits=splits)
    
    best_mae = float("inf")
    best_params = None
    
    # Store all results for variance detection
    results = []

    for params in sampler:
        fold_maes = []
        
        # Manual CV loop
        for train_idx, val_idx in tscv.split(X):
            X_train, X_val = X.iloc[train_idx], X.iloc[val_idx]
            y_train, y_val = y.iloc[train_idx], y.iloc[val_idx]
            
            model = xgb.XGBRegressor(
                objective='reg:squarederror',
                random_state=42,
                tree_method='hist',
                early_stopping_rounds=50,  # Moved here
                **params
            )
            
            # Use eval_set in fit, but the stopping logic is now constructor-bound
            model.fit(
                X_train, y_train,
                eval_set=[(X_val, y_val)],
                verbose=False
            )
            
            preds = model.predict(X_val)
            mae = mean_absolute_error(y_val, preds)
            fold_maes.append(mae)
        
        avg_mae = np.mean(fold_maes)
        std_mae = np.std(fold_maes)
        
        results.append({
            "params": params,
            "avg_mae": avg_mae,
            "std_mae": std_mae,
            "fold_maes": fold_maes
        })
        
        if avg_mae < best_mae:
            best_mae = avg_mae
            best_params = params

    # ── Stability Check ──
    # Pick the best result's metrics
    best_result = next(r for r in results if r["params"] == best_params)
    logger.info(f"Fold-wise MAE: {[f'{m:.4f}' for m in best_result['fold_maes']]}")
    logger.info(f"Avg MAE: {best_result['avg_mae']:.4f} | Std: {best_result['std_mae']:.4f}")

    if best_result['std_mae'] > 0.15:
        logger.warning(f"⚠️ High variance detected across folds (std={best_result['std_mae']:.4f}). Model might be unstable in this regime.")

    logger.info(f"✅ Best Params: {best_params}")

    # Retrain final model on full data with best params
    # Note: Using best iteration count if we wanted, but for now full fit is standard
    final_model = xgb.XGBRegressor(
        objective='reg:squarederror',
        random_state=42,
        tree_method='hist',
        **best_params
    )
    final_model.fit(X, y)

    return final_model, best_params

# Maintain backwards compatibility for main run_pipeline calls
def run_gridsearch_timeseries(name, X, y, splits=3, params=None):
    return run_optimized_timeseries_training(name, X, y, splits=splits)
