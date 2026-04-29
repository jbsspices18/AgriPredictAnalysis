import os
import pandas as pd
from pymongo import MongoClient
from dotenv import load_dotenv
from datetime import datetime

# Load environment variables
load_dotenv()

MONGO_URI = os.getenv("MONGO_URI", "")
DB_NAME = os.getenv("DB_NAME", "AgriPredict")
COLLECTION_NAME = os.getenv("COLLECTION_NAME", "CommodityPrices")
CSV_FILE = "Black Pepper.csv"

def push_data():
    if not os.path.exists(CSV_FILE):
        print(f"Error: {CSV_FILE} not found.")
        return

    print(f"Reading {CSV_FILE}...")
    df = pd.read_csv(CSV_FILE)

    # Column Mapping
    column_mapping = {
        'State': 'state_name',
        'District': 'district_name',
        'Market': 'market_name',
        'Commodity Group': 'group',
        'Commodity': 'commodity',
        'Arrival Quantity': 'arrivals',
        'Min Price': 'min_price',
        'Modal Price': 'modal_price',
        'Max Price': 'max_price',
        'Date': 'reported_date'
    }

    # Rename columns
    df = df.rename(columns=column_mapping)

    # Keep only mapped columns
    df = df[list(column_mapping.values())]

    # Convert Date to datetime objects
    print("Converting dates...")
    df['reported_date'] = pd.to_datetime(
        df['reported_date'],
        format='%d-%m-%Y',
        errors='coerce'
    )

    # Convert numeric columns
    numeric_cols = ['arrivals', 'min_price', 'modal_price', 'max_price']
    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)

    # Drop rows where date is missing after conversion
    initial_len = len(df)
    df = df.dropna(subset=['reported_date'])
    if len(df) < initial_len:
        print(f"Dropped {initial_len - len(df)} rows with invalid dates.")

    # MongoDB Ingestion
    print(f"Connecting to MongoDB at {MONGO_URI}...")
    client = MongoClient(MONGO_URI)
    db = client[DB_NAME]
    collection = db[COLLECTION_NAME]

    # Convert dataframe to list of dictionaries
    records = df.to_dict('records')

    if records:
        print(f"Inserting {len(records)} records into {DB_NAME}.{COLLECTION_NAME}...")
        result = collection.insert_many(records)
        print(f"Successfully inserted {len(result.inserted_ids)} records.")
    else:
        print("No records found to insert.")

    client.close()

if __name__ == "__main__":
    push_data()
