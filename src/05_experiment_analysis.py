
import os
import sqlite3
import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.stats.proportion import proportions_ztest

# ==================================================
# 1. PROJECT PATHS
# ==================================================

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DB_PATH = os.path.join(
    BASE_DIR, "database", "zippto_night_owl.db"
)

OUTPUT_DIR = os.path.join(BASE_DIR, "outputs")
os.makedirs(OUTPUT_DIR, exist_ok=True)

# ==================================================
# 2. LOAD DATABASE TABLES
# ==================================================

connection = sqlite3.connect(DB_PATH)

assignments = pd.read_sql_query(
    "SELECT * FROM experiment_assignment", connection
)

orders = pd.read_sql_query(
    "SELECT * FROM cleaned_orders", connection
)

customers = pd.read_sql_query(
    "SELECT * FROM customers", connection
)

rider_costs = pd.read_sql_query(
    "SELECT * FROM rider_costs", connection
)

cost_config = pd.read_sql_query(
    "SELECT * FROM cost_config", connection
).iloc[0]

connection.close()

# ==================================================
# 3. PREPARE DATA
# ==================================================

assignments["assigned_at"] = pd.to_datetime(
    assignments["assigned_at"]
)

orders["created_at"] = pd.to_datetime(
    orders["created_at"]
)

launch_date = pd.Timestamp("2026-09-28")

assignments = assignments[
    assignments["assigned_at"] >= launch_date
].copy()

# Keep only the two expected experiment groups.
assignments = assignments[
    assignments["experiment_group"].isin(
        ["control", "free_delivery"]
    )
].copy()

# One assignment per customer is required.
assignments = assignments.drop_duplicates(
    subset=["customer_id"],
    keep="first"
)

# ==================================================
# 4. FILTER NIGHT ORDERS AFTER ASSIGNMENT
# ==================================================

experiment_orders = orders.merge(
    assignments[
        ["customer_id", "experiment_group", "assigned_at"]
    ],
    on="customer_id",
    how="inner"
)

experiment_orders = experiment_orders[
    (
        experiment_orders["created_at"]
        >= experiment_orders["assigned_at"]
    )
    & (
        experiment_orders["created_at"]
        >= launch_date
    )
    & (
        experiment_orders["hour"].between(0, 3)
    )
].copy()

# ==================================================
# 5. CUSTOMER-LEVEL METRICS
# ==================================================

customer_metrics = assignments[
    ["customer_id", "experiment_group"]
].copy()

night_summary = (
    experiment_orders.groupby("customer_id")
    .agg(
        night_orders=("order_id", "count"),
        night_gmv=("gmv", "sum"),
        night_aov=("gmv", "mean")
    )
    .reset_index()
)

customer_metrics = customer_metrics.merge(
    night_summary,
    on="customer_id",
    how="left"
)

customer_metrics["night_orders"] = (
    customer_metrics["night_orders"].fillna(0)
)

customer_metrics["night_gmv"] = (
    customer_metrics["night_gmv"].fillna(0)
)

customer_metrics["night_orders"] = (
    customer_metrics["night_orders"].astype(int)
)

customer_metrics["converted"] = (
    customer_metrics["night_orders"] > 0
).astype(int)

# ==================================================
# 6. VARIABLE CONTRIBUTION MARGIN
# ==================================================

experiment_orders = experiment_orders.merge(
    rider_costs,
    on="hour",
    how="left"
)

experiment_orders["rider_cost_per_order"] = (
    experiment_orders["rider_cost_per_order"].fillna(0)
)

gross_margin = float(
    cost_config["gross_margin_on_goods"]
)

packaging_cost = float(
    cost_config["packaging_cost_per_order"]
)

experiment_orders["variable_contribution"] = (
    (
        experiment_orders["gmv"]
        - experiment_orders["discount"]
        - experiment_orders["refunded_gmv"]
    ) * gross_margin
    + experiment_orders["delivery_fee"]
    - experiment_orders["rider_cost_per_order"]
    - packaging_cost
)

margin_summary = (
    experiment_orders.groupby("customer_id")
    ["variable_contribution"]
    .sum()
    .reset_index()
)

customer_metrics = customer_metrics.merge(
    margin_summary,
    on="customer_id",
    how="left"
)

customer_metrics["variable_contribution"] = (
    customer_metrics["variable_contribution"].fillna(0)
)

# ==================================================
# 7. EXPERIMENT GROUP SUMMARY
# ==================================================

group_summary = (
    customer_metrics.groupby("experiment_group")
    .agg(
        assigned_users=("customer_id", "nunique"),
        users_with_night_orders=("converted", "sum"),
        total_night_orders=("night_orders", "sum"),
        orders_per_assigned_user=("night_orders", "mean"),
        conversion_rate=("converted", "mean"),
        variable_margin_per_assigned_user=(
            "variable_contribution", "mean"
        )
    )
    .reset_index()
)

group_summary["conversion_percentage"] = (
    group_summary["conversion_rate"] * 100
)

aov_summary = (
    experiment_orders.groupby("experiment_group")
    .agg(
        night_average_order_value=("gmv", "mean")
    )
    .reset_index()
)

group_summary = group_summary.merge(
    aov_summary,
    on="experiment_group",
    how="left"
)

# ==================================================
# 8. PREPARE CONTROL AND TREATMENT GROUPS
# ==================================================

control = customer_metrics[
    customer_metrics["experiment_group"] == "control"
].copy()

treatment = customer_metrics[
    customer_metrics["experiment_group"] == "free_delivery"
].copy()

