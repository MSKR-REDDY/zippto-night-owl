
import sqlite3
import pandas as pd

DB_PATH = "database/zippto_night_owl.db"

conn = sqlite3.connect(DB_PATH)

query = """
WITH night_customers AS (
    SELECT DISTINCT customer_id
    FROM cleaned_orders
    WHERE hour_band = 'Night'
      AND created_at >= '2026-09-28'
),
customer_orders AS (
    SELECT
        o.customer_id,

        COUNT(*) AS total_orders,

        SUM(
            CASE WHEN o.hour_band = 'Night' THEN 1 ELSE 0 END
        ) AS night_orders,

        SUM(
            CASE WHEN o.hour_band = 'Day' THEN 1 ELSE 0 END
        ) AS day_orders,

        ROUND(
            SUM(
                CASE WHEN o.hour_band = 'Day' THEN o.gmv ELSE 0 END
            ), 2
        ) AS daytime_gmv

    FROM cleaned_orders o

    INNER JOIN night_customers n
        ON o.customer_id = n.customer_id

    WHERE o.created_at >= '2026-09-28'

    GROUP BY o.customer_id
)

SELECT
    COUNT(*) AS night_and_day_customers,
    SUM(night_orders) AS total_night_orders,
    SUM(day_orders) AS total_day_orders,
    ROUND(AVG(day_orders), 2) AS avg_day_orders_per_customer,
    ROUND(SUM(daytime_gmv), 2) AS total_daytime_gmv

FROM customer_orders;
"""

result = pd.read_sql_query(query, conn)

conn.close()

print("\n==============================================")
print("NIGHT CUSTOMERS - DAYTIME ORDER ANALYSIS")
print("==============================================")

print(result.to_string(index=False))

result.to_csv(
    "outputs/bonus_night_customers_day_orders.csv",
    index=False
)

print("\nOutput saved successfully!")
print("File: outputs/bonus_night_customers_day_orders.csv")
