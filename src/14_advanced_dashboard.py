from pathlib import Path
import sqlite3

import pandas as pd
import streamlit as st
import plotly.express as px


# =========================================================
# CONFIGURATION
# =========================================================

PROJECT_DIR = Path(__file__).resolve().parents[1]
DB_PATH = PROJECT_DIR / "database" / "zippto_night_owl.db"
OUTPUT_DIR = PROJECT_DIR / "outputs"

LAUNCH_DATE = pd.Timestamp("2026-09-28")

st.set_page_config(
    page_title="Zippto Night Owl | Advanced Analytics",
    page_icon="Z",
    layout="wide"
)


# =========================================================
# DATA LOADING
# =========================================================

@st.cache_data
def load_dashboard_data():
    conn = sqlite3.connect(DB_PATH)

    orders = pd.read_sql_query(
        "SELECT * FROM cleaned_orders", conn
    )

    stores = pd.read_sql_query(
        "SELECT * FROM stores", conn
    )

    assignments = pd.read_sql_query(
        """
        SELECT customer_id, experiment_group
        FROM experiment_assignment
        """,
        conn
    )

    rider_costs = pd.read_sql_query(
        "SELECT * FROM rider_costs", conn
    )

    config = pd.read_sql_query(
        "SELECT * FROM cost_config", conn
    )

    conn.close()

    orders["created_at"] = pd.to_datetime(
        orders["created_at"], errors="coerce"
    )

    orders = orders.dropna(subset=["created_at"]).copy()

    orders["date"] = orders["created_at"].dt.date
    orders["hour"] = pd.to_numeric(
        orders["hour"], errors="coerce"
    )

    orders = orders.merge(
        assignments,
        on="customer_id",
        how="left"
    )

    orders["experiment_group"] = (
        orders["experiment_group"].fillna("Not assigned")
    )

    orders = orders.merge(
        rider_costs,
        on="hour",
        how="left"
    )

    orders["rider_cost_per_order"] = (
        orders["rider_cost_per_order"].fillna(0)
    )

    settings = config.iloc[0]

    gross_margin = float(settings["gross_margin_on_goods"])
    packaging_cost = float(settings["packaging_cost_per_order"])
    night_store_cost = float(
        settings["night_store_cost_per_store_per_night_inr"]
    )

    orders["variable_margin"] = (
        (
            orders["gmv"]
            - orders["discount"]
            - orders["refunded_gmv"]
        ) * gross_margin
        + orders["delivery_fee"]
        - orders["rider_cost_per_order"]
        - packaging_cost
    )

    return (
        orders,
        stores,
        gross_margin,
        packaging_cost,
        night_store_cost
    )


@st.cache_data
def load_csv(filename):
    path = OUTPUT_DIR / filename

    if not path.exists():
        return pd.DataFrame()

    return pd.read_csv(path)


(
    all_orders,
    all_stores,
    gross_margin,
    packaging_cost,
    night_store_cost
) = load_dashboard_data()


# Advanced analytics outputs
rfm = load_csv("advanced_customer_rfm.csv")
cohorts = load_csv("advanced_cohort_retention.csv")
city_performance = load_csv("advanced_city_performance.csv")
hourly_performance = load_csv("advanced_hourly_performance.csv")

ml_segments = load_csv("customer_ml_segments.csv")
ml_profiles = load_csv("customer_ml_cluster_profiles.csv")
ml_metrics = load_csv("customer_clustering_model_metrics.csv")

unit_city = load_csv("unit_economics_by_city.csv")
unit_hour = load_csv("unit_economics_by_hour_band.csv")

forecast = load_csv("night_order_ml_forecast.csv")
forecast_comparison = load_csv("night_forecast_model_comparison.csv")
forecast_test = load_csv("night_forecast_test_results.csv")

experiment_summary = load_csv("experiment_group_summary.csv")

refund_summary = load_csv("refund_anomaly_city_summary.csv")
refund_review = load_csv("refund_anomalies_for_review.csv")


# =========================================================
# SIDEBAR NAVIGATION
# =========================================================

st.sidebar.title("Zippto Night Owl")

page = st.sidebar.radio(
    "Navigation",
    [
        "Executive Overview",
        "Customer Intelligence",
        "Cohort Retention",
        "Profitability",
        "Night Demand Forecast",
        "Refund Anomaly Monitoring"
    ]
)