if len(control) == 0 or len(treatment) == 0:
    raise ValueError(
        "Both control and free_delivery groups must contain users."
    )

# ==================================================
# 9. CONVERSION SIGNIFICANCE TEST
# ==================================================

conversion_counts = [
    int(treatment["converted"].sum()),
    int(control["converted"].sum())
]

conversion_sizes = [
    len(treatment),
    len(control)
]

z_stat, conversion_p = proportions_ztest(
    conversion_counts,
    conversion_sizes
)

treatment_conversion = treatment["converted"].mean()
control_conversion = control["converted"].mean()

conversion_difference = (
    treatment_conversion - control_conversion
)

conversion_se = np.sqrt(
    treatment_conversion * (1 - treatment_conversion)
    / len(treatment)
    +
    control_conversion * (1 - control_conversion)
    / len(control)
)

conversion_ci = (
    conversion_difference - 1.96 * conversion_se,
    conversion_difference + 1.96 * conversion_se
)

# ==================================================
# 10. ORDER FREQUENCY TEST
# ==================================================

frequency_test = stats.ttest_ind(
    treatment["night_orders"],
    control["night_orders"],
    equal_var=False
)

treatment_frequency = treatment["night_orders"].mean()
control_frequency = control["night_orders"].mean()

frequency_difference = (
    treatment_frequency - control_frequency
)

frequency_lift = (
    frequency_difference / control_frequency * 100
    if control_frequency > 0 else np.nan
)

treatment_var = treatment["night_orders"].var(ddof=1)
control_var = control["night_orders"].var(ddof=1)

frequency_se = np.sqrt(
    treatment_var / len(treatment)
    + control_var / len(control)
)

df_num = frequency_se ** 4

df_den = (
    (treatment_var / len(treatment)) ** 2
    / (len(treatment) - 1)
    +
    (control_var / len(control)) ** 2
    / (len(control) - 1)
)

welch_df = df_num / df_den

critical_value = stats.t.ppf(
    0.975, welch_df
)

frequency_ci = (
    frequency_difference - critical_value * frequency_se,
    frequency_difference + critical_value * frequency_se
)

frequency_lift_ci = (
    frequency_ci[0] / control_frequency * 100,
    frequency_ci[1] / control_frequency * 100
)

# ==================================================
# 11. VARIABLE MARGIN SIGNIFICANCE
# ==================================================

margin_test = stats.ttest_ind(
    treatment["variable_contribution"],
    control["variable_contribution"],
    equal_var=False
)

margin_difference = (
    treatment["variable_contribution"].mean()
    - control["variable_contribution"].mean()
)

# ==================================================
# 12. RANDOMIZATION BALANCE CHECK
# ==================================================

balance = assignments.merge(
    customers[["customer_id", "city", "signup_date"]],
    on="customer_id",
    how="left"
)

city_table = pd.crosstab(
    balance["experiment_group"],
    balance["city"]
)

if city_table.shape[0] == 2 and city_table.shape[1] > 1:
    city_chi2, city_p, _, _ = stats.chi2_contingency(
        city_table
    )
else:
    city_chi2 = np.nan
    city_p = np.nan

# ==================================================
# 13. DISPLAY RESULTS
# ==================================================

print("\n==============================================")
print("ZIPPTO NIGHT OWL - EXPERIMENT ANALYSIS")
print("==============================================")

print("\nEXPERIMENT GROUP PERFORMANCE")
print(group_summary.round(4).to_string(index=False))

print("\nRANDOMIZATION BALANCE")
print("\nAssignment counts:")
print(assignments["experiment_group"].value_counts())

print("\nCity distribution:")
print(city_table)

print(
    "\nCity balance chi-square p-value:",
    round(city_p, 6) if pd.notna(city_p) else "Unavailable"
)

print("\nCONVERSION TEST")
print("Z-statistic:", round(z_stat, 4))
print("P-value:", round(conversion_p, 6))
print(
    "Conversion difference (percentage points):",
    round(conversion_difference * 100, 3)
)
print(
    "Conversion 95% CI:",
    tuple(round(x * 100, 3) for x in conversion_ci)
)

print("\nORDER FREQUENCY TEST")
print("Control orders/user:", round(control_frequency, 4))
print("Treatment orders/user:", round(treatment_frequency, 4))
print("Frequency lift (%):", round(frequency_lift, 2))
print("P-value:", round(frequency_test.pvalue, 6))
print(
    "Frequency lift 95% CI (%):",
    tuple(round(x, 2) for x in frequency_lift_ci)
)

print("\nVARIABLE CONTRIBUTION MARGIN")
print(
    "Control margin/user:",
    round(control["variable_contribution"].mean(), 2)
)
print(
    "Treatment margin/user:",
    round(treatment["variable_contribution"].mean(), 2)
)
print("Difference per user:", round(margin_difference, 2))
print("P-value:", round(margin_test.pvalue, 6))

# ==================================================
# 14. SAVE RESULTS
# ==================================================

group_summary.to_csv(
    os.path.join(
        OUTPUT_DIR, "experiment_group_summary.csv"
    ),
    index=False
)

customer_metrics.to_csv(
    os.path.join(
        OUTPUT_DIR, "experiment_customer_metrics.csv"
    ),
    index=False
)

city_table.to_csv(
    os.path.join(
        OUTPUT_DIR, "experiment_city_balance.csv"
    )
)

print("\nOUTPUT FILES SAVED:")
print("1. experiment_group_summary.csv")
print("2. experiment_customer_metrics.csv")
print("3. experiment_city_balance.csv")

print("\nEXPERIMENT ANALYSIS COMPLETED!")
