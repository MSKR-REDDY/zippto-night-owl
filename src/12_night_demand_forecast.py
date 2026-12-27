
import os
import warnings
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error

warnings.filterwarnings("ignore")

INPUT_FILE = "data/processed_output/cleaned_orders.csv"
OUTPUT_DIR = "outputs"

LAUNCH_DATE = "2026-09-28"
FORECAST_DAYS = 28

os.makedirs(OUTPUT_DIR, exist_ok=True)

print("=" * 65)
print("ZIPPTO NIGHT OWL - NIGHT DEMAND FORECASTING")
print("=" * 65)

# 1. Load cleaned orders
df = pd.read_csv(INPUT_FILE)

required_columns = ["created_at", "hour_band", "order_id"]

missing = [c for c in required_columns if c not in df.columns]

if missing:
    raise ValueError(f"Missing columns in cleaned data: {missing}")

df["created_at"] = pd.to_datetime(
    df["created_at"],
    errors="coerce"
)

df = df.dropna(subset=["created_at"])

# 2. Filter launch-period night orders
df = df[
    (df["created_at"] >= pd.Timestamp(LAUNCH_DATE))
    & (df["hour_band"].astype(str).str.lower() == "night")
].copy()

if df.empty:
    raise ValueError("No night orders found after the launch date.")

# 3. Aggregate orders by calendar date
df["date"] = df["created_at"].dt.normalize()

daily = (
    df.groupby("date")["order_id"]
    .nunique()
    .rename("night_orders")
    .to_frame()
)

# Include dates with zero orders
date_range = pd.date_range(
    daily.index.min(),
    daily.index.max(),
    freq="D"
)

daily = daily.reindex(date_range, fill_value=0)
daily.index.name = "date"
daily = daily.reset_index()

daily["night_orders"] = daily["night_orders"].astype(int)

print(f"\nData start: {daily['date'].min().date()}")
print(f"Data end:   {daily['date'].max().date()}")
print(f"Days available: {len(daily)}")
print(f"Total night orders: {daily['night_orders'].sum():,}")

# 4. Create time-based features
def create_features(data):
    result = data.copy()

    result["day_of_week"] = result["date"].dt.dayofweek
    result["day_of_month"] = result["date"].dt.day
    result["trend"] = np.arange(len(result))

    result["lag_1"] = result["night_orders"].shift(1)
    result["lag_7"] = result["night_orders"].shift(7)

    result["rolling_7_mean"] = (
        result["night_orders"]
        .shift(1)
        .rolling(window=7)
        .mean()
    )

    return result


featured = create_features(daily)
featured = featured.dropna().reset_index(drop=True)

if len(featured) < 20:
    raise ValueError(
        "Not enough daily observations after feature creation."
    )

FEATURES = [
    "day_of_week",
    "day_of_month",
    "trend",
    "lag_1",
    "lag_7",
    "rolling_7_mean"
]

X = featured[FEATURES]
y = featured["night_orders"]

# 5. Chronological train/test split
split_index = int(len(featured) * 0.80)

X_train = X.iloc[:split_index]
X_test = X.iloc[split_index:]

y_train = y.iloc[:split_index]
y_test = y.iloc[split_index:]

test_dates = featured["date"].iloc[split_index:]

print(f"\nTraining observations: {len(X_train)}")
print(f"Testing observations:  {len(X_test)}")

# 6. Seasonal naive baseline
baseline_predictions = X_test["lag_7"].values

# 7. Train Random Forest
model = RandomForestRegressor(
    n_estimators=300,
    max_depth=5,
    min_samples_leaf=2,
    random_state=42,
    n_jobs=-1
)

model.fit(X_train, y_train)

rf_predictions = model.predict(X_test)
rf_predictions = np.maximum(0, rf_predictions)

# 8. Evaluate models
def calculate_metrics(actual, predicted):
    return {
        "MAE": mean_absolute_error(actual, predicted),
        "RMSE": np.sqrt(mean_squared_error(actual, predicted))
    }


baseline_metrics = calculate_metrics(
    y_test,
    baseline_predictions
)