st.sidebar.divider()
st.sidebar.subheader("Dashboard Filters")

# Use the launch period for the main business analysis.
orders = all_orders[
    all_orders["created_at"] >= LAUNCH_DATE
].copy()

min_date = orders["created_at"].min().date()
max_date = orders["created_at"].max().date()

date_range = st.sidebar.date_input(
    "Date range",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date
)

if not isinstance(date_range, (tuple, list)) or len(date_range) != 2:
    st.warning("Please select both a start date and an end date.")
    st.stop()

start_date, end_date = date_range

city_options = ["All"] + sorted(
    orders["city"].dropna().unique().tolist()
)

selected_city = st.sidebar.selectbox(
    "City",
    city_options
)

hour_options = ["All", "Night", "Day"]

selected_hour = st.sidebar.selectbox(
    "Hour band",
    hour_options
)

experiment_options = ["All"] + sorted(
    orders["experiment_group"].dropna().unique().tolist()
)

selected_experiment = st.sidebar.selectbox(
    "Experiment group",
    experiment_options
)


# =========================================================
# APPLY FILTERS
# =========================================================

filtered = orders[
    (orders["created_at"].dt.date >= start_date)
    & (orders["created_at"].dt.date <= end_date)
].copy()

if selected_city != "All":
    filtered = filtered[
        filtered["city"] == selected_city
    ]

if selected_hour != "All":
    filtered = filtered[
        filtered["hour_band"] == selected_hour
    ]

if selected_experiment != "All":
    filtered = filtered[
        filtered["experiment_group"] == selected_experiment
    ]


# =========================================================
# HEADER
# =========================================================

st.title("Zippto Night Owl")
st.caption(
    "Advanced analytics platform | Customer intelligence, "
    "profitability, forecasting and refund monitoring"
)

st.caption(
    f"Analysis period: {start_date} to {end_date}"
)


# =========================================================
# PAGE 1: EXECUTIVE OVERVIEW
# =========================================================

