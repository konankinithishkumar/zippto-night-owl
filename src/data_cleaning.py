import pandas as pd
from pathlib import Path


base_dir = Path(__file__).resolve().parent.parent

raw_dir = base_dir / "data" / "raw"
processed_dir = base_dir / "data" / "processed"

processed_dir.mkdir(parents=True, exist_ok=True)


def load_orders():
    orders = pd.read_csv(raw_dir / "orders.csv")

    print("Raw transaction records:", len(orders))

    return orders

def standardize_timestamps(orders):

    utc_mask = orders["created_at"].str.endswith("Z")

    utc_time = pd.to_datetime(
        orders.loc[utc_mask, "created_at"],
        utc=True
    )

    local_time = pd.to_datetime(
        orders.loc[~utc_mask, "created_at"],
        format="%Y-%m-%d %H:%M:%S"
    )

    utc_to_ist = utc_time.dt.tz_convert("Asia/Kolkata")

    local_ist = local_time.dt.tz_localize("Asia/Kolkata")

    orders["created_ist"] = pd.concat(
        [utc_to_ist, local_ist]
    ).sort_index()

    if orders["created_ist"].isna().any():
        raise ValueError("Missing timestamps after conversion")

    print("UTC timestamps converted:", utc_mask.sum())
    print("IST timestamps localized:", (~utc_mask).sum())

    return orders
def standardize_cities(orders):

    city_mapping = {
        "bengaluru": "Bengaluru",
        "bangalore": "Bengaluru",
        "blr": "Bengaluru",
        "mumbai": "Mumbai",
        "bombay": "Mumbai",
        "gurugram": "Gurugram",
        "gurgaon": "Gurugram",
        "hyderabad": "Hyderabad",
        "hyd": "Hyderabad"
    }

    normalized_city = orders["city"].str.strip().str.lower()

    orders["city_clean"] = normalized_city.map(city_mapping)

    if orders["city_clean"].isna().any():
        raise ValueError("Unmapped city names found")

    stores = pd.read_csv(raw_dir / "stores.csv")

    if stores["store_id"].duplicated().any():
        raise ValueError("Duplicate store IDs found")

    store_city_mapping = stores.set_index("store_id")["city"]

    expected_city = orders["store_id"].map(store_city_mapping)

    if expected_city.isna().any():
        raise ValueError("Missing store or store city found")

    city_mismatch = orders["city_clean"] != expected_city

    if city_mismatch.any():
        raise ValueError("Order and store cities do not match")

    corrected_rows = (orders["city"] != orders["city_clean"]).sum()

    print("City records corrected:", corrected_rows)
    print("Unique cities:", orders["city_clean"].nunique())

    return orders
def remove_duplicates(orders):

    initial_count = len(orders)

    orders = orders.drop_duplicates()

    exact_duplicates = initial_count - len(orders)

    repeated_orders = orders[
        orders.duplicated(subset=["order_id"], keep=False)
    ]

    business_columns = [
        "customer_id",
        "store_id",
        "rider_id",
        "city_clean",
        "created_ist",
        "status",
        "gmv",
        "discount",
        "delivery_fee",
        "promo_code",
        "promised_minutes",
        "delivered_minutes",
        "is_test"
    ]

    field_counts = repeated_orders.groupby(
        "order_id"
    )[business_columns].nunique(dropna=False)

    conflicts = field_counts > 1

    conflicting_orders = conflicts.any(axis=1).sum()

    if conflicting_orders > 0:
        raise ValueError(
            f"Found {conflicting_orders} conflicting order IDs"
        )

    before_deduplication = len(orders)

    orders = orders.drop_duplicates(
        subset=["order_id"],
        keep="first"
    ).copy()

    additional_duplicates = before_deduplication - len(orders)

    total_duplicates = initial_count - len(orders)

    if not orders["order_id"].is_unique:
        raise ValueError("Duplicate order IDs still exist")

    print("Exact duplicates removed:", exact_duplicates)
    print("Additional duplicates removed:", additional_duplicates)
    print("Total duplicates removed:", total_duplicates)

    return orders
def remove_tests_and_cancellations(orders):

    initial_count = len(orders)

    test_count = orders["is_test"].sum()

    orders = orders[~orders["is_test"]]

    cancelled_count = (orders["status"] == "CANCELLED").sum()

    orders = orders[orders["status"] != "CANCELLED"].copy()

    expected_count = initial_count - test_count - cancelled_count

    if len(orders) != expected_count:
        raise ValueError("Row count mismatch after filtering")

    if orders["is_test"].any():
        raise ValueError("Test records still exist")

    valid_statuses = ["DELIVERED", "REFUNDED"]

    if not orders["status"].isin(valid_statuses).all():
        raise ValueError("Unexpected transaction status found")

    print("Test records removed:", test_count)
    print("Cancelled records removed:", cancelled_count)

    return orders
