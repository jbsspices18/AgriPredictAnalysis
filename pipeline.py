import pandas as pd
import numpy as np
from math import log

df = pd.read_csv("jeera.csv")
df['Date'] = pd.to_datetime(df['Date'], format='%d-%m-%Y')
df = df.sort_values('Date').reset_index(drop=True)

print("Date Range:")
print(df['Date'].min(), "→", df['Date'].max())
violations = df[
    (df['Min Price'] > df['Modal Price']) |
    (df['Modal Price'] > df['Max Price'])
]

print("Price Violations:", len(violations))
negative_prices = df[
    (df[['Min Price','Modal Price','Max Price']] < 0).any(axis=1)
]

print("Negative Prices:", len(negative_prices))
df_clean = df[
    (df['Min Price'] <= df['Modal Price']) &
    (df['Modal Price'] <= df['Max Price'])
]

df_clean = df_clean[
    ~(df_clean[['Min Price','Modal Price','Max Price']] < 0).any(axis=1)
]

print("Rows Removed:", len(df) - len(df_clean))
df = df_clean.copy()

district_density = df.groupby('District')['Date'].nunique()
full_range = pd.date_range(df['Date'].min(), df['Date'].max())
total_days = len(full_range)

district_coverage = (district_density / total_days * 100).sort_values(ascending=False)

print("\nTop District Coverage %:\n")
print(district_coverage.head(20))

MODELLING_THRESHOLD = 66

safe_districts = district_coverage[district_coverage >= MODELLING_THRESHOLD].index

print("Modelling-Safe Districts:", len(safe_districts))
moderate_districts = district_coverage[
    (district_coverage >= 20) &
    (district_coverage < MODELLING_THRESHOLD)
].index

print("Moderate Reliability Districts:", len(moderate_districts))
df_safe = df[df['District'].isin(safe_districts)]
def add_lag_features(df, col, lags):
    for lag in lags:
        df[f'{col}_lag_{lag}'] = df[col].shift(lag)
    return df

def add_ma_features(df, col, windows):
    for w in windows:
        df[f'{col}_ma_{w}'] = df[col].rolling(w).mean()
    return df
def add_ema_features(df, col, windows):
    for w in windows:
        df[f'{col}_ema_{w}'] = df[col].ewm(span=w, adjust=False).mean()
    return df

def add_volatility_features(df, col, windows):
    for w in windows:
        df[f'{col}_volatility_{w}'] = df[col].rolling(w).std()
    return df

def add_momentum_features(df, col, windows):
    for w in windows:
        df[f'{col}_momentum_{w}'] = df[col] - df[col].shift(w)
        df[f'{col}_roc_{w}'] = df[col].pct_change(w)
    return df

def add_mean_reversion_features(df, col, windows):
    for w in windows:
        df[f'{col}_dist_ma_{w}'] = df[col] - df[f'{col}_ma_{w}']
        df[f'{col}_ratio_ma_{w}'] = df[col] / df[f'{col}_ma_{w}']
    return df

def add_trend_interactions(df, col):
    df[f'{col}_ma_diff_7_30'] = df[f'{col}_ma_7'] - df[f'{col}_ma_30']
    df[f'{col}_ma_diff_14_30'] = df[f'{col}_ma_14'] - df[f'{col}_ma_30']
    df[f'{col}_ema_diff_14_30'] = df[f'{col}_ema_14'] - df[f'{col}_ema_30']
    return df

def add_range_feature(df):
    df['price_range'] = df['Max Price'] - df['Min Price']
    return df

def add_arrival_features(df):

    ARRIVAL_LAGS = [1,3,7,14,30]
    ARRIVAL_WINDOWS = [7,14,30]

    # Lagged arrivals
    for lag in ARRIVAL_LAGS:
        df[f'arrival_lag_{lag}'] = df['Arrival Quantity'].shift(lag)

    # Rolling averages
    for w in ARRIVAL_WINDOWS:
        df[f'arrival_ma_{w}'] = df['Arrival Quantity'].rolling(w).mean()

    # Momentum
    for w in [7,14]:
        df[f'arrival_momentum_{w}'] = (
            df['Arrival Quantity'] - df['Arrival Quantity'].shift(w)
        )

    # Supply shocks 🔥
    df['arrival_shock_14'] = df['Arrival Quantity'] / df['arrival_ma_14']
    df['arrival_shock_30'] = df['Arrival Quantity'] / df['arrival_ma_30']

    return df

