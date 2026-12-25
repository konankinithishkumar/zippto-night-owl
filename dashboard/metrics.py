import numpy as np


def filter_data(
    data,
    cities,
    hour_band,
    weeks,
    experiment_group,
    stores
):

    filtered = data[
        data["city"].isin(cities)
        & data["launch_week"].isin(weeks)
        & data["store_id"].isin(stores)
    ]

    if hour_band != "All":
        filtered = filtered[
            filtered["hour_band"] == hour_band
        ]

    if experiment_group != "All":
        filtered = filtered[
            filtered["experiment_group"] == experiment_group
        ]

    return filtered


def calculate_unallocated_cost(
    calendar,
    cities,
    hour_band,
    weeks,
    experiment_group,
    stores
):

    if hour_band == "Day":
        return 0.0

    # Empty store-nights have no customer group assignment
    if experiment_group != "All":
        return 0.0

    filtered = calendar[
        calendar["city"].isin(cities)
        & calendar["launch_week"].isin(weeks)
        & calendar["store_id"].isin(stores)
    ]

    return filtered["unallocated_store_cost"].sum()


def calculate_kpis(metrics, customers, unallocated_cost=0):

    total_orders = metrics["total_orders"].sum()

    if total_orders == 0:
        return None

    total_gmv = metrics["total_gmv"].sum()

    total_refunds = metrics["total_refunds"].sum()

    total_margin = (
        metrics["contribution_margin"].sum()
        - unallocated_cost
    )

    on_time_orders = metrics["on_time_orders"].sum()

    customer_orders = customers.groupby(
        "customer_key"
    )["order_count"].sum()

    total_customers = len(customer_orders)

    repeat_customers = (customer_orders >= 2).sum()

    if customer_orders.sum() != total_orders:
        raise ValueError("Customer and order totals do not match")

    return {
        "orders": int(total_orders),
        "customers": total_customers,
        "gmv": total_gmv,
        "net_gmv": total_gmv - total_refunds,
        "aov": total_gmv / total_orders,
        "total_margin": total_margin,
        "cm_per_order": total_margin / total_orders,
        "repeat_customers": int(repeat_customers),
        "repeat_rate": repeat_customers / total_customers * 100,
        "on_time_pct": on_time_orders / total_orders * 100,
        "refund_rate": (
            total_refunds / total_gmv * 100
            if total_gmv > 0 else np.nan
        )
    }


def format_currency(value):

    sign = "-" if value < 0 else ""

    amount = abs(value)

    if amount >= 10000000:
        return f"{sign}₹{amount / 10000000:.2f} Cr"

    if amount >= 100000:
        return f"{sign}₹{amount / 100000:.2f} L"

    return f"{sign}₹{amount:,.2f}"