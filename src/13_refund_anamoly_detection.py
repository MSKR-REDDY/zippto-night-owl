
import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

INPUT_FILE = "data/processed_output/cleaned_orders.csv"
OUTPUT_DIR = "outputs"
LAUNCH_DATE = "2026-09-28"

os.makedirs(OUTPUT_DIR, exist_ok=True)

print("=" * 65)
print("ZIPPTO NIGHT OWL - REFUND ANOMALY DETECTION")
print("=" * 65)

# 1. Load cleaned order data
df = pd.read_csv(INPUT_FILE)

required_columns = [
    "order_id",
    "city",
    "created_at",
    "hour",
    "hour_band",
    "gmv",
    "discount",
    "delivery_fee",
    "promised_minutes",
    "delivered_minutes",
    "refunded_gmv"
]

missing = [col for col in required_columns if col not in df.columns]

if missing:
    raise ValueError(f"Missing required columns: {missing}")

# 2. Convert data types
df["created_at"] = pd.to_datetime(
    df["created_at"],
    errors="coerce"
)

numeric_columns = [
    "hour",
    "gmv",
    "discount",
    "delivery_fee",
    "promised_minutes",
    "delivered_minutes",
    "refunded_gmv"
]

for col in numeric_columns:
    df[col] = pd.to_numeric(df[col], errors="coerce")

df = df.dropna(subset=["created_at", "refunded_gmv"])

# 3. Filter orders since launch
df = df[
    df["created_at"] >= pd.Timestamp(LAUNCH_DATE)
].copy()

# 4. Keep orders with a positive refund
refunds = df[df["refunded_gmv"] > 0].copy()

if len(refunds) < 20:
    raise ValueError("Not enough refund records for anomaly detection.")

print(f"\nOrders since launch: {len(df):,}")
print(f"Refunded orders since launch: {len(refunds):,}")

# 5. Build analytical features
refunds["refund_to_gmv_ratio"] = np.where(
    refunds["gmv"] > 0,
    refunds["refunded_gmv"] / refunds["gmv"],
    0
)

refunds["discount_ratio"] = np.where(
    refunds["gmv"] > 0,
    refunds["discount"] / refunds["gmv"],
    0
)

refunds["delivery_delay_minutes"] = (
    refunds["delivered_minutes"] - refunds["promised_minutes"]
)

refunds["delivery_delay_minutes"] = (
    refunds["delivery_delay_minutes"].fillna(0)
)

refunds["is_late"] = (
    refunds["delivery_delay_minutes"] > 0
).astype(int)

# 6. Prepare numerical and categorical features
feature_columns = [
    "gmv",
    "discount",
    "delivery_fee",
    "refunded_gmv",
    "refund_to_gmv_ratio",
    "discount_ratio",
    "hour",
    "promised_minutes",
    "delivered_minutes",
    "delivery_delay_minutes",
    "is_late"
]

model_data = refunds[feature_columns].copy()

# Add city and hour-band information
categorical_data = pd.get_dummies(
    refunds[["city", "hour_band"]],
    columns=["city", "hour_band"],
    dtype=int
)

model_data = pd.concat(
    [model_data.reset_index(drop=True),
     categorical_data.reset_index(drop=True)],
    axis=1
)

model_data = model_data.replace(
    [np.inf, -np.inf],
    np.nan
)

model_data = model_data.fillna(
    model_data.median(numeric_only=True)
).fillna(0)

# 7. Standardise model features
scaler = StandardScaler()
X_scaled = scaler.fit_transform(model_data)

# 8. Train Isolation Forest
model = IsolationForest(
    n_estimators=300,
    contamination=0.03,
    random_state=42,
    n_jobs=-1
)

predictions = model.fit_predict(X_scaled)

# 9. Attach anomaly results
refunds["anomaly_prediction"] = predictions

refunds["anomaly_status"] = np.where(
    predictions == -1,
    "Anomaly - Review",
    "Normal Pattern"
)

refunds["anomaly_score"] = model.decision_function(
    X_scaled
)

refunds["refund_to_gmv_ratio"] = (
    refunds["refund_to_gmv_ratio"].round(4)
)

# 10. Save all refund analysis results
refunds.to_csv(
    os.path.join(
        OUTPUT_DIR,
        "refund_anomaly_results.csv"
    ),
    index=False
)

# 11. Save only flagged transactions
anomalies = refunds[
    refunds["anomaly_prediction"] == -1
].copy()

anomalies = anomalies.sort_values(
    "anomaly_score",
    ascending=True
)

anomalies.to_csv(
    os.path.join(
        OUTPUT_DIR,
        "refund_anomalies_for_review.csv"
    ),
    index=False
)

# 12. Create city-level anomaly summary
city_summary = (
    refunds.groupby("city")
    .agg(
        refund_orders=("order_id", "count"),
        total_refunded_gmv=("refunded_gmv", "sum"),
        average_refund=("refunded_gmv", "mean"),
        flagged_orders=("anomaly_prediction",
                        lambda x: (x == -1).sum())
    )
    .reset_index()
)

city_summary["anomaly_percentage"] = (
    city_summary["flagged_orders"]
    / city_summary["refund_orders"]
    * 100
).round(2)

city_summary = city_summary.round(2)

city_summary.to_csv(
    os.path.join(
        OUTPUT_DIR,
        "refund_anomaly_city_summary.csv"
    ),
    index=False
)

# 13. Create visualisation
plt.figure(figsize=(10, 6))

normal = refunds[
    refunds["anomaly_prediction"] == 1
]

flagged = refunds[
    refunds["anomaly_prediction"] == -1
]

plt.scatter(
    normal["gmv"],
    normal["refunded_gmv"],
    alpha=0.35,
    s=15,
    label="Normal pattern"
)

plt.scatter(
    flagged["gmv"],
    flagged["refunded_gmv"],
    alpha=0.75,
    s=25,
    label="Flagged for review"
)

plt.title("Refund Anomaly Detection")
plt.xlabel("Original Order GMV (INR)")
plt.ylabel("Refund Amount (INR)")
plt.legend()
plt.tight_layout()

plt.savefig(
    os.path.join(
        OUTPUT_DIR,
        "refund_anomaly_visualisation.png"
    ),
    dpi=150
)

plt.close()

# 14. Print summary
print("\nANOMALY DETECTION SUMMARY")

print(f"Refund transactions analysed: {len(refunds):,}")
print(f"Flagged transactions: {len(anomalies):,}")

print(
    "Flagged percentage:",
    round(len(anomalies) / len(refunds) * 100, 2),
    "%"
)

print("\nCITY-LEVEL SUMMARY")
print(city_summary.to_string(index=False))

print("\nOUTPUT FILES CREATED:")
print("1. refund_anomaly_results.csv")
print("2. refund_anomalies_for_review.csv")
print("3. refund_anomaly_city_summary.csv")
print("4. refund_anomaly_visualisation.png")

print("\nREFUND ANOMALY DETECTION COMPLETED!")