def add_calendar_features(df):

    df['month'] = df['Date'].dt.month
    df['day_of_week'] = df['Date'].dt.dayofweek

    # Cyclic encoding 🔥
    df['month_sin'] = np.sin(2 * np.pi * df['month'] / 12)
    df['month_cos'] = np.cos(2 * np.pi * df['month'] / 12)

    return df

def add_interaction_features(df):

    df['price_to_arrival'] = df['Modal Price'] / df['Arrival Quantity']
    df['price_to_arrival_ma14'] = df['Modal Price'] / df['arrival_ma_14']

    return df

def build_features(df, price_col='Modal Price'):
    df = add_lag_features(df, price_col, [1,2,3,5,7,10,14,21,30,60,90])
    df = add_ma_features(df, price_col, [7,14,21,30,45,90,180,365])
    df = add_ema_features(df, price_col, [7,14,30,90])
    df = add_volatility_features(df, price_col, [7,14,30])
    df = add_momentum_features(df, price_col, [7,14,30])
    df = add_mean_reversion_features(df, price_col, [14,30,90])
    df = add_trend_interactions(df, price_col)
    df = add_range_feature(df)
    df = add_arrival_features(df)
    df = add_calendar_features(df)
    df = add_interaction_features(df)
    return df

def aggregate_india(df):

    india_df = (
        df.groupby('Date')
          .agg({
              'Modal Price': 'mean',        # latent national price
              'Arrival Quantity': 'sum',    # total supply 🔥
              'Min Price': 'mean',
              'Max Price': 'mean'
          })
          .reset_index()
          .sort_values('Date')
    )

    return india_df

def aggregate_state(df, state_name):

    state_df = df[df['State'] == state_name]

    state_df = (
        state_df.groupby('Date')
                .agg({
                    'Modal Price': 'mean',
                    'Arrival Quantity': 'sum',
                    'Min Price': 'mean',
                    'Max Price': 'mean'
                })
                .reset_index()
                .sort_values('Date')
    )

    return state_df

def aggregate_district(df, district_name):

    district_df = df[df['District'] == district_name]

    district_df = (
        district_df.groupby('Date')
                   .agg({
                       'Modal Price': 'mean',
                       'Arrival Quantity': 'sum',
                       'Min Price': 'mean',
                       'Max Price': 'mean'
                   })
                   .reset_index()
                   .sort_values('Date')
    )

    return district_df

def add_target_price(df, horizon=14, price_col='Modal Price'):
    df = df.copy()

    df['target'] = np.log(df[price_col].shift(-horizon))

    return df

def prepare_dataset(df):
    df = build_features(df)
    df = add_target_price(df, horizon=14)
    df = df.dropna()
    return df

def aggregate_global(aggregation_criteria, df, state_name=None, district_name=None):
    
    if aggregation_criteria == "India":
        return aggregate_india(df)
    elif aggregation_criteria == "State":
        return aggregate_state(df, state_name=state_name)
    elif aggregation_criteria == "District":
        return aggregate_district(df, district_name=district_name)
    else:
        raise ValueError("Invalid aggregation criteria")
    
india_df = aggregate_global("India", df)
india_df = prepare_dataset(india_df)
raj_df = aggregate_global("State", df, state_name="Rajasthan")
raj_df = prepare_dataset(raj_df)
guj_df = aggregate_global("State", df, state_name="Gujarat")
guj_df = prepare_dataset(guj_df)

DISTRICTS = [
    "Rajkot",
    "Morbi",
    "Jodhpur",
    "Patan",
    "Banaskanth",
    "Mehsana",
    "Amreli",
    "Nagaur"
]

district_datasets = {}

for district in DISTRICTS:

    d_df = aggregate_global("District", df, district_name=district)
    d_df = prepare_dataset(d_df)

    district_datasets[district] = d_df

    print(f"{district} Dataset:", d_df.shape)