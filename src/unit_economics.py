import pandas as pd
import numpy as np
import json
from pathlib import Path

base_dir = Path(__file__).resolve().parent.parent

raw_dir = base_dir / "data" / "raw"
processed_dir = base_dir / "data" / "processed"

launch_date = pd.Timestamp("2026-09-28")
end_date = pd.Timestamp("2026-11-22")

def load_data():

    orders = pd.read_parquet(
        processed_dir / "cleaned_orders.parquet"
    )
    stores = pd.read_csv(
        raw_dir / "stores.csv"
    )
    rider_cost = pd.read_csv(
        raw_dir / "cost_rider_by_hour.csv"
    )
    with open(raw_dir / "cost_sheet.json", encoding="utf-8") as file:
        cost_sheet = json.load(file)

    return orders, stores, rider_cost, cost_sheet
def filter_post_launch_orders(orders):

    post_launch_orders = orders[
        orders["is_post_launch"]
    ].copy()

    if post_launch_orders.empty:
        raise ValueError("No post-launch orders found")

    valid_dates = post_launch_orders["order_date"].between(
        launch_date,
        end_date
    )

    if not valid_dates.all():
        raise ValueError("Orders outside the analysis period")

    if not post_launch_orders["order_id"].is_unique:
        raise ValueError("Duplicate orders found")

    expected_period = orders["order_date"].between(
        launch_date,
        end_date
    )

    if not orders["is_post_launch"].equals(expected_period):
        raise ValueError("Incorrect post-launch classification")

    return post_launch_orders
def calculate_net_revenue(orders, cost_sheet):

    gross_margin = cost_sheet["gross_margin_on_goods"]

    if not 0 < gross_margin <= 1:
        raise ValueError("Invalid gross margin percentage")

    orders["discounted_gmv"] = (
        orders["gmv"] - orders["discount"]
    )

    if (orders["discounted_gmv"] < 0).any():
        raise ValueError("Discount exceeds GMV")

    orders["goods_margin"] = (
        orders["discounted_gmv"] * gross_margin
    )

    orders["net_revenue"] = (
        orders["goods_margin"] + orders["delivery_fee"]
    )

    if orders["net_revenue"].isna().any():
        raise ValueError("Missing net revenue values")

    print("Net revenue calculated successfully")

    return orders
def calculate_variable_costs(orders, rider_cost, cost_sheet):

    packaging_cost = cost_sheet["packaging_cost_per_order"]

    if packaging_cost < 0:
        raise ValueError("Invalid packaging cost")

    if rider_cost["hour"].duplicated().any():
        raise ValueError("Duplicate rider cost hours")

    expected_hours = set(range(24))

    available_hours = set(rider_cost["hour"])

    if expected_hours != available_hours:
        raise ValueError("Incomplete or invalid rider cost hours")

    if (rider_cost["rider_cost_per_order"] <= 0).any():
        raise ValueError("Invalid rider cost")

    rider_cost_mapping = rider_cost.set_index(
        "hour"
    )["rider_cost_per_order"]

    orders["rider_cost"] = orders["order_hour"].map(
        rider_cost_mapping
    )

    if orders["rider_cost"].isna().any():
        raise ValueError("Missing rider cost for orders")

    orders["packaging_cost"] = packaging_cost

    orders["variable_cost"] = (
        orders["rider_cost"] + orders["packaging_cost"]
    )

    print("Variable costs calculated successfully")

    return orders
def calculate_margin_before_store(orders):

    orders["margin_before_store"] = (
        orders["net_revenue"] - orders["variable_cost"]
    )

    if orders["margin_before_store"].isna().any():
        raise ValueError("Missing contribution margin values")

    print("Margin before store cost calculated successfully")

    return orders
