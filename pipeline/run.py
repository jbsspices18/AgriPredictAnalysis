"""
run.py — full AgriPredict pipeline orchestrator.
"""
import logging
import pandas as pd
import xgboost as xgb

from .loader import load_and_clean
from .aggregators import aggregate
from .target import prepare_dataset_full
from .correlation import process_dataset
from .split_data import split_features_target
from .hyperparameter_tuning import run_gridsearch_timeseries
from .cross_validation import time_series_cv_price
from .forecasting import generate_forecast
from .config import COMMODITY, HORIZON_MAP
from .features import get_windows_for_horizon

logger = logging.getLogger(__name__)

def run_pipeline(
    aggregation_level: str,
    filter_value: str,
    commodity: str = COMMODITY,
    cv_splits: int = 3,
    df_raw: pd.DataFrame = None,
    df_agg: pd.DataFrame = None,
    horizon_days: int = 14,
) -> dict:
    label = f"{aggregation_level}:{filter_value}"
    horizon_label = HORIZON_MAP[horizon_days]

    logger.info(f"\n[RUN]\nCommodity: {commodity}\nState: {filter_value if aggregation_level == 'State' else 'N/A'}\nDistrict: {filter_value if aggregation_level == 'District' else 'N/A'}\nHorizon: {horizon_days} days ({horizon_label})")

    if df_agg is None:
        if df_raw is None:
            df_raw = load_and_clean(commodity)
        else:
            df_raw = df_raw.copy()
        df_agg = aggregate(aggregation_level, df_raw, filter_value)
    else:
        df_agg = df_agg.copy()

    # Determine the minimum history needed based on the largest feature window
    windows = get_windows_for_horizon(horizon_label)
    min_required_history = max(windows) + horizon_days

    if len(df_agg) < min_required_history:
        logger.warning(f"Skipping {horizon_days}d: not enough data ({len(df_agg)} < {min_required_history})")
        return None

    df_featured, df_model = prepare_dataset_full(df_agg, horizon_days=horizon_days, horizon_label=horizon_label)

    df_cleaned = process_dataset(label, df_model)

    X, y = split_features_target(df_cleaned)
    feature_cols = list(X.columns)

    final_model, best_params = run_gridsearch_timeseries(
        label, X, y, splits=cv_splits
    )

    cv_metrics = time_series_cv_price(
        label, X, y, params=best_params, splits=cv_splits
    )

    logger.info(f"✅ Final model trained on {X.shape[0]} rows × {X.shape[1]} features")

    # Generate multi horizon forecast targeting the explicit horizon param
    forecast = generate_forecast(final_model, df_featured, feature_cols, horizon=horizon_days)

    return {
        "df_featured":  df_featured,
        "df_cleaned":   df_cleaned,
        "feature_cols": feature_cols,
        "best_params":  best_params,
        "cv_metrics":   cv_metrics,
        "final_model":  final_model,
        "forecast":     forecast,
    }
