import os
import pandas as pd
from io import StringIO

INPUT_FOLDER = "recovered_data2"
OUTPUT_FILE = "merged_recovered2.csv"

CANONICAL_HEADER = [
    "State",
    "District",
    "Market",
    "Commodity Group",
    "Commodity",
    "Date",
    "Arrival Quantity",
    "Arrival Unit",
    "Min Price",
    "Modal Price",
    "Max Price",
    "Price Unit"
]

# -----------------------------
# CLEAN SINGLE AGMARKNET FILE
# -----------------------------
def clean_agmarknet_file(path):

    with open(path, "r", encoding="utf-8") as f:
        lines = f.readlines()

    cleaned_lines = []
    header_found = False

    for line in lines:

        # Detect TRUE header
        if line.startswith("State,"):
            header_found = True
            cleaned_lines.append(line)
            continue

        # Stop at footer
        if line.startswith("Note:"):
            break

        if header_found:
            cleaned_lines.append(line)

    cleaned_csv = StringIO("".join(cleaned_lines))
    df = pd.read_csv(cleaned_csv)

    return df

# -----------------------------
# PROCESS FILES
# -----------------------------
all_dfs = []

files = [f for f in os.listdir(INPUT_FOLDER) if f.endswith(".csv")]

print("Files detected:", len(files))

for file in files:

    path = os.path.join(INPUT_FOLDER, file)

    try:
        print("\nProcessing:", file)

        df = clean_agmarknet_file(path)

        print("Raw columns:", list(df.columns))

        # -----------------------------
        # REMOVE MSP IF EXISTS
        # -----------------------------
        msp_cols = [col for col in df.columns if "MSP" in col]

        if msp_cols:
            print("Removing MSP column:", msp_cols)
            df = df.drop(columns=msp_cols)

        # -----------------------------
        # NORMALIZE COLUMN NAMES
        # -----------------------------
        df.columns = range(len(df.columns))

        # -----------------------------
        # SELECT SAFE POSITIONS
        # -----------------------------
        df = df[[0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11]]

        df.columns = CANONICAL_HEADER

        all_dfs.append(df)

    except Exception as e:
        print("Failed:", file)
        print("Error:", e)

# -----------------------------
# CONCAT
# -----------------------------
merged_df = pd.concat(all_dfs, ignore_index=True)

print("\nRows before dedup:", len(merged_df))

# -----------------------------
# NUMERIC CONVERSION
# -----------------------------
numeric_cols = [
    "Arrival Quantity",
    "Min Price",
    "Modal Price",
    "Max Price"
]

for col in numeric_cols:
    merged_df[col] = pd.to_numeric(merged_df[col], errors='coerce')

# -----------------------------
# DEDUPLICATION
# -----------------------------
merged_df.drop_duplicates(inplace=True)

print("Rows after dedup:", len(merged_df))

# -----------------------------
# SAVE OUTPUT
# -----------------------------
merged_df.to_csv(OUTPUT_FILE, index=False)

print("\nCombine complete 🚀")
print("Saved as:", OUTPUT_FILE)
