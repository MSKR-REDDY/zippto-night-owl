
import sqlite3
import pandas as pd
import streamlit as st
import plotly.express as px

DB_PATH = "database/zippto_night_owl.db"

st.set_page_config(
    page_title="Zippto Night Owl Analytics",
    page_icon="🌙",
    layout="wide"
)

st.title("🌙 Zippto Night Owl Analytics")
st.caption("Late-night order performance, profitability and customer behaviour")

# -----------------------------
# LOAD DATA
# -----------------------------

@st.cache_data
def load_data():
    conn = sqlite3.connect(DB_PATH)

    orders = pd.read_sql_query(
        "SELECT * FROM cleaned_orders", conn
    )

    stores = pd.read_sql_query(
        "SELECT * FROM stores", conn
    )

    assignments = pd.read_sql_query(
        "SELECT customer_id, experiment_group FROM experiment_assignment",
        conn
    )

    rider_costs = pd.read_sql_query(
        "SELECT * FROM rider_costs", conn
    )

    config = pd.read_sql_query(
        "SELECT * FROM cost_config", conn
    )

    conn.close()

    orders["created_at"] = pd.to_datetime(orders["created_at"])
    orders["date"] = orders["created_at"].dt.date

    orders = orders.merge(
        assignments,
        on="customer_id",
        how="left"
    )

    orders["experiment_group"] = (
        orders["experiment_group"].fillna("Not assigned")
    )

    orders["hour"] = pd.to_numeric(orders["hour"])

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
        (orders["gmv"] - orders["discount"] - orders["refunded_gmv"])
        * gross_margin
        + orders["delivery_fee"]
        - orders["rider_cost_per_order"]
        - packaging_cost
    )

    return orders, stores, gross_margin, packaging_cost, night_store_cost


orders, stores, gross_margin, packaging_cost, night_store_cost = load_data()

# -----------------------------
# FILTERS
# -----------------------------

st.sidebar.header("Dashboard Filters")

min_date = orders["created_at"].min().date()
max_date = orders["created_at"].max().date()

date_range = st.sidebar.date_input(
    "Select date range",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date
)

if not isinstance(date_range, (tuple, list)) or len(date_range) != 2:
    st.warning("Please select both a start date and an end date.")
    st.stop()

start_date, end_date = date_range

city_options = ["All"] + sorted(orders["city"].dropna().unique().tolist())

selected_city = st.sidebar.selectbox(
    "City",
    city_options
)

hour_options = ["All", "Night", "Day"]

selected_hour = st.sidebar.selectbox(
    "Hour band",
    hour_options
)

experiment_options = (
    ["All"] +
    sorted(orders["experiment_group"].dropna().unique().tolist())
)

selected_experiment = st.sidebar.selectbox(
    "Experiment group",
    experiment_options
)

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

if filtered.empty:
    st.warning("No orders found for the selected filters.")
    st.stop()

# -----------------------------
# KPI CALCULATIONS
# -----------------------------

total_orders = len(filtered)
total_gmv = filtered["gmv"].sum()
total_refunds = filtered["refunded_gmv"].sum()
net_gmv = total_gmv - total_refunds

aov = filtered["gmv"].mean()

on_time_orders = (
    filtered["delivered_minutes"]
    <= filtered["promised_minutes"]
).sum()

on_time_rate = (
    on_time_orders / total_orders * 100
    if total_orders else 0
)

variable_margin_total = filtered["variable_margin"].sum()
variable_margin_per_order = (
    variable_margin_total / total_orders
    if total_orders else 0
)

# Night store cost is a fixed operating cost.
# It is shown separately and deducted only for an unfiltered
# experiment view to avoid misleading cohort-level allocations.

night_store_data = stores[
    stores["night_enabled"] == 1
].copy()

if selected_city != "All":
    night_store_data = night_store_data[
        night_store_data["city"] == selected_city
    ]

number_of_days = (end_date - start_date).days + 1

fixed_night_cost = (
    len(night_store_data) * number_of_days * night_store_cost
)

if selected_hour == "Day":
    fixed_night_cost = 0

if selected_experiment == "All":
    contribution_margin = variable_margin_total - fixed_night_cost
    margin_label = "Contribution margin after fixed night cost"