def create_store_calendar(orders, stores, cost_sheet):

    night_store_cost = cost_sheet[
        "night_store_cost_per_store_per_night_inr"
    ]

    if night_store_cost <= 0:
        raise ValueError("Invalid night store cost")

    if stores["store_id"].duplicated().any():
        raise ValueError("Duplicate store IDs found")

    night_stores = stores.loc[
        stores["night_enabled"],
        ["store_id", "city"]
    ].copy()

    if night_stores.empty:
        raise ValueError("No night-enabled stores found")

    operating_dates = pd.date_range(
        start=launch_date,
        end=end_date,
        freq="D"
    )

    dates = pd.DataFrame({
        "order_date": operating_dates
    })

    store_calendar = night_stores.merge(
        dates,
        how="cross"
    )

    expected_store_nights = len(night_stores) * len(dates)

    if len(store_calendar) != expected_store_nights:
        raise ValueError("Incorrect store-night calendar size")

    night_orders = orders[
        orders["hour_band"] == "Night"
    ]

    order_counts = (
        night_orders.groupby(
            ["store_id", "order_date"]
        )
        .size()
        .reset_index(name="night_orders")
    )

    store_calendar = store_calendar.merge(
        order_counts,
        on=["store_id", "order_date"],
        how="left",
        validate="one_to_one"
    )

    store_calendar["night_orders"] = (
        store_calendar["night_orders"]
        .fillna(0)
        .astype(int)
    )

    store_calendar["store_cost"] = night_store_cost

    if store_calendar["night_orders"].sum() != len(night_orders):
        raise ValueError("Night order count mismatch")

    print("Store-night calendar created successfully")

    return store_calendar
def allocate_store_costs(orders, store_calendar):

    store_calendar = store_calendar.copy()

    active_nights = store_calendar["night_orders"] > 0

    store_calendar["store_cost_per_order"] = (
        store_calendar["store_cost"] /
        store_calendar["night_orders"].where(active_nights)
    )

    allocation = store_calendar[
        ["store_id", "order_date", "store_cost_per_order"]
    ]

    initial_count = len(orders)

    orders = orders.merge(
        allocation,
        on=["store_id", "order_date"],
        how="left",
        validate="many_to_one"
    )

    if len(orders) != initial_count:
        raise ValueError("Order count changed during cost allocation")

    day_orders = orders["hour_band"] == "Day"

    orders.loc[day_orders, "store_cost_per_order"] = 0

    if orders["store_cost_per_order"].isna().any():
        raise ValueError("Missing store cost for night orders")

    expected_cost = store_calendar.loc[
        active_nights, "store_cost"
    ].sum()

    allocated_cost = orders["store_cost_per_order"].sum()

    if abs(expected_cost - allocated_cost) > 0.005:
        raise ValueError("Store cost allocation mismatch")

    print("Store costs allocated successfully")

    print("Total allocated store cost:",
          round(allocated_cost, 2))

    return orders

def calculate_contribution_margin(orders):

    orders["contribution_margin"] = (
        orders["margin_before_store"] -
        orders["store_cost_per_order"]
    )

    if orders["contribution_margin"].isna().any():
        raise ValueError("Missing contribution margin values")

    print("Contribution margin calculated successfully")

    return orders

def profitability_summary(orders, store_calendar, group_columns):

    summary = orders.groupby(group_columns).agg(
        total_orders=("order_id", "size"),
        total_gmv=("gmv", "sum"),
        total_discount=("discount", "sum"),
        total_delivery_fee=("delivery_fee", "sum"),
        total_net_revenue=("net_revenue", "sum"),
        total_rider_cost=("rider_cost", "sum"),
        total_packaging_cost=("packaging_cost", "sum"),
        margin_before_store=("margin_before_store", "sum")
    ).reset_index()

    calendar = store_calendar.copy()

    calendar["hour_band"] = "Night"

    store_expenses = calendar.groupby(group_columns).agg(
        total_store_cost=("store_cost", "sum")
    ).reset_index()

    summary = summary.merge(
        store_expenses,
        on=group_columns,
        how="outer",
        validate="one_to_one"
    )

    numeric_columns = [
        "total_orders",
        "total_gmv",
        "total_discount",
        "total_delivery_fee",
        "total_net_revenue",
        "total_rider_cost",
        "total_packaging_cost",
        "margin_before_store",
        "total_store_cost"
    ]

    summary[numeric_columns] = (
        summary[numeric_columns].fillna(0)
    )

    summary["total_contribution_margin"] = (
        summary["margin_before_store"] -
        summary["total_store_cost"]
    )

    valid_orders = summary["total_orders"] > 0

    summary["cm_per_order"] = (
        summary["total_contribution_margin"] /
        summary["total_orders"].where(valid_orders)
    )

    return summary

