import pandas as pd

ORIGINAL_CSV = "jeera.csv"
RECOVERED_CSV = "merged_recovered.csv"
OUTPUT_FILE = "final_union.csv"

print("Loading datasets...")

orig_df = pd.read_csv(ORIGINAL_CSV)
rec_df = pd.read_csv(RECOVERED_CSV)

combined_df = pd.concat([orig_df, rec_df], ignore_index=True)

print("\nRows before dedup:", len(combined_df))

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
    combined_df[col] = pd.to_numeric(combined_df[col], errors='coerce')

# -----------------------------
# SIMPLE DEDUP (SAFE)
# -----------------------------
combined_df.drop_duplicates(inplace=True)

print("Rows after dedup:", len(combined_df))

# -----------------------------
# SAVE OUTPUT
# -----------------------------
combined_df.to_csv(OUTPUT_FILE, index=False)

print("\nFINAL UNION complete 🚀")
print("Saved as:", OUTPUT_FILE)
