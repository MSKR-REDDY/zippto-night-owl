
import pandas as pd
import os
# Project paths
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
OUTPUT_DIR = os.path.join(DATA_DIR, "processed_output")
os.makedirs(OUTPUT_DIR, exist_ok=True)
# Load raw orders
orders = pd.read_csv(os.path.join(DATA_DIR, "orders.csv"))
print("=" * 60)
print("ZIPPT0 NIGHT OWL - DATA QUALITY INSPECTION")
print("=" * 60)
# 1. Dataset dimensions
print("\n1. DATASET SIZE")
print("Total rows:", len(orders))
print("Total columns:", len(orders.columns))
# 2. Missing values
print("\n2. MISSING VALUES")
print(orders.isnull().sum())
# 3. Duplicate order IDs
print("\n3. DUPLICATE ORDER IDs")
print("Duplicate rows to remove:",
      orders["order_id"].duplicated().sum())
print("Unique duplicated order IDs:",
      orders.loc[
          orders["order_id"].duplicated(keep=False),
          "order_id"
      ].nunique())
# 4. Status distribution
print("\n4. ORDER STATUS")
print(orders["status"].value_counts(dropna=False))
# 5. Test orders
print("\n5. TEST ORDERS")
print(orders["is_test"].value_counts(dropna=False))
# 6. City spelling variations
print("\n6. CITY VALUES")
print(orders["city"].value_counts(dropna=False))
# 7. Timestamp source distribution
print("\n7. TIMESTAMP SOURCE")
print(orders["source_system"].value_counts(dropna=False))
# 8. UTC timestamp count
utc_count = (
    orders["created_at"].astype(str).str.endswith("Z")
).sum()
print("\n8. UTC TIMESTAMPS")
print("Rows stamped in UTC:", utc_count)
# 9. Refund records
refunds = orders[orders["status"] == "REFUNDED"]
print("\n9. REFUND RECORDS")
print("Refund rows:", len(refunds))
print("Total refunded GMV:", refunds["gmv"].sum())
# 10. Negative GMV records
print("\n10. NEGATIVE GMV")
print("Negative GMV rows:", (orders["gmv"] < 0).sum())
# 11. Save profile
profile = pd.DataFrame({
    "column": orders.columns,
    "missing_values": orders.isnull().sum().values
})
profile.to_csv(
    os.path.join(OUTPUT_DIR, "data_quality_profile.csv"),
    index=False
)
print("\nProfile saved successfully!")
print("=" * 60)
