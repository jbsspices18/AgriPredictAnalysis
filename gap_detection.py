import pandas as pd

# -----------------------------
# CONFIG
# -----------------------------
CSV_FILE = "jeera.csv"
GAP_THRESHOLD = 5

DISTRICTS_TO_CHECK = [
    "Jodhpur",
    "Nagaur",
    "Rajkot",
    "Morbi",
    "Mehsana",
    "Patan",
    "Banaskanth",
    "Amreli"
]

# -----------------------------
# LOAD DATA
# -----------------------------
df = pd.read_csv(CSV_FILE)
df['Date'] = pd.to_datetime(df['Date'], format="%d-%m-%Y", errors='coerce')

# -----------------------------
# GAP DETECTION FUNCTION
# -----------------------------
def detect_gaps(district_df):

    dates = district_df['Date'].drop_duplicates().sort_values()

    full_range = pd.date_range(dates.min(), dates.max())

    missing_dates = full_range.difference(dates)

    if len(missing_dates) == 0:
        return pd.DataFrame(columns=['start', 'end', 'length'])

    missing_df = pd.DataFrame({'Date': missing_dates})

    missing_df['streak'] = (
        missing_df['Date']
        .diff()
        .dt.days
        .ne(1)
        .cumsum()
    )

    streaks = (
        missing_df.groupby('streak')
                  .agg(start=('Date', 'min'),
                       end=('Date', 'max'),
                       length=('Date', 'count'))
    )

    return streaks[streaks['length'] >= GAP_THRESHOLD]

# -----------------------------
# RUN ANALYSIS
# -----------------------------
print("\nDistrict Gap Diagnostics:\n")

for district in DISTRICTS_TO_CHECK:

    district_df = df[df['District'] == district]

    if len(district_df) == 0:
        print(f"{district:15s} | No data found")
        continue

    gaps = detect_gaps(district_df)

    print(f"\n{district}")
    print("-" * len(district))

    if gaps.empty:
        print("✅ No gaps ≥ threshold")
    else:
        print("⚠ Gaps detected:")
        print(gaps)