def calculate_break_even(city_summary, store_calendar):

    break_even = city_summary[
        city_summary["hour_band"] == "Night"
    ].copy()

    store_nights = store_calendar.groupby(
        "city"
    ).size()

    break_even["store_nights"] = break_even["city"].map(
        store_nights
    )

    if break_even["store_nights"].isna().any():
        raise ValueError("Missing store-night count")

    valid_orders = break_even["total_orders"] > 0

    break_even["avg_variable_contribution"] = (
        break_even["margin_before_store"] /
        break_even["total_orders"].where(valid_orders)
    )

    positive_contribution = (
        break_even["avg_variable_contribution"] > 0
    )

    break_even["break_even_orders"] = np.ceil(
        break_even["total_store_cost"] /
        break_even["avg_variable_contribution"].where(
            positive_contribution
        )
    ).astype("Int64")

    break_even["additional_orders_required"] = (
        break_even["break_even_orders"] -
        break_even["total_orders"]
    ).clip(lower=0)

    break_even["required_growth_pct"] = (
        break_even["additional_orders_required"] /
        break_even["total_orders"].where(valid_orders)
    ) * 100

    break_even["current_orders_per_store_night"] = (
        break_even["total_orders"] /
        break_even["store_nights"]
    )

    break_even["required_orders_per_store_night"] = (
        break_even["break_even_orders"] /
        break_even["store_nights"]
    )

    break_even = break_even.sort_values(
        "required_growth_pct"
    )

    return break_even

def refund_sensitivity(orders, overall_summary, cost_sheet):

    gross_margin = cost_sheet["gross_margin_on_goods"]

    refund_summary = orders.groupby("hour_band").agg(
        total_refunds=("refund_amount", "sum"),
        refunded_orders=("is_refunded", "sum")
    ).reset_index()

    sensitivity = overall_summary.merge(
        refund_summary,
        on="hour_band",
        how="left",
        validate="one_to_one"
    )

    sensitivity["total_refunds"] = (
        sensitivity["total_refunds"].fillna(0)
    )

    sensitivity["refunded_orders"] = (
        sensitivity["refunded_orders"].fillna(0)
    )

    valid_gmv = sensitivity["total_gmv"] > 0

    sensitivity["refund_rate_pct"] = (
        sensitivity["total_refunds"] /
        sensitivity["total_gmv"].where(valid_gmv)
    ) * 100

    sensitivity["goods_margin_adjusted_cm"] = (
        sensitivity["total_contribution_margin"] -
        sensitivity["total_refunds"] * gross_margin
    )

    sensitivity["full_refund_adjusted_cm"] = (
        sensitivity["total_contribution_margin"] -
        sensitivity["total_refunds"]
    )

    valid_orders = sensitivity["total_orders"] > 0

    sensitivity["goods_adjusted_cm_per_order"] = (
        sensitivity["goods_margin_adjusted_cm"] /
        sensitivity["total_orders"].where(valid_orders)
    )

    sensitivity["full_refund_cm_per_order"] = (
        sensitivity["full_refund_adjusted_cm"] /
        sensitivity["total_orders"].where(valid_orders)
    )

    return sensitivity

