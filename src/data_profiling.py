import pandas as pd
import json
from pathlib import Path

base_dir = Path(__file__).resolve().parent.parent
raw_dir = base_dir / "data" / "raw"

orders = pd.read_csv(raw_dir / "orders.csv")
customers = pd.read_csv(raw_dir / "customers.csv")
stores = pd.read_csv(raw_dir / "stores.csv")
riders = pd.read_csv(raw_dir / "riders.csv")
experiment = pd.read_csv(raw_dir / "experiment_assignment.csv")
rider_cost = pd.read_csv(raw_dir / "cost_rider_by_hour.csv")

with open(raw_dir / "cost_sheet.json", encoding="utf-8") as file:
    cost_sheet = json.load(file)

print("Orders:", orders.shape)
print("Customers:", customers.shape)
print("Stores:", stores.shape)
print("Riders:", riders.shape)
print("Experiment:", experiment.shape)
print("Rider cost:", rider_cost.shape)

print("\nOrder columns:")
print(orders.columns.tolist())

print("\nSample orders:")
print(orders.head().to_string(index=False))

print("\nCost sheet:")
print(cost_sheet)

datasets = {
    "Orders": orders,
    "Customers": customers,
    "Stores": stores,
    "Riders": riders,
    "Experiment": experiment,
    "Rider Cost": rider_cost
}

for name, df in datasets.items():

    print(f"\n{name} - Data Quality Summary")

    summary = pd.DataFrame({
        "data_type": df.dtypes,
        "missing_count": df.isnull().sum(),
        "missing_percentage": (df.isnull().mean() * 100).round(2)
    })

    print(summary)

print("\nMissing delivery time by order status")

delivery_summary = orders.groupby("status")["delivered_minutes"].agg(
    total_rows="size",
    available_values="count"
)

delivery_summary["missing_values"] = (
    delivery_summary["total_rows"] -
    delivery_summary["available_values"]
)

print(delivery_summary)


print("\nPromo code and discount analysis")

delivered = orders[orders["status"] == "DELIVERED"]

promo_missing = delivered["promo_code"].isnull()
has_discount = delivered["discount"] > 0

print(pd.crosstab(
    promo_missing,
    has_discount,
    rownames=["promo_missing"],
    colnames=["has_discount"]
))


print("\nMissing promo codes by status")

print(pd.crosstab(
    orders["status"],
    orders["promo_code"].isnull()
))
print("\nDuplicate analysis")

print("Total rows:", len(orders))

print("Unique order IDs:", orders["order_id"].nunique())

print("Exact duplicate rows:", orders.duplicated().sum())

print("Repeated order IDs:",
      orders.duplicated(subset=["order_id"]).sum())

print("Repeated order ID and status:",
      orders.duplicated(subset=["order_id", "status"]).sum())


print("\nExact duplicates by status")

duplicates = orders[orders.duplicated()]

print(duplicates["status"].value_counts())


print("\nExact duplicates by test flag")

print(duplicates["is_test"].value_counts())


print("\nSample duplicate records")

duplicate_rows = orders[orders.duplicated(keep=False)]

print(
    duplicate_rows.sort_values("order_id")
    .head(10)
    .to_string(index=False)
)
print("\nRepeated records after excluding exact duplicates")

unique_rows = orders.drop_duplicates()

repeated = unique_rows.duplicated(
    subset=["order_id", "status"],
    keep=False
)

conflicting_rows = unique_rows[repeated]

print("Total repeated rows:", len(conflicting_rows))

print(conflicting_rows["status"].value_counts())

print(
    conflicting_rows.sort_values("order_id")
    .head(10)
    .to_string(index=False)
)
print("\nRefund analysis")

orders_by_id = orders.drop_duplicates(subset=["order_id"])

delivered_orders = orders_by_id[
    orders_by_id["status"] == "DELIVERED"
].copy()

refunds = orders_by_id[
    orders_by_id["status"] == "REFUNDED"
].copy()

print("Unique delivered records:", len(delivered_orders))
print("Unique refund records:", len(refunds))

print("\nSample refund records")

print(
    refunds[["order_id", "customer_id", "gmv", "status"]]
    .head(10)
    .to_string(index=False)
)

print("\nRefund IDs ending with -R:",
      refunds["order_id"].str.endswith("-R").sum())

print("Refunds with non-negative GMV:",
      (refunds["gmv"] >= 0).sum())
refunds["original_order_id"] = (
    refunds["order_id"].str.removesuffix("-R")
)

