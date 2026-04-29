"""
main.py — entry point for the AgriPredict pipeline.

Run:
    python main.py

Three prompts:
  1. Commodity        — e.g. Cummin Seed(Jeera)
  2. Aggregation Level — India | State | District
  3. Filter            — India | <State Name> | <District Name>

Full pipeline:
  load (from MongoDB, filtered by commodity)
       → aggregate → features → target → correlation filter
       → hyperparameter tuning → cross-validation → final model → 14-day forecast

⚠️  GridSearch covers 729 combinations × 5 folds. Expect several minutes.
"""
import numpy as np
from pipeline import run_pipeline


def main():
    print("=" * 56)
    print("          AgriPredict Data Pipeline")
    print("=" * 56)

    commodity = input(
        "\nCommodity        (e.g. Cummin Seed(Jeera)): "
    ).strip()

    aggregation_level = input(
        "Aggregation Level (India / State / District): "
    ).strip()

    filter_value = input(
        "Filter           (India / <State Name> / <District Name>): "
    ).strip()

    print(
        f"\nRunning pipeline → commodity='{commodity}'"
        f", level='{aggregation_level}', filter='{filter_value}' ...\n"
    )

    result = run_pipeline(aggregation_level, filter_value, commodity=commodity)

    df_featured  = result["df_featured"]
    df_cleaned   = result["df_cleaned"]
    feature_cols = result["feature_cols"]
    best_params  = result["best_params"]
    cv_metrics   = result["cv_metrics"]
    forecast     = result["forecast"]

    # ── Summary ───────────────────────────────────────────────────────────────
    print("\n" + "=" * 56)
    print("  Pipeline complete ✅")
    print("=" * 56)

    print(f"\n  Commodity : {commodity}")
    print(f"\n  {'Stage':<32} {'Shape':>10}")
    print(f"  {'-'*42}")
    print(f"  {'Featured df (before filter)':<32} {str(df_featured.shape):>10}")
    print(f"  {'Cleaned df  (after filter)':<32}  {str(df_cleaned.shape):>10}")
    print(f"  {'Features used in model':<32} {len(feature_cols):>10}")

    # ── Best params ───────────────────────────────────────────────────────────
    print("\n  Best Hyperparameters:")
    for k, v in best_params.items():
        print(f"    {k:<22} : {v}")

    # ── CV metrics ────────────────────────────────────────────────────────────
    maes  = [m[0] for m in cv_metrics]
    rmses = [m[1] for m in cv_metrics]
    print(f"\n  Cross-Validation Summary ({len(cv_metrics)} folds):")
    print(f"    Avg MAE  (log-price) : {round(float(np.mean(maes)),  4)}")
    print(f"    Avg RMSE (log-price) : {round(float(np.mean(rmses)), 4)}")

    # ── 14-day forecast ───────────────────────────────────────────────────────
    print(f"\n  14-Day Price Forecast (₹):")
    print(f"  {'#':<4} {'Forecast Date':<18} {'Predicted Price (₹)':>20}")
    print(f"  {'-'*44}")
    for i, row in forecast.iterrows():
        print(f"  {i+1:<4} {str(row['forecast_date'].date()):<18} {row['predicted_price']:>20.2f}")


if __name__ == "__main__":
    main()
