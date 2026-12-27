
from pathlib import Path

from io import BytesIO

import pandas as pd
import plotly.express as px
import streamlit as st


# ============================================================
# 1. PAGE CONFIGURATION
# ============================================================

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "public_data"

st.set_page_config(
    page_title="Zippto Night Owl | Public Analytics",
    page_icon="🌙",
    layout="wide"
)


# ============================================================
# 2. DASHBOARD STYLE
# ============================================================

st.markdown(
    """
    <style>
    .main {
        background-color: #f7f9fc;
    }

    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 2rem;
    }

    h1, h2, h3 {
        color: #172554;
    }

    [data-testid="stMetric"] {
        background-color: white;
        border: 1px solid #e2e8f0;
        padding: 15px;
        border-radius: 10px;
    }
    </style>
    """,
    unsafe_allow_html=True
)


# ============================================================
# 3. DATA LOADING
# ============================================================

@st.cache_data
def load_data(filename):
    path = DATA_DIR / filename

    if not path.exists():
        return pd.DataFrame()

    return pd.read_csv(path)


city_data = load_data(
    "advanced_city_performance.csv"
)

cohort_data = load_data(
    "advanced_cohort_retention.csv"
)

hourly_data = load_data(
    "advanced_hourly_performance.csv"
)

cluster_data = load_data(
    "customer_ml_cluster_profiles.csv"
)

cluster_metrics = load_data(
    "customer_clustering_model_metrics.csv"
)

experiment_data = load_data(
    "experiment_group_summary.csv"
)

forecast_data = load_data(
    "night_order_ml_forecast.csv"
)

forecast_models = load_data(
    "night_forecast_model_comparison.csv"
)

forecast_test = load_data(
    "night_forecast_test_results.csv"
)

refund_data = load_data(
    "refund_anomaly_city_summary.csv"
)

city_economics = load_data(
    "unit_economics_by_city.csv"
)

band_economics = load_data(
    "unit_economics_by_hour_band.csv"
)


# ============================================================
# 4. DATA VALIDATION
# ============================================================

required_files = {
    "City performance": city_data,
    "Cohort retention": cohort_data,
    "Hourly performance": hourly_data,
    "Customer segments": cluster_data,
    "Experiment": experiment_data,
    "Forecast": forecast_data,
    "Refund monitoring": refund_data,
    "City economics": city_economics,
    "Day/night economics": band_economics
}

missing_files = [
    name
    for name, frame in required_files.items()
    if frame.empty
]

if missing_files:
    st.error(
        "Some public aggregate data files are missing or empty: "
        + ", ".join(missing_files)
    )
    st.stop()


# ============================================================
# 5. HEADER
# ============================================================

st.title("🌙 Zippto Night Owl")

st.subheader(
    "Night-Time Delivery Analytics & Business Intelligence"
)

st.caption(
    "An interactive analytics dashboard covering delivery "
    "performance, unit economics, customer segments, experiments "
    "and demand forecasting."
)

st.divider()


# ============================================================
# 6. SIDEBAR FILTERS
# ============================================================

st.sidebar.title("Dashboard Filters")

cities = ["All"] + sorted(
    city_data["city"].dropna().unique().tolist()
)

selected_city = st.sidebar.selectbox(
    "Select City",
    cities
)

hour_options = ["All"] + sorted(
    hourly_data["hour_band"].dropna().unique().tolist()
)

selected_band = st.sidebar.selectbox(
    "Select Hour Band",
    hour_options
)

st.sidebar.divider()

st.sidebar.caption(
    "This public dashboard uses aggregate analytics only. "
    "Individual customer and order records are not included."
)


# ============================================================
# 7. FILTER AGGREGATE DATA
# ============================================================

city_view = city_data.copy()
hour_view = hourly_data.copy()
economics_view = city_economics.copy()
refund_view = refund_data.copy()

if selected_city != "All":
    city_view = city_view[
        city_view["city"] == selected_city
    ]

    economics_view = economics_view[
        economics_view["city"] == selected_city
    ]

    refund_view = refund_view[
        refund_view["city"] == selected_city
    ]

if selected_band != "All":
    economics_view = economics_view[
        economics_view["hour_band"] == selected_band
    ]

    hour_view = hour_view[
        hour_view["hour_band"] == selected_band
    ]


# ============================================================
# 8. EXECUTIVE KPIs
# ============================================================

st.header("Executive Overview")

total_orders = city_view["total_orders"].sum()

total_gmv = city_view["total_net_gmv"].sum()