if page == "Executive Overview":

    st.header("Executive Overview")

    if filtered.empty:
        st.warning("No orders match the selected filters.")
        st.stop()

    total_orders = len(filtered)
    total_gmv = filtered["gmv"].sum()
    total_refunds = filtered["refunded_gmv"].sum()
    net_gmv = total_gmv - total_refunds

    average_order_value = filtered["gmv"].mean()

    on_time_orders = (
        filtered["delivered_minutes"]
        <= filtered["promised_minutes"]
    ).sum()

    on_time_percentage = (
        on_time_orders / total_orders * 100
    )

    variable_margin_total = filtered["variable_margin"].sum()

    # Fixed night costs are allocated only to the overall
    # business view, not to individual experiment groups.
    fixed_cost = 0

    if selected_experiment == "All" and selected_hour != "Day":

        night_stores = all_stores[
            all_stores["night_enabled"] == 1
        ].copy()

        if selected_city != "All":
            night_stores = night_stores[
                night_stores["city"] == selected_city
            ]

        number_of_days = (
            pd.Timestamp(end_date) - pd.Timestamp(start_date)
        ).days + 1

        fixed_cost = (
            len(night_stores)
            * number_of_days
            * night_store_cost
        )

    contribution_margin = (
        variable_margin_total - fixed_cost
    )

    margin_per_order = (
        contribution_margin / total_orders
    )

    night_orders = filtered[
        filtered["hour_band"] == "Night"
    ]

    night_customer_counts = (
        night_orders.groupby("customer_id")
        .size()
    )

    repeat_rate = (
        (night_customer_counts >= 2).mean() * 100
        if len(night_customer_counts) > 0
        else 0
    )

    # KPI row 1
    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Delivered Orders",
        f"{total_orders:,}"
    )

    c2.metric(
        "Net GMV",
        f"₹{net_gmv:,.0f}"
    )

    c3.metric(
        "Average Order Value",
        f"₹{average_order_value:,.2f}"
    )

    c4.metric(
        "On-Time Delivery",
        f"{on_time_percentage:.2f}%"
    )

    # KPI row 2
    c5, c6, c7, c8 = st.columns(4)

    c5.metric(
        "Variable Margin",
        f"₹{variable_margin_total:,.0f}"
    )

    c6.metric(
        "Fixed Night Store Cost",
        f"₹{fixed_cost:,.0f}"
    )

    c7.metric(
        "Contribution Margin / Order",
        f"₹{margin_per_order:,.2f}"
    )

    c8.metric(
        "Night Repeat Rate",
        f"{repeat_rate:.2f}%"
    )

    st.caption(
        "Fixed night store costs are excluded from experiment-group "
        "views. Variable margin is shown separately."
    )

    st.divider()

    # Daily trend
    st.subheader("Daily Order Trend")

    daily = (
        filtered.groupby(["date", "hour_band"])
        .size()
        .reset_index(name="orders")
    )

    fig_daily = px.line(
        daily,
        x="date",
        y="orders",
        color="hour_band",
        markers=True,
        title="Daily Orders: Night vs Day"
    )

    st.plotly_chart(
        fig_daily,
        use_container_width=True
    )

    # City performance
    st.subheader("City Performance")

    city_data = (
        filtered.groupby("city")
        .agg(
            orders=("order_id", "count"),
            net_gmv=("net_gmv", "sum"),
            variable_margin=("variable_margin", "sum")
        )
        .reset_index()
    )

    city_data["margin_per_order"] = (
        city_data["variable_margin"] / city_data["orders"]
    )

    fig_city = px.bar(
        city_data,
        x="city",
        y="margin_per_order",
        color="city",
        title="Variable Margin per Order by City",
        labels={
            "city": "City",
            "margin_per_order": "Variable Margin per Order (₹)"
        }
    )

    st.plotly_chart(
        fig_city,
        use_container_width=True
    )

    # Day and night comparison
    st.subheader("Night vs Day Performance")

    hour_data = (
        filtered.groupby("hour_band")
        .agg(
            orders=("order_id", "count"),
            average_gmv=("gmv", "mean"),
            average_delivery_time=("delivered_minutes", "mean"),
            variable_margin=("variable_margin", "sum")
        )
        .reset_index()
    )

    hour_data["variable_margin_per_order"] = (
        hour_data["variable_margin"] / hour_data["orders"]
    )

    st.dataframe(
        hour_data.round(2),
        use_container_width=True,
        hide_index=True
    )

    # Experiment results
    st.subheader("Free Delivery Experiment")

    if not experiment_summary.empty:
        st.dataframe(
            experiment_summary.round(3),
            use_container_width=True,
            hide_index=True
        )

    # Advanced city ranking
    st.subheader("City Ranking")

    if not city_performance.empty:
        st.dataframe(
            city_performance,
            use_container_width=True,
            hide_index=True
        )


# =========================================================
# PAGE 2: CUSTOMER INTELLIGENCE
# =========================================================

elif page == "Customer Intelligence":

    st.header("Customer Intelligence")

    st.markdown(
        "Customer segmentation using RFM analytics and "
        "K-Means clustering."
    )

    if not rfm.empty:

        st.subheader("RFM Customer Segments")

        segment_summary = (
            rfm.groupby("customer_segment")
            .agg(
                customers=("customer_id", "count"),
                average_orders=("frequency", "mean"),
                average_spend=("monetary_value", "mean"),
                average_recency=("recency_days", "mean")
            )
            .reset_index()
        )

        segment_summary["average_spend"] = (
            segment_summary["average_spend"].round(2)
        )

        st.dataframe(
            segment_summary.round(2),
            use_container_width=True,
            hide_index=True
        )

        fig_rfm = px.bar(
            segment_summary,
            x="customer_segment",
            y="customers",
            color="customer_segment",
            title="Customers by RFM Segment"
        )

        st.plotly_chart(
            fig_rfm,
            use_container_width=True
        )

    st.divider()

    if not ml_profiles.empty:

        st.subheader("K-Means Customer Segmentation")

        st.dataframe(
            ml_profiles.round(2),
            use_container_width=True,
            hide_index=True
        )

    if not ml_metrics.empty:

        st.subheader("Clustering Model Evaluation")

        st.dataframe(
            ml_metrics.round(4),
            use_container_width=True,
            hide_index=True
        )

        fig_silhouette = px.line(
            ml_metrics,
            x="clusters",
            y="silhouette_score",
            markers=True,
            title="Silhouette Score by Number of Clusters"
        )

        st.plotly_chart(
            fig_silhouette,
            use_container_width=True
        )

    st.subheader("Customer Segment Distribution")

    if not ml_segments.empty:

        cluster_counts = (
            ml_segments["cluster"]
            .value_counts()
            .sort_index()
            .reset_index()
        )

        cluster_counts.columns = [
            "cluster",
            "customers"
        ]

        fig_clusters = px.pie(
            cluster_counts,
            names="cluster",
            values="customers",
            title="K-Means Customer Distribution"
        )

        st.plotly_chart(
            fig_clusters,
            use_container_width=True
        )

    st.info(
        "RFM segments and K-Means clusters are analytical groupings. "
        "They describe observed behaviour and should not be treated "
        "as verified customer personalities."
    )


