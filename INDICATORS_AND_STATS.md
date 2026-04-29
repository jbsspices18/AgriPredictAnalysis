# 📈 AgriPredict: Comprehensive Indicators & Statistics Master Reference

This document provides an exhaustive, granular breakdown of every metric, technical indicator, and data visualization implemented in the AgriPredict ecosystem (Backend, Analysis Pipeline, and Frontend Trading Terminal).

---

## 1. Dashboard: Market Snapshot (High-Level)
The Dashboard provides an immediate assessment of market health using a 0-100 scoring system and trend-validated metrics.

### 📍 Current Modal Price
*   **Definition:** The most frequently occurring trading price reported across all markets in the selected region today.
*   **Calculation:** Statistical "Mode" of reported daily prices.
*   **Trader Utility:** Use this as your **negotiation baseline**. It represents the "fair market value" where the bulk of transactions are happening.
*   **UI Hint:** The percentage sub-value shows the 24-hour change (1D).

### 📊 30-Day Average Price
*   **Definition:** The arithmetic mean of modal prices over the last 30 days.
*   **Trader Utility:** Filters out daily price "noise." If the Current Price is significantly above this average, the market is in a short-term premium phase.

### ⚖️ Volatility Index (Risk Metric)
*   **Calculation:** Annualized standard deviation of daily logarithmic returns over a 180-day window.
*   **Thresholds:**
    *   **High (>30%):** Large, unpredictable price swings. High risk, high reward.
    *   **Medium (15-30%):** Standard market fluctuations.
    *   **Low (<15%):** Stable pricing; ideal for low-risk procurement.
*   **Trader Utility:** Determines the "Buffer" needed in contracts. In High Volatility, use shorter contract terms.

### 🌡️ Market Sentiment
*   **Logic:** Compares today's modal price against the 30-day moving average.
*   **Levels:**
    *   **Bullish:** Price > 30D SMA. Buyers are in control; prices may rise further.
    *   **Bearish:** Price < 30D SMA. Sellers are dominating; prices are likely to drop.
*   **Trader Tip:** If Bullish, consider **holding inventory** for a peak. If Bearish, **liquidate** before further drops.

---

## 2. Advanced Performance Metrics
These scores provide deep insights into supply chain health and data reliability.

### 🔍 Market Depth (Liquidity Indicator)
*   **Definition:** The count of distinct, active reporting markets (Mandis) providing data today.
*   **Trader Utility:** High Depth (e.g., >10 markets) implies **high data reliability**. Low depth suggests regional price variance may be high.

### 🚀 Price Momentum (Breakout Score)
*   **Calculation:** `((SMA_7 - SMA_30) / SMA_30) * 100`
*   **Interpretation:** Measures the "Velocity" of a price change.
    *   **Positive Score:** Short-term trend (7D) is accelerating faster than the long-term trend (30D). This is a **Bullish Breakout**.
    *   **Negative Score:** Momentum is fading; the market is cooling down.

### 📦 Supply Index (Glut Warning)
*   **Calculation:** A normalized 0-100 score comparing the last 7 days of arrivals against historical capacity.
*   **Thresholds:**
    *   **>60 (High Supply):** Market is entering a "Glut" phase. Expect price drops within 2-5 days.
    *   **<40 (Low Supply):** Scarcity is building. Prices are likely to find support or rise.

### 💎 Quality Index (Grade Proxy)
*   **Logic:** Inversely proportional to the "Price Spread" (Max Price - Min Price).
*   **Interpretation:** 
    *   **High Score (>70):** Tight spread. Indicates uniform, high-quality commodity across the region.
    *   **Low Score:** Wide spread. Suggests significant variance in grade/moisture content/impurities.

---

## 3. Trading Terminal: Technical Analysis
For professional traders using the charting engine to time market entries.

### 🛡️ Moving Averages (MA7, MA30, MA90)
*   **MA7 (Blue):** Sensitive to immediate shifts. Used for day-trading.
*   **MA30 (Orange):** The "Trend Baseline." 
*   **MA90:** Structural trend. Only changes with fundamental shifts (e.g., new harvest season).
*   **Strategy:** Watch for the **Golden Cross** (MA7 crossing above MA30) to confirm an entry point.

### 💠 Bollinger Bands (Volatility Channels)
*   **Logic:** 20-day SMA +/- 2 Standard Deviations.
*   **Trader Utility:** 95% of price action happens *inside* these bands.
    *   **Hugging Upper Band:** Market is "Overbought." A correction is likely.
    *   **Hugging Lower Band:** Market is "Oversold." A bounce is likely.

### 〽️ MACD (Trend Reversal Engine)
*   **Components:** MACD Line (12-26 EMA), Signal Line (9 EMA), and Histogram.
*   **How to Read:** When the **Histogram** flips from negative (purple) to positive (blue), it signals a **Trend Reversal** from bearish to bullish.

### 💗 RSI (Momentum Oscillator)
*   **Range:** 0 to 100.
*   **Critical Levels:**
    *   **>70:** Extreme Overbought. Stop buying; prepare to sell.
    *   **<30:** Extreme Oversold. High probability of price support. Start procuring.

---

## 4. Supply-Demand Visualization

### 📉 Price Distribution (Histogram)
*   **Visualization:** Divides regional prices into 10 buckets (Bins).
*   **Trader Utility:** Shows where the "Weight of the Market" lies. If the average price is ₹10k, but the histogram shows a huge spike at ₹9k, there is a **hidden pocket of cheap supply** you should investigate.

### 📅 Seasonal Heatmap (10-Year View)
*   **Logic:** Average modal price per month, per year, for a decade.
*   **Trader Utility:** Identifies "Black Swan" years. If this year's "October" price is inconsistent with the last 9 years of October data, a fundamental supply shift (e.g., crop failure) has occurred.

---

## 5. AI Signals & Risk Management

### 🤖 Signal Confidence
*   **Calculation:** Percentage of technical indicators (RSI, MACD, SMA, BB) currently in alignment.
    *   **High (>80%):** Strong consensus. Low probability of a "Fakeout."

### ⚠️ Risk Level
*   **Low:** Stable arrivals, low volatility, price inside Bollinger Bands.
*   **High:** Extreme RSI (>80 or <20), Price outside BB, or Arrivals Shock (>40% change).

---

> [!IMPORTANT]
> **Cardinal Rule of Agri-Trading:** Indicators are most powerful when they **overlap**. 
> *   **Strong Buy:** RSI < 30 + Price at Lower Bollinger Band + Supply Index < 30.
> *   **Strong Sell:** RSI > 70 + Price at Upper Bollinger Band + Supply Index > 70.
