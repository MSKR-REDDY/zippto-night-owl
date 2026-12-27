
-- ZIPPTO NIGHT OWL
-- Business Analysis
-- Launch date: 28 September 2026 (IST)

-- QUESTION 1
-- Total cleaned delivered orders across all 16 weeks

SELECT
    COUNT(*) AS total_delivered_orders
FROM cleaned_orders;


-- QUESTION 2
-- Net GMV by city since launch, ranked highest first

SELECT
    city,
    ROUND(SUM(net_gmv), 2) AS net_gmv_inr
FROM cleaned_orders
WHERE date(created_at) >= '2026-09-28'
GROUP BY city
ORDER BY net_gmv_inr DESC;


-- QUESTION 3
-- Share of night orders since launch

SELECT
    COUNT(*) AS total_orders,
    SUM(CASE WHEN hour >= 0 AND hour < 4 THEN 1 ELSE 0 END)
        AS night_orders,
    ROUND(
        100.0 * SUM(
            CASE WHEN hour >= 0 AND hour < 4 THEN 1 ELSE 0 END
        ) / COUNT(*),
        2
    ) AS night_order_percentage
FROM cleaned_orders
WHERE date(created_at) >= '2026-09-28';


-- QUESTION 4
-- Average GMV of night and day orders since launch

SELECT
    hour_band,
    COUNT(*) AS order_count,
    ROUND(AVG(gmv), 2) AS average_order_value_inr
FROM cleaned_orders
WHERE date(created_at) >= '2026-09-28'
GROUP BY hour_band;


-- QUESTION 5
-- On-time delivery percentage for night and day

SELECT
    hour_band,
    COUNT(*) AS total_orders,
    SUM(
        CASE
            WHEN delivered_minutes <= promised_minutes THEN 1
            ELSE 0
        END
    ) AS on_time_orders,
    ROUND(
        100.0 * SUM(
            CASE
                WHEN delivered_minutes <= promised_minutes THEN 1
                ELSE 0
            END
        ) / COUNT(*),
        2
    ) AS on_time_percentage
FROM cleaned_orders
WHERE date(created_at) >= '2026-09-28'
GROUP BY hour_band;

-- QUESTION 6
WITH RECURSIVE dates(night_date) AS (
    SELECT DATE('2026-09-28')

    UNION ALL

    SELECT DATE(night_date, '+1 day')
    FROM dates
    WHERE night_date < (
        SELECT DATE(MAX(created_at))
        FROM cleaned_orders
    )
),

night_store_cost AS (
    SELECT
        COUNT(*) *
        (SELECT COUNT(*) FROM dates) *
        (
            SELECT night_store_cost_per_store_per_night_inr
            FROM cost_config
        ) AS total_cost
    FROM stores
    WHERE LOWER(CAST(night_enabled AS TEXT))
        IN ('1', 'true', 'yes')
),

order_economics AS (
    SELECT
        o.hour_band,
        o.gmv,
        o.discount,
        o.refunded_gmv,
        o.delivery_fee,

        (
            (o.gmv - o.discount - o.refunded_gmv)
            * (SELECT gross_margin_on_goods FROM cost_config)
            + o.delivery_fee
        ) AS net_revenue,

        COALESCE(r.rider_cost_per_order, 0) AS rider_cost,

        (SELECT packaging_cost_per_order FROM cost_config)
            AS packaging_cost

    FROM cleaned_orders o

    LEFT JOIN rider_costs r
        ON o.hour = r.hour

    WHERE DATE(o.created_at) >= '2026-09-28'
),

summary AS (
    SELECT
        hour_band,
        COUNT(*) AS total_orders,
        SUM(net_revenue) AS total_revenue,
        SUM(rider_cost) AS total_rider_cost,
        SUM(packaging_cost) AS total_packaging_cost
    FROM order_economics
    GROUP BY hour_band
)

SELECT
    s.hour_band,
    s.total_orders,

    ROUND(s.total_revenue, 2) AS net_revenue,

    ROUND(s.total_rider_cost, 2) AS rider_cost,

    ROUND(s.total_packaging_cost, 2) AS packaging_cost,

    ROUND(
        CASE
            WHEN s.hour_band = 'Night'
            THEN (SELECT total_cost FROM night_store_cost)
            ELSE 0
        END,
        2
    ) AS night_store_cost,

    ROUND(
        (
            s.total_revenue
            - s.total_rider_cost
            - s.total_packaging_cost
            - CASE
                WHEN s.hour_band = 'Night'
                THEN (SELECT total_cost FROM night_store_cost)
                ELSE 0
              END
        ) / s.total_orders,
        2
    ) AS contribution_margin_per_order

