
import sqlite3
import pandas as pd
import numpy as np

DB_PATH = "database/zippto_night_owl.db"
OUTPUT_PATH = "outputs/night_order_4_week_forecast.csv"

conn = sqlite3.connect(DB_PATH)

query = """
SELECT
    created_at,
    COUNT(*) AS night_orders
FROM cleaned_orders
WHERE hour_band = 'Night'
  AND created_at >= '2026-09-28'
GROUP BY DATE(created_at)
ORDER BY DATE(created_at);
"""

daily = pd.read_sql_query(query, conn)
conn.close()

# Prepare daily time series
daily["date"] = pd.to_datetime(daily["created_at"]).dt.normalize()

daily = (
    daily[["date", "night_orders"]]
    .set_index("date")
    .asfreq("D", fill_value=0)
)

if len(daily) < 28:
    raise ValueError("At least 28 days of data are required.")

# Use the most recent 28 days to calculate weekday averages
recent = daily.tail(28).copy()
overall_average = recent["night_orders"].mean()

weekday_average = recent.groupby(
    recent.index.dayofweek
)["night_orders"].mean()

weekday_std = recent.groupby(
    recent.index.dayofweek
)["night_orders"].std().fillna(0)

# Forecast the next 28 days
last_date = daily.index.max()
future_dates = pd.date_range(
    start=last_date + pd.Timedelta(days=1),
    periods=28,
    freq="D"
)

forecast_rows = []

for forecast_date in future_dates:
    weekday = forecast_date.dayofweek

    predicted = weekday_average.get(
        weekday, overall_average
    )

    variation = weekday_std.get(weekday, 0)

    lower = max(0, predicted - 1.96 * variation)
    upper = max(predicted, predicted + 1.96 * variation)

    forecast_rows.append({
        "date": forecast_date.date(),
        "weekday": forecast_date.day_name(),
        "forecast_night_orders": round(predicted),
        "lower_95_estimate": round(lower),
        "upper_95_estimate": round(upper)
    })

forecast = pd.DataFrame(forecast_rows)

forecast.to_csv(OUTPUT_PATH, index=False)

print("\n==============================================")
print("ZIPPTO NIGHT OWL - 4 WEEK FORECAST")
print("==============================================")

print("\nRecent 28-day average night orders per day:")
print(round(recent["night_orders"].mean(), 2))

print("\n28-day forecast:")
print(forecast.to_string(index=False))

print("\nTotal forecast night orders:")
print(int(forecast["forecast_night_orders"].sum()))

print("\nForecast saved successfully!")
print(OUTPUT_PATH)
