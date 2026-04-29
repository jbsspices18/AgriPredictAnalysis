"""
run_14d_gridsearch.py — Specialized script for exhaustive 14D testing.
"""
import logging
from datetime import date
import pandas as pd

from pipeline import run_pipeline
from pipeline.loader import load_and_clean
from pipeline.aggregators import aggregate
from pipeline.config import TARGETS_BY_COMMODITY

TODAY = date.today().isoformat()
logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

def main():
    commodity = "Cummin Seed(Jeera)"
    targets = TARGETS_BY_COMMODITY[commodity]
    
    print("=" * 60)
    print(f"   AgriPredict — 14-Day EXHAUSTIVE GridSearch")
    print(f"   Targeting: {commodity}")
    print("=" * 60)

    df_raw = load_and_clean(commodity)
    results_list = []

    for aggregation_level, filter_value in targets:
        try:
            df_agg = aggregate(aggregation_level, df_raw.copy(), filter_value)
            
            # Use the newly optimized 3-fold high-speed tuner
            result = run_pipeline(
                aggregation_level, 
                filter_value, 
                commodity=commodity, 
                df_agg=df_agg, 
                horizon_days=14
            )

            if result:
                cv_metrics = result["cv_metrics"]
                avg_mae = sum(m[0] for m in cv_metrics) / len(cv_metrics)
                avg_rmse = sum(m[1] for m in cv_metrics) / len(cv_metrics)
                
                results_list.append({
                    "Target": f"{aggregation_level}:{filter_value}",
                    "MAE": round(avg_mae, 4),
                    "RMSE": round(avg_rmse, 4)
                })
        except Exception as e:
            logger.error(f"Failed for {aggregation_level}:{filter_value}: {e}")

    # Output simple summary table
    print("\n" + "=" * 60)
    print(f"   SUMMARY RESULTS (14-Day Exhaustive)")
    print("=" * 60)
    print(f"{'Target':<30} | {'MAE':<10} | {'RMSE':<10}")
    print("-" * 60)
    for res in results_list:
        print(f"{res['Target']:<30} | {res['MAE']:<10} | {res['RMSE']:<10}")
    print("=" * 60)

if __name__ == "__main__":
    main()
