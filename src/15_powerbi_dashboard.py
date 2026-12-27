
from pathlib import Path
from io import BytesIO
import sqlite3

import pandas as pd
import streamlit as st
import plotly.express as px


# ============================================================
# 1. PROJECT CONFIGURATION
# ============================================================

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "database" / "zippto_night_owl.db"
OUTPUTS = ROOT / "outputs"

LAUNCH_DATE = pd.Timestamp("2026-09-28")

st.set_page_config(
    page_title="Zippto Night Owl | Power BI Dashboard",
    page_icon="🌙",
    layout="wide",
    initial_sidebar_state="expanded"
)

px.defaults.template = "plotly_white"


# ============================================================
# 2. POWER BI LIGHT THEME
# ============================================================

st.markdown("""
<style>
    .stApp {
        background-color: #F4F6FA;
        color: #202B3C;
    }

    .block-container {
        max-width: 1600px;
        padding-top: 1.5rem;
        padding-bottom: 2rem;
    }

    [data-testid="stHeader"] {
        background-color: #F4F6FA;
    }

    [data-testid="stSidebar"] {
        background-color: #EAF0F8;
        border-right: 1px solid #D5DEEA;
    }

    [data-testid="stMetric"] {
        background-color: #FFFFFF;
        border: 1px solid #DCE3ED;
        padding: 18px;
        border-radius: 10px;
        box-shadow: 0 2px 6px rgba(20,40,70,0.06);
    }

    [data-testid="stMetricLabel"],
    [data-testid="stMetricValue"],
    [data-testid="stMetricDelta"] {
        color: #202B3C !important;
    }

    [data-testid="stMarkdownContainer"],
    [data-testid="stMarkdownContainer"] p,
    [data-testid="stMarkdownContainer"] li {
        color: #334155;
    }

    h1, h2, h3 {
        color: #17365D !important;
        font-weight: 700;
    }

    [data-testid="stDataFrame"] {
        background-color: #FFFFFF;
        border: 1px solid #DCE3ED;
        border-radius: 8px;
    }

    .stButton button,
    .stDownloadButton button {
        border-radius: 7px;
        font-weight: 600;
    }

    hr {
        border-color: #DCE3ED;
    }
</style>
""", unsafe_allow_html=True)


# ============================================================
# 3. DATA LOADING
# ============================================================

