import csv
from datetime import datetime
from pymongo import MongoClient

# MongoDB connection
client = MongoClient("")
db = client["AgriPredict"]
collection = db["CommodityPrices"]

csv_file = "download.csv"

docs = []

with open(csv_file, newline="") as f:
    reader = csv.DictReader(f)

    for row in reader:
        doc = {}

        # Commodity
        doc["commodity"] = "Small Cardamom"

        # Market (Auctioneer)
        if row.get("Auctioneer"):
            doc["market_name"] = row["Auctioneer"].strip()

        # Prices
        if row.get("MaxPrice (Rs./Kg)"):
            doc["max_price"] = float(row["MaxPrice (Rs./Kg)"].replace(",", ""))

        if row.get("Avg.Price (Rs./Kg)"):
            doc["modal_price"] = float(row["Avg.Price (Rs./Kg)"].replace(",", ""))

        # Arrivals
        if row.get("Total Qty Arrived (Kgs)"):
            doc["arrivals"] = float(row["Total Qty Arrived (Kgs)"].replace(",", ""))

        # Date
        if row.get("Date of Auction"):
            doc["reported_date"] = datetime.strptime(row["Date of Auction"], "%m/%d/%y")

        docs.append(doc)

# Insert into MongoDB
if docs:
    collection.insert_many(docs)

print(f"{len(docs)} documents inserted.")