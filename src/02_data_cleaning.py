
import pandas as pd
import os

# -------------------------------------------------
# 1. PROJECT PATHS
# -------------------------------------------------

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
OUTPUT_DIR = os.path.join(DATA_DIR, "processed_output")

os.makedirs(OUTPUT_DIR, exist_ok=True)

# -------------------------------------------------
# 2. LOAD RAW DATA
# -------------------------------------------------

orders = pd.read_csv(os.path.join(DATA_DIR, "orders.csv"))

raw_count = len(orders)

print("ZIPPTO NIGHT OWL - DATA CLEANING")
print("=" * 60)

# -------------------------------------------------
# 3. COUNT UTC TIMESTAMPS
# -------------------------------------------------

utc_mask = orders["created_at"].astype(str).str.endswith("Z")
utc_count = int(utc_mask.sum())

print("Raw rows:", raw_count)
print("UTC timestamp rows:", utc_count)

# -------------------------------------------------
# 4. REMOVE DUPLICATE ORDER ROWS
# -------------------------------------------------

duplicate_count = int(orders["order_id"].duplicated().sum())

# Prefer app records where an order exists in both sources
orders["source_priority"] = orders["source_system"].map({
    "app": 0,
    "legacy_pos": 1
}).fillna(2)

orders = orders.sort_values(
    "source_priority",
    kind="stable"
)

orders = orders.drop_duplicates(
    subset="order_id",
    keep="first"
).copy()

orders.drop(columns=["source_priority"], inplace=True)

print("Duplicate rows removed:", duplicate_count)

# -------------------------------------------------
# 5. CONVERT TIMESTAMPS TO IST
# -------------------------------------------------

raw_timestamps = orders["created_at"].astype(str)

created_at_ist = pd.Series(
    pd.NaT,
    index=orders.index,
    dtype="datetime64[ns]"
)

legacy_mask = orders["source_system"].eq("legacy_pos")
app_mask = orders["source_system"].eq("app")

# App timestamps are already IST
created_at_ist.loc[app_mask] = pd.to_datetime(
    raw_timestamps.loc[app_mask],
    errors="coerce"
)

# Legacy timestamps are UTC: convert to IST
created_at_ist.loc[legacy_mask] = (
    pd.to_datetime(
        raw_timestamps.loc[legacy_mask],
        utc=True,
        errors="coerce"
    )
    .dt.tz_convert("Asia/Kolkata")
    .dt.tz_localize(None)
)

orders["created_at"] = created_at_ist

print("Timestamps converted to IST.")

# -------------------------------------------------
# 6. FIX CITY SPELLINGS
# -------------------------------------------------

city_mapping = {
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad"
}

orders["city"] = (
    orders["city"]
    .astype("string")
    .str.strip()
    .str.lower()
    .map(city_mapping)
)

print("City names standardised.")

# -------------------------------------------------
# 7. REMOVE TEST ORDERS
# -------------------------------------------------

test_mask = (
    orders["is_test"]
    .astype(str)
    .str.strip()
    .str.lower()
    .isin(["true", "1", "yes"])
)

test_count = int(test_mask.sum())

orders = orders.loc[~test_mask].copy()

print("Test orders removed:", test_count)

# -------------------------------------------------
# 8. SEPARATE REFUND RECORDS
# -------------------------------------------------

refunds = orders[
    orders["status"].eq("REFUNDED")
].copy()

refunds["base_order_id"] = refunds["order_id"].str.replace(
    r"-R$", "", regex=True
)

refunds["refunded_gmv"] = refunds["gmv"].abs()

refund_summary = (
    refunds.groupby("base_order_id", as_index=False)
    .agg(refunded_gmv=("refunded_gmv", "sum"))
)

print("Refund records:", len(refunds))

# -------------------------------------------------
# 9. KEEP DELIVERED ORDERS ONLY
# -------------------------------------------------

delivered = orders[
    orders["status"].eq("DELIVERED")
].copy()

delivered = delivered.rename(
    columns={"order_id": "order_id"}
)

# Attach refunds to their original order
delivered = delivered.merge(
    refund_summary,
    left_on="order_id",
    right_on="base_order_id",
    how="left"
)

delivered["refunded_gmv"] = (
    delivered["refunded_gmv"].fillna(0)
)

delivered["net_gmv"] = (
    delivered["gmv"] - delivered["refunded_gmv"]
)

delivered.drop(
    columns=["base_order_id"],
    inplace=True
)

# -------------------------------------------------
# 10. CREATE NIGHT / DAY CLASSIFICATION
# -------------------------------------------------

delivered["hour"] = delivered["created_at"].dt.hour

delivered["hour_band"] = delivered["hour"].apply(
    lambda x: "Night" if 0 <= x < 4 else "Day"
)

# -------------------------------------------------
# 11. SAVE CLEANED DATA
# -------------------------------------------------

output_file = os.path.join(
    OUTPUT_DIR,
    "cleaned_orders.csv"
)

delivered.to_csv(output_file, index=False)

# -------------------------------------------------
# 12. CREATE DATA QUALITY AUDIT
# -------------------------------------------------

audit = pd.DataFrame({
    "metric": [
        "Raw order rows",
        "UTC timestamp rows",
        "Duplicate rows removed",
        "Test orders removed",
        "Refund records",
        "Delivered orders after cleaning"
    ],
    "count": [
        raw_count,
        utc_count,
        duplicate_count,
        test_count,
        len(refunds),
        len(delivered)
    ]
})

audit.to_csv(
    os.path.join(OUTPUT_DIR, "data_quality_audit.csv"),
    index=False
)

# -------------------------------------------------
# 13. DISPLAY FINAL RESULTS
# -------------------------------------------------

print("\n" + "=" * 60)
print("DATA CLEANING COMPLETED")
print("=" * 60)

print("Final delivered orders:", len(delivered))
print("Cities:", delivered["city"].unique())
print("\nNight / Day distribution:")
print(delivered["hour_band"].value_counts())

print("\nMissing timestamps:", delivered["created_at"].isna().sum())

print("\nFiles saved:")
print("1. cleaned_orders.csv")
print("2. data_quality_audit.csv")

print("\nCleaning completed successfully!")
