"""
aggregators.py — district / state / national aggregation logic.
"""
import pandas as pd

_AGG = {
    "Modal Price":       "mean",
    "Arrival Quantity":  "sum",
    "Min Price":         "mean",
    "Max Price":         "mean",
}


def aggregate_india(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate all records by Date → national-level time series."""
    return (
        df.groupby("Date")
          .agg(_AGG)
          .reset_index()
          .sort_values("Date")
          .reset_index(drop=True)
    )


def aggregate_state(df: pd.DataFrame, state_name: str) -> pd.DataFrame:
    """Filter to a single state, then aggregate by Date."""
    state_df = df[df["State"] == state_name]
    if state_df.empty:
        raise ValueError(f"No data found for state: '{state_name}'")
    return (
        state_df.groupby("Date")
                .agg(_AGG)
                .reset_index()
                .sort_values("Date")
                .reset_index(drop=True)
    )


def aggregate_district(df: pd.DataFrame, district_name: str) -> pd.DataFrame:
    """Filter to a single district, then aggregate by Date."""
    district_df = df[df["District"] == district_name]
    if district_df.empty:
        raise ValueError(f"No data found for district: '{district_name}'")
    return (
        district_df.groupby("Date")
                   .agg(_AGG)
                   .reset_index()
                   .sort_values("Date")
                   .reset_index(drop=True)
    )


def aggregate(
    aggregation_level: str,
    df: pd.DataFrame,
    filter_value: str = "India",
) -> pd.DataFrame:
    """
    Dispatcher — routes to the correct aggregation function.

    Parameters
    ----------
    aggregation_level : "India" | "State" | "District"
    df                : clean source DataFrame (from loader.load_and_clean)
    filter_value      : "India" for national, or a state/district name

    Returns
    -------
    Aggregated time-series DataFrame (Date + 4 price/quantity columns).
    """
    level = aggregation_level.strip().title()

    if level == "India":
        return aggregate_india(df)
    elif level == "State":
        return aggregate_state(df, state_name=filter_value)
    elif level == "District":
        return aggregate_district(df, district_name=filter_value)
    else:
        raise ValueError(
            f"Invalid aggregation_level '{aggregation_level}'. "
            "Choose from: India, State, District."
        )