rf_metrics = calculate_metrics(
    y_test,
    rf_predictions
)

comparison = pd.DataFrame([
    {
        "model": "Seasonal Naive (7-day lag)",
        **baseline_metrics
    },
    {
        "model": "Random Forest",
        **rf_metrics
    }
])

comparison["MAE"] = comparison["MAE"].round(2)
comparison["RMSE"] = comparison["RMSE"].round(2)

comparison.to_csv(
    os.path.join(OUTPUT_DIR, "night_forecast_model_comparison.csv"),
    index=False
)

print("\nMODEL COMPARISON")
print(comparison.to_string(index=False))

# 9. Save test predictions
test_results = pd.DataFrame({
    "date": test_dates.values,
    "actual_orders": y_test.values,
    "seasonal_naive_prediction": baseline_predictions,
    "random_forest_prediction": rf_predictions
})

test_results.to_csv(
    os.path.join(OUTPUT_DIR, "night_forecast_test_results.csv"),
    index=False
)

# 10. Train final model on all available observations
final_model = RandomForestRegressor(
    n_estimators=300,
    max_depth=5,
    min_samples_leaf=2,
    random_state=42,
    n_jobs=-1
)

final_model.fit(X, y)

# 11. Recursively forecast 28 days after data cutoff
history = daily.copy()
future_rows = []

for step in range(1, FORECAST_DAYS + 1):

    next_date = history["date"].iloc[-1] + pd.Timedelta(days=1)

    lag_1 = history["night_orders"].iloc[-1]
    lag_7 = history["night_orders"].iloc[-7]
    rolling_7_mean = history["night_orders"].tail(7).mean()

    features = pd.DataFrame([{
        "day_of_week": next_date.dayofweek,
        "day_of_month": next_date.day,
        "trend": len(history),
        "lag_1": lag_1,
        "lag_7": lag_7,
        "rolling_7_mean": rolling_7_mean
    }])

    prediction = float(final_model.predict(features[FEATURES])[0])
    prediction = max(0, prediction)

    # Keep the prediction as a fractional expected count
    future_rows.append({
        "date": next_date,
        "forecast_night_orders": round(prediction, 2)
    })

    history = pd.concat([
        history,
        pd.DataFrame([{
            "date": next_date,
            "night_orders": prediction
        }])
    ], ignore_index=True)

forecast = pd.DataFrame(future_rows)

forecast.to_csv(
    os.path.join(OUTPUT_DIR, "night_order_ml_forecast.csv"),
    index=False
)

# 12. Plot historical orders and forecast
plt.figure(figsize=(12, 6))

plt.plot(
    daily["date"],
    daily["night_orders"],
    label="Actual night orders"
)

plt.plot(
    forecast["date"],
    forecast["forecast_night_orders"],
    label="Random Forest forecast"
)

plt.axvline(
    daily["date"].max(),
    linestyle="--",
    label="Dataset cutoff"
)

plt.title("Zippto Night Owl - 28-Day Night Demand Forecast")
plt.xlabel("Date")
plt.ylabel("Night orders")
plt.legend()
plt.xticks(rotation=45)
plt.tight_layout()

plt.savefig(
    os.path.join(OUTPUT_DIR, "night_demand_ml_forecast.png"),
    dpi=150
)

plt.close()

# 13. Display forecast summary
print("\nFORECAST SUMMARY")
print(f"Dataset cutoff: {daily['date'].max().date()}")
print(f"Forecast start: {forecast['date'].min().date()}")
print(f"Forecast end:   {forecast['date'].max().date()}")
print(
    "Expected orders over 28 days:",
    round(forecast["forecast_night_orders"].sum())
)

print(
    "Average expected orders per day:",
    round(forecast["forecast_night_orders"].mean(), 2)
)

print("\nFORECAST COMPLETED SUCCESSFULLY!")

print("\nFILES CREATED:")
print("1. night_forecast_model_comparison.csv")
print("2. night_forecast_test_results.csv")
print("3. night_order_ml_forecast.csv")
print("4. night_demand_ml_forecast.png")