night_orders = city_view["night_orders"].sum()

night_share = (
    night_orders / total_orders * 100
    if total_orders else 0
)

overall_aov = (
    total_gmv / total_orders
    if total_orders else 0
)

k1, k2, k3, k4 = st.columns(4)

k1.metric(
    "Delivered Orders",
    f"{total_orders:,.0f}"
)

k2.metric(
    "Net GMV",
    f"₹{total_gmv:,.0f}"
)

k3.metric(
    "Night Orders",
    f"{night_orders:,.0f}"
)

k4.metric(
    "Night Order Share",
    f"{night_share:.2f}%"
)

st.caption(
    "These executive KPIs use the full-period city aggregate data. "
    "The city selector changes the selected-city totals."
)

st.divider()


# ============================================================
# 9. CITY PERFORMANCE
# ============================================================

st.header("City Performance")

city_col1, city_col2 = st.columns(2)

with city_col1:

    fig_city_orders = px.bar(
        city_view.sort_values(
            "total_orders",
            ascending=False
        ),
        x="city",
        y="total_orders",
        color="city",
        title="Delivered Orders by City",
        labels={
            "city": "City",
            "total_orders": "Orders"
        }
    )

    st.plotly_chart(
        fig_city_orders,
        use_container_width=True
    )

with city_col2:

    fig_city_gmv = px.bar(
        city_view.sort_values(
            "total_net_gmv",
            ascending=False
        ),
        x="city",
        y="total_net_gmv",
        color="city",
        title="Net GMV by City",
        labels={
            "city": "City",
            "total_net_gmv": "Net GMV (₹)"
        }
    )

    st.plotly_chart(
        fig_city_gmv,
        use_container_width=True
    )

st.subheader("City Performance Summary")

st.dataframe(
    city_view.round(2),
    use_container_width=True,
    hide_index=True
)

st.divider()


# ============================================================
# 10. HOURLY DELIVERY PERFORMANCE
# ============================================================

st.header("Hourly Delivery Performance")

hour_col1, hour_col2 = st.columns(2)

with hour_col1:

    fig_hour_orders = px.bar(
        hour_view.sort_values("hour"),
        x="hour",
        y="total_orders",
        color="hour_band",
        title="Orders by Hour",
        labels={
            "hour": "Hour of Day",
            "total_orders": "Orders",
            "hour_band": "Hour Band"
        }
    )

    st.plotly_chart(
        fig_hour_orders,
        use_container_width=True
    )

with hour_col2:

    fig_on_time = px.line(
        hour_view.sort_values("hour"),
        x="hour",
        y="on_time_percentage",
        color="hour_band",
        markers=True,
        title="On-Time Delivery by Hour",
        labels={
            "hour": "Hour of Day",
            "on_time_percentage": "On-Time Delivery (%)"
        }
    )

    st.plotly_chart(
        fig_on_time,
        use_container_width=True
    )

st.subheader("Hourly Performance Table")

st.dataframe(
    hour_view.round(2),
    use_container_width=True,
    hide_index=True
)

st.divider()


# ============================================================
# 11. UNIT ECONOMICS
# ============================================================

st.header("Profitability & Unit Economics")

if not economics_view.empty:

    economics_view = economics_view.copy()

    economics_view["margin_per_order"] = (
        economics_view["contribution_margin_per_order"]
    )

    profit_col1, profit_col2 = st.columns(2)

    with profit_col1:

        fig_margin_city = px.bar(
            economics_view,
            x="city",
            y="margin_per_order",
            color="hour_band",
            barmode="group",
            title="Contribution Margin per Order by City",
            labels={
                "city": "City",
                "margin_per_order": "Margin per Order (₹)",
                "hour_band": "Hour Band"
            }
        )

        fig_margin_city.add_hline(y=0)

        st.plotly_chart(
            fig_margin_city,
            use_container_width=True
        )

    with profit_col2:

        fig_margin_band = px.bar(
            band_economics,
            x="hour_band",
            y="contribution_margin_per_order",
            color="hour_band",
            title="Day vs Night Contribution Margin",
            labels={
                "hour_band": "Hour Band",
                "contribution_margin_per_order": "Margin per Order (₹)"
            }
        )

        fig_margin_band.add_hline(y=0)

        st.plotly_chart(
            fig_margin_band,
            use_container_width=True
        )

    st.subheader("Unit Economics Details")

    st.dataframe(
        economics_view.round(2),
        use_container_width=True,
        hide_index=True
    )

    st.caption(
        "Contribution margin includes the allocated night-store "
        "fixed cost shown in the source unit-economics analysis."
    )

