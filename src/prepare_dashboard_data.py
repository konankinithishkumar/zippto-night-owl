from pathlib import Path

import numpy as np
import pandas as pd


base_dir = Path(__file__).resolve().parent.parent

processed_dir = base_dir / "data" / "processed"
dashboard_dir = base_dir / "dashboard_data"


def load_dashboard_sources():

    economics_path = processed_dir / "order_economics.parquet"

    calendar_path = processed_dir / "store_nights.parquet"

    if not economics_path.exists():
        raise FileNotFoundError("Order economics dataset not found")

    if not calendar_path.exists():
        raise FileNotFoundError("Store-night calendar not found")

    orders = pd.read_parquet(economics_path)

    calendar = pd.read_parquet(calendar_path)

    return orders, calendar


def create_dashboard_metrics(orders):

    dimensions = [
        "city",
        "store_id",
        "launch_week",
        "hour_band",
        "experiment_group"
    ]

    if orders[dimensions].isna().any().any():
        raise ValueError("Missing dashboard filter values")

    metrics = orders.groupby(
        dimensions,
        observed=True
    ).agg(
        total_orders=("order_id", "size"),
        total_gmv=("gmv", "sum"),
        total_refunds=("refund_amount", "sum"),
        net_gmv=("net_gmv", "sum"),
        total_discount=("discount", "sum"),
        delivery_fee=("delivery_fee", "sum"),
        goods_margin=("goods_margin", "sum"),
        net_revenue=("net_revenue", "sum"),
        rider_cost=("rider_cost", "sum"),
        packaging_cost=("packaging_cost", "sum"),
        variable_margin=("margin_before_store", "sum"),
        allocated_store_cost=("store_cost_per_order", "sum"),
        contribution_margin=("contribution_margin", "sum"),
        on_time_orders=("is_on_time", "sum"),
        refunded_orders=("is_refunded", "sum"),
        total_delivery_minutes=("delivered_minutes", "sum")
    ).reset_index()

    print("\nDashboard metrics created")
    print("Aggregated records:", len(metrics))

    return metrics


def create_dashboard_customers(orders):

    columns = [
        "customer_id",
        "city",
        "store_id",
        "launch_week",
        "hour_band",
        "experiment_group"
    ]

    customers = orders[columns].copy()

    if customers.isna().any().any():
        raise ValueError("Missing customer information")

    # Replace original customer IDs with internal numeric keys
    customers["customer_key"] = pd.factorize(
        customers["customer_id"],
        sort=False
    )[0].astype("int32")

    customers = customers.drop(columns="customer_id")

    dimensions = [
        "customer_key",
        "city",
        "store_id",
        "launch_week",
        "hour_band",
        "experiment_group"
    ]

    customer_orders = customers.groupby(
        dimensions,
        observed=True
    ).size().reset_index(name="order_count")

    if customer_orders["customer_key"].nunique() != orders[
        "customer_id"
    ].nunique():
        raise ValueError("Customer key reconciliation failed")

    print("\nDashboard customer dataset created")

    print("Customer records:", len(customer_orders))

    print(
        "Unique customer keys:",
        customer_orders["customer_key"].nunique()
    )

    return customer_orders


def create_dashboard_calendar(calendar):

    data = calendar.copy()

    data["order_date"] = pd.to_datetime(
        data["order_date"]
    ).dt.normalize()

    if data.isna().any().any():
        raise ValueError("Missing store-night information")

    if data.duplicated(["store_id", "order_date"]).any():
        raise ValueError("Duplicate store-night records")

    launch_date = pd.Timestamp("2026-09-28")

    data["launch_week"] = (
        (data["order_date"] - launch_date).dt.days // 7
    ) + 1

    if not data["launch_week"].between(1, 8).all():
        raise ValueError("Unexpected store operating dates")

    data["zero_order_night"] = data["night_orders"] == 0

    data["unallocated_store_cost"] = np.where(
        data["zero_order_night"],
        data["store_cost"],
        0
    )

    store_calendar = data.groupby(
        ["city", "store_id", "launch_week"]
    ).agg(
        store_nights=("order_date", "size"),
        night_orders=("night_orders", "sum"),
        total_store_cost=("store_cost", "sum"),
        zero_order_nights=("zero_order_night", "sum"),
        unallocated_store_cost=("unallocated_store_cost", "sum")
    ).reset_index()

    print("\nDashboard store calendar created")

    print("Store-week records:", len(store_calendar))

    print(
        "Total store-nights:",
        store_calendar["store_nights"].sum()
    )

    return store_calendar


def calculate_dashboard_kpis(metrics, customers, unallocated_cost=0):

    total_orders = metrics["total_orders"].sum()

    if total_orders == 0:
        raise ValueError("No orders available for KPI calculation")

    total_gmv = metrics["total_gmv"].sum()

    contribution_margin = (
        metrics["contribution_margin"].sum()
        - unallocated_cost
    )

    on_time_orders = metrics["on_time_orders"].sum()

    customer_orders = customers.groupby(
        "customer_key"
    )["order_count"].sum()

    total_customers = len(customer_orders)

    if total_customers == 0:
        raise ValueError("No customers available for KPI calculation")

    if customer_orders.sum() != total_orders:
        raise ValueError("Customer and order totals do not match")

    repeat_customers = (customer_orders >= 2).sum()

    return {
        "total_orders": total_orders,
        "total_customers": total_customers,
        "total_gmv": total_gmv,
        "aov": total_gmv / total_orders,
        "total_contribution_margin": contribution_margin,
        "cm_per_order": contribution_margin / total_orders,
        "repeat_customers": repeat_customers,
        "repeat_rate_pct": repeat_customers / total_customers * 100,
        "on_time_pct": on_time_orders / total_orders * 100
    }


