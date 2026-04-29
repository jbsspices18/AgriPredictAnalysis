# import pandas as pd

# df = pd.read_csv("jeera.csv")
# df['Date'] = pd.to_datetime(df['Date'], format="%d-%m-%Y", errors='coerce')

# # -----------------------------
# # FILTER RAJASTHAN
# # -----------------------------
# raj_df = df[df['State'] == "Gujarat"]

# # -----------------------------
# # FULL RAJASTHAN DATE RANGE
# # -----------------------------
# full_range = pd.date_range(raj_df['Date'].min(), raj_df['Date'].max())

# observed_dates = raj_df['Date'].drop_duplicates()

# missing_dates = full_range.difference(observed_dates)

# print("Total Gujarat reporting days:", len(observed_dates))
# print("Total theoretical days:", len(full_range))
# print("Missing days:", len(missing_dates))

# print("\nMissing Dates:")
# print(missing_dates)

import pandas as pd

df = pd.read_csv("jeera.csv")
df['Date'] = pd.to_datetime(df['Date'], format="%d-%m-%Y", errors='coerce')

# -----------------------------
# FILTER RAJASTHAN
# -----------------------------
raj_df = df[df['State'] == "Gujarat"]

# -----------------------------
# FULL STATE DATE RANGE
# -----------------------------
full_range = pd.date_range(raj_df['Date'].min(), raj_df['Date'].max())
total_days = len(full_range)

# -----------------------------
# DISTRICT COVERAGE
# -----------------------------
district_days = raj_df.groupby('District')['Date'].nunique()

district_coverage = (
    district_days / total_days * 100
).sort_values(ascending=False)

print("District Coverage % (Rajasthan):\n")
print(district_coverage)
