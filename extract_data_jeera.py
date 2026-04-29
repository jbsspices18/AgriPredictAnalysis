import pandas as pd
import requests
import os
from datetime import timedelta

# -----------------------------
# CONFIG
# -----------------------------
CSV_FILE = "jeera.csv"
GAP_THRESHOLD = 5
OUTPUT_FOLDER = "recovered_data2"

API_TEMPLATE = (
    "https://api.agmarknet.gov.in/v1/all-type-report/all-type-report"
    "?type=4"
    "&from_date={from_date}"
    "&to_date={to_date}"
    "&msp=0"
    "&period=date"
    "&group=[7]"
    "&commodity=[38]"
    "&state=[99999]"
    "&district=[99999]"
    "&market=[99999]"
    "&page=1"
    "&options=3"
    "&downloadformat=csv"
    "&export=true"
)

# -----------------------------
# LOAD DATA
# -----------------------------
df = pd.read_csv(CSV_FILE)

df['Date'] = pd.to_datetime(df['Date'], format="%d-%m-%Y", errors='coerce')

# -----------------------------
# REMOVE OUTLIERS (Modal Price)
# -----------------------------
Q1 = df['Modal Price'].quantile(0.25)
Q3 = df['Modal Price'].quantile(0.75)
IQR = Q3 - Q1

lower_bound = Q1 - 1.5 * IQR
upper_bound = Q3 + 1.5 * IQR

clean_df = df[
    (df['Modal Price'] >= lower_bound) &
    (df['Modal Price'] <= upper_bound)
]

print("Outlier bounds:", lower_bound, "→", upper_bound)
print("Rows removed:", len(df) - len(clean_df))

# -----------------------------
# USE ALL DATES (NO FILTER)
# -----------------------------
dates = (
    clean_df['Date']
    .drop_duplicates()
    .sort_values()
    .reset_index(drop=True)
)

# -----------------------------
# DETECT GAPS
# -----------------------------
missing_windows = []

for i in range(1, len(dates)):
    prev_date = dates.iloc[i - 1]
    curr_date = dates.iloc[i]

    gap = (curr_date - prev_date).days

    if gap > GAP_THRESHOLD:
        missing_start = prev_date + timedelta(days=1)
        missing_end = curr_date - timedelta(days=1)

        missing_windows.append((missing_start, missing_end, gap))

# -----------------------------
# REPORT GAPS
# -----------------------------
print("\nDetected Missing Windows:")

for start, end, gap in missing_windows:
    print(f"{start.date()} → {end.date()} | Gap: {gap} days")


# -----------------------------
# CREATE OUTPUT FOLDER
# -----------------------------
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

# -----------------------------
# DOWNLOAD DATA
# -----------------------------
for start, end, gap in missing_windows:
    from_date = start.strftime("%Y-%m-%d")
    to_date = end.strftime("%Y-%m-%d")

    url = API_TEMPLATE.format(from_date=from_date, to_date=to_date)

    print(f"\nRequesting: {from_date} → {to_date}")
    print("URL:", url)
    try:
        response = requests.get(url)

        if response.status_code == 200:
            filename = f"{from_date}_to_{to_date}.csv"
            filepath = os.path.join(OUTPUT_FOLDER, filename)

            with open(filepath, "wb") as f:
                f.write(response.content)

            print("Saved:", filepath)

        else:
            print("Failed:", response.status_code)

    except Exception as e:
        print("Error:", e)

print("\nRecovery complete 🚀")
