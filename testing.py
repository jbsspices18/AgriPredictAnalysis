import pandas as pd

df = pd.read_csv("Mustard.csv")

print(df['Date'].head(30))
print(df['Date'].astype(str).str.strip().value_counts().head(20))
parsed_dates = pd.to_datetime(
    df['Date'].astype(str).str.strip(),
    errors='coerce',
    dayfirst=True   # try both True & False later
)

invalid_rows = df[parsed_dates.isna()]

print(f"Invalid date rows: {len(invalid_rows)}")
print(invalid_rows[['Date']].head(50))

print(df['Date'].astype(str).str.len().describe())
pd.to_datetime(df['Date'], dayfirst=True, errors='coerce')
pd.to_datetime(df['Date'], dayfirst=False, errors='coerce')
print("Dayfirst=True invalid:", pd.to_datetime(df['Date'], dayfirst=True, errors='coerce').isna().sum())
print("Dayfirst=False invalid:", pd.to_datetime(df['Date'], dayfirst=False, errors='coerce').isna().sum())
invalid_values = (
    df['Date']
    .astype(str)
    .str.strip()
)

invalid_values = invalid_values[
    pd.to_datetime(invalid_values, errors='coerce', dayfirst=True).isna()
]

print(invalid_values.unique()[:50])