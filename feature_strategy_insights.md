# 🧪 Feature Engineering & Segmentation Strategy

This document details the advanced data transformation and partitioning strategies implemented in `modeling.ipynb`.

---

## 5️⃣ Feature Engineering 🔥 (Core Stage)

The pipeline uses a multi-layered approach to extract signal from raw price and arrival data:

### 🛠️ Statistical Price Features
*   **Time Lags:** Captured absolute price points at intervals: `[1, 2, 3, 5, 7, 10, 14, 21, 30, 60, 90]` days.
*   **Moving Averages (MA):** Hierarchical windows from short-term (7-day) to long-term (365-day) to capture seasonality and cyclicality.
*   **Exponential Moving Averages (EMA):** `[7, 14, 30, 90]` days for faster response to recent price volatility.
*   **Volatility:** Rolling standard deviation over 7, 14, and 30-day windows.
*   **Momentum:** Rate of Change (ROC) and absolute momentum over 7, 14, and 30 days.
*   **Mean Reversion:** Distance and ratio from moving averages (14, 30, 90 days).
*   **Trend Interactions:** Differences between EMAs and MAs (e.g., `ma_7 - ma_30`) to detect momentum shifts.

### 📦 Arrival & Supply Signals
*   **Supply Shocks:** Current arrivals divided by 14 and 30-day moving averages to identify sudden market influxes.
*   **Momentum:** 7 and 14-day momentum in arrival quantities.

### 📅 Calendar & Temporal Context
*   **Cyclic Encoding:** Month indexing transformed into Sin/Cos components to maintain the wrap-around relationship between December (12) and January (1).

### 🛡️ Signal Optimization (Multicollinearity)
*   **Correlation Threshold:** Features with >0.90 correlation were removed to prevent model overfitting.
*   **Protected features:** `target`, `Modal Price_ma_14`, and `Modal Price_lag_1` were exempted from removal.
*   **Weak Feature Pruning:** Features with <0.05 correlation with the target were dropped as noise.

### 📉 Correlation Analysis (Signal Optimization)
To prevent multicollinearity, we visualized the feature correlations and systematically removed redundant signals (Threshold: >0.90).

````carousel
![Correlation Before Cleanup](/Users/thejas/.gemini/antigravity/brain/0661a2a9-e715-472c-9a24-398126350e00/assets/correlation_heatmap_before.png)
<!-- slide -->
![Correlation After Cleanup](/Users/thejas/.gemini/antigravity/brain/0661a2a9-e715-472c-9a24-398126350e00/assets/correlation_heatmap_after.png)
````

---

## 6️⃣ Dataset Segmentation

To ensure model validity and prevent data leakage, a strict **Time-Aware Split** was implemented:

### 📈 Partitioning Logic
*   **Training Set (70%):** Original historical data for building the base signal.
*   **Validation Set (15%):** Out-of-sample data for hyperparameter tuning.
*   **Testing Set (15%):** Final hold-out set for true performance evaluation.

### 🔍 Regime Balance Diagnostics
*   The segmentation includes automated diagnostics to compare the `Modal Price` distribution (Mean, Std, Min/Max) across the three splits.
*   **Validation Check:** Confirmed that the model is trained on a "High Price" regime (~28k mean) but tested and validated on "Lower Price" regimes (~18k-19k mean) to stress-test generalization.

---

### 💾 Output Structure
*   Cleaned and segmented datasets are saved recursively for **India**, **Rajasthan**, **Gujarat**, and **8 Top Districts**, ensuring each model has a tailored, high-signal training set.
