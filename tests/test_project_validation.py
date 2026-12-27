
from pathlib import Path
import sqlite3

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]

DB_PATH = ROOT / "database" / "zippto_night_owl.db"
OUTPUTS = ROOT / "outputs"
PROCESSED = ROOT / "data" / "processed_output"


def test_database_exists():
    assert DB_PATH.exists(), "SQLite database is missing."


def test_required_database_tables():
    assert DB_PATH.exists()

    with sqlite3.connect(DB_PATH) as conn:
        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }

    required = {
        "cleaned_orders",
        "customers",
        "stores",
        "experiment_assignment",
        "rider_costs",
        "cost_config",
    }

    assert required.issubset(tables)


def test_cleaned_orders_quality():
    with sqlite3.connect(DB_PATH) as conn:
        orders = pd.read_sql_query(
            "SELECT * FROM cleaned_orders",
            conn
        )

    assert len(orders) > 0
    assert orders["order_id"].notna().all()
    assert orders["customer_id"].notna().all()
    assert orders["created_at"].notna().all()

    assert orders["order_id"].is_unique

    assert set(orders["hour_band"].dropna().unique()).issubset(
        {"Day", "Night"}
    )

    assert set(orders["city"].dropna().unique()).issubset(
        {"Bengaluru", "Mumbai", "Gurugram", "Hyderabad"}
    )

    assert (orders["gmv"] >= 0).all()
    assert (orders["refunded_gmv"] >= 0).all()


def test_cleaned_order_count():
    with sqlite3.connect(DB_PATH) as conn:
        count = pd.read_sql_query(
            "SELECT COUNT(*) AS total FROM cleaned_orders",
            conn
        ).iloc[0, 0]

    assert count == 316981


def test_data_quality_audit_exists():
    audit_path = PROCESSED / "data_quality_audit.csv"

    assert audit_path.exists()

    audit = pd.read_csv(audit_path)

    assert {"metric", "count"}.issubset(audit.columns)

    assert not audit.empty


def test_advanced_analytics_outputs_exist():
    required_files = [
        "advanced_customer_rfm.csv",
        "advanced_cohort_retention.csv",
        "advanced_city_performance.csv",
        "advanced_hourly_performance.csv",
    ]

    for filename in required_files:
        assert (OUTPUTS / filename).exists(), (
            f"Missing output: {filename}"
        )


def test_customer_rfm_output():
    path = OUTPUTS / "advanced_customer_rfm.csv"
    rfm = pd.read_csv(path)

    required_columns = {
        "customer_id",
        "recency_days",
        "frequency",
        "monetary_value",
        "customer_segment",
    }

    assert required_columns.issubset(rfm.columns)
    assert not rfm.empty
    assert rfm["customer_id"].is_unique

    assert (rfm["frequency"] > 0).all()
    assert (rfm["monetary_value"] >= 0).all()


def test_customer_ml_segments():
    path = OUTPUTS / "customer_ml_segments.csv"
    segments = pd.read_csv(path)

    assert {
        "customer_id",
        "recency_days",
        "frequency",
        "monetary_value",
        "cluster",
    }.issubset(segments.columns)

    assert not segments.empty
    assert segments["customer_id"].is_unique
    assert segments["cluster"].nunique() >= 2


def test_clustering_metrics():
    path = OUTPUTS / "customer_clustering_model_metrics.csv"
    metrics = pd.read_csv(path)

    assert {
        "clusters",
        "silhouette_score",
        "inertia",
    }.issubset(metrics.columns)

    assert not metrics.empty
    assert np.isfinite(metrics["silhouette_score"]).all()
    assert metrics["silhouette_score"].between(-1, 1).all()


def test_forecast_outputs():
    path = OUTPUTS / "night_order_ml_forecast.csv"
    forecast = pd.read_csv(path)

    assert {
        "date",
        "forecast_night_orders",
    }.issubset(forecast.columns)

    assert len(forecast) == 28
    assert forecast["forecast_night_orders"].notna().all()
    assert (forecast["forecast_night_orders"] >= 0).all()


def test_refund_anomaly_outputs():
    path = OUTPUTS / "refund_anomaly_city_summary.csv"
    anomalies = pd.read_csv(path)

    assert {
        "city",
        "refund_orders",
        "flagged_orders",
        "anomaly_percentage",
    }.issubset(anomalies.columns)

    assert len(anomalies) == 4
    assert anomalies["flagged_orders"].ge(0).all()
    assert anomalies["anomaly_percentage"].between(0, 100).all()


def test_unit_economics_outputs():
    path = OUTPUTS / "unit_economics_by_hour_band.csv"
    economics = pd.read_csv(path)

    assert {
        "hour_band",
        "orders",
        "net_revenue",
        "rider_cost",
        "packaging_cost",
        "night_store_cost",
        "contribution_margin",
        "contribution_margin_per_order",
    }.issubset(economics.columns)

    assert {"Day", "Night"}.issubset(
        set(economics["hour_band"])
    )

    assert economics["orders"].gt(0).all()


def test_experiment_outputs():
    path = OUTPUTS / "experiment_group_summary.csv"
    experiment = pd.read_csv(path)

    assert {
        "experiment_group",
        "assigned_users",
        "users_with_night_orders",
        "total_night_orders",
        "orders_per_assigned_user",
    }.issubset(experiment.columns)

    assert len(experiment) >= 2
    assert experiment["assigned_users"].gt(0).all()
