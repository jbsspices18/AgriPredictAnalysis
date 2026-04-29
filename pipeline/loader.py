"""
loader.py — load raw data from MongoDB and apply data-quality cleaning.
"""
import pandas as pd
from .db import load_from_mongo
from .config import COMMODITY


def load_and_clean(commodity: str = COMMODITY) -> pd.DataFrame:
    """
    Load records for `commodity` from MongoDB and remove:
      - rows where Min > Modal or Modal > Max (price ordering violations)
      - rows with any negative price

    Returns a clean, sorted DataFrame.
    """
    df = load_from_mongo(commodity)
    df = df.sort_values("Date").reset_index(drop=True)

    # Remove price-ordering violations
    df = df[
        (df["Min Price"] <= df["Modal Price"]) &
        (df["Modal Price"] <= df["Max Price"])
    ]

    # Remove negative prices
    df = df[
        ~(df[["Min Price", "Modal Price", "Max Price"]] < 0).any(axis=1)
    ]

    return df.reset_index(drop=True)