def validate_dashboard_data(
    orders,
    calendar,
    metrics,
    customers,
    store_calendar
):

    print("\nDashboard data validation")

    if orders["order_id"].duplicated().any():
        raise ValueError("Duplicate source orders")

    if not orders["is_post_launch"].all():
        raise ValueError("Pre-launch orders found")

    if metrics.isna().any().any():
        raise ValueError("Missing dashboard metrics")

    if customers.isna().any().any():
        raise ValueError("Missing dashboard customer data")

    if metrics["total_orders"].sum() != len(orders):
        raise ValueError("Order count mismatch")

    if customers["order_count"].sum() != len(orders):
        raise ValueError("Customer order count mismatch")

    if metrics["on_time_orders"].sum() != orders["is_on_time"].sum():
        raise ValueError("On-time order mismatch")

    if store_calendar["store_nights"].sum() != len(calendar):
        raise ValueError("Store-night count mismatch")

    if store_calendar["night_orders"].sum() != (
        orders["hour_band"] == "Night"
    ).sum():
        raise ValueError("Store calendar demand mismatch")

    financial_columns = {
        "gmv": "total_gmv",
        "refund_amount": "total_refunds",
        "net_gmv": "net_gmv",
        "discount": "total_discount",
        "delivery_fee": "delivery_fee",
        "goods_margin": "goods_margin",
        "net_revenue": "net_revenue",
        "rider_cost": "rider_cost",
        "packaging_cost": "packaging_cost",
        "margin_before_store": "variable_margin",
        "store_cost_per_order": "allocated_store_cost",
        "contribution_margin": "contribution_margin"
    }

    for source_column, dashboard_column in financial_columns.items():

        original_total = orders[source_column].sum()

        dashboard_total = metrics[dashboard_column].sum()

        if not np.isclose(
            original_total,
            dashboard_total,
            rtol=0,
            atol=0.01
        ):
            raise ValueError(
                f"Financial mismatch in {dashboard_column}"
            )

    allocated_cost = metrics["allocated_store_cost"].sum()

    unallocated_cost = store_calendar[
        "unallocated_store_cost"
    ].sum()

    actual_store_cost = calendar["store_cost"].sum()

    if not np.isclose(
        allocated_cost + unallocated_cost,
        actual_store_cost,
        rtol=0,
        atol=0.01
    ):
        raise ValueError("Store cost reconciliation failed")

    if (
        metrics.loc[
            metrics["hour_band"] == "Day",
            "allocated_store_cost"
        ].abs() > 0.01
    ).any():
        raise ValueError("Day orders contain night store expenses")

    print("Order reconciliation passed")
    print("Customer reconciliation passed")
    print("Financial reconciliation passed")
    print("Store cost reconciliation passed")
    print("Delivery performance reconciliation passed")
    print("Dashboard data validation passed")


def display_dashboard_kpis(metrics, customers, store_calendar):

    results = []

    for band in ["All", "Day", "Night"]:

        if band == "All":

            filtered_metrics = metrics
            filtered_customers = customers

        else:

            filtered_metrics = metrics[
                metrics["hour_band"] == band
            ]

            filtered_customers = customers[
                customers["hour_band"] == band
            ]

        if band in ["All", "Night"]:

            unallocated_cost = store_calendar[
                "unallocated_store_cost"
            ].sum()

        else:

            unallocated_cost = 0

        kpis = calculate_dashboard_kpis(
            filtered_metrics,
            filtered_customers,
            unallocated_cost
        )

        kpis["hour_band"] = band

        results.append(kpis)

    summary = pd.DataFrame(results)

    columns = [
        "hour_band",
        "total_orders",
        "total_customers",
        "total_gmv",
        "aov",
        "total_contribution_margin",
        "cm_per_order",
        "repeat_customers",
        "repeat_rate_pct",
        "on_time_pct"
    ]

    print("\nDashboard KPI benchmarks")

    print(
        summary[columns].round(2).to_string(index=False)
    )

    return summary[columns]


def export_dashboard_data(datasets):

    dashboard_dir.mkdir(parents=True, exist_ok=True)

    print("\nExporting dashboard datasets")

    for filename, data in datasets.items():

        if data.empty:
            raise ValueError(f"Empty dashboard dataset: {filename}")

        file_path = dashboard_dir / filename

        data.to_parquet(
            file_path,
            index=False,
            compression="snappy"
        )

        exported = pd.read_parquet(file_path)

        pd.testing.assert_frame_equal(
            data.reset_index(drop=True),
            exported,
            check_dtype=False
        )

        file_size = file_path.stat().st_size / (1024 * 1024)

        print(
            filename,
            "-",
            len(exported),
            "rows -",
            round(file_size, 3),
            "MB"
        )

    print("Dashboard datasets exported successfully")


def main():

    orders, calendar = load_dashboard_sources()

    print("Source orders:", len(orders))

    print(
        "Source customers:",
        orders["customer_id"].nunique()
    )

    metrics = create_dashboard_metrics(orders)

    customers = create_dashboard_customers(orders)

    store_calendar = create_dashboard_calendar(calendar)

    validate_dashboard_data(
        orders,
        calendar,
        metrics,
        customers,
        store_calendar
    )

    display_dashboard_kpis(
        metrics,
        customers,
        store_calendar
    )

    datasets = {
        "dashboard_metrics.parquet": metrics,
        "dashboard_customers.parquet": customers,
        "dashboard_store_nights.parquet": store_calendar
    }

    export_dashboard_data(datasets)


if __name__ == "__main__":
    main()