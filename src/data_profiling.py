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