from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.stats.multitest import multipletests

base_dir = Path(__file__).resolve().parent.parent

processed_dir = base_dir / "data" / "processed"
reports_dir = base_dir / "reports"

alpha = 0.05
def load_customer_data():

    file_path = processed_dir / "experiment_users.parquet"

    if not file_path.exists():
        raise FileNotFoundError(
            "Run experiment_analysis.py before daytime analysis"
        )

    users = pd.read_parquet(file_path)

    return users

def create_customer_segments(users):

    data = users.copy()

    if data["customer_id"].duplicated().any():
        raise ValueError("Duplicate customers found")

    if not data["night_converted"].eq(
        data["night_orders"] > 0
    ).all():
        raise ValueError("Inconsistent night customer classification")

    data["customer_segment"] = np.where(
        data["night_orders"] > 0,
        "Night users",
        "Non-night users"
    )

    # Both observation periods contain eight weeks
    data["day_order_change"] = (
        data["post_day_orders"] - data["pre_orders"]
    )

    data["day_gmv_change"] = (
        data["post_day_gmv"] - data["pre_gmv"]
    )

    data["post_day_active"] = data["post_day_orders"] > 0

    print("\nCustomer segmentation completed")

    print(data["customer_segment"].value_counts())

    return data
def summarize_daytime_behavior(users):

    summary = users.groupby("customer_segment").agg(
        total_customers=("customer_id", "size"),
        pre_active_customers=("pre_active", "sum"),
        post_active_customers=("post_day_active", "sum"),
        pre_total_orders=("pre_orders", "sum"),
        post_total_orders=("post_day_orders", "sum"),
        pre_orders_per_user=("pre_orders", "mean"),
        post_orders_per_user=("post_day_orders", "mean"),
        avg_order_change=("day_order_change", "mean"),
        pre_gmv_per_user=("pre_gmv", "mean"),
        post_gmv_per_user=("post_day_gmv", "mean"),
        avg_gmv_change=("day_gmv_change", "mean"),
        post_margin_per_user=("post_day_margin", "mean")
    ).reset_index()

    summary["pre_active_pct"] = (
        summary["pre_active_customers"]
        / summary["total_customers"] * 100
    )

    summary["post_active_pct"] = (
        summary["post_active_customers"]
        / summary["total_customers"] * 100
    )

    summary["order_growth_pct"] = (
        summary["avg_order_change"]
        / summary["pre_orders_per_user"].replace(0, np.nan)
        * 100
    )

    summary["gmv_growth_pct"] = (
        summary["avg_gmv_change"]
        / summary["pre_gmv_per_user"].replace(0, np.nan)
        * 100
    )

    return summary
def validate_daytime_summary(users, summary):

    print("\nDaytime analysis validation")

    if len(summary) != 2:
        raise ValueError("Incorrect number of customer segments")

    if summary["total_customers"].sum() != len(users):
        raise ValueError("Customer population mismatch")

    if summary["pre_total_orders"].sum() != users["pre_orders"].sum():
        raise ValueError("Pre-launch order mismatch")

    if summary["post_total_orders"].sum() != users["post_day_orders"].sum():
        raise ValueError("Post-launch order mismatch")

    expected_change = (
        users["post_day_orders"].sum()
        - users["pre_orders"].sum()
    )

    if users["day_order_change"].sum() != expected_change:
        raise ValueError("Day order change mismatch")

    expected_gmv_change = (
        users["post_day_gmv"].sum()
        - users["pre_gmv"].sum()
    )

    if not np.isclose(
        users["day_gmv_change"].sum(),
        expected_gmv_change,
        rtol=0,
        atol=0.01
    ):
        raise ValueError("Day GMV change mismatch")

    print("Total customers:", summary["total_customers"].sum())

    print(
        "Pre-launch daytime orders:",
        summary["pre_total_orders"].sum()
    )

    print(
        "Post-launch daytime orders:",
        summary["post_total_orders"].sum()
    )

    print("Net change in daytime orders:", expected_change)

    print("Daytime analysis validation passed")

def compare_customer_groups(group_a, group_b, column, metric):

    values_a = group_a[column]
    values_b = group_b[column]

    if len(values_a) < 2 or len(values_b) < 2:
        raise ValueError("Insufficient customers for comparison")

    if not np.isfinite(values_a).all():
        raise ValueError(f"Invalid values in {column}")

    if not np.isfinite(values_b).all():
        raise ValueError(f"Invalid values in {column}")

    mean_a = values_a.mean()
    mean_b = values_b.mean()

    difference = mean_a - mean_b

    result = stats.ttest_ind(
        values_a,
        values_b,
        equal_var=False
    )

    confidence_interval = result.confidence_interval(
        confidence_level=1 - alpha
    )

    if not np.isfinite(result.pvalue):
        raise ValueError(f"Undefined statistical test for {column}")

    return {
        "metric": metric,
        "group_a_mean": mean_a,
        "group_b_mean": mean_b,
        "difference": difference,
        "ci_lower": confidence_interval.low,
        "ci_upper": confidence_interval.high,
        "p_value": result.pvalue
    }