else:
    contribution_margin = variable_margin_total
    margin_label = "Variable margin (cohort view)"

margin_per_order = (
    contribution_margin / total_orders
    if total_orders else 0
)

# Customer repeat rate among customers with night orders
night_orders = filtered[
    filtered["hour_band"] == "Night"
]

night_customer_counts = night_orders.groupby(
    "customer_id"
).size()

repeat_rate = (
    (night_customer_counts >= 2).mean() * 100
    if len(night_customer_counts) else 0
)

# -----------------------------
# KPI DISPLAY
# -----------------------------

st.subheader("Business Performance")

c1, c2, c3, c4 = st.columns(4)

c1.metric("Delivered Orders", f"{total_orders:,}")
c2.metric("Net GMV", f"₹{net_gmv:,.0f}")
c3.metric("Average Order Value", f"₹{aov:,.2f}")
c4.metric("On-Time Delivery", f"{on_time_rate:.2f}%")

c5, c6, c7, c8 = st.columns(4)

c5.metric("Variable Margin", f"₹{variable_margin_total:,.0f}")
c6.metric("Fixed Night Store Cost", f"₹{fixed_night_cost:,.0f}")
c7.metric("Contribution Margin / Order", f"₹{margin_per_order:,.2f}")
c8.metric("Night Repeat Rate", f"{repeat_rate:.2f}%")

st.caption(
    f"{margin_label}. Fixed night store costs are shown separately "
    "for experiment-group views."
)

st.divider()

# -----------------------------
# DAILY ORDER TREND
# -----------------------------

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

st.plotly_chart(fig_daily, use_container_width=True)

# -----------------------------
# CITY PERFORMANCE
# -----------------------------

st.subheader("City Performance")

city_data = (
    filtered.groupby("city")
    .agg(
        orders=("order_id", "count"),
        gmv=("gmv", "sum"),
        variable_margin=("variable_margin", "sum")
    )
    .reset_index()
)

city_data["variable_margin_per_order"] = (
    city_data["variable_margin"] / city_data["orders"]
)

fig_city = px.bar(
    city_data,
    x="city",
    y="variable_margin_per_order",
    color="city",
    title="Variable Margin per Order by City",
    labels={
        "city": "City",
        "variable_margin_per_order": "Margin per Order (₹)"
    }
)

st.plotly_chart(fig_city, use_container_width=True)

# -----------------------------
# HOUR BAND ANALYSIS
# -----------------------------

st.subheader("Night vs Day Analysis")

hour_data = (
    filtered.groupby("hour_band")
    .agg(
        orders=("order_id", "count"),
        average_gmv=("gmv", "mean"),
        average_variable_margin=("variable_margin", "mean"),
        average_delivery_time=("delivered_minutes", "mean")
    )
    .reset_index()
)

st.dataframe(
    hour_data.round(2),
    use_container_width=True,
    hide_index=True
)

# -----------------------------
# EXPERIMENT ANALYSIS
# -----------------------------

st.subheader("Free Delivery Experiment")

experiment_data = (
    filtered.groupby("experiment_group")
    .agg(
        assigned_customer_orders=("order_id", "count"),
        average_order_value=("gmv", "mean"),
        variable_margin=("variable_margin", "sum")
    )
    .reset_index()
)

st.dataframe(
    experiment_data.round(2),
    use_container_width=True,
    hide_index=True
)

# -----------------------------
# ORDER DRILL-DOWN
# -----------------------------

st.subheader("Order-Level Details")

detail_columns = [
    "order_id",
    "customer_id",
    "city",
    "created_at",
    "hour_band",
    "gmv",
    "discount",
    "delivery_fee",
    "refunded_gmv",
    "delivered_minutes",
    "promised_minutes",
    "experiment_group",
    "variable_margin"
]

st.dataframe(
    filtered[detail_columns].sort_values(
        "created_at", ascending=False
    ),
    use_container_width=True,
    hide_index=True
)

# -----------------------------
# DOWNLOAD
# -----------------------------

csv_data = filtered.to_csv(index=False).encode("utf-8")

st.download_button(
    "Download filtered order data",
    data=csv_data,
    file_name="zippto_filtered_orders.csv",
    mime="text/csv"
)

st.success("Dashboard loaded successfully.")