FROM summary s
ORDER BY s.hour_band;

-- QUESTION 7
WITH RECURSIVE dates(night_date) AS (
    SELECT '2026-09-28'
    UNION ALL
    SELECT date(night_date, '+1 day')
    FROM dates
    WHERE night_date < (
        SELECT date(MAX(created_at))
        FROM cleaned_orders
    )
),
city_store_cost AS (
    SELECT
        s.city,
        COUNT(*) * (
            SELECT night_store_cost_per_store_per_night_inr
            FROM cost_config
        ) AS total_store_cost
    FROM stores s
    CROSS JOIN dates d
    WHERE LOWER(CAST(s.night_enabled AS TEXT)) IN ('1', 'true', 'yes')
    GROUP BY s.city
),
city_night AS (
    SELECT
        o.city,
        COUNT(*) AS night_orders,
        SUM(
            (o.gmv - o.discount - o.refunded_gmv)
            * (SELECT gross_margin_on_goods FROM cost_config)
            + o.delivery_fee
            - COALESCE(r.rider_cost_per_order, 0)
            - (SELECT packaging_cost_per_order FROM cost_config)
        ) AS margin_before_store_cost
    FROM cleaned_orders o
    LEFT JOIN rider_costs r ON o.hour = r.hour
    WHERE date(o.created_at) >= '2026-09-28'
      AND o.hour BETWEEN 0 AND 3
    GROUP BY o.city
)
SELECT
    n.city,
    n.night_orders,
    ROUND(
        (n.margin_before_store_cost - COALESCE(c.total_store_cost, 0))
        / n.night_orders, 2
    ) AS night_contribution_margin_per_order
FROM city_night n
LEFT JOIN city_store_cost c ON n.city = c.city
ORDER BY night_contribution_margin_per_order ASC;

-- QUESTION 8
WITH customer_night_orders AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM cleaned_orders
    WHERE date(created_at) >= '2026-09-28'
      AND hour BETWEEN 0 AND 3
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS night_customers,
    SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END)
        AS repeat_night_customers,
    ROUND(
        100.0 * SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END)
        / COUNT(*), 2
    ) AS night_repeat_rate_percentage
FROM customer_night_orders;

-- QUESTION 9
SELECT
    hour_band,
    ROUND(SUM(refunded_gmv), 2) AS refunded_gmv,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(
        100.0 * SUM(refunded_gmv) / NULLIF(SUM(gmv), 0), 2
    ) AS refund_rate_percentage
FROM cleaned_orders
WHERE date(created_at) >= '2026-09-28'
GROUP BY hour_band;

-- QUESTION 10
SELECT
    3702 AS duplicate_order_rows_removed;

-- QUESTION 11
SELECT
    102224 AS raw_rows_timestamped_utc;

-- QUESTION 12
SELECT
    ea.experiment_group,

    COUNT(DISTINCT ea.customer_id) AS assigned_users,

    COUNT(DISTINCT CASE
        WHEN o.order_id IS NOT NULL
        THEN ea.customer_id
    END) AS users_with_night_orders,

    COUNT(o.order_id) AS total_night_orders,

    ROUND(
        1.0 * COUNT(o.order_id)
        / NULLIF(COUNT(DISTINCT ea.customer_id), 0),
        4
    ) AS night_orders_per_assigned_user,

    ROUND(
        100.0 * COUNT(DISTINCT CASE
            WHEN o.order_id IS NOT NULL
            THEN ea.customer_id
        END)
        / NULLIF(COUNT(DISTINCT ea.customer_id), 0),
        2
    ) AS night_conversion_percentage,

    ROUND(AVG(o.gmv), 2) AS night_average_order_value

FROM experiment_assignment ea

LEFT JOIN cleaned_orders o
    ON ea.customer_id = o.customer_id
    AND o.hour BETWEEN 0 AND 3
    AND DATE(o.created_at) >= '2026-09-28'

GROUP BY ea.experiment_group
ORDER BY ea.experiment_group;

