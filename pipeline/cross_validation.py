from sklearn.model_selection import TimeSeriesSplit
import xgboost as xgb
import numpy as np
from .metrics import regression_metrics_price

# Default XGBoost params used when none are supplied
_DEFAULT_PARAMS = {
    "objective":    "reg:squarederror",
    "random_state": 42,
}

def time_series_cv_price(name, X, y, params=None, splits=5):
    """
    Run time-series cross-validation with XGBoost.

    Parameters
    ----------
    name   : label for logging
    X, y   : features and target (already split_features_target'd)
    params : XGBRegressor kwargs; uses _DEFAULT_PARAMS if None
    splits : number of TimeSeriesSplit folds

    Returns
    -------
    List of (mae, rmse) tuples — one per fold.
    """
    print(f"\n🔥 Price Model CV → {name}")

    if params is None:
        params = _DEFAULT_PARAMS

    tscv = TimeSeriesSplit(n_splits=splits)
    fold_metrics = []

    for fold, (train_idx, test_idx) in enumerate(tscv.split(X)):

        X_train, X_test = X.iloc[train_idx], X.iloc[test_idx]
        y_train, y_test = y.iloc[train_idx], y.iloc[test_idx]

        model = xgb.XGBRegressor(**params)
        model.fit(X_train, y_train)

        y_pred = model.predict(X_test)
        mae, rmse = regression_metrics_price(y_test, y_pred)

        print(f"\nFold {fold + 1}")
        print("MAE :", round(mae, 4))
        print("RMSE:", round(rmse, 4))

        fold_metrics.append((mae, rmse))

    avg_mae  = round(float(np.mean([m[0] for m in fold_metrics])), 4)
    avg_rmse = round(float(np.mean([m[1] for m in fold_metrics])), 4)
    print(f"\nAvg MAE : {avg_mae}  |  Avg RMSE : {avg_rmse}")

    return fold_metrics
