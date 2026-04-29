"""
Central configuration / constants for the AgriPredict pipeline.
Edit here to change any threshold or window globally.
"""

# ── Commodity ─────────────────────────────────────────────────────────────────
COMMODITY = "Cummin Seed(Jeera)"

# ── Data-quality filter ───────────────────────────────────────────────────────
# Districts with coverage >= this threshold are considered "modelling-safe"
MODELLING_THRESHOLD = 66  # percent

# ── Feature-engineering windows ───────────────────────────────────────────────
PRICE_LAGS        = [1, 2, 3, 5, 7, 10, 14, 21, 30, 60, 90]
PRICE_MA_WINDOWS  = [7, 14, 21, 30, 45, 90, 180]  # Removed 365 to save 1 year of data
PRICE_EMA_WINDOWS = [7, 14, 30, 90]
VOLATILITY_WINDOWS= [7, 14, 30]
MOMENTUM_WINDOWS  = [7, 14, 30]
MEAN_REV_WINDOWS  = [14, 30, 90]

ARRIVAL_LAGS    = [1, 3, 7, 14, 30]
ARRIVAL_WINDOWS = [7, 14, 30]

# ── Target ────────────────────────────────────────────────────────────────────
FORECAST_HORIZON = 14          # days ahead for the log-price target
PRICE_COL        = "Modal Price"

# ── Training Targets (Commodity → List of (Level, Filter)) ────────────────────
# Districts selected via 66% data-completeness filter.

TARGETS_BY_COMMODITY = {
    "Cummin Seed(Jeera)": (
        [("India", "India")]
        + [("State", s) for s in ["Rajasthan", "Gujarat"]]
        + [("District", d) for d in [
            "Rajkot", "Morbi", "Jodhpur", "Patan",
            "Banaskanth", "Mehsana", "Amreli", "Nagaur",
        ]]
    ),
    "Mustard": (
        [("India", "India")]
        + [("State", s) for s in ["Rajasthan"]]
        + [("District", d) for d in [
            "Nadia", "Dausa", "Kanpur Dehat", "Tonk", 
            "Bulandshahar", "Purba Bardhaman", "Mainpuri",
            "Hanumangarh", "Jaipur Rural", "Ganganagar", "Hamirpur"
        ]]
    ),
    "Sesamum": (
        [("India", "India")]
        + [("State", s) for s in ["Rajasthan", "Gujarat", "Madhya Pradesh"]]
        + [("District", d) for d in [
            "Purba Bardhaman", "Rajkot", "Amreli",
            "Dausa", "Bhavnagar", "Morbi", "Junagarh",
        ]]
    ),
    # "Sesamum": ([("District", d) for d in [
    #         "Rajkot"
    #     ]]
    # ),
    "Methi Seeds": (
        [("India", "India")]
        + [("State", s) for s in ["Rajasthan", "Gujarat", "Madhya Pradesh"]]
        + [("District", d) for d in [
            "Kota", "Rajkot", "Ratlam",
        ]]
    ),
    "Corriander seed": (
        [("India", "India")]
        + [("State", s) for s in ["Maharashtra", "Rajasthan", "Gujarat", "Karnataka"]]
        + [("District", d) for d in [
            "Baran", "Kota", "Rajkot", "Jhalawar", "Amreli", "Junagarh"
        ]]
    ),
    "Ajwan": (
        [("India", "India")]
        + [("State", s) for s in ["Gujarat"]]
        + [("District", d) for d in [
            "Mehsana"
        ]]
    ),
    "Black pepper": (
        [("India", "India")]
        + [("State", s) for s in ["Kerala", "Karnataka"]]
        + [("District", d) for d in [
            "Kannur", "Kasargod", "Wayanad", "Ernakulam", "Idukki"
        ]]
    ),
    "Small Cardamom": (
        [("India", "India")]
        + [("State", s) for s in ["Kerala"]]
        + [("District", d) for d in ["Idukki"]]
    )
}

# ── Multi-Horizon Mapping ─────────────────────────────────────────────────────
HORIZON_MAP = {
    14: "14d",
    30: "1m",
    90: "3m",
    180: "6m"
}