else:
    st.info("No unit economics data for the selected filters.")

st.divider()


# ============================================================
# 12. CUSTOMER SEGMENTATION
# ============================================================

st.header("Customer Segmentation")

st.caption(
    "Aggregate K-Means cluster profiles. No individual customer "
    "identifiers or customer histories are displayed."
)

seg_col1, seg_col2 = st.columns(2)

with seg_col1:

    fig_cluster_size = px.bar(
        cluster_data,
        x="cluster",
        y="customers",
        color="cluster",
        title="Customers by ML Cluster",
        labels={
            "cluster": "Cluster",
            "customers": "Customers"
        }
    )

    st.plotly_chart(
        fig_cluster_size,
        use_container_width=True
    )

with seg_col2:

    fig_cluster_spend = px.bar(
        cluster_data,
        x="cluster",
        y="avg_spend",
        color="cluster",
        title="Average Customer Spend by Cluster",
        labels={
            "cluster": "Cluster",
            "avg_spend": "Average Spend (₹)"
        }
    )

    st.plotly_chart(
        fig_cluster_spend,
        use_container_width=True
    )

st.subheader("Cluster Profiles")

st.dataframe(
    cluster_data.round(2),
    use_container_width=True,
    hide_index=True
)

if not cluster_metrics.empty:

    st.subheader("Clustering Model Evaluation")

    fig_silhouette = px.line(
        cluster_metrics,
        x="clusters",
        y="silhouette_score",
        markers=True,
        title="Silhouette Score by Number of Clusters"
    )

    st.plotly_chart(
        fig_silhouette,
        use_container_width=True
    )

st.divider()


# ============================================================
# 13. COHORT RETENTION
# ============================================================

st.header("Customer Cohort Retention")

cohort_view = cohort_data.copy()

cohort_pivot = cohort_view.pivot(
    index="cohort_month",
    columns="activity_month",
    values="retention_percentage"
)

fig_cohort = px.imshow(
    cohort_pivot,
    text_auto=".1f",
    aspect="auto",
    color_continuous_scale="Blues",
    labels={
        "x": "Activity Month",
        "y": "Cohort Month",
        "color": "Retention (%)"
    },
    title="Cohort Retention Heatmap"
)

st.plotly_chart(
    fig_cohort,
    use_container_width=True
)

st.dataframe(
    cohort_view.round(2),
    use_container_width=True,
    hide_index=True
)

st.divider()


# ============================================================
# 14. FREE DELIVERY EXPERIMENT
# ============================================================

st.header("Free Delivery Experiment")

st.caption(
    "Precomputed full-period experiment results. "
    "These values are not changed by the city or hour filters."
)

experiment_col1, experiment_col2 = st.columns(2)

with experiment_col1:

    fig_orders_user = px.bar(
        experiment_data,
        x="experiment_group",
        y="orders_per_assigned_user",
        color="experiment_group",
        title="Night Orders per Assigned User"
    )

    st.plotly_chart(
        fig_orders_user,
        use_container_width=True
    )

with experiment_col2:

    fig_margin_user = px.bar(
        experiment_data,
        x="experiment_group",
        y="variable_margin_per_assigned_user",
        color="experiment_group",
        title="Variable Margin per Assigned User",
        labels={
            "variable_margin_per_assigned_user": "Margin (₹)"
        }
    )

    st.plotly_chart(
        fig_margin_user,
        use_container_width=True
    )

st.subheader("Experiment Summary")

st.dataframe(
    experiment_data.round(3),
    use_container_width=True,
    hide_index=True
)

st.warning(
    "The free-delivery group generated more night orders per "
    "assigned user, but had lower variable margin per assigned user. "
    "The conversion-rate difference was not statistically significant. "
    "Universal rollout is therefore not recommended based on this test."
)

st.divider()


# ============================================================
# 15. NIGHT DEMAND FORECAST
# ============================================================

st.header("Night Demand Forecast")

forecast_view = forecast_data.copy()

forecast_view["date"] = pd.to_datetime(
    forecast_view["date"],
    errors="coerce"
)

forecast_view = forecast_view.dropna(
    subset=["date"]
).sort_values("date")

