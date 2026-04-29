"""
features.py — all feature-engineering functions for the AgriPredict pipeline.
"""
import numpy as np
import pandas as pd
import logging
import xgboost as xgb
from .config import PRICE_COL

logger = logging.getLogger(__name__)

# ── Multi-Scale Configuration ───────────────────────────────────────────────

BASE_WINDOWS = [7, 14, 30]

HORIZON_EXTRA_WINDOWS = {
    "14d": [3],
    "1m":  [],
    "3m":  [60],
    "6m":  [60, 90]
}

def get_windows_for_horizon(horizon_label: str) -> list:
    extras = HORIZON_EXTRA_WINDOWS.get(horizon_label, [])
    return sorted(list(set(BASE_WINDOWS + extras)))

# ── Price features ────────────────────────────────────────────────────────────

def add_lag_features(df: pd.DataFrame, col: str, horizon_label: str) -> pd.DataFrame:
    # All windows get standard lags, 14d gets an extra sharp one
    lags = [1, 2, 3, 7, 14, 30]
    if horizon_label == "6m":
        lags += [60, 90]
    
    for lag in sorted(list(set(lags))):
        df[f"{col}_lag_{lag}"] = df[col].shift(lag)
    return df

def add_ma_features(df: pd.DataFrame, col: str, windows: list) -> pd.DataFrame:
    for w in windows:
        df[f"{col}_ma_{w}"] = df[col].shift(1).rolling(w).mean()
    return df

def add_ema_features(df: pd.DataFrame, col: str, windows: list) -> pd.DataFrame:
    for w in windows:
        df[f"{col}_ema_{w}"] = df[col].shift(1).ewm(span=w, adjust=False).mean()
    return df

def add_volatility_features(df: pd.DataFrame, col: str, windows: list) -> pd.DataFrame:
    for w in windows:
        df[f"{col}_volatility_{w}"] = df[col].shift(1).rolling(w).std()
    return df

def add_momentum_features(df: pd.DataFrame, col: str, windows: list) -> pd.DataFrame:
    for w in windows:
        df[f"{col}_momentum_{w}"] = df[col].shift(1) - df[col].shift(w + 1)
        df[f"{col}_roc_{w}"]      = df[col].shift(1).pct_change(w)
    return df

def add_mean_reversion_features(df: pd.DataFrame, col: str, windows: list) -> pd.DataFrame:
    for w in windows:
        ma_col = f"{col}_ma_{w}"
        if ma_col in df.columns:
            df[f"{col}_dist_ma_{w}"]  = df[col].shift(1) - df[ma_col]
            df[f"{col}_ratio_ma_{w}"] = df[col].shift(1) / (df[ma_col] + 1e-8)
    return df

def add_trend_divergence(df: pd.DataFrame, col: str) -> pd.DataFrame:
    """Explicitly requested trend signal divergence features."""
    # MA Diffs
    if f"{col}_ma_7" in df.columns and f"{col}_ma_30" in df.columns:
        df[f"{col}_ma_diff_7_30"] = df[f"{col}_ma_7"] - df[f"{col}_ma_30"]
    if f"{col}_ma_14" in df.columns and f"{col}_ma_30" in df.columns:
        df[f"{col}_ma_diff_14_30"] = df[f"{col}_ma_14"] - df[f"{col}_ma_30"]
    
    # EMA Diffs
    if f"{col}_ema_14" in df.columns and f"{col}_ema_30" in df.columns:
        df[f"{col}_ema_diff_14_30"] = df[f"{col}_ema_14"] - df[f"{col}_ema_30"]
    
    return df

def add_range_feature(df: pd.DataFrame) -> pd.DataFrame:
    # Use lagged range to avoid internal day leakage
    df["price_range_lag1"] = (df["Max Price"] - df["Min Price"]).shift(1)
    return df

# ── Arrival features ─────────────────────────────────────────────────────────

def add_arrival_features(df: pd.DataFrame, windows: list) -> pd.DataFrame:
    col = "Arrival Quantity"
    for lag in [1, 2, 3, 7]:
        df[f"arrival_lag_{lag}"] = df[col].shift(lag)

    for w in windows:
        df[f"arrival_ma_{w}"] = df[col].shift(1).rolling(w).mean()
        df[f"arrival_momentum_{w}"] = df[col].shift(1) - df[col].shift(w + 1)
        
        ma_col = f"arrival_ma_{w}"
        if ma_col in df.columns:
            df[f"arrival_shock_{w}"] = df[col].shift(1) / (df[ma_col] + 1e-8)
    return df

# ── Calendar & Time features ────────────────────────────────────────────────

def add_time_features(df: pd.DataFrame) -> pd.DataFrame:
    df["month"]       = df["Date"].dt.month
    df["day_of_week"] = df["Date"].dt.dayofweek
    df["month_sin"]   = np.sin(2 * np.pi * df["month"] / 12)
    df["month_cos"]   = np.cos(2 * np.pi * df["month"] / 12)
    df["time_idx"]    = np.arange(len(df))
    return df