# =========================================================
# PAGE 3: COHORT RETENTION
# =========================================================

elif page == "Cohort Retention":

    st.header("Cohort Retention Analysis")

    st.markdown(
        "Track how customer activity changes after the month "
        "in which customers first placed an order."
    )

    if cohorts.empty:

        st.warning("Cohort retention data is not available.")

    else:

        st.subheader("Cohort Retention Table")

        retention_pivot = cohorts.pivot_table(
            index="cohort_month",
            columns="month_number",
            values="retention_percentage",
            aggfunc="mean"
        )

        retention_pivot.columns = [
            f"Month {int(column)}"
            for column in retention_pivot.columns
        ]

        st.dataframe(
            retention_pivot.round(2),
            use_container_width=True
        )

        st.subheader("Retention Heatmap")

        heatmap_data = cohorts.pivot_table(
            index="cohort_month",
            columns="month_number",
            values="retention_percentage",
            aggfunc="mean"
        )

        fig_heatmap = px.imshow(
            heatmap_data,
            text_auto=".1f",
            aspect="auto",
            labels={
                "x": "Months Since First Order",
                "y": "Customer Cohort",
                "color": "Retention %"
            },
            title="Monthly Customer Retention (%)"
        )

        st.plotly_chart(
            fig_heatmap,
            use_container_width=True
        )

        st.subheader("Cohort Details")

        st.dataframe(
            cohorts.round(2),
            use_container_width=True,
            hide_index=True
        )

    st.caption(
        "Cohort retention is based on the precomputed customer "
        "cohort analysis and is not recalculated by the city filter."
    )


# =========================================================
# PAGE 4: PROFITABILITY
# =========================================================

elif page == "Profitability":

    st.header("Profitability and Unit Economics")

    st.markdown(
        "Explore revenue, rider cost, packaging cost and "
        "contribution margin across cities and hour bands."
    )

    if not unit_hour.empty:

        st.subheader("Unit Economics: Night vs Day")

        hour_view = unit_hour.copy()

        if selected_hour != "All":
            hour_view = hour_view[
                hour_view["hour_band"] == selected_hour
            ]

        st.dataframe(
            hour_view.round(2),
            use_container_width=True,
            hide_index=True
        )

        fig_hour_margin = px.bar(
            hour_view,
            x="hour_band",
            y="contribution_margin_per_order",
            color="hour_band",
            title="Contribution Margin per Order"
        )

        st.plotly_chart(
            fig_hour_margin,
            use_container_width=True
        )

    st.divider()

    if not unit_city.empty:

        st.subheader("City-Level Unit Economics")

        city_view = unit_city.copy()

        if selected_city != "All":
            city_view = city_view[
                city_view["city"] == selected_city
            ]

        if selected_hour != "All":
            city_view = city_view[
                city_view["hour_band"] == selected_hour
            ]

        st.dataframe(
            city_view.round(2),
            use_container_width=True,
            hide_index=True
        )

        if not city_view.empty:

            fig_city_margin = px.bar(
                city_view,
                x="city",
                y="contribution_margin_per_order",
                color="hour_band",
                barmode="group",
                title="City Contribution Margin per Order"
            )

            st.plotly_chart(
                fig_city_margin,
                use_container_width=True
            )

    st.info(
        "These unit-economics CSVs represent the complete analysis "
        "period since launch. The city and hour-band selections "
        "filter the displayed rows; the date filter does not "
        "recalculate the precomputed cost allocations."
    )


# =========================================================
# PAGE 5: NIGHT DEMAND FORECAST
# =========================================================