def reconcile_refunds(orders):

    delivered = orders[
        orders["status"] == "DELIVERED"
    ].copy()

    refunds = orders[
        orders["status"] == "REFUNDED"
    ].copy()

    if not refunds["order_id"].str.endswith("-R").all():
        raise ValueError("Unexpected refund ID format")

    if (refunds["gmv"] >= 0).any():
        raise ValueError("Invalid refund amount")

    refunds["original_order_id"] = (
        refunds["order_id"].str.removesuffix("-R")
    )

    refunds["refund_amount"] = -refunds["gmv"]

    if refunds["original_order_id"].duplicated().any():
        raise ValueError("Multiple refunds found for an order")

    orphan_refunds = ~refunds["original_order_id"].isin(
        delivered["order_id"]
    )

    if orphan_refunds.any():
        raise ValueError("Refund without original order found")

    refund_details = refunds[
        ["original_order_id", "customer_id",
         "store_id", "refund_amount"]
    ]

    cleaned_orders = delivered.merge(
        refund_details,
        left_on="order_id",
        right_on="original_order_id",
        how="left",
        validate="one_to_one",
        suffixes=("", "_refund")
    )

    has_refund = cleaned_orders["original_order_id"].notna()

    customer_mismatch = (
        cleaned_orders["customer_id"] !=
        cleaned_orders["customer_id_refund"]
    )

    store_mismatch = (
        cleaned_orders["store_id"] !=
        cleaned_orders["store_id_refund"]
    )

    if (has_refund & customer_mismatch).any():
        raise ValueError("Refund customer mismatch")

    if (has_refund & store_mismatch).any():
        raise ValueError("Refund store mismatch")

    cleaned_orders["refund_amount"] = (
        cleaned_orders["refund_amount"].fillna(0)
    )

    if (cleaned_orders["refund_amount"] > cleaned_orders["gmv"]).any():
        raise ValueError("Refund exceeds original GMV")

    cleaned_orders["net_gmv"] = (
        cleaned_orders["gmv"] - cleaned_orders["refund_amount"]
    ).round(2)

    cleaned_orders = cleaned_orders.drop(columns=[
        "original_order_id",
        "customer_id_refund",
        "store_id_refund"
    ])

    if len(cleaned_orders) != len(delivered):
        raise ValueError("Order count changed during refund merge")

    original_refund_total = (
        refunds["refund_amount"] * 100
    ).round().astype("int64").sum()

    merged_refund_total = (
        cleaned_orders["refund_amount"] * 100
    ).round().astype("int64").sum()

    if original_refund_total != merged_refund_total:
        raise ValueError("Refund amount reconciliation failed")

    print("Refunds reconciled:", len(refunds))
    print("Total refund amount:", merged_refund_total / 100)

    return cleaned_orders
def create_features(orders):

    start_date = pd.Timestamp("2026-08-03")

    launch_date = pd.Timestamp("2026-09-28")

    orders["order_date"] = (
        orders["created_ist"].dt.tz_localize(None).dt.normalize()
    )

    orders["order_hour"] = orders["created_ist"].dt.hour

    orders["hour_band"] = "Day"

    orders.loc[orders["order_hour"] < 4, "hour_band"] = "Night"

    orders["is_post_launch"] = (
        orders["order_date"] >= launch_date
    )

    orders["week_number"] = (
        (orders["order_date"] - start_date).dt.days // 7
    ) + 1

    orders["launch_week"] = (
        (orders["order_date"] - launch_date).dt.days // 7
    ) + 1

    orders["launch_week"] = orders["launch_week"].astype("Int64")

    orders.loc[~orders["is_post_launch"], "launch_week"] = pd.NA

    orders["is_on_time"] = (
        orders["delivered_minutes"] <= orders["promised_minutes"]
    )

    orders["is_refunded"] = orders["refund_amount"] > 0

    experiment = pd.read_csv(
        raw_dir / "experiment_assignment.csv"
    )

    if experiment["customer_id"].duplicated().any():
        raise ValueError("Duplicate experiment assignments found")

    group_mapping = experiment.set_index(
        "customer_id"
    )["experiment_group"]

    orders["experiment_group"] = orders["customer_id"].map(
        group_mapping
    )

    if orders["experiment_group"].isna().any():
        raise ValueError("Missing experiment assignments")

    valid_groups = ["control", "free_delivery"]

    if not orders["experiment_group"].isin(valid_groups).all():
        raise ValueError("Invalid experiment group found")

    print("Analytical features created successfully")

    return orders