@st.cache_data
def load_dashboard_data():

    if not DB_PATH.exists():
        raise FileNotFoundError(
            f"Database not found: {DB_PATH}"
        )

    conn = sqlite3.connect(DB_PATH)

    try:
        orders = pd.read_sql_query(
            "SELECT * FROM cleaned_orders",
            conn
        )

        stores = pd.read_sql_query(
            "SELECT * FROM stores",
            conn
        )

        assignments = pd.read_sql_query(
            """
            SELECT customer_id, experiment_group
            FROM experiment_assignment
            """,
            conn
        )

        rider_costs = pd.read_sql_query(
            "SELECT * FROM rider_costs",
            conn
        )

        config = pd.read_sql_query(
            "SELECT * FROM cost_config",
            conn
        )

    finally:
        conn.close()

    if config.empty:
        raise ValueError("Cost configuration table is empty.")

    orders["created_at"] = pd.to_datetime(
        orders["created_at"],
        errors="coerce"
    )

    orders = orders.dropna(
        subset=["created_at"]
    ).copy()

    orders["date"] = orders["created_at"].dt.date

    orders["hour"] = pd.to_numeric(
        orders["hour"],
        errors="coerce"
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

    gross_margin = float(
        settings["gross_margin_on_goods"]
    )

    packaging_cost = float(
        settings["packaging_cost_per_order"]
    )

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

    return orders, stores, night_store_cost


@st.cache_data
def load_csv(filename):

    path = OUTPUTS / filename

    if not path.exists():
        return pd.DataFrame()

    return pd.read_csv(path)


try:
    orders, stores, night_store_cost = load_dashboard_data()

except Exception as error:
    st.error(f"Unable to load dashboard data: {error}")
    st.stop()


# ============================================================
# 4. LOAD EXISTING ANALYTICS OUTPUTS
# ============================================================

rfm_data = load_csv("advanced_customer_rfm.csv")
cohort_data = load_csv("advanced_cohort_retention.csv")

city_performance = load_csv(
    "advanced_city_performance.csv"
)

unit_city = load_csv("unit_economics_by_city.csv")
unit_hour = load_csv("unit_economics_by_hour_band.csv")

experiment_data = load_csv(
    "experiment_group_summary.csv"
)

forecast_data = load_csv(
    "night_order_ml_forecast.csv"
)

forecast_test = load_csv(
    "night_forecast_test_results.csv"
)

forecast_models = load_csv(
    "night_forecast_model_comparison.csv"
)

refund_data = load_csv(
    "refund_anomaly_city_summary.csv"
)

refund_cases = load_csv(
    "refund_anomalies_for_review.csv"
)


# ============================================================
# 5. HELPER FUNCTIONS
# ============================================================

def get_chart_values(event, field_name):

    values = []

    try:
        points = event.selection.points
    except Exception:
        return values

    for point in points:

        custom_data = point.get("customdata")

        if custom_data is not None:

            if isinstance(custom_data, (list, tuple)):
                value = custom_data[0]
            else:
                value = custom_data

        else:
            value = point.get("x")

        if value is not None:
            values.append(str(value))

    return list(dict.fromkeys(values))


def format_inr(value):
    return f"₹{value:,.2f}"


def format_delta(current, previous):

    if previous == 0 or pd.isna(previous):
        return None

    difference = current - previous

    return f"{difference:+,.2f}"


def calculate_metrics(data):

    if data.empty:

        return {
            "orders": 0,
            "net_gmv": 0,
            "aov": 0,
            "on_time": 0,
            "variable_margin": 0
        }

    total_orders = len(data)

    net_gmv = (
        data["gmv"].sum()
        - data["refunded_gmv"].sum()
    )

    aov = data["gmv"].mean()

    on_time = (
        data["delivered_minutes"]
        <= data["promised_minutes"]
    ).mean() * 100

    variable_margin = data["variable_margin"].sum()

    return {
        "orders": total_orders,
        "net_gmv": net_gmv,
        "aov": aov,
        "on_time": on_time,
        "variable_margin": variable_margin
    }


def make_excel_report(data, metrics, city_summary):

    buffer = BytesIO()

    with pd.ExcelWriter(
        buffer,
        engine="openpyxl"
    ) as writer:

        data.to_excel(
            writer,
            sheet_name="Filtered Orders",
            index=False
        )

        pd.DataFrame(
            [metrics]
        ).to_excel(
            writer,
            sheet_name="KPI Summary",
            index=False
        )

        city_summary.to_excel(
            writer,
            sheet_name="City Performance",
            index=False
        )

    buffer.seek(0)

    return buffer.getvalue()


# ============================================================
# 6. DASHBOARD HEADER
# ============================================================

st.title("🌙 Zippto Night Owl")

st.caption(
    "Interactive Business Intelligence Dashboard"
)

st.markdown(
    "Customer Analytics | Revenue | Profitability | "
    "Forecasting | Experiment Analysis"
)

st.divider()


# ============================================================
# 7. SIDEBAR FILTERS
# ============================================================

st.sidebar.title("Dashboard Filters")

analysis_orders = orders[
    orders["created_at"] >= LAUNCH_DATE
].copy()

if analysis_orders.empty:
    st.error("No records found since the launch date.")
    st.stop()

minimum_date = analysis_orders["created_at"].min().date()
maximum_date = analysis_orders["created_at"].max().date()

date_range = st.sidebar.date_input(
    "Select Date Range",
    value=(minimum_date, maximum_date),
    min_value=minimum_date,
    max_value=maximum_date
)

if not isinstance(date_range, (tuple, list)) or len(date_range) != 2:
    st.warning("Please select both start and end dates.")
    st.stop()

start_date, end_date = date_range

if start_date > end_date:
    st.error("Start date cannot be after end date.")
    st.stop()

city_options = ["All"] + sorted(
    analysis_orders["city"].dropna().unique().tolist()
)

selected_city = st.sidebar.selectbox(
    "City",
    city_options
)

hour_options = ["All", "Night", "Day"]

selected_hour = st.sidebar.selectbox(
    "Hour Band",
    hour_options
)

experiment_options = ["All"] + sorted(
    analysis_orders["experiment_group"].dropna().unique().tolist()
)

selected_experiment = st.sidebar.selectbox(
    "Experiment Group",
    experiment_options
)

st.sidebar.divider()

if "chart_version" not in st.session_state:
    st.session_state.chart_version = 0

if st.sidebar.button(
    "Clear Chart Selections",
    use_container_width=True
):

    st.session_state.chart_version += 1
    st.rerun()


# ============================================================
# 8. APPLY SIDEBAR FILTERS
# ============================================================

base = analysis_orders[
    (analysis_orders["created_at"].dt.date >= start_date)
    & (analysis_orders["created_at"].dt.date <= end_date)
].copy()

if selected_city != "All":
    base = base[
        base["city"] == selected_city
    ]

if selected_hour != "All":
    base = base[
        base["hour_band"] == selected_hour
    ]

if selected_experiment != "All":
    base = base[
        base["experiment_group"] == selected_experiment
    ]

if base.empty:
    st.warning("No orders found for these filters.")
    st.stop()


# ============================================================
# 9. INTERACTIVE CROSS-FILTER CHARTS
# ============================================================

st.header("Interactive Business Analysis")

st.caption(
    "Select one or more bars to cross-filter the dashboard. "
    "Use Ctrl-click to select multiple bars."
)

city_chart_data = (
    base.groupby("city")
    .size()
    .reset_index(name="orders")
)

hour_chart_data = (
    base.groupby("hour_band")
    .size()
    .reset_index(name="orders")
)

chart1, chart2 = st.columns(2)

with chart1:

    st.subheader("Orders by City")

    city_fig = px.bar(
        city_chart_data,
        x="city",
        y="orders",
        color="city",
        custom_data=["city"],
        title="Select a City"
    )

    city_fig.update_layout(
        clickmode="event+select",
        showlegend=False,
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF"
    )

    city_event = st.plotly_chart(
        city_fig,
        use_container_width=True,
        key=f"city_chart_{st.session_state.chart_version}",
        on_select="rerun",
        selection_mode="points"
    )

with chart2:

    st.subheader("Orders by Hour Band")

    hour_fig = px.bar(
        hour_chart_data,
        x="hour_band",
        y="orders",
        color="hour_band",
        custom_data=["hour_band"],
        title="Select Night or Day"
    )

    hour_fig.update_layout(
        clickmode="event+select",
        showlegend=False,
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF"
    )

    hour_event = st.plotly_chart(
        hour_fig,
        use_container_width=True,
        key=f"hour_chart_{st.session_state.chart_version}",
        on_select="rerun",
        selection_mode="points"
    )


# Read selected chart values
selected_cities = get_chart_values(
    city_event,
    "city"
)

selected_hours = get_chart_values(
    hour_event,
    "hour_band"
)

filtered = base.copy()

if selected_cities:
    filtered = filtered[
        filtered["city"].astype(str).isin(selected_cities)
    ]

if selected_hours:
    filtered = filtered[
        filtered["hour_band"].astype(str).isin(selected_hours)
    ]

if filtered.empty:
    st.warning(
        "No records match the selected chart filters. "
        "Use Clear Chart Selections to reset."
    )
    st.stop()

st.caption(
    f"Selected cities: "
    f"{', '.join(selected_cities) if selected_cities else 'All'}"
)

st.caption(
    f"Selected hour bands: "
    f"{', '.join(selected_hours) if selected_hours else 'All'}"
)


# ============================================================
# 10. PREVIOUS PERIOD COMPARISON
# ============================================================

period_days = (
    pd.Timestamp(end_date)
    - pd.Timestamp(start_date)
).days + 1

previous_end = (
    pd.Timestamp(start_date)
    - pd.Timedelta(days=1)
).date()

previous_start = (
    pd.Timestamp(previous_end)
    - pd.Timedelta(days=period_days - 1)
).date()

previous = analysis_orders[
    (
        analysis_orders["created_at"].dt.date >= previous_start
    )
    & (
        analysis_orders["created_at"].dt.date <= previous_end
    )
].copy()

if selected_city != "All":
    previous = previous[
        previous["city"] == selected_city
    ]

if selected_hour != "All":
    previous = previous[
        previous["hour_band"] == selected_hour
    ]

if selected_experiment != "All":
    previous = previous[
        previous["experiment_group"] == selected_experiment
    ]

if selected_cities:
    previous = previous[
        previous["city"].astype(str).isin(selected_cities)
    ]

if selected_hours:
    previous = previous[
        previous["hour_band"].astype(str).isin(selected_hours)
    ]

current_metrics = calculate_metrics(filtered)
previous_metrics = calculate_metrics(previous)


# ============================================================
# 11. KPI CARDS
# ============================================================

st.divider()

st.header("Executive Performance Indicators")

k1, k2, k3, k4 = st.columns(4)

k1.metric(
    "Delivered Orders",
    f"{current_metrics['orders']:,}",
    format_delta(
        current_metrics["orders"],
        previous_metrics["orders"]
    )
)

k2.metric(
    "Net GMV",
    format_inr(current_metrics["net_gmv"]),
    format_delta(
        current_metrics["net_gmv"],
        previous_metrics["net_gmv"]
    )
)

k3.metric(
    "Average Order Value",
    format_inr(current_metrics["aov"]),
    format_delta(
        current_metrics["aov"],
        previous_metrics["aov"]
    )
)

k4.metric(
    "On-Time Delivery",
    f"{current_metrics['on_time']:.2f}%",
    format_delta(
        current_metrics["on_time"],
        previous_metrics["on_time"]
    ),
    help="Change in percentage points against the previous period."
)

k5, k6, k7, k8 = st.columns(4)

variable_margin = current_metrics["variable_margin"]

# Fixed costs are estimated using the sidebar date and city filters.
# They are not allocated by chart selections or experiment group.
fixed_cost = 0

if selected_hour != "Day" and selected_experiment == "All":

    night_stores = stores[
        stores["night_enabled"] == 1
    ].copy()

    if selected_city != "All":
        night_stores = night_stores[
            night_stores["city"] == selected_city
        ]

    selected_days = (
        pd.Timestamp(end_date)
        - pd.Timestamp(start_date)
    ).days + 1

    fixed_cost = (
        len(night_stores)
        * selected_days
        * night_store_cost
    )

contribution_margin = variable_margin - fixed_cost

margin_per_order = (
    contribution_margin / len(filtered)
    if len(filtered)
    else 0
)

k5.metric(
    "Variable Margin",
    format_inr(variable_margin)
)

k6.metric(
    "Estimated Fixed Night Cost",
    format_inr(fixed_cost)
)

k7.metric(
    "Contribution Margin",
    format_inr(contribution_margin)
)

k8.metric(
    "Margin per Order",
    format_inr(margin_per_order)
)

st.caption(
    "KPI comparisons use the previous equal-length calendar period. "
    "Fixed night-store cost is an estimate based on sidebar city and "
    "date selections. It is not recalculated for chart-selected subsets."
)


# ============================================================
# 12. BUSINESS TRENDS
# ============================================================

st.divider()

st.header("Business Trends")

trend1, trend2 = st.columns(2)

with trend1:

    daily_orders = (
        filtered.groupby(["date", "hour_band"])
        .size()
        .reset_index(name="orders")
    )

    fig_daily = px.line(
        daily_orders,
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

with trend2:

    daily_gmv = (
        filtered.groupby("date")
        .agg(net_gmv=("net_gmv", "sum"))
        .reset_index()
    )

    fig_gmv = px.area(
        daily_gmv,
        x="date",
        y="net_gmv",
        title="Daily Net GMV"
    )

    st.plotly_chart(
        fig_gmv,
        use_container_width=True
    )


# ============================================================
# 13. PROFITABILITY ANALYSIS
# ============================================================

st.divider()

st.header("Profitability Analysis")

profit1, profit2 = st.columns(2)

city_margin = (
    filtered.groupby("city")
    .agg(
        orders=("order_id", "count"),
        variable_margin=("variable_margin", "sum")
    )
    .reset_index()
)

city_margin["margin_per_order"] = (
    city_margin["variable_margin"]
    / city_margin["orders"]
)

band_margin = (
    filtered.groupby("hour_band")
    .agg(
        orders=("order_id", "count"),
        variable_margin=("variable_margin", "sum")
    )
    .reset_index()
)

band_margin["margin_per_order"] = (
    band_margin["variable_margin"]
    / band_margin["orders"]
)

with profit1:

    fig_city_margin = px.bar(
        city_margin,
        x="city",
        y="margin_per_order",
        color="city",
        title="Variable Margin per Order by City"
    )

    st.plotly_chart(
        fig_city_margin,
        use_container_width=True
    )

with profit2:

    fig_band_margin = px.bar(
        band_margin,
        x="hour_band",
        y="margin_per_order",
        color="hour_band",
        title="Variable Margin per Order: Night vs Day"
    )

    st.plotly_chart(
        fig_band_margin,
        use_container_width=True
    )

st.subheader("Detailed Profitability Table")

profit_table = (
    filtered.groupby(["city", "hour_band"])
    .agg(
        orders=("order_id", "count"),
        net_gmv=("net_gmv", "sum"),
        variable_margin=("variable_margin", "sum")
    )
    .reset_index()
)

st.dataframe(
    profit_table.round(2),
    use_container_width=True,
    hide_index=True
)


# ============================================================
# 14. CUSTOMER DRILL-DOWN
# ============================================================

st.divider()

st.header("Customer Intelligence Drill-Down")

if not rfm_data.empty:

    segment_options = ["All"] + sorted(
        rfm_data["customer_segment"].dropna().unique().tolist()
    )

    selected_segment = st.selectbox(
        "Select RFM Customer Segment",
        segment_options
    )

    customer_view = rfm_data.copy()

    if selected_segment != "All":
        customer_view = customer_view[
            customer_view["customer_segment"] == selected_segment
        ]

    st.metric(
        "Customers in Selected Segment",
        f"{len(customer_view):,}"
    )

    segment_summary = (
        customer_view.groupby("customer_segment")
        .size()
        .reset_index(name="customers")
    )

    fig_segments = px.bar(
        segment_summary,
        x="customer_segment",
        y="customers",
        color="customer_segment",
        title="Customer Distribution by RFM Segment"
    )

    st.plotly_chart(
        fig_segments,
        use_container_width=True
    )

    customer_options = sorted(
        customer_view["customer_id"]
        .dropna()
        .astype(str)
        .unique()
        .tolist()
    )

    if customer_options:

        selected_customer = st.selectbox(
            "Select Customer ID",
            customer_options
        )

        customer_profile = customer_view[
            customer_view["customer_id"].astype(str)
            == selected_customer
        ]

        st.subheader("Customer RFM Profile")

        st.dataframe(
            customer_profile,
            use_container_width=True,
            hide_index=True
        )

        customer_orders = filtered[
            filtered["customer_id"].astype(str)
            == selected_customer
        ].copy()

        st.subheader("Customer Order History")

        if customer_orders.empty:
            st.info(
                "No orders for this customer under the current filters."
            )
        else:
            st.dataframe(
                customer_orders.sort_values(
                    "created_at",
                    ascending=False
                ),
                use_container_width=True,
                hide_index=True
            )

else:
    st.info("RFM customer data is unavailable.")


# ============================================================
# 15. ORDER-LEVEL DRILL-DOWN
# ============================================================

st.divider()

st.header("Order-Level Drill-Down")

search_order = st.text_input(
    "Search Order ID",
    placeholder="Enter an order ID"
)

if search_order.strip():

    order_result = filtered[
        filtered["order_id"].astype(str).str.contains(
            search_order.strip(),
            case=False,
            regex=False
        )
    ]

    st.dataframe(
        order_result,
        use_container_width=True,
        hide_index=True
    )

    if order_result.empty:
        st.info("No matching order found.")

else:

    st.dataframe(
        filtered.sort_values(
            "created_at",
            ascending=False
        ).head(100),
        use_container_width=True,
        hide_index=True
    )

    st.caption(
        "Showing the latest 100 matching orders. "
        "Use the search field to find a specific order."
    )


# ============================================================
# 16. EXPERIMENT ANALYSIS
# ============================================================

st.divider()

st.header("Free Delivery Experiment")

if not experiment_data.empty:

    st.dataframe(
        experiment_data.round(3),
        use_container_width=True,
        hide_index=True
    )

    fig_experiment = px.bar(
        experiment_data,
        x="experiment_group",
        y="orders_per_assigned_user",
        color="experiment_group",
        title="Night Orders per Assigned User"
    )

    st.plotly_chart(
        fig_experiment,
        use_container_width=True
    )

    st.caption(
        "This is the precomputed full-period experiment summary. "
        "It does not change with the dashboard date and city filters."
    )


# ============================================================
# 17. INTERACTIVE NIGHT DEMAND FORECAST
# ============================================================

st.divider()

st.header("Night Demand Forecast")

if not forecast_data.empty:

    forecast_view = forecast_data.copy()

    forecast_view["date"] = pd.to_datetime(
        forecast_view["date"],
        errors="coerce"
    )

    forecast_view = forecast_view.dropna(
        subset=["date"]
    ).sort_values("date")

    maximum_horizon = min(
        28,
        len(forecast_view)
    )

    if maximum_horizon >= 7:

        horizon = st.slider(
            "Forecast Horizon (Days)",
            min_value=7,
            max_value=maximum_horizon,
            value=maximum_horizon
        )

    else:
        horizon = maximum_horizon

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
        f"{horizon}"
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
        title=f"Night Demand Projection — {horizon} Days"
    )

    st.plotly_chart(
        fig_forecast,
        use_container_width=True
    )

    st.subheader("Forecast Model Comparison")

    if not forecast_models.empty:

        st.dataframe(
            forecast_models.round(2),
            use_container_width=True,
            hide_index=True
        )

    st.subheader("Historical Model Validation")

    if not forecast_test.empty:

        model_choice = st.selectbox(
            "Validation Model",
            [
                "Both Models",
                "Random Forest",
                "Seasonal Naive"
            ]
        )

        validation_columns = ["actual_orders"]

        if model_choice in [
            "Both Models",
            "Random Forest"
        ]:
            validation_columns.append(
                "random_forest_prediction"
            )

        if model_choice in [
            "Both Models",
            "Seasonal Naive"
        ]:
            validation_columns.append(
                "seasonal_naive_prediction"
            )

        fig_validation = px.line(
            forecast_test,
            x="date",
            y=validation_columns,
            markers=True,
            title="Actual vs Predicted Night Orders"
        )

        st.plotly_chart(
            fig_validation,
            use_container_width=True
        )

    st.warning(
        "The saved forecast starts after the dataset cutoff of "
        "22 November 2026. It is a historical model projection, "
        "not a live forecast from today's date. Model validation "
        "is preliminary because the test period is small."
    )

else:
    st.info("Forecast data is unavailable.")


# ============================================================
# 18. REFUND ANOMALY MONITORING
# ============================================================

st.divider()

st.header("Refund Anomaly Monitoring")

if not refund_data.empty:

    refund_view = refund_data.copy()

    if selected_city != "All":
        refund_view = refund_view[
            refund_view["city"] == selected_city
        ]

    st.dataframe(
        refund_view.round(2),
        use_container_width=True,
        hide_index=True
    )

    if not refund_view.empty:

        fig_refunds = px.bar(
            refund_view,
            x="city",
            y="anomaly_percentage",
            color="city",
            title="Flagged Refund Percentage by City"
        )

        st.plotly_chart(
            fig_refunds,
            use_container_width=True
        )

if not refund_cases.empty:

    st.subheader("Refund Cases for Investigation")

    review = refund_cases.copy()

    if selected_city != "All":
        review = review[
            review["city"] == selected_city
        ]

    if "anomaly_prediction" in review.columns:
        review = review[
            review["anomaly_prediction"] == -1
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
        if column in review.columns
    ]

    st.metric(
        "Flagged Cases for Review",
        f"{len(review):,}"
    )

    st.dataframe(
        review[review_columns],
        use_container_width=True,
        hide_index=True
    )

    refund_csv = review[
        review_columns
    ].to_csv(index=False).encode("utf-8")

    st.download_button(
        "Download Refund Review CSV",
        data=refund_csv,
        file_name="zippto_refund_review.csv",
        mime="text/csv"
    )

st.caption(
    "Anomaly flags indicate unusual refund patterns for investigation. "
    "They are not proof of fraud or misconduct."
)


# ============================================================
# 19. CSV AND EXCEL DOWNLOADS
# ============================================================

st.divider()

st.header("Download Business Reports")

download_columns = [
    "order_id",
    "customer_id",
    "city",
    "created_at",
    "hour_band",
    "gmv",
    "discount",
    "delivery_fee",
    "refunded_gmv",
    "net_gmv",
    "delivered_minutes",
    "promised_minutes",
    "experiment_group",
    "variable_margin"
]

download_columns = [
    column for column in download_columns
    if column in filtered.columns
]

export_data = filtered[
    download_columns
].copy()

csv_data = export_data.to_csv(
    index=False
).encode("utf-8")

excel_data = make_excel_report(
    export_data,
    current_metrics,
    city_margin
)

download1, download2 = st.columns(2)

with download1:

    st.download_button(
        "Download Filtered CSV",
        data=csv_data,
        file_name="zippto_filtered_orders.csv",
        mime="text/csv",
        use_container_width=True
    )

with download2:

    st.download_button(
        "Download Excel Report",
        data=excel_data,
        file_name="zippto_business_report.xlsx",
        mime=(
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        ),
        use_container_width=True
    )


# ============================================================
# 20. FOOTER
# ============================================================

st.divider()

st.caption(
    "Zippto Night Owl | Interactive Business Intelligence Dashboard"
)

st.caption(
    "Built with Python, SQL, Streamlit, Plotly and Machine Learning."
)
