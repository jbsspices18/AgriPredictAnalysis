"""
run_all_parallel.py — multithreaded batch training script.

Works exactly like run_all.py, but uses a ThreadPoolExecutor to train and store
multiple horizons and targets concurrently.
"""
import os
import logging
from datetime import date
from concurrent.futures import ThreadPoolExecutor, as_completed

from pipeline import run_pipeline
from pipeline.db import save_model_params
from pipeline.loader import load_and_clean
from pipeline.aggregators import aggregate
from pipeline.config import TARGETS_BY_COMMODITY, HORIZON_MAP

TODAY = date.today().isoformat()
logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

def train_and_save(aggregation_level: str, filter_value: str, commodity: str, time_interval: int, df_agg=None):
    label = f"{aggregation_level} / {filter_value}"
    horizon_label = HORIZON_MAP[time_interval]
    
    logger.info(f"Starting → {label} | {time_interval}d ({horizon_label})")

    result = run_pipeline(
        aggregation_level, filter_value, commodity=commodity, 
        df_agg=df_agg, horizon_days=time_interval
    )

    if result is None:
        logger.warning(f"No result generated for {label} at {time_interval}d.")
        return False

    df_featured = result["df_featured"]
    df_cleaned  = result["df_cleaned"]
    best_params = result["best_params"]
    cv_metrics  = result["cv_metrics"]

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

    logger.info(f"✅ {label} | {time_interval}d done | dates: {start_date} → {last_date}")
    return {
        "aggregation_level": aggregation_level,
        "filter_value": filter_value,
        "time_interval": time_interval,
        "horizon_label": horizon_label,
        "mae": metrics.get("mae", None),
        "rmse": metrics.get("rmse", None)
    }


def process_target_base(aggregation_level: str, filter_value: str, commodity: str, df_raw):
    """Synchronously aggregate the raw data for a specific target location."""
    try:
        df_agg = aggregate(aggregation_level, df_raw.copy(), filter_value)
    except Exception as exc:
        logger.error(f"Failed to aggregate {aggregation_level}/{filter_value}: {exc}")
        raise exc
    return df_agg


def process_commodity(commodity: str, TODAY: str):
    if commodity not in TARGETS_BY_COMMODITY:
        logger.error(f"Unknown commodity '{commodity}'. Skipping.")
        return

    targets = TARGETS_BY_COMMODITY[commodity]
    total_runs = len(targets) * 4  # 4 horizons

    print(f"\n" + "-" * 40)
    print(f"  📦 Processing: {commodity}")
    print(f"  Targets   : {len(targets)}")
    print(f"  Total Runs: {total_runs}")
    print("-" * 40)

    try:
        df_raw = load_and_clean(commodity)
    except Exception as e:
        logger.error(f"Failed to load data for {commodity}: {e}")
        return

    failed = []
    all_metrics = []
    success_count = 0
    max_workers = min(os.cpu_count() or 4, 8)

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_to_task = {}

        for aggregation_level, filter_value in targets:
            try:
                df_agg = process_target_base(aggregation_level, filter_value, commodity, df_raw)
                for time_interval in [14, 30, 90, 180]:
                    future = executor.submit(
                        train_and_save, 
                        aggregation_level, 
                        filter_value, 
                        commodity, 
                        time_interval, 
                        df_agg
                    )
                    future_to_task[future] = (aggregation_level, filter_value, time_interval)
            except Exception as exc:
                for t in [14, 30, 90, 180]:
                    failed.append((aggregation_level, filter_value, t, str(exc)))

        for future in as_completed(future_to_task):
            lvl, flt, t_int = future_to_task[future]
            try:
                res = future.result()
                if res:
                    success_count += 1
                    if isinstance(res, dict):
                        all_metrics.append(res)
            except Exception as exc:
                logger.error(f"Failed for horizon {t_int}d [{lvl}/{flt}]: {exc}")
                failed.append((lvl, flt, t_int, str(exc)))

    import json
    if all_metrics:
        safe_commodity = commodity.replace(" ", "_").replace("/", "_").replace("(", "").replace(")", "")
        out_file = f"metrics_{safe_commodity}_{TODAY}.json"
        with open(out_file, "w") as f:
            json.dump(all_metrics, f, indent=4)
        print(f"  💾 Exported metrics to {out_file}")

    print(f"  ✅ {commodity} Complete: {success_count}/{total_runs} succeeded")
    if failed:
        print(f"  ❌ {len(failed)} runs failed.")

def main():
    print("=" * 60)
    print("   AgriPredict — Parallel Batch Training (All Crops)")
    print("=" * 60)

    keys = list(TARGETS_BY_COMMODITY.keys())
    print("\nAvailable commodities:")
    for i, c in enumerate(keys, 1):
        print(f"  {i}. {c}")
    print(f"  {len(keys) + 1}. ALL CROPS")

    choice = input("\nSelect commodity (name or number) or type 'all': ").strip()

    if choice.lower() == 'all' or choice == str(len(keys) + 1):
        to_process = keys
    elif choice.isdigit() and 1 <= int(choice) <= len(keys):
        to_process = [keys[int(choice) - 1]]
    elif choice in keys:
        to_process = [choice]
    else:
        # Check case-insensitive as a fallback
        matched = [k for k in keys if k.lower() == choice.lower()]
        if matched:
            to_process = [matched[0]]
        else:
            print("Invalid selection. Exiting.")
            return

    print(f"\n🚀 Starting batch run for {len(to_process)} commodities...")
    
    for commodity in to_process:
        process_commodity(commodity, TODAY)

    print("\n" + "=" * 60)
    print("   GLOBAL BATCH RUN COMPLETE")
    print("=" * 60)


if __name__ == "__main__":
    main()
