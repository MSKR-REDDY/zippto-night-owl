
-- ============================================================
-- ZIPPTO NIGHT OWL - ADVANCED SQL ANALYTICS
-- Database: SQLite
-- Analysis launch date: 2026-09-28
-- ============================================================


-- QUERY: customer_rfm

WITH customer_metrics AS (
    SELECT
        customer_id,
        COUNT(*) AS frequency,
        ROUND(SUM(net_gmv), 2) AS monetary_value,
        CAST(
            julianday(
                (SELECT date(MAX(created_at), '+1 day')
                 FROM cleaned_orders
                 WHERE date(created_at) >= '2026-09-28')
            ) -
            julianday(MAX(date(created_at)))
            AS INTEGER
        ) AS recency_days
    FROM cleaned_orders
    WHERE date(created_at) >= '2026-09-28'
    GROUP BY customer_id
),

rfm_scores AS (
    SELECT
        *,
        NTILE(4) OVER (ORDER BY recency_days DESC) AS r_score,
        NTILE(4) OVER (ORDER BY frequency ASC) AS f_score,
        NTILE(4) OVER (ORDER BY monetary_value ASC) AS m_score
    FROM customer_metrics
)

SELECT
    customer_id,
    recency_days,
    frequency,
    monetary_value,
    r_score,
    f_score,
    m_score,
    CASE
        WHEN r_score >= 3 AND f_score >= 3 AND m_score >= 3
            THEN 'Champions'
        WHEN f_score >= 3 AND r_score >= 2
            THEN 'Loyal Customers'
        WHEN r_score >= 3 AND f_score <= 2
            THEN 'Potential Loyalists'
        WHEN r_score <= 2 AND f_score >= 3
            THEN 'At Risk'
        ELSE 'Needs Attention'
    END AS customer_segment
FROM rfm_scores
ORDER BY monetary_value DESC;


-- QUERY: cohort_retention

WITH first_purchase AS (
    SELECT
        customer_id,
        MIN(date(created_at)) AS first_order_date
    FROM cleaned_orders
    WHERE date(created_at) >= '2026-09-28'
    GROUP BY customer_id
),

customer_cohorts AS (
    SELECT
        customer_id,
        strftime('%Y-%m', first_order_date) AS cohort_month,
        CAST(strftime('%Y', first_order_date) AS INTEGER) * 12
          + CAST(strftime('%m', first_order_date) AS INTEGER) AS cohort_index
    FROM first_purchase
),

monthly_activity AS (
    SELECT DISTINCT
        customer_id,
        strftime('%Y-%m', date(created_at)) AS activity_month,
        CAST(strftime('%Y', date(created_at)) AS INTEGER) * 12
          + CAST(strftime('%m', date(created_at)) AS INTEGER) AS activity_index
    FROM cleaned_orders
    WHERE date(created_at) >= '2026-09-28'
),

cohort_sizes AS (
    SELECT
        cohort_month,
        COUNT(DISTINCT customer_id) AS cohort_size
    FROM customer_cohorts
    GROUP BY cohort_month
),

retention AS (
    SELECT
        c.cohort_month,
        a.activity_month,
        a.activity_index - c.cohort_index AS month_number,
        COUNT(DISTINCT a.customer_id) AS active_customers
    FROM customer_cohorts c
    JOIN monthly_activity a
        ON c.customer_id = a.customer_id
    GROUP BY
        c.cohort_month,
        a.activity_month,
        a.activity_index - c.cohort_index
)

SELECT
    r.cohort_month,
    r.activity_month,
    r.month_number,
    r.active_customers,
    s.cohort_size,
    ROUND(
        100.0 * r.active_customers / NULLIF(s.cohort_size, 0),
        2
    ) AS retention_percentage
FROM retention r
JOIN cohort_sizes s
    ON r.cohort_month = s.cohort_month
ORDER BY r.cohort_month, r.month_number;


-- QUERY: city_performance

WITH city_metrics AS (
    SELECT
        city,
        COUNT(*) AS total_orders,
        ROUND(SUM(net_gmv), 2) AS total_net_gmv,
        ROUND(AVG(net_gmv), 2) AS average_net_gmv_per_order,
        SUM(CASE WHEN hour_band = 'Night' THEN 1 ELSE 0 END)
            AS night_orders,
        ROUND(
            100.0 * SUM(CASE WHEN hour_band = 'Night' THEN 1 ELSE 0 END)
            / NULLIF(COUNT(*), 0),
            2
        ) AS night_order_percentage
    FROM cleaned_orders
    WHERE date(created_at) >= '2026-09-28'
    GROUP BY city
)

SELECT
    *,
    RANK() OVER (ORDER BY total_net_gmv DESC) AS revenue_rank
FROM city_metrics
ORDER BY revenue_rank;


-- QUERY: hourly_performance

WITH hourly_metrics AS (
    SELECT
        hour,
        hour_band,
        COUNT(*) AS total_orders,
        ROUND(AVG(gmv), 2) AS average_order_value,
        ROUND(SUM(net_gmv), 2) AS total_net_gmv,
        SUM(
            CASE
                WHEN delivered_minutes <= promised_minutes THEN 1
                ELSE 0
            END
        ) AS on_time_orders
    FROM cleaned_orders
    WHERE date(created_at) >= '2026-09-28'
    GROUP BY hour, hour_band
)

SELECT
    *,
    ROUND(
        100.0 * on_time_orders / NULLIF(total_orders, 0),
        2
    ) AS on_time_percentage,
    RANK() OVER (ORDER BY total_orders DESC) AS order_volume_rank
FROM hourly_metrics
ORDER BY hour;