print("\nOrders with multiple refunds:",
      (refunds["original_order_id"].value_counts() > 1).sum())
orphan_refunds = refunds[
    ~refunds["original_order_id"].isin(delivered_orders["order_id"])
]

print("Orphan refunds:", len(orphan_refunds))
refund_check = refunds.merge(
    delivered_orders,
    left_on="original_order_id",
    right_on="order_id",
    how="inner",
    suffixes=("_refund", "_order"),
    validate="one_to_one"
)

refund_check["refund_amount"] = -refund_check["gmv_refund"]

print("\nRefund validation")

print("Matched refunds:", len(refund_check))

print("Customer mismatches:",
      (refund_check["customer_id_refund"] !=
       refund_check["customer_id_order"]).sum())

print("Store mismatches:",
      (refund_check["store_id_refund"] !=
       refund_check["store_id_order"]).sum())

print("Test flag mismatches:",
      (refund_check["is_test_refund"] !=
       refund_check["is_test_order"]).sum())

print("Refunds exceeding GMV:",
      (refund_check["refund_amount"] >
       refund_check["gmv_order"]).sum())

print("Full refunds:",
      (refund_check["refund_amount"] ==
       refund_check["gmv_order"]).sum())

print("Partial refunds:",
      (refund_check["refund_amount"] <
       refund_check["gmv_order"]).sum())
print("\nTimestamp analysis")

utc_mask = orders["created_at"].str.endswith("Z")

print("Total raw rows:", len(orders))
print("UTC timestamp rows:", utc_mask.sum())
print("Local timestamp rows:", (~utc_mask).sum())

print("\nTimestamp format by source system")

print(pd.crosstab(
    orders["source_system"],
    utc_mask,
    colnames=["is_utc"]
))
utc_time = pd.to_datetime(
    orders.loc[utc_mask, "created_at"],
    utc=True
)

utc_to_ist = utc_time.dt.tz_convert("Asia/Kolkata")

local_time = pd.to_datetime(
    orders.loc[~utc_mask, "created_at"],
    format="%Y-%m-%d %H:%M:%S"
)

local_ist = local_time.dt.tz_localize("Asia/Kolkata")

created_ist = pd.concat([utc_to_ist, local_ist]).sort_index()

print("\nConverted timestamp details")

print("Total converted timestamps:", len(created_ist))
print("Missing timestamps:", created_ist.isna().sum())
print("Timestamp data type:", created_ist.dtype)

print("\nSample converted timestamps")

timestamp_sample = pd.DataFrame({
    "original": orders["created_at"],
    "converted": created_ist,
    "source": orders["source_system"]
})

print(timestamp_sample.head(10).to_string(index=False))
print("\nImpact of timezone conversion")

before = utc_time.dt.tz_localize(None)
after = utc_to_ist.dt.tz_localize(None)

date_changed = (
    before.dt.normalize() != after.dt.normalize()
)

night_changed = (
    (before.dt.hour < 4) != (after.dt.hour < 4)
)

launch_date = pd.Timestamp("2026-09-28")

launch_changed = (
    (before >= launch_date) != (after >= launch_date)
)

print("Calendar date changed:", date_changed.sum())

print("Night/day classification changed:",
      night_changed.sum())

print("Launch classification changed:",
      launch_changed.sum())
print("\nDuplicate timestamp validation")

duplicate_check = orders.drop_duplicates().copy()

duplicate_check["created_ist"] = created_ist

repeated_ids = duplicate_check[
    duplicate_check.duplicated(
        subset=["order_id"],
        keep=False
    )
]

timestamp_counts = (
    repeated_ids.groupby("order_id")["created_ist"]
    .nunique()
)

print("Repeated order IDs:", len(timestamp_counts))

print("Matching timestamps:",
      (timestamp_counts == 1).sum())

print("Conflicting timestamps:",
      (timestamp_counts > 1).sum())
print("\nCity analysis")

print("Unique city labels:", orders["city"].nunique())

print("\nRaw city distribution")

print(orders["city"].value_counts())

print("\nCity labels including whitespace")

for city in sorted(orders["city"].unique()):
    print(repr(city))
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

city_normalized = orders["city"].str.strip().str.lower()

city_clean = city_normalized.map(city_mapping)

print("\nCity standardization")

print("Unique cities before cleaning:",
      orders["city"].nunique())

print("Unique cities after cleaning:",
      city_clean.nunique())