if not forecast_view.empty:

    horizon = st.slider(
        "Forecast Horizon (Days)",
        min_value=7,
        max_value=min(28, len(forecast_view)),
        value=min(28, len(forecast_view))
    )

    forecast_view = forecast_view.head(horizon)

    forecast_total = forecast_view[
        "forecast_night_orders"
    ].sum()

    forecast_average = forecast_view[
        "forecast_night_orders"
    ].mean()

    f1, f2, f3 = st.columns(3)

    f1.metric(
        "Forecast Days",
        horizon
    )

    f2.metric(
        "Expected Night Orders",
        f"{forecast_total:,.0f}"
    )

    f3.metric(
        "Average Orders per Day",
        f"{forecast_average:,.1f}"
    )

    fig_forecast = px.line(
        forecast_view,
        x="date",
        y="forecast_night_orders",
        markers=True,
        title="Projected Night Demand"
    )

    st.plotly_chart(
        fig_forecast,
        use_container_width=True
    )

if not forecast_models.empty:

    st.subheader("Forecast Model Comparison")

    fig_models = px.bar(
        forecast_models,
        x="model",
        y="MAE",
        color="model",
        title="Model Comparison — Mean Absolute Error",
        labels={
            "model": "Model",
            "MAE": "MAE (Orders)"
        }
    )

    st.plotly_chart(
        fig_models,
        use_container_width=True
    )

    st.dataframe(
        forecast_models.round(2),
        use_container_width=True,
        hide_index=True
    )

if not forecast_test.empty:

    st.subheader("Historical Model Validation")

    validation_fig = px.line(
        forecast_test,
        x="date",
        y=[
            "actual_orders",
            "random_forest_prediction",
            "seasonal_naive_prediction"
        ],
        markers=True,
        title="Actual vs Predicted Night Orders"
    )

    st.plotly_chart(
        validation_fig,
        use_container_width=True
    )

st.warning(
    "Historical projection only: the source dataset ends on "
    "22 November 2026, and the saved forecast covers "
    "23 November–20 December 2026. It is not a live forecast. "
    "Model validation is preliminary because the test period is small."
)

st.divider()


# ============================================================
# 16. REFUND ANOMALY MONITORING
# ============================================================

st.header("Refund Anomaly Monitoring")

if not refund_view.empty:

    refund_col1, refund_col2 = st.columns(2)

    with refund_col1:

        fig_refund = px.bar(
            refund_view,
            x="city",
            y="anomaly_percentage",
            color="city",
            title="Flagged Refund Percentage by City",
            labels={
                "city": "City",
                "anomaly_percentage": "Flagged (%)"
            }
        )

        st.plotly_chart(
            fig_refund,
            use_container_width=True
        )

    with refund_col2:

        fig_refund_count = px.bar(
            refund_view,
            x="city",
            y="flagged_orders",
            color="city",
            title="Flagged Refund Records by City"
        )

        st.plotly_chart(
            fig_refund_count,
            use_container_width=True
        )

    st.subheader("Aggregate Refund Summary")

    st.dataframe(
        refund_view.round(2),
        use_container_width=True,
        hide_index=True
    )

st.caption(
    "Anomaly flags identify unusual refund patterns for further "
    "investigation. They are not proof of fraud or misconduct."
)

st.divider()


# ============================================================
# 17. AGGREGATE REPORT DOWNLOADS
# ============================================================

st.header("Download Aggregate Business Reports")

report_frames = {
    "City Performance": city_view,
    "Hourly Performance": hour_view,
    "Unit Economics": economics_view,
    "Customer Clusters": cluster_data,
    "Experiment Summary": experiment_data,
    "Refund Summary": refund_view,
    "Cohort Retention": cohort_data
}

csv_buffer = BytesIO()

with pd.ExcelWriter(
    csv_buffer,
    engine="openpyxl"
) as writer:

    for sheet_name, frame in report_frames.items():

        if not frame.empty:
            frame.to_excel(
                writer,
                sheet_name=sheet_name[:31],
                index=False
            )

st.download_button(
    label="Download Aggregate Excel Report",
    data=csv_buffer.getvalue(),
    file_name="zippto_aggregate_business_report.xlsx",
    mime=(
        "application/vnd.openxmlformats-officedocument."
        "spreadsheetml.sheet"
    ),
    use_container_width=True
)

st.divider()


# ============================================================
# 18. FOOTER
# ============================================================

st.caption(
    "Zippto Night Owl | Public Business Intelligence Dashboard"
)

st.caption(
    "Built with Python, SQL, Pandas, Streamlit, Plotly "
    "and Machine Learning."
)

st.caption(
    "Public dashboard contains aggregate analytical results only."
)