elif page == "Night Demand Forecast":

    st.header("Night Demand Forecasting")

    st.markdown(
        "Machine learning forecast of night-time order demand "
        "using historical daily order patterns."
    )

    if not forecast_comparison.empty:

        st.subheader("Model Performance Comparison")

        st.dataframe(
            forecast_comparison.round(2),
            use_container_width=True,
            hide_index=True
        )

        fig_model = px.bar(
            forecast_comparison,
            x="model",
            y="MAE",
            color="model",
            title="Forecast Model Comparison: MAE"
        )

        st.plotly_chart(
            fig_model,
            use_container_width=True
        )

    if not forecast_test.empty:

        st.subheader("Actual vs Predicted Orders")

        fig_test = px.line(
            forecast_test,
            x="date",
            y=[
                "actual_orders",
                "seasonal_naive_prediction",
                "random_forest_prediction"
            ],
            markers=True,
            title="Model Test Results"
        )

        st.plotly_chart(
            fig_test,
            use_container_width=True
        )

    if not forecast.empty:

        st.subheader("28-Day Night Demand Projection")

        forecast["date"] = pd.to_datetime(
            forecast["date"]
        )

        fig_forecast = px.line(
            forecast,
            x="date",
            y="forecast_night_orders",
            markers=True,
            title="Projected Night Orders"
        )

        st.plotly_chart(
            fig_forecast,
            use_container_width=True
        )

        forecast_total = forecast[
            "forecast_night_orders"
        ].sum()

        forecast_average = forecast[
            "forecast_night_orders"
        ].mean()

        f1, f2 = st.columns(2)

        f1.metric(
            "Projected 28-Day Orders",
            f"{forecast_total:,.0f}"
        )

        f2.metric(
            "Average Projected Orders / Day",
            f"{forecast_average:,.1f}"
        )

        st.dataframe(
            forecast.round(2),
            use_container_width=True,
            hide_index=True
        )

    st.warning(
        "Important: this forecast starts after the dataset cutoff "
        "of 22 November 2026. It is a historical model projection, "
        "not a live forecast from today's date. The test period is "
        "small, so treat the results as preliminary."
    )


# =========================================================
# PAGE 6: REFUND ANOMALY MONITORING
# =========================================================

elif page == "Refund Anomaly Monitoring":

    st.header("Refund Anomaly Monitoring")

    st.markdown(
        "Isolation Forest identifies unusual refund patterns "
        "for further business review."
    )

    if not refund_summary.empty:

        st.subheader("Refund Anomaly Summary by City")

        summary_view = refund_summary.copy()

        if selected_city != "All":
            summary_view = summary_view[
                summary_view["city"] == selected_city
            ]

        st.dataframe(
            summary_view.round(2),
            use_container_width=True,
            hide_index=True
        )

        if not summary_view.empty:

            fig_anomaly = px.bar(
                summary_view,
                x="city",
                y="anomaly_percentage",
                color="city",
                title="Flagged Refunds as a Percentage of Refund Orders"
            )

            st.plotly_chart(
                fig_anomaly,
                use_container_width=True
            )

    st.divider()

    st.subheader("Refund Cases for Review")

    if not refund_review.empty:

        review_view = refund_review.copy()

        if selected_city != "All":
            review_view = review_view[
                review_view["city"] == selected_city
            ]

        if "anomaly_prediction" in review_view.columns:
            review_view = review_view[
                review_view["anomaly_prediction"] == -1
            ]

        review_columns = [
            column for column in [
                "order_id",
                "city",
                "created_at",
                "hour_band",
                "gmv",
                "refunded_gmv",
                "refund_to_gmv_ratio",
                "anomaly_score",
                "anomaly_status"
            ]
            if column in review_view.columns
        ]

        st.metric(
            "Flagged Cases",
            f"{len(review_view):,}"
        )

        st.dataframe(
            review_view[review_columns].round(3),
            use_container_width=True,
            hide_index=True
        )

        review_csv = review_view[
            review_columns
        ].to_csv(index=False).encode("utf-8")

        st.download_button(
            "Download flagged refund cases",
            data=review_csv,
            file_name="zippto_refund_cases_for_review.csv",
            mime="text/csv"
        )

    else:

        st.warning("Refund anomaly review data is not available.")

    st.warning(
        "An anomaly flag is not proof of fraud or misconduct. "
        "The Isolation Forest model was configured with 3% "
        "contamination, so flagged cases must be checked manually."
    )


# =========================================================
# FOOTER
# =========================================================

st.divider()

st.caption(
    "Zippto Night Owl | Advanced Data Analytics Project | "
    "Python, SQL, Streamlit, Plotly and Machine Learning"
)