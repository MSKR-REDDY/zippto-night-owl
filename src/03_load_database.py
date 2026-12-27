
import pandas as pd
import sqlite3
import json
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
PROCESSED_DIR = os.path.join(DATA_DIR, "processed_output")

DB_DIR = os.path.join(BASE_DIR, "database")
os.makedirs(DB_DIR, exist_ok=True)

DB_PATH = os.path.join(DB_DIR, "zippto_night_owl.db")

# Load datasets
orders = pd.read_csv(
    os.path.join(PROCESSED_DIR, "cleaned_orders.csv")
)

customers = pd.read_csv(
    os.path.join(DATA_DIR, "customers.csv")
)

stores = pd.read_csv(
    os.path.join(DATA_DIR, "stores.csv")
)

experiment = pd.read_csv(
    os.path.join(DATA_DIR, "experiment_assignment.csv")
)

rider_costs = pd.read_csv(
    os.path.join(DATA_DIR, "cost_rider_by_hour.csv")
)

with open(
    os.path.join(DATA_DIR, "cost_sheet.json"),
    "r"
) as file:
    cost_data = json.load(file)

cost_config = pd.DataFrame([{
    "gross_margin_on_goods": cost_data["gross_margin_on_goods"],
    "packaging_cost_per_order": cost_data["packaging_cost_per_order"],
    "night_store_cost_per_store_per_night_inr":
       cost_data["night_store_cost_per_store_per_night_inr"]
}])

# Connect to SQLite
connection = sqlite3.connect(DB_PATH)

# Load tables
tables = {
    "cleaned_orders": orders,
    "customers": customers,
    "stores": stores,
    "experiment_assignment": experiment,
    "rider_costs": rider_costs,
    "cost_config": cost_config
}

for table_name, dataframe in tables.items():
    dataframe.to_sql(
        table_name,
        connection,
        if_exists="replace",
        index=False
    )
    print(f"Loaded {table_name}: {len(dataframe)} rows")

# Verify database
cursor = connection.cursor()

print("\nDATABASE VERIFICATION")
print("=" * 45)

for table_name in tables:
    cursor.execute(
        f"SELECT COUNT(*) FROM {table_name}"
    )
    count = cursor.fetchone()[0]
    print(f"{table_name}: {count}")

connection.close()

print("\nDatabase created successfully!")
print(DB_PATH)