def validate_orders(orders):

    print("\nRunning final data validation")

    required_columns = [
        "order_id",
        "customer_id",
        "store_id",
        "rider_id",
        "city_clean",
        "created_ist",
        "status",
        "is_test",
        "gmv",
        "discount",
        "delivery_fee",
        "refund_amount",
        "net_gmv",
        "promised_minutes",
        "delivered_minutes",
        "order_date",
        "order_hour",
        "hour_band",
        "is_post_launch",
        "week_number",
        "is_on_time",
        "is_refunded",
        "experiment_group"
    ]

    if orders.empty:
        raise ValueError("Cleaned dataset is empty")

    if orders[required_columns].isna().any().any():
        raise ValueError("Missing values in required columns")

    if not orders["order_id"].is_unique:
        raise ValueError("Duplicate order IDs found")

    if not (orders["status"] == "DELIVERED").all():
        raise ValueError("Non-delivered orders found")

    if orders["is_test"].any():
        raise ValueError("Test orders found")

    if (orders["gmv"] <= 0).any():
        raise ValueError("Invalid GMV")

    if not orders["discount"].between(0, orders["gmv"]).all():
        raise ValueError("Invalid discount amount")

    if (orders["delivery_fee"] < 0).any():
        raise ValueError("Negative delivery fee found")

    if not orders["refund_amount"].between(0, orders["gmv"]).all():
        raise ValueError("Invalid refund amount")

    expected_net_gmv = (
        orders["gmv"] - orders["refund_amount"]
    ).round(2)

    if not orders["net_gmv"].eq(expected_net_gmv).all():
        raise ValueError("Net GMV calculation mismatch")

    if not orders["order_hour"].between(0, 23).all():
        raise ValueError("Invalid order hour")

    if not orders["week_number"].between(1, 16).all():
        raise ValueError("Invalid week number")

    if not orders["hour_band"].isin(["Day", "Night"]).all():
        raise ValueError("Invalid hour band")

    expected_night = orders["order_hour"] < 4

    actual_night = orders["hour_band"] == "Night"

    if not expected_night.equals(actual_night):
        raise ValueError("Incorrect hour band classification")

    post_launch = orders["is_post_launch"]

    if (actual_night & ~post_launch).any():
        raise ValueError("Night orders found before launch")

    launch_weeks = orders.loc[post_launch, "launch_week"]

    if launch_weeks.isna().any():
        raise ValueError("Missing post-launch week number")

    if not launch_weeks.between(1, 8).all():
        raise ValueError("Invalid launch week")

    if orders.loc[~post_launch, "launch_week"].notna().any():
        raise ValueError("Launch week assigned before launch")

    if (orders["promised_minutes"] <= 0).any():
        raise ValueError("Invalid promised duration")

    if (orders["delivered_minutes"] <= 0).any():
        raise ValueError("Invalid delivery duration")

    expected_on_time = (
        orders["delivered_minutes"] <= orders["promised_minutes"]
    )

    if not orders["is_on_time"].equals(expected_on_time):
        raise ValueError("Incorrect on-time classification")

    expected_refunded = orders["refund_amount"] > 0

    if not orders["is_refunded"].equals(expected_refunded):
        raise ValueError("Incorrect refund classification")

    print("All final validation checks passed")
def save_orders(orders):

    columns_to_remove = [
        "city",
        "created_at",
        "source_system",
        "is_test",
        "status"
    ]

    final_orders = orders.drop(columns=columns_to_remove)

    final_orders = final_orders.rename(
        columns={"city_clean": "city"}
    )

    file_path = processed_dir / "cleaned_orders.parquet"

    final_orders.to_parquet(
        file_path,
        engine="pyarrow",
        compression="snappy",
        index=False
    )

    saved_orders = pd.read_parquet(file_path)

    if len(saved_orders) != len(final_orders):
        raise ValueError("Row count mismatch after export")

    if not saved_orders["order_id"].is_unique:
        raise ValueError("Duplicate orders found after export")

    pd.testing.assert_frame_equal(
        final_orders.reset_index(drop=True),
        saved_orders,
        check_exact=True
    )

    file_size = file_path.stat().st_size / (1024 * 1024)

    print("\nParquet export successful")

    print("File:", file_path.name)
    print("Rows exported:", len(saved_orders))
    print("Columns exported:", len(saved_orders.columns))
    print("File size (MB):", round(file_size, 2))

    print("\nExported columns")
    print(saved_orders.columns.tolist())
def main():
    orders = load_orders()

    orders = standardize_timestamps(orders)

    orders = standardize_cities(orders)

    orders = remove_duplicates(orders)

    orders = remove_tests_and_cancellations(orders)

    orders = reconcile_refunds(orders)

    orders = create_features(orders)

    validate_orders(orders)

    print("Final delivered orders:", len(orders))

    print("\nOrder distribution by hour band")
    print(orders["hour_band"].value_counts())

    print("\nPre and post launch distribution")
    print(orders["is_post_launch"].value_counts())

    print("\nWeekly distribution")
    print(orders["week_number"].value_counts().sort_index())

    print("\nPost-launch weekly distribution")
    print(orders["launch_week"].value_counts().sort_index())

    print("\nPost-launch hour band distribution")

    post_launch = orders[orders["is_post_launch"]]

    print(post_launch["hour_band"].value_counts())

    print("\nPost-launch on-time percentage")

    print(
        (post_launch.groupby("hour_band")["is_on_time"]
         .mean() * 100).round(2)
    )

    print("\nNight orders by experiment group")

    night_orders = post_launch[
        post_launch["hour_band"] == "Night"
    ]

    print(night_orders["experiment_group"].value_counts())

    save_orders(orders)


if __name__ == "__main__":
    main()