print("Unmapped city records:",
      city_clean.isna().sum())

print("Rows requiring city correction:",
      (orders["city"] != city_clean).sum())

print("\nStandardized city distribution")

print(city_clean.value_counts())
print("\nStore and city validation")

print("Duplicate store IDs:",
      stores["store_id"].duplicated().sum())

store_city_mapping = stores.set_index("store_id")["city"]

expected_city = orders["store_id"].map(store_city_mapping)

print("Orders with unknown stores:",
      expected_city.isna().sum())

city_mismatch = (
    city_clean.notna() &
    expected_city.notna() &
    (city_clean != expected_city)
)

print("City mismatches with store data:",
      city_mismatch.sum())
print("\nFinal duplicate consistency check")

duplicate_check["city_clean"] = city_clean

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

repeated_rows = duplicate_check[
    duplicate_check.duplicated(
        subset=["order_id"],
        keep=False
    )
]

field_counts = (
    repeated_rows.groupby("order_id")[business_columns]
    .nunique(dropna=False)
)

conflicts = field_counts > 1

print("\nConflicts by column")

print(conflicts.sum())

print("\nOrder IDs with conflicting business data:",
      conflicts.any(axis=1).sum())

if conflicts.any(axis=1).any():
    raise ValueError("Conflicting duplicate records found")

print("\nTest order analysis")

print("Raw test records:", orders["is_test"].sum())

print("Test records after deduplication:",
      orders_by_id["is_test"].sum())

print("\nOrder status by test flag")

print(pd.crosstab(
    orders_by_id["status"],
    orders_by_id["is_test"],
    margins=True
))
print("\nNon-test transactions")

non_test_orders = orders_by_id[
    orders_by_id["is_test"] == False
]

print("Remaining records:", len(non_test_orders))

print("\nStatus distribution after removing test records")

print(non_test_orders["status"].value_counts())
valid_orders = non_test_orders[
    non_test_orders["status"] == "DELIVERED"
]

cancelled_orders = non_test_orders[
    non_test_orders["status"] == "CANCELLED"
]

valid_refunds = non_test_orders[
    non_test_orders["status"] == "REFUNDED"
]

print("\nFinal transaction breakdown")

print("Delivered orders:", len(valid_orders))
print("Cancelled orders:", len(cancelled_orders))
print("Refund transactions:", len(valid_refunds))

print("Unique delivered order IDs:",
      valid_orders["order_id"].nunique())
print("\nRow reconciliation")

raw_count = len(orders)

duplicate_count = len(orders) - len(orders_by_id)

test_count = orders_by_id["is_test"].sum()

cancelled_count = len(cancelled_orders)

refund_count = len(valid_refunds)

delivered_count = len(valid_orders)

reconciled_count = (
    duplicate_count +
    test_count +
    cancelled_count +
    refund_count +
    delivered_count
)

print("Raw records:", raw_count)
print("Duplicates removed:", duplicate_count)
print("Test records removed:", test_count)
print("Cancelled records excluded:", cancelled_count)
print("Refund records separated:", refund_count)
print("Final delivered orders:", delivered_count)

print("Unaccounted records:",
      raw_count - reconciled_count)

assert raw_count == reconciled_count, "Row reconciliation failed"

assert valid_orders["order_id"].is_unique, "Duplicate orders remain"

assert not valid_orders["is_test"].any(), "Test orders remain"

print("All row reconciliation checks passed")
print("\nRelationship integrity analysis")

key_columns = {
    "Customers": (customers, "customer_id"),
    "Stores": (stores, "store_id"),
    "Riders": (riders, "rider_id"),
    "Experiment": (experiment, "customer_id"),
    "Rider cost": (rider_cost, "hour")
}

for name, (df, key) in key_columns.items():

    print(f"\n{name}")

    print("Total rows:", len(df))
    print("Unique keys:", df[key].nunique())
    print("Duplicate keys:", df[key].duplicated().sum())
    print("Missing keys:", df[key].isna().sum())
print("\nForeign key validation")

missing_customers = ~valid_orders["customer_id"].isin(
    customers["customer_id"]
)

missing_stores = ~valid_orders["store_id"].isin(
    stores["store_id"]
)

missing_riders = ~valid_orders["rider_id"].isin(
    riders["rider_id"]
)

missing_assignments = ~valid_orders["customer_id"].isin(
    experiment["customer_id"]
)

print("Orders with missing customers:",
      missing_customers.sum())

