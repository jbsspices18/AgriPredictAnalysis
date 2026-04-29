"""
forecast.py — fast 14-day price forecasting using pre-trained parameters.

Skips hyperparameter tuning and cross-validation entirely.
Instead:
  1. Looks up best_params from AgriPredict.ModelParams for the given
     (commodity, aggregation_level, filter_value)
  2. Runs the full data pipeline (load → aggregate → features → target)
  3. Trains a single XGBoost model using the saved params
  4. Generates and prints the 14-day price forecast

Usage:
    python forecast.py

Same three inputs as main.py:
  - Commodity        e.g. Cummin Seed(Jeera)
  - Aggregation Level India | State | District
  - Filter           India | <State Name> | <District Name>

⚠️  Requires that run_all.py (or main.py) has been run first to populate ModelParams.
"""
import xgboost as xgb

from pipeline.loader import load_and_clean
from pipeline.aggregators import aggregate
from pipeline.target import prepare_dataset_full
from pipeline.correlation import process_dataset
from pipeline.split_data import split_features_target
from pipeline.forecasting import generate_forecast
from pipeline.db import get_client, DB_NAME, PARAMS_COLLECTION


def fetch_params(aggregation_level: str, filter_value: str, commodity: str) -> dict:
    """
    Retrieve saved hyperparameters from AgriPredict.ModelParams.
    Raises RuntimeError if no entry is found for the given key.
    """
    client = get_client()
    try:
        doc = client[DB_NAME][PARAMS_COLLECTION].find_one(
            {
                "aggregation_level": aggregation_level,
                "filter_value":      filter_value,
                "commodity":         commodity,
            },
            sort=[("trained_on", -1)],   # most recent first
        )
    finally:
        client.close()

    if doc is None:
        raise RuntimeError(
            f"No saved params found for "
            f"aggregation_level='{aggregation_level}', "
            f"filter_value='{filter_value}', "
            f"commodity='{commodity}'.\n"
            f"Run run_all.py or main.py first to train and store params."
        )

    return doc["params"]


def forecast_only(
    commodity: str,
    aggregation_level: str,
    filter_value: str,
) -> None:
    label = f"{aggregation_level}:{filter_value}"

    # ── Step 1: Fetch saved params ─────────────────────────────────────────────
    print(f"\nFetching saved params for [{label}] / '{commodity}' ...")
    params = fetch_params(aggregation_level, filter_value, commodity)
    print("  Params loaded:", params)

    # ── Step 2: Data pipeline (no tuning / CV) ────────────────────────────────
    print("\nRunning data pipeline ...")
    df_raw      = load_and_clean(commodity)
    df_agg      = aggregate(aggregation_level, df_raw, filter_value)
    df_featured, df_model = prepare_dataset_full(df_agg)
    df_cleaned  = process_dataset(label, df_model)
    X, y        = split_features_target(df_cleaned)
    feature_cols = list(X.columns)

    # ── Step 3: Train model with saved params ─────────────────────────────────
    print(f"\nTraining model on {X.shape[0]} rows × {X.shape[1]} features ...")
    model = xgb.XGBRegressor(**params)
    model.fit(X, y)
    print("  Model trained ✅")

    # ── Step 4: Generate 14-day forecast ──────────────────────────────────────
    forecast = generate_forecast(model, df_featured, feature_cols)

    # ── Output ────────────────────────────────────────────────────────────────
    print("\n" + "=" * 48)
    print(f"  14-Day Price Forecast — {filter_value} ({commodity})")
    print("=" * 48)
    print(f"  {'#':<4} {'Forecast Date':<18} {'Predicted Price (₹)':>20}")
    print(f"  {'-'*44}")
    for i, row in forecast.iterrows():
        print(f"  {i+1:<4} {str(row['forecast_date'].date()):<18} {row['predicted_price']:>20.2f}")


def main():
    print("=" * 48)
    print("   AgriPredict — Quick Forecast")
    print("=" * 48)

    commodity = input(
        "\nCommodity        (e.g. Cummin Seed(Jeera)): "
    ).strip()

    aggregation_level = input(
        "Aggregation Level (India / State / District): "
    ).strip()

    filter_value = input(
        "Filter           (India / <State Name> / <District Name>): "
    ).strip()

    try:
        forecast_only(commodity, aggregation_level, filter_value)
    except RuntimeError as e:
        print(f"\n❌ Error: {e}")


if __name__ == "__main__":
    main()
