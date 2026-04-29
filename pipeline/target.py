"""
target.py — target variable creation and full dataset preparation.
"""
import numpy as np
import pandas as pd
from .config import FORECAST_HORIZON, PRICE_COL
from .features import build_features_by_horizon


def add_target_price(
    df: pd.DataFrame,
    horizon: int = FORECAST_HORIZON,
    price_col: str = PRICE_COL,
) -> pd.DataFrame:
    """
    Add a log-price target column shifted `horizon` days into the future.
    """
    df = df.copy()
    df["target"] = np.log(df[price_col].shift(-horizon))
    df["target"] = df["target"].replace([np.inf, -np.inf], np.nan)
    return df


def prepare_dataset_full(df: pd.DataFrame, horizon_days: int = FORECAST_HORIZON, horizon_label: str = "14d"):
    """
    Same as prepare_dataset but returns TWO DataFrames:

    df_featured : features + target, BEFORE dropna.
                  The last FORECAST_HORIZON rows have NaN targets but fully
                  valid feature values — used for generating forecasts.

    df_model    : features + target, AFTER dropna.
                  Safe for training / cross-validation.
    """
    df_featured = build_features_by_horizon(df, horizon=horizon_label)
    df_featured = add_target_price(df_featured, horizon=horizon_days)

    assert df_featured.index.is_monotonic_increasing, "Data must be sorted by time"

    df_model = df_featured.dropna().reset_index(drop=True)

    assert len(df_model) > 0, f"No data left after applying horizon {horizon_days}"

    return df_featured, df_model
