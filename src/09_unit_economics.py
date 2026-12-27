
import sqlite3
import pandas as pd
from pathlib import Path

# ==========================================
# 1. CONFIGURATION
# ==========================================

DB_PATH = "database/zippto_night_owl.db"
OUTPUT_DIR = Path("outputs")
OUTPUT_DIR.mkdir(exist_ok=True)

LAUNCH_DATE = pd.Timestamp("2026-09-28")

GROSS_MARGIN = 0.22
PACKAGING_COST = 7.0
NIGHT_STORE_COST = 2300.0

# ==========================================
# 2. LOAD DATABASE TABLES
# ==========================================

conn = sqlite3.connect(DB_PATH)

orders = pd.read_sql_query(
    "SELECT * FROM cleaned_orders", conn
)

stores = pd.read_sql_query(
    "SELECT * FROM stores", conn
)

rider_costs = pd.read_sql_query(
    "SELECT * FROM rider_costs", conn
)

conn.close()

# ==========================================
# 3. FILTER ORDERS SINCE LAUNCH
# ==========================================

orders["created_at"] = pd.to_datetime(orders["created_at"])

orders = orders[
    orders["created_at"] >= LAUNCH_DATE
].copy()

orders["date"] = orders["created_at"].dt.date
orders["hour"] = pd.to_numeric(orders["hour"], errors="coerce")

orders["gmv"] = pd.to_numeric(orders["gmv"], errors="coerce")
orders["discount"] = pd.to_numeric(
    orders["discount"], errors="coerce"
).fillna(0)

orders["delivery_fee"] = pd.to_numeric(
    orders["delivery_fee"], errors="coerce"
).fillna(0)

orders["refunded_gmv"] = pd.to_numeric(
    orders["refunded_gmv"], errors="coerce"
).fillna(0)

# ==========================================
# 4. MERGE RIDER COSTS
# ==========================================

rider_costs["hour"] = pd.to_numeric(
    rider_costs["hour"], errors="coerce"
)

orders = orders.merge(
    rider_costs[["hour", "rider_cost_per_order"]],
    on="hour",
    how="left"
)

if orders["rider_cost_per_order"].isna().any():
    raise ValueError(
        "Missing rider cost for one or more orders."
    )

# ==========================================
# 5. CALCULATE REVENUE AND VARIABLE COSTS
# ==========================================

orders["net_revenue"] = (
    (orders["gmv"] - orders["discount"]
     - orders["refunded_gmv"]) * GROSS_MARGIN
    + orders["delivery_fee"]
)

orders["packaging_cost"] = PACKAGING_COST

orders["variable_margin"] = (
    orders["net_revenue"]
    - orders["rider_cost_per_order"]
    - orders["packaging_cost"]
)

# ==========================================
# 6. CALCULATE FIXED NIGHT STORE COST
# ==========================================

stores["night_enabled"] = pd.to_numeric(
    stores["night_enabled"], errors="coerce"
).fillna(0)

enabled_stores = (
    stores[stores["night_enabled"] == 1]
    .groupby("city")["store_id"]
    .nunique()
)

max_date = orders["created_at"].max().normalize()

number_of_nights = len(
    pd.date_range(
        start=LAUNCH_DATE,
        end=max_date,
        freq="D"
    )
)

total_enabled_stores = int(enabled_stores.sum())

total_night_store_cost = (
    total_enabled_stores
    * number_of_nights
    * NIGHT_STORE_COST
)

# ==========================================
# 7. UNIT ECONOMICS BY HOUR BAND
# ==========================================

hour_band_summary = (
    orders.groupby("hour_band")
    .agg(
        orders=("order_id", "count"),
        net_revenue=("net_revenue", "sum"),
        rider_cost=("rider_cost_per_order", "sum"),
        packaging_cost=("packaging_cost", "sum")
    )
    .reset_index()
)

hour_band_summary["night_store_cost"] = (
    hour_band_summary["hour_band"].apply(
        lambda band:
        total_night_store_cost if band == "Night" else 0
    )
)

hour_band_summary["contribution_margin"] = (
    hour_band_summary["net_revenue"]
    - hour_band_summary["rider_cost"]
    - hour_band_summary["packaging_cost"]
    - hour_band_summary["night_store_cost"]
)

hour_band_summary["contribution_margin_per_order"] = (
    hour_band_summary["contribution_margin"]
    / hour_band_summary["orders"]
)

hour_band_summary.to_csv(
    OUTPUT_DIR / "unit_economics_by_hour_band.csv",
    index=False
)

# ==========================================
# 8. UNIT ECONOMICS BY CITY AND HOUR BAND
# ==========================================

city_summary = (
    orders.groupby(["city", "hour_band"])
    .agg(
        orders=("order_id", "count"),
        net_revenue=("net_revenue", "sum"),
        rider_cost=("rider_cost_per_order", "sum"),
        packaging_cost=("packaging_cost", "sum")
    )
    .reset_index()
)

city_summary["night_store_cost"] = city_summary.apply(
    lambda row: (
        int(enabled_stores.get(row["city"], 0))
        * number_of_nights
        * NIGHT_STORE_COST
        if row["hour_band"] == "Night"
        else 0
    ),
    axis=1
)

city_summary["contribution_margin"] = (
    city_summary["net_revenue"]
    - city_summary["rider_cost"]
    - city_summary["packaging_cost"]
    - city_summary["night_store_cost"]
)

city_summary["contribution_margin_per_order"] = (
    city_summary["contribution_margin"]
    / city_summary["orders"]
)

city_summary.to_csv(
    OUTPUT_DIR / "unit_economics_by_city.csv",
    index=False
)

# ==========================================
# 9. DISPLAY RESULTS
# ==========================================

print("\n" + "=" * 60)
print("ZIPPTO NIGHT OWL - UNIT ECONOMICS")
print("=" * 60)

print("\nANALYSIS PERIOD")
print("Launch date:", LAUNCH_DATE.date())
print("Last order date:", max_date.date())

print("\nUNIT ECONOMICS BY HOUR BAND")
print(hour_band_summary.round(2).to_string(index=False))

print("\nUNIT ECONOMICS BY CITY AND HOUR BAND")
print(city_summary.round(2).to_string(index=False))

print("\nFIXED NIGHT STORE COST")
print("Number of nights:", number_of_nights)
print("Night-enabled stores:", total_enabled_stores)
print("Total fixed night-store cost: ₹",
      round(total_night_store_cost, 2))

print("\nOUTPUT FILES")
print("1. outputs/unit_economics_by_hour_band.csv")
print("2. outputs/unit_economics_by_city.csv")

print("\nUnit economics analysis completed successfully!")