def export_financial_data(
    orders,
    store_calendar,
    overall_summary,
    city_summary,
    break_even,
    sensitivity
):

    processed_dir.mkdir(parents=True, exist_ok=True)

    orders.to_parquet(
        processed_dir / "order_economics.parquet",
        engine="pyarrow",
        compression="snappy",
        index=False
    )

    store_calendar.to_parquet(
        processed_dir / "store_nights.parquet",
        engine="pyarrow",
        compression="snappy",
        index=False
    )

    overall_summary.to_csv(
        processed_dir / "overall_profitability.csv",
        index=False
    )

    city_summary.to_csv(
        processed_dir / "city_profitability.csv",
        index=False
    )

    break_even.to_csv(
        processed_dir / "break_even_analysis.csv",
        index=False
    )

    sensitivity.to_csv(
        processed_dir / "refund_sensitivity.csv",
        index=False
    )

    saved_orders = pd.read_parquet(
        processed_dir / "order_economics.parquet"
    )

    saved_calendar = pd.read_parquet(
        processed_dir / "store_nights.parquet"
    )

    pd.testing.assert_frame_equal(
        orders.reset_index(drop=True),
        saved_orders,
        check_exact=True
    )

    pd.testing.assert_frame_equal(
        store_calendar.reset_index(drop=True),
        saved_calendar,
        check_exact=True
    )

    print("\nFinancial data exported successfully")

    print("Order economics rows:", len(saved_orders))

    print("Store calendar rows:", len(saved_calendar))

    print("Parquet export validation passed")


def main():

    orders, stores, rider_cost, cost_sheet = load_data()

    print("Total delivered orders:", len(orders))

    print("Total stores:", len(stores))

    print("Night enabled stores:", stores["night_enabled"].sum())

    orders = filter_post_launch_orders(orders)

    print("Total post-launch orders:", len(orders))

    orders = calculate_net_revenue(orders, cost_sheet)

    orders = calculate_variable_costs(
        orders, rider_cost, cost_sheet
    )

    orders = calculate_margin_before_store(orders)

    store_calendar = create_store_calendar(
        orders, stores, cost_sheet
    )

    orders = allocate_store_costs(
        orders, store_calendar
    )

    orders = calculate_contribution_margin(orders)

    overall_summary = profitability_summary(
        orders,
        store_calendar,
        ["hour_band"]
    )

    city_summary = profitability_summary(
        orders,
        store_calendar,
        ["city", "hour_band"]
    )

    print("\nOverall profitability")

    print(overall_summary.round(2).to_string(index=False))

    print("\nNight profitability ranking")

    night_summary = city_summary[
        city_summary["hour_band"] == "Night"
    ]

    night_summary = night_summary.sort_values(
        "cm_per_order"
    )

    selected_columns = [
        "city",
        "total_orders",
        "total_store_cost",
        "total_contribution_margin",
        "cm_per_order"
    ]

    print(
        night_summary[selected_columns]
        .round(2)
        .to_string(index=False)
    )

    print("\nFinancial reconciliation")

    empty_nights = store_calendar["night_orders"] == 0

    unallocated_cost = store_calendar.loc[
        empty_nights, "store_cost"
    ].sum()

    order_margin = (
        orders["contribution_margin"].sum() -
        unallocated_cost
    )

    overall_margin = (
        overall_summary["total_contribution_margin"].sum()
    )

    city_margin = (
        city_summary["total_contribution_margin"].sum()
    )

    if abs(order_margin - overall_margin) > 0.005:
        raise ValueError("Overall margin reconciliation failed")

    if abs(city_margin - overall_margin) > 0.005:
        raise ValueError("City margin reconciliation failed")

    print("Financial reconciliation passed")

    break_even = calculate_break_even(
        city_summary, store_calendar
    )

    print("\nBreak-even analysis")

    break_even_columns = [
        "city",
        "total_orders",
        "break_even_orders",
        "additional_orders_required",
        "required_growth_pct"
    ]

    print(
        break_even[break_even_columns]
        .round(2)
        .to_string(index=False)
    )

    sensitivity = refund_sensitivity(
        orders,
        overall_summary,
        cost_sheet
    )

    print("\nRefund sensitivity analysis")

    sensitivity_columns = [
        "hour_band",
        "total_refunds",
        "refund_rate_pct",
        "cm_per_order",
        "goods_adjusted_cm_per_order",
        "full_refund_cm_per_order"
    ]

    print(
        sensitivity[sensitivity_columns]
        .round(2)
        .to_string(index=False)
    )

    export_financial_data(
        orders,
        store_calendar,
        overall_summary,
        city_summary,
        break_even,
        sensitivity
    )


if __name__ == "__main__":
    main()