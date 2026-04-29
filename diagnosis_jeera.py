# import os
# import pandas as pd
# from io import StringIO

# INPUT_FOLDER = "recovered_data"

# EXPECTED_COLUMNS = [
#     "State",
#     "District",
#     "Market",
#     "Commodity Group",
#     "Commodity",
#     "Date",
#     "Arrival Quantity",
#     "Arrival Unit",
#     "Min Price",
#     "Modal Price",
#     "Max Price",
#     "Price Unit"
# ]

# files = [f for f in os.listdir(INPUT_FOLDER) if f.endswith(".csv")]

# print("Files detected:", len(files))

# for file in files:
#     path = os.path.join(INPUT_FOLDER, file)

#     try:
#         print("\n----------------------------------")
#         print("File:", file)

#         # -----------------------------
#         # READ RAW LINES
#         # -----------------------------
#         with open(path, "r", encoding="utf-8") as f:
#             lines = f.readlines()

#         lines = lines[1:]      # remove junk first row
#         lines = lines[:-5]     # remove junk footer

#         cleaned_csv = StringIO("".join(lines))
#         df = pd.read_csv(cleaned_csv)

#         original_cols = list(df.columns)
#         col_count = len(df.columns)

#         print("Column count:", col_count)
#         print("Original columns:")
#         print(original_cols)

#         # -----------------------------
#         # REMOVE MSP IF EXISTS
#         # -----------------------------
#         msp_cols = [col for col in df.columns if "MSP" in col]

#         if msp_cols:
#             print("MSP column detected → Removing:", msp_cols)
#             df = df.drop(columns=msp_cols)

#         # -----------------------------
#         # NORMALIZE COLUMN POSITIONS
#         # -----------------------------
#         df.columns = range(len(df.columns))

#         print("Post-MSP column count:", len(df.columns))

#         # -----------------------------
#         # CHECK STRUCTURAL COMPLETENESS
#         # -----------------------------
#         missing_fields = []

#         if len(df.columns) < len(EXPECTED_COLUMNS):
#             missing_fields = EXPECTED_COLUMNS[len(df.columns):]

#         if missing_fields:
#             print("⚠ Missing fields:", missing_fields)
#         else:
#             print("✅ Structural fields look complete")

#     except Exception as e:
#         print("\nFailed:", file)
#         print("Error:", e)

# print("\nDiagnosis complete 🚀")

import pandas as pd

df = pd.read_csv("jeera.csv")
df['Date'] = pd.to_datetime(df['Date'], format="%d-%m-%Y", errors='coerce')

# -----------------------------
# FULL DATASET DATE RANGE
# -----------------------------
full_range = pd.date_range(df['Date'].min(), df['Date'].max())
total_days = len(full_range)

print("Total theoretical days:", total_days)

# -----------------------------
# STATE COVERAGE
# -----------------------------
state_days = df.groupby('State')['Date'].nunique()

state_coverage = (state_days / total_days * 100).sort_values(ascending=False)

print("\nState Coverage %:")
print(state_coverage)