# ── Interaction features ──────────────────────────────────────────────────────

def add_interaction_features(df: pd.DataFrame, windows: list) -> pd.DataFrame:
    price = "Modal Price"
    arrival = "Arrival Quantity"
    
    df["price_to_arrival_lag1"] = df[price].shift(1) / (df[arrival].shift(1) + 1e-8)
    
    for w in windows:
        ma_col = f"arrival_ma_{w}"
        if ma_col in df.columns:
            df[f"price_to_arrival_ma_{w}"] = df[price].shift(1) / (df[ma_col] + 1e-8)
    return df

# ── Feature Selection ─────────────────────────────────────────────────────────

PROTECTED_PATTERNS = [
    "ma_30",
    "ema_30",
    "arrival_ma_30",
    "ma_diff_",
]

def is_protected(col: str) -> bool:
    """Check if a column matches any critical signal patterns."""
    return any(p in col for p in PROTECTED_PATTERNS)

def select_features(df: pd.DataFrame, target_col: str, name: str = "Model", min_features: int = 20) -> pd.DataFrame:
    """
    Intelligent Signal Preservation Selection:
    1. Relaxed Correlation Filter (> 0.97) - spares high-signal overlaps.
    2. Model-based Importance selection (Top 40) - keeps more trend context.
    3. Explicit protection for long-term trend features (MA30, etc).
    """
    protected = [target_col, 'time_idx', 'Date']
    initial_cols = [c for c in df.columns if c not in protected]
    
    df_numeric = df.select_dtypes(include=[np.number])
    
    # --- Stage 1: Redundancy (Relaxed Correlation) ---
    # Correlation threshold bumped to 0.97 to preserve multi-scale overlaps
    corr_matrix = df_numeric.drop(columns=[target_col], errors='ignore').corr().abs()
    upper = corr_matrix.where(np.triu(np.ones(corr_matrix.shape), k=1).astype(bool))
    
    to_drop_corr = []
    for column in upper.columns:
        if column in protected or is_protected(column):
            continue
        if any(upper[column] > 0.97):
            to_drop_corr.append(column)
            
    df_stage1 = df.drop(columns=to_drop_corr)
    
    # --- Stage 2: Weak Signals (REMOVED per request to avoid losing non-linear impact) ---
    df_stage2 = df_stage1 # Signal preservation over blind pruning
    
    # --- Stage 3: Model Importance (Expanded) ---
    final_numeric = df_stage2.dropna().select_dtypes(include=[np.number])
    if len(final_numeric) > 50:
        X_tmp = final_numeric.drop(columns=[target_col], errors='ignore')
        y_tmp = final_numeric[target_col]
        
        tmp_model = xgb.XGBRegressor(n_estimators=100, max_depth=3, learning_rate=0.1, random_state=42, tree_method='hist')
        tmp_model.fit(X_tmp, y_tmp)
        
        importances = pd.Series(tmp_model.feature_importances_, index=X_tmp.columns)
        # Keep top 40 features instead of 25
        top_features = importances.sort_values(ascending=False).head(40).index.tolist()
        
        # Merge with protected patterns
        keep_cols = list(set(top_features + protected + [c for c in X_tmp.columns if is_protected(c)]))
        df_final = df_stage2[[c for c in df_stage2.columns if c in keep_cols or c == 'Date']]
    else:
        df_final = df_stage2

    # Safeguard
    final_features_list = [c for c in df_final.columns if c not in protected]
    if len(final_features_list) < min_features:
        logger.warning(f"[{name}] Selection too aggressive ({len(final_features_list)} < {min_features}). Falling back to Stage 1.")
        df_final = df_stage1

    logger.info(
        f"[{name}] Feature Selection | Initial: {len(initial_cols)} | "
        f"Removed (Corr): {len(to_drop_corr)} | "
        f"Removed (Importance): {len(initial_cols) - len(to_drop_corr) - len(final_features_list)} | "
        f"Final: {len(final_features_list)}"
    )
    
    return df_final

# ── Master builder ────────────────────────────────────────────────────────────

def build_features_by_horizon(df: pd.DataFrame, horizon: str, price_col: str = PRICE_COL) -> pd.DataFrame:
    logger.info(f"Building Multi-Scale features for {horizon}")
    df = df.copy()
    
    windows = get_windows_for_horizon(horizon)
    
    df = add_lag_features(df, price_col, horizon)
    df = add_ma_features(df, price_col, windows)
    df = add_ema_features(df, price_col, windows)
    df = add_volatility_features(df, price_col, windows)
    df = add_momentum_features(df, price_col, windows)
    df = add_mean_reversion_features(df, price_col, windows)
    df = add_trend_divergence(df, price_col)
    df = add_range_feature(df)
    df = add_arrival_features(df, windows)
    df = add_time_features(df)
    df = add_interaction_features(df, windows)
    
    return df
