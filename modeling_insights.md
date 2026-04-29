# 📊 Modeling Insights & Data Realizations

This document summarizes the key technical realizations and findings from the analysis performed in `modeling.ipynb`.

---

## 1️⃣ Data Understanding & Structural Validation

*   **Temporal Scope:** The dataset spans from **2021-02-01** to **2026-02-16**.
*   **Geographic Coverage:** 
    *   **10** Unique States
    *   **56** Unique Districts
    *   **127** Unique Markets
*   **Schema Integrity:** 
    *   Verified 12 core columns including `Arrival Quantity`, `Min Price`, `Modal Price`, and `Max Price`.
    *   Confirmed **0 duplicate rows** and **0 missing values** in the primary `jeera.csv` dataset.
    *   Data types standardized (Date to `datetime64`, Prices and Quantities to `float64`).

---

## 2️⃣ Data Cleaning & Conditioning

*   **Logic-Based Cleaning:** Removed **67 rows** representing price violations where `Min Price > Modal Price` or `Modal Price > Max Price`.
*   **Negative Value Check:** Confirmed no negative prices exist in the dataset.
*   **Regime-Safe Outlier Handling:** 
    *   Implemented outlier filtering using the **1st and 99th percentiles**.
    *   **Lower Bound:** 9,889.5
    *   **Upper Bound:** 55,000.0
    *   **Impact:** Removed **827 outlier rows** to stabilize volatility for training.
*   **Final Stats:** Post-cleaning, the `Modal Price` shows a mean of ~21,515 and a standard deviation of ~8,473.

### 📉 Modal Price Distribution
The following distribution was used to identify outlier bounds and skewness in the raw data.

![Modal Price Distribution](/Users/thejas/.gemini/antigravity/brain/0661a2a9-e715-472c-9a24-398126350e00/assets/modal_price_distribution.png)

---

## 3️⃣ Reliability & Coverage Filtering

We categorized data sources based on reporting density to ensure model stability:

*   **Coverage Tiers:** 
    *   **Safe (Reliability > 66%):** 8 Districts (including Rajkot, Morbi, Jodhpur, Patan). Total: **23,355 rows**.
    *   **Moderate (20% - 66%):** 16 Districts. Total: **15,849 rows**.
    *   **Weak (< 20%):** 32 Districts. Total: **1,453 rows**.
*   **Key Insight:** Rajasthan (92%) and Gujarat (84%) demonstrate the highest reporting density, making them the primary candidates for high-resolution modeling.

---

## 4️⃣ Modelling Strategy Definition

*   **Modelling Hierarchy:** Hierarchical approach capturing dynamics from **India-level** (macro) down to **State-level** (Regional) and **District-level** (Local).
*   **Prediction Horizon:** Fixed **14-day** forecast window.
*   **Target Variable:** Normalized Price Change (Delta) calculated as:
    `target = (Future_Modal_Price - Current_Modal_Price) / Current_Modal_Price`
*   **Forecast Principle:** Use aggregated statistical signals (Moving Averages, Lag Features, Momentum) to predict price shifts rather than absolute values.
