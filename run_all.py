"""
run_all.py — batch training script for all aggregation levels.
"""
import logging
from datetime import date
from pipeline import run_pipeline
from pipeline.db import save_model_params
from pipeline.loader import load_and_clean
from pipeline.aggregators import aggregate
from pipeline.config import TARGETS_BY_COMMODITY, HORIZON_MAP

TODAY = date.today().isoformat()   # e.g. "2026-02-19"
logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

def train_and_save(aggregation_level: str, filter_value: str, commodity: str, time_interval: int, df_agg=None) -> None:
    sep = "=" * 60
    label = f"{aggregation_level} / {filter_value}"
    horizon_label = HORIZON_MAP[time_interval]
    
    print(f"\n{sep}")
    print(f"  Training → {label} | {time_interval}d ({horizon_label})  [{commodity}]")
    print(sep)

    result = run_pipeline(
        aggregation_level, filter_value, commodity=commodity, 
        df_agg=df_agg, horizon_days=time_interval
    )

    if result is None:
        logger.warning(f"No result generated for {label} at {time_interval}d.")
        return

    df_featured = result["df_featured"]
    df_cleaned  = result["df_cleaned"]
    best_params = result["best_params"]
    cv_metrics  = result["cv_metrics"]

    # Compute average metrics
    if cv_metrics:
        avg_mae = sum(m[0] for m in cv_metrics) / len(cv_metrics)
        avg_rmse = sum(m[1] for m in cv_metrics) / len(cv_metrics)
        metrics = {"mae": float(avg_mae), "rmse": float(avg_rmse)}
    else:
        metrics = {}

    start_date = str(df_cleaned["Date"].min().date())
    last_date  = str(df_featured["Date"].max().date())

    save_model_params(
        aggregation_level = aggregation_level,
        filter_value      = filter_value,
        commodity         = commodity,
        time_interval     = time_interval,
        horizon_label     = horizon_label,
        params            = best_params,
        feature_columns   = result["feature_cols"],
        metrics           = metrics,
        trained_on        = TODAY,
        start_date        = start_date,
        last_date         = last_date,
    )

    print(f"\n  ✅ {label} | {time_interval}d done | dates: {start_date} → {last_date}")


def main():
    print("=" * 60)
    print("   AgriPredict — Batch Training & Param Storage")
    print("=" * 60)

    print("\nAvailable commodities:")
    keys = list(TARGETS_BY_COMMODITY.keys())
    for i, c in enumerate(keys, 1):
        print(f"  {i}. {c}")

    commodity = input("\nCommodity name (or number): ").strip()

    if commodity.isdigit() and 1 <= int(commodity) <= len(keys):
        commodity = keys[int(commodity) - 1]

    if commodity not in TARGETS_BY_COMMODITY:
        print(f"Unknown commodity '{commodity}'. Exiting.")
        return

    targets = TARGETS_BY_COMMODITY[commodity]

    print(f"\n  Commodity : {commodity}")
    print(f"  Targets   : {len(targets)}")
    print(f"  Date      : {TODAY}")
    print("=" * 60)

    print(f"\n  Fetching data for '{commodity}' from MongoDB...")
    df_raw = load_and_clean(commodity)

    failed = []
    total_runs = len(targets) * 4  # 4 horizons

    for aggregation_level, filter_value in targets:
        # Pre-aggregate base
        try:
            df_agg = aggregate(aggregation_level, df_raw.copy(), filter_value)
        except Exception as exc:
            logger.error(f"Failed to aggregate {aggregation_level}/{filter_value}: {exc}")
            for t in [14, 30, 90, 180]:
                failed.append((aggregation_level, filter_value, t, str(exc)))
            continue

        for time_interval in [14, 30, 90, 180]:
            try:
                train_and_save(aggregation_level, filter_value, commodity, time_interval=time_interval, df_agg=df_agg)
            except Exception as exc:
                logger.error(f"Failed for horizon {time_interval}d [{aggregation_level}/{filter_value}]: {exc}")
                failed.append((aggregation_level, filter_value, time_interval, str(exc)))
                continue

    # ── Summary ───────────────────────────────────────────────────────────────
    print("\n" + "=" * 60)
    print(f"  Batch complete — {total_runs - len(failed)}/{total_runs} succeeded")
    if failed:
        print("\n  Failed runs:")
        for lvl, flt, t_int, err in failed:
            print(f"    [{lvl}/{flt} | {t_int}d] {err}")
    print("=" * 60)


if __name__ == "__main__":
    main()
