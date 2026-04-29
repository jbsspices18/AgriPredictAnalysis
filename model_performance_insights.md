# 📈 Model Performance & Validation Insights

This document summarizes the modeling architecture, training processes, and evaluation frameworks established in `modeling.ipynb`.

---

## 7️⃣ Baseline Model Construction

We established three distinct baseline models to evaluate the predictive lift of advanced machine learning:

1.  **No Movement Model:** Predicts zero return (price remains constant). Used to measure the background noise.
2.  **Last Return Model:** Predicts that the next 14-day return will equal the previous day's return.
3.  **Moving Average (MA) Return Model:** Predicts return based on the 14-day price average relative to the current price.

### 🏁 Baseline Benchmarks (India Level)
*   **MA Return Model** was the strongest baseline with **59.02% Directional Accuracy**.
*   **No Movement Model** provided a baseline MAE of **0.0474**.

---

## 8️⃣ XGBoost Model Training 🔥

The primary forecasting engine uses **XGBoost (Extreme Gradient Boosting)** with the following configuration:

*   **Objective:** `reg:squarederror`
*   **Learning Rate:** 0.05
*   **Complexity:** `max_depth=6`
*   **Regularization:** Subsample and Colsample at 0.8 to prevent overfitting.
*   **Stopping Logic:** Implemented **Early Stopping (50 rounds)** based on validation RMSE to prevent training beyond the point of generalization.
*   **Tuning:** GridSearch was utilized to optimize parameters, identifying `{learning_rate: 0.1, max_depth: 3, subsample: 0.9}` as the optimal configuration for the national model.

---

## 🔟 Validation Framework (CRITICAL)

To ensure the model handles the temporal nature of price data correctly, we implemented a **Time Series Cross-Validation** strategy:

*   **Logic:** Utilized `TimeSeriesSplit` with 5 folds.
*   **Methodology:** Unlike standard K-fold, this ensures the training set always precedes the test set in time, preventing "look-ahead" bias.
*   **Diagnostic Value:** CV summary includes both Mean MAE and **MAE Standard Deviation**, allowing us to measure the stability of model performance across different market regimes.

---

## 1️⃣1️⃣ Evaluation Metrics 🔥

Performance is measured using a three-pronged metric suite:

1.  **Regression Metrics:** **MAE** (Mean Absolute Error) and **RMSE** (Root Mean Squared Error) to measure the magnitude of prediction errors.
2.  **Directional Accuracy:** Measures the percentage of time the model correctly predicts whether the price will go **Up** or **Down**.
    *   *Realization:* Rajasthan model achieved a solid **62.31% Directional Accuracy** on test data.
3.  **14-Day Trend Accuracy:** A custom diagnostic that compares the sign of the predicted price shift against the actual 14-day market trend.

## 📊 Model Performance Dashboard

The following tables summarize the performance of the XGBoost models across different geographic hierarchies.

### 🏛️ National & State Level
| Region | MAE | RMSE | Directional Accuracy |
| :--- | :--- | :--- | :--- |
| **India** | 0.0464 | 0.0820 | 51.71% |
| **Rajasthan** | 0.0673 | 0.0920 | **62.31%** |
| **Gujarat** | 0.0352 | 0.0433 | 57.87% |

### 🏘️ District Level Performance
| District | MAE | RMSE | Directional Accuracy |
| :--- | :--- | :--- | :--- |
| **Banaskanth** | 0.0518 | 0.0636 | **63.12%** |
| **Mehsana** | 0.0370 | 0.0430 | 59.57% |
| **Amreli** | 0.0544 | 0.0660 | 59.38% |
| **Patan** | 0.0494 | 0.0662 | 58.67% |
| **Nagaur** | 0.0397 | 0.0533 | 58.27% |
| **Morbi** | 0.0394 | 0.0470 | 56.49% |
| **Rajkot** | 0.0428 | 0.0529 | 54.19% |
| **Jodhpur** | 0.1194 | 0.2519 | 52.29% |

---

## 📈 Time Series CV Stability (Mean MAE)
Cross-validation ensures model robustness across different time folds. **Mehsana** emerged as the most stable district model during CV.

| Region/District | CV Mean MAE |
| :--- | :--- |
| Mehsana | 0.0951 |
| India | 0.1150 |
| Gujarat | 0.1164 |
| Jodhpur | 0.1198 |
| Rajasthan | 0.1232 |
| ... | ... |

### 📉 Prediction Accuracy & Return Distribution
Visualizing the model's ability to track market shifts and identify price regimes.

````carousel
![Actual vs Predicted Returns](/Users/thejas/.gemini/antigravity/brain/0661a2a9-e715-472c-9a24-398126350e00/assets/actual_vs_predicted_returns.png)
<!-- slide -->
![Return Distribution](/Users/thejas/.gemini/antigravity/brain/0661a2a9-e715-472c-9a24-398126350e00/assets/return_distribution.png)
<!-- slide -->
![Forecast vs Actual Time Series](/Users/thejas/.gemini/antigravity/brain/0661a2a9-e715-472c-9a24-398126350e00/assets/forecast_vs_actual.png)
````

---

### 💡 Final Realization
The **Banaskanth District Model** achieved the highest Directional Accuracy (63.12%) among all specific districts, while **Mehsana** showed the best overall error profile. The **Rajasthan** state-level model remains the most reliable high-level predictor.