print("Orders with missing stores:",
      missing_stores.sum())

print("Orders with missing riders:",
      missing_riders.sum())

print("Orders with missing experiment assignments:",
      missing_assignments.sum())
print("\nExperiment assignment validation")

customer_ids = set(customers["customer_id"])

assigned_ids = set(experiment["customer_id"])

print("Customers without assignment:",
      len(customer_ids - assigned_ids))

print("Assignments without customer:",
      len(assigned_ids - customer_ids))

print("\nExperiment group distribution")

print(experiment["experiment_group"].value_counts())

print("\nAssignment dates")

print(experiment["assigned_at"].value_counts())

ordering_customers = set(valid_orders["customer_id"])

print("\nCustomers with delivered orders:",
      len(ordering_customers))

print("Assigned customers without delivered orders:",
      len(assigned_ids - ordering_customers))
print("\nRider cost coverage")

expected_hours = set(range(24))

available_hours = set(rider_cost["hour"])

print("Missing hours:",
      sorted(expected_hours - available_hours))

print("Unexpected hours:",
      sorted(available_hours - expected_hours))

print("Invalid rider costs:",
      (rider_cost["rider_cost_per_order"] <= 0).sum())
print("\nNumerical validation")

numeric_columns = [
    "gmv",
    "discount",
    "delivery_fee",
    "promised_minutes",
    "delivered_minutes"
]

print(valid_orders[numeric_columns].describe().round(2))

print("\nFinancial validation")

print("Non-positive GMV:",
      (valid_orders["gmv"] <= 0).sum())

print("Negative discounts:",
      (valid_orders["discount"] < 0).sum())

print("Discount exceeding GMV:",
      (valid_orders["discount"] > valid_orders["gmv"]).sum())

print("Negative delivery fees:",
      (valid_orders["delivery_fee"] < 0).sum())
print("\nDelivery time validation")

print("Invalid promised duration:",
      (valid_orders["promised_minutes"] <= 0).sum())

print("Invalid delivery duration:",
      (valid_orders["delivered_minutes"] <= 0).sum())

print("\nPromised time distribution")

print(valid_orders["promised_minutes"].value_counts())

print("\nDelivery time percentiles")

print(
    valid_orders["delivered_minutes"]
    .quantile([0.50, 0.90, 0.95, 0.99])
)
print("\nCustomer signup validation")

order_time = created_ist.loc[valid_orders.index]

signup_mapping = customers.set_index(
    "customer_id"
)["signup_date"]

signup_dates = valid_orders["customer_id"].map(
    signup_mapping
)

signup_dates = pd.to_datetime(signup_dates).dt.tz_localize(
    "Asia/Kolkata"
)

before_signup = order_time < signup_dates

print("Orders before customer signup:",
      before_signup.sum())

print("Affected customers:",
      valid_orders.loc[
          before_signup, "customer_id"
      ].nunique())
print("\nNight delivery validation")

launch_time = pd.Timestamp(
    "2026-09-28",
    tz="Asia/Kolkata"
)

is_night = order_time.dt.hour < 4

is_post_launch = order_time >= launch_time

store_night_mapping = stores.set_index(
    "store_id"
)["night_enabled"]

night_enabled = valid_orders["store_id"].map(
    store_night_mapping
)

print("Night orders before launch:",
      (is_night & ~is_post_launch).sum())

print("Night orders from disabled stores:",
      (is_night & is_post_launch & ~night_enabled).sum())

print("Earliest order:", order_time.min())

print("Latest order:", order_time.max())
print("\nExperiment compliance validation")

group_mapping = experiment.set_index(
    "customer_id"
)["experiment_group"]

experiment_group = valid_orders["customer_id"].map(
    group_mapping
)

night_orders = is_night & is_post_launch

night_groups = experiment_group[night_orders]

night_fees = valid_orders.loc[
    night_orders, "delivery_fee"
]

print("\nNight delivery fees by experiment group")

print(pd.crosstab(
    night_groups,
    night_fees,
    margins=True
))

free_group = night_groups == "free_delivery"

control_group = night_groups == "control"

print("\nFree delivery orders charged a fee:",
      (free_group & (night_fees > 0)).sum())

print("Control orders with zero fee:",
      (control_group & (night_fees == 0)).sum())
print("\nDelivery promise by hour band")

hour_band = is_night.map({
    True: "Night",
    False: "Day"
})

print(pd.crosstab(
    hour_band,
    valid_orders["promised_minutes"],
    margins=True
))