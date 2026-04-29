"""
forecasting.py — generate price forecasts for dynamic horizons.
"""
import numpy as np
import pandas as pd
from .config import FORECAST_HORIZON

def generate_forecast(
    model,
    df_featured: pd.DataFrame,
    feature_cols: list,
    horizon: int = FORECAST_HORIZON,
) -> pd.DataFrame:
    """
    Generate `horizon`-day-ahead price forecasts.
    """
    # The last `horizon` rows: NaN target but fully valid features
    forecast_rows = df_featured.tail(horizon).copy()

    # Apply the exact same feature column set as training
    X_forecast = forecast_rows[feature_cols]

    predicted_log   = model.predict(X_forecast)
    predicted_price = np.exp(predicted_log)

    forecast_df = pd.DataFrame({
        "source_date":     forecast_rows["Date"].values,
        "forecast_date":   forecast_rows["Date"].values + pd.Timedelta(days=horizon),
        "predicted_price": np.round(predicted_price, 2),
    }).reset_index(drop=True)

    return forecast_df