def analyze_segment_differences(users):

    night_users = users[
        users["customer_segment"] == "Night users"
    ]

    non_night_users = users[
        users["customer_segment"] == "Non-night users"
    ]

    metrics = {
        "Pre-launch day orders": "pre_orders",
        "Post-launch day orders": "post_day_orders",
        "Change in day orders": "day_order_change",
        "Post-launch day GMV": "post_day_gmv",
        "Change in day GMV": "day_gmv_change",
        "Post-launch day margin": "post_day_margin"
    }

    results = []

    for metric, column in metrics.items():

        comparison = compare_customer_groups(
            night_users,
            non_night_users,
            column,
            metric
        )

        results.append(comparison)

    results = pd.DataFrame(results)

    results = results.rename(columns={
        "group_a_mean": "night_users",
        "group_b_mean": "non_night_users"
    })

    reject, adjusted_p_values, _, _ = multipletests(
        results["p_value"],
        alpha=alpha,
        method="holm"
    )

    results["holm_p_value"] = adjusted_p_values
    results["significant"] = reject

    print("\nStatistical comparison of customer segments")

    print(
        results.to_string(
            index=False,
            float_format=lambda x: f"{x:.6g}"
        )
    )

    return results

def analyze_daytime_spillover(users):

    treatment = users[
        users["experiment_group"] == "free_delivery"
    ]

    control = users[
        users["experiment_group"] == "control"
    ]

    if len(treatment) + len(control) != len(users):
        raise ValueError("Unexpected experiment group")

    metrics = {
        "Post-launch day orders": "post_day_orders",
        "Change in day orders": "day_order_change",
        "Post-launch day GMV": "post_day_gmv",
        "Change in day GMV": "day_gmv_change",
        "Post-launch day margin": "post_day_margin"
    }

    results = []

    for metric, column in metrics.items():

        comparison = compare_customer_groups(
            treatment,
            control,
            column,
            metric
        )

        results.append(comparison)

    results = pd.DataFrame(results)

    results = results.rename(columns={
        "group_a_mean": "free_delivery",
        "group_b_mean": "control"
    })

    reject, adjusted_p_values, _, _ = multipletests(
        results["p_value"],
        alpha=alpha,
        method="holm"
    )

    results["holm_p_value"] = adjusted_p_values
    results["significant"] = reject

    print("\nRandomized daytime spillover analysis")

    print(
        results.to_string(
            index=False,
            float_format=lambda x: f"{x:.6g}"
        )
    )

    return results

def export_daytime_results(
    summary,
    segment_results,
    spillover_results
):

    reports_dir.mkdir(parents=True, exist_ok=True)

    reports = {
        "daytime_summary.csv": summary,
        "daytime_segment_tests.csv": segment_results,
        "daytime_spillover.csv": spillover_results
    }

    print("\nExporting daytime analysis reports")

    for filename, data in reports.items():

        if data.empty:
            raise ValueError(f"Empty report: {filename}")

        file_path = reports_dir / filename

        data.to_csv(file_path, index=False)

        exported = pd.read_csv(file_path)

        pd.testing.assert_frame_equal(
            data.reset_index(drop=True),
            exported,
            check_dtype=False,
            check_exact=False,
            rtol=1e-10,
            atol=1e-12
        )

        print(filename, "-", len(exported), "rows")

    print("Daytime analysis reports exported successfully")


def main():

    users = load_customer_data()

    print("Total customers:", len(users))
    print("Unique customers:", users["customer_id"].nunique())

    users = create_customer_segments(users)

    summary = summarize_daytime_behavior(users)

    validate_daytime_summary(users, summary)

    print("\nDaytime order frequency comparison")

    order_columns = [
        "customer_segment",
        "total_customers",
        "pre_orders_per_user",
        "post_orders_per_user",
        "avg_order_change",
        "order_growth_pct"
    ]

    print(
        summary[order_columns].round(4).to_string(index=False)
    )

    print("\nDaytime spending comparison")

    gmv_columns = [
        "customer_segment",
        "pre_gmv_per_user",
        "post_gmv_per_user",
        "avg_gmv_change",
        "gmv_growth_pct",
        "post_margin_per_user"
    ]

    print(
        summary[gmv_columns].round(4).to_string(index=False)
    )

    print("\nDaytime customer activity comparison")

    activity_columns = [
        "customer_segment",
        "pre_active_pct",
        "post_active_pct"
    ]

    print(
        summary[activity_columns].round(4).to_string(index=False)
    )
    segment_results = analyze_segment_differences(users)

    spillover_results = analyze_daytime_spillover(users)
    export_daytime_results(
        summary,
        segment_results,
        spillover_results
    )

if __name__ == "__main__":
    main()