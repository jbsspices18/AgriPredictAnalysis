"""
db.py — MongoDB connection and data loading for the AgriPredict pipeline.
"""
import os
from datetime import date, datetime
import pandas as pd
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv()

# ── Connection ─────────────────────────────────────────────────────────────────
MONGO_URI   = os.getenv("MONGO_URI", "mongodb://admin:admin123@3.104.76.147:27017/?authSource=admin")
DB_NAME     = os.getenv("DB_NAME", "AgriPredict")

# ── Collections ────────────────────────────────────────────────────────────────
PRICES_COLLECTION = "CommodityPrices"
PARAMS_COLLECTION = "ModelParams2"

# ── MongoDB field → DataFrame column ──────────────────────────────────────────
_FIELD_MAP = {
    "state_name":    "State",
    "district_name": "District",
    "market_name":   "Market",
    "arrivals":      "Arrival Quantity",
    "min_price":     "Min Price",
    "modal_price":   "Modal Price",
    "max_price":     "Max Price",
    "reported_date": "Date",
}


def get_client() -> MongoClient:
    """Return a MongoClient using the configured URI."""
    return MongoClient(MONGO_URI)


def load_from_mongo(commodity: str = "Cummin Seed(Jeera)") -> pd.DataFrame:
    """
    Fetch all records for `commodity` from AgriPredict.CommodityPrices and
    return them as a DataFrame with the column names the pipeline expects.

    Parameters
    ----------
    commodity : str  (default "Cummin Seed(Jeera)")

    Returns
    -------
    pd.DataFrame with columns:
        State, District, Market, Arrival Quantity,
        Min Price, Modal Price, Max Price, Date
    """
    client = get_client()
    try:
        collection = client[DB_NAME][PRICES_COLLECTION]

        # Only pull the fields we need; exclude _id and commodity-level fields
        projection = {field: 1 for field in _FIELD_MAP} | {"_id": 0}
        
        # Use a cursor with no timeout and a specific batch size to handle large collections
        cursor = collection.find(
            {"commodity": commodity}, 
            projection,
            no_cursor_timeout=True,
            batch_size=10000
        )

        records = list(cursor)
        cursor.close()
        if not records:
            raise ValueError(
                f"No records found in {DB_NAME}.{PRICES_COLLECTION} "
                f"for commodity='{commodity}'"
            )

        df = pd.DataFrame(records).rename(columns=_FIELD_MAP)

        # ── Fill missing columns with sensible defaults ───────────────────────
        _NUMERIC_COLS = ["Arrival Quantity", "Min Price", "Modal Price", "Max Price"]
        _TEXT_COLS    = ["State", "District", "Market"]

        for col in _NUMERIC_COLS:
            if col not in df.columns:
                df[col] = 0
        for col in _TEXT_COLS:
            if col not in df.columns:
                df[col] = ""
        if "Date" not in df.columns:
            raise ValueError(
                f"No 'reported_date' / 'Date' field found for commodity='{commodity}'"
            )

        # Ensure correct dtypes
        df["Date"] = pd.to_datetime(df["Date"])
        for col in _NUMERIC_COLS:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)

        print(f"  Loaded {len(df):,} rows for '{commodity}' from MongoDB")
        return df

    finally:
        client.close()


def save_model_params(
    aggregation_level: str,
    filter_value: str,
    commodity: str,
    time_interval: int,
    horizon_label: str,
    params: dict,
    feature_columns: list,
    metrics: dict,
    trained_on: str,
    start_date: str,
    last_date: str,
) -> None:
    """
    Upsert a model-params document into AgriPredict.ModelParams.
    """
    def _to_datetime(val) -> datetime:
        """Convert str / date / datetime → datetime (midnight UTC)."""
        if isinstance(val, datetime):
            return val
        if isinstance(val, date):
            return datetime(val.year, val.month, val.day)
        # assume ISO string "YYYY-MM-DD"
        return datetime.strptime(str(val), "%Y-%m-%d")

    trained_on_dt = _to_datetime(trained_on)

    client = get_client()
    try:
        collection = client[DB_NAME][PARAMS_COLLECTION]

        # ── Idempotency check ─────────────────────────────────────────────────
        today_start = datetime(trained_on_dt.year, trained_on_dt.month, trained_on_dt.day)
        today_end   = datetime(trained_on_dt.year, trained_on_dt.month, trained_on_dt.day, 23, 59, 59)

        existing = collection.find_one({
            "aggregation_level": aggregation_level,
            "filter_value":      filter_value,
            "commodity":         commodity,
            "time_interval":     time_interval,
            "trained_on":        {"$gte": today_start, "$lte": today_end},
        })

        if existing:
            print(
                f"  [{aggregation_level} / {filter_value} | {time_interval}d] already trained today — skipping."
            )
            return

        # ── Upsert ────────────────────────────────────────────────────────────
        doc = {
            "aggregation_level": aggregation_level,
            "filter_value":      filter_value,
            "commodity":         commodity,
            "time_interval":     time_interval,
            "horizon_label":     horizon_label,
            "params":            params,
            "feature_columns":   feature_columns,
            "metrics":           metrics,
            "trained_on":        trained_on_dt,
            "start_date":        _to_datetime(start_date),
            "last_date":         _to_datetime(last_date),
        }

        result = collection.update_one(
            filter={
                "aggregation_level": aggregation_level,
                "filter_value":      filter_value,
                "commodity":         commodity,
                "time_interval":     time_interval,
                "trained_on":        trained_on_dt,
            },
            update={"$set": doc},
            upsert=True,
        )

        op = "upserted" if result.upserted_id else "updated"
        print(f"  [{aggregation_level} / {filter_value} | {time_interval}d] params {op} in {DB_NAME}.{PARAMS_COLLECTION}")

    finally:
        client.close()

