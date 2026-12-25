import pandas as pd
import numpy as np
from pathlib import Path
from scipy import stats
from statsmodels.stats.proportion import proportions_ztest
from statsmodels.stats.multitest import multipletests
import statsmodels.api as sm

base_dir = Path(__file__).resolve().parent.parent

raw_dir = base_dir / "data" / "raw"
processed_dir = base_dir / "data" / "processed"
reports_dir = base_dir / "reports"

alpha = 0.05


def load_data():

    experiment = pd.read_csv(
        raw_dir / "experiment_assignment.csv"
    )

    customers = pd.read_csv(
        raw_dir / "customers.csv"
    )

    orders = pd.read_parquet(
        processed_dir / "cleaned_orders.parquet"
    )

    economics = pd.read_parquet(
        processed_dir / "order_economics.parquet"
    )

    return experiment, customers, orders, economics

def validate_assignments(experiment, customers):

    if experiment["customer_id"].isna().any():
        raise ValueError("Missing experiment customer IDs")

    if experiment["customer_id"].duplicated().any():
        raise ValueError("Duplicate experiment assignments")

    if customers["customer_id"].duplicated().any():
        raise ValueError("Duplicate customer IDs")

    valid_groups = {"control", "free_delivery"}

    actual_groups = set(experiment["experiment_group"])

    if actual_groups != valid_groups:
        raise ValueError("Unexpected experiment groups")

    assigned_customers = set(experiment["customer_id"])

    all_customers = set(customers["customer_id"])

    if assigned_customers != all_customers:
        raise ValueError("Experiment assignment coverage mismatch")

    assignment_dates = pd.to_datetime(
        experiment["assigned_at"]
    )

    if not (assignment_dates == pd.Timestamp("2026-09-28")).all():
        raise ValueError("Unexpected experiment assignment dates")

    print("Experiment assignment validation passed")

    print("Total assigned users:", len(experiment))

    print("\nExperiment group distribution")

    print(experiment["experiment_group"].value_counts())

def check_sample_ratio(experiment):

    group_counts = experiment["experiment_group"].value_counts()

    control_users = group_counts["control"]

    treatment_users = group_counts["free_delivery"]

    total_users = len(experiment)

    observed = [control_users, treatment_users]

    expected = [total_users * 0.5, total_users * 0.5]

    chi_square, p_value = stats.chisquare(
        f_obs=observed,
        f_exp=expected
    )

    print("\nSample Ratio Mismatch Test")

    print("Control users:", control_users)

    print("Treatment users:", treatment_users)

    print("Expected users per group:", total_users / 2)

    print("Chi-square statistic:", round(chi_square, 4))

    print("P-value:", round(p_value, 6))

    if p_value < alpha:

        print("Significant sample ratio mismatch detected")

    else:

        print("No significant evidence of sample ratio mismatch")

    return chi_square, p_value

def create_baseline_data(experiment, customers, orders):

    pre_launch = orders[
        ~orders["is_post_launch"]
    ]

    purchase_history = pre_launch.groupby(
        "customer_id"
    ).agg(
        pre_orders=("order_id", "size"),
        pre_gmv=("gmv", "sum")
    ).reset_index()

    baseline = experiment.merge(
        customers[["customer_id", "city"]],
        on="customer_id",
        how="left",
        validate="one_to_one"
    )

    baseline = baseline.merge(
        purchase_history,
        on="customer_id",
        how="left",
        validate="one_to_one"
    )

    baseline["pre_orders"] = (
        baseline["pre_orders"].fillna(0).astype(int)
    )

    baseline["pre_gmv"] = baseline["pre_gmv"].fillna(0)

    baseline["pre_active"] = baseline["pre_orders"] > 0

    if len(baseline) != len(experiment):
        raise ValueError("Baseline customer count mismatch")

    if baseline["city"].isna().any():
        raise ValueError("Missing customer city")

    if baseline["pre_orders"].sum() != len(pre_launch):
        raise ValueError("Pre-launch order count mismatch")

    if abs(baseline["pre_gmv"].sum() - pre_launch["gmv"].sum()) > 0.005:
        raise ValueError("Pre-launch GMV mismatch")

    return baseline

def check_baseline_metrics(baseline):

    control = baseline[
        baseline["experiment_group"] == "control"
    ]

    treatment = baseline[
        baseline["experiment_group"] == "free_delivery"
    ]

    metrics = ["pre_orders", "pre_gmv"]

    results = []

    for metric in metrics:

        control_values = control[metric]

        treatment_values = treatment[metric]

        control_mean = control_values.mean()

        treatment_mean = treatment_values.mean()

        difference = treatment_mean - control_mean

        pooled_std = np.sqrt(
            (
                control_values.var() +
                treatment_values.var()
            ) / 2
        )

        if pooled_std > 0:
            smd = difference / pooled_std
        else:
            smd = 0 if difference == 0 else np.nan

        t_stat, p_value = stats.ttest_ind(
            treatment_values,
            control_values,
            equal_var=False
        )

        results.append({
            "metric": metric,
            "control_mean": control_mean,
            "treatment_mean": treatment_mean,
            "difference": difference,
            "smd": smd,
            "p_value": p_value
        })

    return pd.DataFrame(results)

def check_baseline_activity(baseline):

    control = baseline[
        baseline["experiment_group"] == "control"
    ]

    treatment = baseline[
        baseline["experiment_group"] == "free_delivery"
    ]

    control_active = control["pre_active"].sum()

    treatment_active = treatment["pre_active"].sum()

    control_rate = control_active / len(control)

    treatment_rate = treatment_active / len(treatment)

    pooled_std = np.sqrt(
        (
            treatment_rate * (1 - treatment_rate) +
            control_rate * (1 - control_rate)
        ) / 2
    )

    if pooled_std > 0:
        activity_smd = (
            treatment_rate - control_rate
        ) / pooled_std
    else:
        activity_smd = (
            0 if treatment_rate == control_rate else np.nan
        )

    counts = [treatment_active, control_active]

    observations = [len(treatment), len(control)]

    z_stat, p_value = proportions_ztest(
        count=counts,
        nobs=observations
    )

    print("\nPre-launch active customer analysis")

    print("Control active rate:",
          round(control_rate * 100, 4), "%")

    print("Treatment active rate:",
          round(treatment_rate * 100, 4), "%")

    print("Difference in percentage points:",
          round((treatment_rate - control_rate) * 100, 4))

    print("Z-statistic:", round(z_stat, 4))

    print("P-value:", round(p_value, 6))
    print("Standardized mean difference:",round(activity_smd,4))

    return control_rate, treatment_rate, p_value

def check_city_balance(baseline):

    city_table = pd.crosstab(
        baseline["city"],
        baseline["experiment_group"]
    )

    city_percentage = pd.crosstab(
        baseline["city"],
        baseline["experiment_group"],
        normalize="columns"
    ) * 100

    chi_square, p_value, dof, expected = (
        stats.chi2_contingency(city_table)
    )

    print("\nCity distribution")

    print(city_table)

    print("\nCity distribution percentage")

    print(city_percentage.round(2))

    print("\nCity balance test")

    print("Chi-square statistic:", round(chi_square, 4))

    print("Degrees of freedom:", dof)

    print("P-value:", round(p_value, 6))

    return city_table, p_value

def create_user_dataset(baseline, economics):

    night = economics[
        economics["hour_band"] == "Night"
    ]

    day = economics[
        economics["hour_band"] == "Day"
    ]

    night_summary = night.groupby("customer_id").agg(
        night_orders=("order_id", "size"),
        night_gmv=("gmv", "sum"),
        night_revenue=("net_revenue", "sum"),
        night_variable_margin=("margin_before_store", "sum"),
        night_margin=("contribution_margin", "sum"),
        night_refunds=("refund_amount", "sum")
    ).reset_index()

    day_summary = day.groupby("customer_id").agg(
        post_day_orders=("order_id", "size"),
        post_day_gmv=("gmv", "sum"),
        post_day_margin=("contribution_margin", "sum")
    ).reset_index()

    users = baseline.merge(
        night_summary,
        on="customer_id",
        how="left",
        validate="one_to_one"
    )

    users = users.merge(
        day_summary,
        on="customer_id",
        how="left",
        validate="one_to_one"
    )

    activity_columns = [
        "night_orders",
        "night_gmv",
        "night_revenue",
        "night_variable_margin",
        "night_margin",
        "night_refunds",
        "post_day_orders",
        "post_day_gmv",
        "post_day_margin"
    ]

    users[activity_columns] = (
        users[activity_columns].fillna(0)
    )

    users["night_orders"] = users["night_orders"].astype(int)

    users["post_day_orders"] = (
        users["post_day_orders"].astype(int)
    )

    users["night_converted"] = users["night_orders"] > 0

    users["night_repeat"] = users["night_orders"] >= 2

    if len(users) != len(baseline):
        raise ValueError("Experiment population changed")

    if not users["customer_id"].is_unique:
        raise ValueError("Duplicate experiment customers")

    if users["night_orders"].sum() != len(night):
        raise ValueError("Night order reconciliation failed")

    if users["post_day_orders"].sum() != len(day):
        raise ValueError("Day order reconciliation failed")

    if abs(users["night_gmv"].sum() - night["gmv"].sum()) > 0.005:
        raise ValueError("Night GMV reconciliation failed")

    if abs(
        users["night_margin"].sum() -
        night["contribution_margin"].sum()
    ) > 0.005:
        raise ValueError("Night margin reconciliation failed")

    return users

def analyze_conversion(users):

    control = users[
        users["experiment_group"] == "control"
    ]

    treatment = users[
        users["experiment_group"] == "free_delivery"
    ]

    control_users = len(control)

    treatment_users = len(treatment)

    control_converted = control["night_converted"].sum()

    treatment_converted = treatment["night_converted"].sum()

    control_rate = control_converted / control_users

    treatment_rate = treatment_converted / treatment_users

    difference = treatment_rate - control_rate

    if control_rate > 0:
        relative_lift = (difference / control_rate) * 100
    else:
        relative_lift = np.nan

    counts = [treatment_converted, control_converted]

    observations = [treatment_users, control_users]

    z_stat, p_value = proportions_ztest(
        count=counts,
        nobs=observations,
        alternative="two-sided"
    )

    standard_error = np.sqrt(
        treatment_rate * (1 - treatment_rate) / treatment_users +
        control_rate * (1 - control_rate) / control_users
    )

    critical_value = stats.norm.ppf(1 - alpha / 2)

    ci_lower = difference - critical_value * standard_error

    ci_upper = difference + critical_value * standard_error

    print("\nConversion rate analysis")

    print("Control conversion rate:",
          round(control_rate * 100, 4), "%")

    print("Treatment conversion rate:",
          round(treatment_rate * 100, 4), "%")

    print("Absolute difference:",
          round(difference * 100, 4), "percentage points")

    print("Relative lift:",
          round(relative_lift, 4), "%")

    print("Z-statistic:", round(z_stat, 6))

    print("P-value:", round(p_value, 6))

    print("95% confidence interval:",
          round(ci_lower * 100, 4),
          "to",
          round(ci_upper * 100, 4),
          "percentage points")

    if p_value < alpha:
        print("Statistically significant conversion difference")
    else:
        print("No statistically significant conversion difference")

    return {
        "metric": "Conversion rate",
        "control": control_rate,
        "treatment": treatment_rate,
        "difference": difference,
        "relative_lift_pct": relative_lift,
        "p_value": p_value,
        "ci_lower": ci_lower,
        "ci_upper": ci_upper
    }

def analyze_frequency(users):

    control = users.loc[
        users["experiment_group"] == "control",
        "night_orders"
    ]

    treatment = users.loc[
        users["experiment_group"] == "free_delivery",
        "night_orders"
    ]

    control_mean = control.mean()

    treatment_mean = treatment.mean()

    difference = treatment_mean - control_mean

    if control_mean > 0:
        relative_lift = (difference / control_mean) * 100
    else:
        relative_lift = np.nan

    test_result = stats.ttest_ind(
        treatment,
        control,
        equal_var=False,
        alternative="two-sided"
    )

    t_stat = test_result.statistic

    p_value = test_result.pvalue

    confidence_interval = test_result.confidence_interval(
        confidence_level=1 - alpha
    )

    ci_lower = confidence_interval.low

    ci_upper = confidence_interval.high

    print("\nNight order frequency analysis")

    print("Control orders per user:",
          round(control_mean, 6))

    print("Treatment orders per user:",
          round(treatment_mean, 6))

    print("Absolute difference:",
          round(difference, 6))

    print("Relative lift:",
          round(relative_lift, 6), "%")

    print("T-statistic:", round(t_stat, 6))

    print("P-value:", f"{p_value:.6e}")

    print("95% confidence interval:",
          round(ci_lower, 6),
          "to",
          round(ci_upper, 6))

    if p_value < alpha:
        print("Statistically significant frequency difference")
    else:
        print("No statistically significant frequency difference")

    return {
        "metric": "Night orders per assigned user",
        "control": control_mean,
        "treatment": treatment_mean,
        "difference": difference,
        "relative_lift_pct": relative_lift,
        "p_value": p_value,
        "ci_lower": ci_lower,
        "ci_upper": ci_upper
    }

def analyze_customer_behavior(users):

    converted = users[
        users["night_converted"]
    ]

    behavior = converted.groupby(
        "experiment_group"
    ).agg(
        converted_customers=("customer_id", "size"),
        total_night_orders=("night_orders", "sum"),
        avg_orders_per_buyer=("night_orders", "mean"),
        repeat_customers=("night_repeat", "sum")
    )

    behavior["repeat_rate_pct"] = (
        behavior["repeat_customers"] /
        behavior["converted_customers"]
    ) * 100

    print("\nConverted customer behavior")

    print(behavior.round(4).to_string())

    return behavior

def calculate_aov_statistics(group):

    total_gmv = group["night_gmv"].sum()
    total_orders = group["night_orders"].sum()
    total_users = len(group)

    if total_orders == 0:
        raise ValueError("Cannot calculate AOV without orders")

    if total_users < 2:
        raise ValueError("Insufficient users for variance estimation")

    aov = total_gmv / total_orders

    average_orders = group["night_orders"].mean()

    # Account for multiple orders placed by the same customer
    adjusted_gmv = (
        group["night_gmv"]
        - aov * group["night_orders"]
    )

    influence = adjusted_gmv / average_orders

    variance = influence.var(ddof=1) / total_users

    return aov, variance

def analyze_aov(users):

    control = users[
        users["experiment_group"] == "control"
    ]

    treatment = users[
        users["experiment_group"] == "free_delivery"
    ]

    control_aov, control_variance = calculate_aov_statistics(
        control
    )

    treatment_aov, treatment_variance = calculate_aov_statistics(
        treatment
    )

    difference = treatment_aov - control_aov

    relative_lift = (difference / control_aov) * 100

    standard_error = np.sqrt(
        control_variance + treatment_variance
    )

    if standard_error == 0:
        raise ValueError("AOV standard error is zero")

    z_stat = difference / standard_error

    p_value = 2 * stats.norm.sf(abs(z_stat))

    critical_value = stats.norm.ppf(1 - alpha / 2)

    ci_lower = difference - critical_value * standard_error
    ci_upper = difference + critical_value * standard_error

    print("\nAverage order value analysis")

    print("Control AOV:", round(control_aov, 4))
    print("Treatment AOV:", round(treatment_aov, 4))
    print("Absolute difference:", round(difference, 4))
    print("Relative lift:", round(relative_lift, 4), "%")

    print("Standard error:", round(standard_error, 6))
    print("Z-statistic:", round(z_stat, 6))
    print("P-value:", round(p_value, 6))

    print(
        "95% confidence interval:",
        round(ci_lower, 4),
        "to",
        round(ci_upper, 4)
    )

    if p_value < alpha:
        print("Statistically significant AOV difference")
    else:
        print("No statistically significant AOV difference")

    return {
        "metric": "Night average order value",
        "control": control_aov,
        "treatment": treatment_aov,
        "difference": difference,
        "relative_lift_pct": relative_lift,
        "p_value": p_value,
        "ci_lower": ci_lower,
        "ci_upper": ci_upper
    }

def analyze_margin(users, column, metric_name):

    control = users.loc[
        users["experiment_group"] == "control",
        column
    ]

    treatment = users.loc[
        users["experiment_group"] == "free_delivery",
        column
    ]

    if control.isna().any() or treatment.isna().any():
        raise ValueError(f"Missing values found in {column}")

    control_mean = control.mean()
    treatment_mean = treatment.mean()

    difference = treatment_mean - control_mean

    # Percentage changes can be misleading for negative margins
    if control_mean > 0:
        relative_lift = (difference / control_mean) * 100
    else:
        relative_lift = np.nan

    result = stats.ttest_ind(
        treatment,
        control,
        equal_var=False
    )

    t_stat = result.statistic
    p_value = result.pvalue

    confidence_interval = result.confidence_interval(
        confidence_level=1 - alpha
    )

    ci_lower = confidence_interval.low
    ci_upper = confidence_interval.high

    print(f"\n{metric_name}")

    print("Control mean:", round(control_mean, 4))
    print("Treatment mean:", round(treatment_mean, 4))
    print("Absolute difference:", round(difference, 4))

    if pd.notna(relative_lift):
        print("Relative lift:", round(relative_lift, 4), "%")

    print("T-statistic:", round(t_stat, 6))
    print("P-value:", f"{p_value:.6e}")

    print(
        "95% confidence interval:",
        round(ci_lower, 4),
        "to",
        round(ci_upper, 4)
    )

    if p_value < alpha:
        print("Statistically significant margin difference")
    else:
        print("No statistically significant margin difference")

    return {
        "metric": metric_name,
        "control": control_mean,
        "treatment": treatment_mean,
        "difference": difference,
        "relative_lift_pct": relative_lift,
        "p_value": p_value,
        "ci_lower": ci_lower,
        "ci_upper": ci_upper
    }

def decompose_margin_impact(users, economics):

    night_orders = economics[
        economics["hour_band"] == "Night"
    ].copy()

    if night_orders["delivery_fee"].isna().any():
        raise ValueError("Missing night delivery fees")

    fees = night_orders.groupby(
        "customer_id"
    )["delivery_fee"].sum()

    data = users[
        [
            "customer_id",
            "experiment_group",
            "night_orders",
            "night_variable_margin"
        ]
    ].copy()

    data["night_delivery_fee"] = (
        data["customer_id"].map(fees).fillna(0)
    )

    if not np.isclose(
        data["night_delivery_fee"].sum(),
        night_orders["delivery_fee"].sum(),
        rtol=0,
        atol=0.01
    ):
        raise ValueError("Delivery fee reconciliation failed")

    # Remove delivery fees to isolate the remaining contribution
    data["margin_excluding_fee"] = (
        data["night_variable_margin"]
        - data["night_delivery_fee"]
    )

    summary = data.groupby("experiment_group").agg(
        assigned_users=("customer_id", "size"),
        orders_per_user=("night_orders", "mean"),
        fee_per_user=("night_delivery_fee", "mean"),
        margin_excluding_fee=("margin_excluding_fee", "mean"),
        variable_margin=("night_variable_margin", "mean")
    )

    control = summary.loc["control"]
    treatment = summary.loc["free_delivery"]

    additional_contribution = (
        treatment["margin_excluding_fee"]
        - control["margin_excluding_fee"]
    )

    fee_revenue_lost = (
        control["fee_per_user"]
        - treatment["fee_per_user"]
    )

    net_impact = additional_contribution - fee_revenue_lost

    observed_difference = (
        treatment["variable_margin"]
        - control["variable_margin"]
    )

    if not np.isclose(
        net_impact,
        observed_difference,
        rtol=0,
        atol=0.0001
    ):
        raise ValueError("Margin decomposition failed")

    if fee_revenue_lost > 0:
        recovery_pct = (
            additional_contribution / fee_revenue_lost
        ) * 100
    else:
        recovery_pct = np.nan

    print("\nFinancial impact decomposition")
    print(summary.round(4).to_string())

    print("\nImpact per assigned user")

    print(
        "Additional contribution excluding fees:",
        round(additional_contribution, 4)
    )

    print(
        "Delivery fee revenue forgone:",
        round(fee_revenue_lost, 4)
    )

    print(
        "Net financial impact:",
        round(net_impact, 4)
    )

    print(
        "Fee revenue recovery percentage:",
        round(recovery_pct, 2),
        "%"
    )

    print("Financial decomposition reconciliation passed")

    return {
        "additional_contribution": additional_contribution,
        "fee_revenue_lost": fee_revenue_lost,
        "net_impact": net_impact,
        "recovery_pct": recovery_pct
    }

def create_weekly_dataset(users, economics):

    night_orders = economics[
        economics["hour_band"] == "Night"
    ].copy()

    weeks = pd.DataFrame({
        "launch_week": range(1, 9)
    })

    customers = users[
        ["customer_id", "experiment_group"]
    ].copy()

    # Include every assigned customer in every experiment week
    weekly_users = customers.merge(
        weeks,
        how="cross"
    )

    weekly_orders = night_orders.groupby(
        ["customer_id", "launch_week"]
    ).agg(
        night_orders=("order_id", "size"),
        night_gmv=("gmv", "sum"),
        night_variable_margin=("margin_before_store", "sum"),
        night_margin=("contribution_margin", "sum")
    ).reset_index()

    weekly_users = weekly_users.merge(
        weekly_orders,
        on=["customer_id", "launch_week"],
        how="left",
        validate="one_to_one"
    )

    numeric_columns = [
        "night_orders",
        "night_gmv",
        "night_variable_margin",
        "night_margin"
    ]

    weekly_users[numeric_columns] = (
        weekly_users[numeric_columns].fillna(0)
    )

    weekly_users["night_orders"] = (
        weekly_users["night_orders"].astype(int)
    )

    weekly_users["night_converted"] = (
        weekly_users["night_orders"] > 0
    )

    return weekly_users

def validate_weekly_dataset(weekly_users, users):

    print("\nWeekly dataset validation")

    expected_rows = len(users) * 8

    if len(weekly_users) != expected_rows:
        raise ValueError("Incorrect customer-week row count")

    if weekly_users.duplicated(
        ["customer_id", "launch_week"]
    ).any():
        raise ValueError("Duplicate customer-week records")

    weeks_per_customer = weekly_users.groupby(
        "customer_id"
    )["launch_week"].nunique()

    if not weeks_per_customer.eq(8).all():
        raise ValueError("Incomplete customer week coverage")

    if weekly_users.isna().any().any():
        raise ValueError("Missing values in weekly dataset")

    # Reconcile weekly totals with customer-level totals
    columns = [
        "night_orders",
        "night_gmv",
        "night_variable_margin",
        "night_margin"
    ]

    weekly_totals = weekly_users.groupby(
        "customer_id"
    )[columns].sum().sort_index()

    user_totals = users.set_index(
        "customer_id"
    )[columns].sort_index()

    if not weekly_totals.index.equals(user_totals.index):
        raise ValueError("Customer IDs do not match")

    for column in columns:

        if not np.allclose(
            weekly_totals[column],
            user_totals[column],
            rtol=0,
            atol=0.01
        ):
            raise ValueError(
                f"Weekly reconciliation failed for {column}"
            )

    print("Total customer-week records:", len(weekly_users))

    print(
        "Unique customers:",
        weekly_users["customer_id"].nunique()
    )

    print(
        "Total experiment weeks:",
        weekly_users["launch_week"].nunique()
    )

    print(
        "Total night orders:",
        weekly_users["night_orders"].sum()
    )

    print(
        "Total night GMV:",
        round(weekly_users["night_gmv"].sum(), 2)
    )

    print(
        "Total night variable margin:",
        round(weekly_users["night_variable_margin"].sum(), 2)
    )

    print(
        "Total night allocated margin:",
        round(weekly_users["night_margin"].sum(), 2)
    )

    print("Weekly dataset validation passed")

def analyze_weekly_effects(weekly_users):

    results = []

    for week, data in weekly_users.groupby("launch_week"):

        control = data[
            data["experiment_group"] == "control"
        ]

        treatment = data[
            data["experiment_group"] == "free_delivery"
        ]

        control_orders = control["night_orders"]
        treatment_orders = treatment["night_orders"]

        control_mean = control_orders.mean()
        treatment_mean = treatment_orders.mean()

        difference = treatment_mean - control_mean

        if control_mean > 0:
            relative_lift = (difference / control_mean) * 100
        else:
            relative_lift = np.nan

        result = stats.ttest_ind(
            treatment_orders,
            control_orders,
            equal_var=False
        )

        confidence_interval = result.confidence_interval(
            confidence_level=1 - alpha
        )

        control_margin = control["night_variable_margin"].mean()

        treatment_margin = treatment[
            "night_variable_margin"
        ].mean()

        margin_difference = treatment_margin - control_margin

        results.append({
            "launch_week": week,
            "control_orders_per_user": control_mean,
            "treatment_orders_per_user": treatment_mean,
            "difference": difference,
            "relative_lift_pct": relative_lift,
            "ci_lower": confidence_interval.low,
            "ci_upper": confidence_interval.high,
            "p_value": result.pvalue,
            "control_margin": control_margin,
            "treatment_margin": treatment_margin,
            "margin_difference": margin_difference
        })

    weekly_results = pd.DataFrame(results)

    print("\nWeekly treatment effect analysis")

    columns = [
        "launch_week",
        "control_orders_per_user",
        "treatment_orders_per_user",
        "difference",
        "relative_lift_pct",
        "ci_lower",
        "ci_upper",
        "p_value",
        "margin_difference"
    ]

    print(
        weekly_results[columns].round(6).to_string(index=False)
    )

    return weekly_results

def test_novelty_effect(weekly_users):

    data = weekly_users.copy()

    data["period"] = np.where(
        data["launch_week"] <= 4,
        "early",
        "late"
    )

    # Calculate average weekly orders for each customer
    period_orders = data.groupby(
        ["customer_id", "experiment_group", "period"]
    )["night_orders"].mean().unstack()

    period_orders = period_orders.reset_index()

    if period_orders[["early", "late"]].isna().any().any():
        raise ValueError("Incomplete experiment periods")

    # Measure how each customer's ordering frequency changed
    period_orders["change"] = (
        period_orders["late"] - period_orders["early"]
    )

    control = period_orders[
        period_orders["experiment_group"] == "control"
    ]

    treatment = period_orders[
        period_orders["experiment_group"] == "free_delivery"
    ]

    control_early = control["early"].mean()
    control_late = control["late"].mean()

    treatment_early = treatment["early"].mean()
    treatment_late = treatment["late"].mean()

    early_difference = treatment_early - control_early
    late_difference = treatment_late - control_late

    early_lift = (
        early_difference / control_early
    ) * 100 if control_early > 0 else np.nan

    late_lift = (
        late_difference / control_late
    ) * 100 if control_late > 0 else np.nan

    effect_change = late_difference - early_difference

    result = stats.ttest_ind(
        treatment["change"],
        control["change"],
        equal_var=False
    )

    confidence_interval = result.confidence_interval(
        confidence_level=1 - alpha
    )

    # Verify both calculations give the same treatment effect change
    observed_change = (
        treatment["change"].mean()
        - control["change"].mean()
    )

    if not np.isclose(effect_change, observed_change):
        raise ValueError("Treatment effect reconciliation failed")

    print("\nNovelty effect analysis")

    print("\nEarly period - Weeks 1 to 4")
    print("Control weekly average:", round(control_early, 6))
    print("Treatment weekly average:", round(treatment_early, 6))
    print("Absolute difference:", round(early_difference, 6))
    print("Relative lift:", round(early_lift, 4), "%")

    print("\nLate period - Weeks 5 to 8")
    print("Control weekly average:", round(control_late, 6))
    print("Treatment weekly average:", round(treatment_late, 6))
    print("Absolute difference:", round(late_difference, 6))
    print("Relative lift:", round(late_lift, 4), "%")

    print("\nChange in treatment effect")
    print("Effect change:", round(effect_change, 6))
    print("T-statistic:", round(result.statistic, 6))
    print("P-value:", f"{result.pvalue:.6e}")

    print(
        "95% confidence interval:",
        round(confidence_interval.low, 6),
        "to",
        round(confidence_interval.high, 6)
    )

    if result.pvalue < alpha:

        if effect_change < 0:
            print("Statistically significant decline in treatment effect")
        else:
            print("Statistically significant increase in treatment effect")

    else:
        print("Insufficient evidence of a change in treatment effect")

    return {
        "control_early": control_early,
        "treatment_early": treatment_early,
        "control_late": control_late,
        "treatment_late": treatment_late,
        "early_difference": early_difference,
        "late_difference": late_difference,
        "early_lift_pct": early_lift,
        "late_lift_pct": late_lift,
        "effect_change": effect_change,
        "p_value": result.pvalue,
        "ci_lower": confidence_interval.low,
        "ci_upper": confidence_interval.high
    }

def create_regression_features(users):

    features = users[
        ["pre_orders", "pre_gmv", "pre_active"]
    ].copy()

    features["pre_active"] = features["pre_active"].astype(int)

    features["treatment"] = (
        users["experiment_group"] == "free_delivery"
    ).astype(int)

    if users["city"].isna().any():
        raise ValueError("Missing customer city")

    # Use one city as the reference category
    city_features = pd.get_dummies(
        users["city"],
        prefix="city",
        drop_first=True,
        dtype=int
    )

    features = pd.concat(
        [features, city_features],
        axis=1
    )

    features = sm.add_constant(features)

    features = features.astype(float)

    if not np.isfinite(features.to_numpy()).all():
        raise ValueError("Invalid regression features")

    if np.linalg.matrix_rank(features.to_numpy()) < features.shape[1]:
        raise ValueError("Regression features are linearly dependent")

    print("\nRegression dataset validation")
    print("Total observations:", len(features))
    print("Regression columns:", features.columns.tolist())

    return features

def analyze_adjusted_effects(users):

    features = create_regression_features(users)

    outcomes = {
        "Night conversion": "night_converted",
        "Night frequency": "night_orders",
        "Night variable margin": "night_variable_margin",
        "Day variable margin": "post_day_margin",
        "Combined variable margin": "combined_variable_margin"
    }

    results = []

    for metric, column in outcomes.items():

        outcome = users[column].astype(float)

        if not np.isfinite(outcome.to_numpy()).all():
            raise ValueError(f"Invalid values in {column}")

        model = sm.OLS(
            outcome,
            features,
            missing="raise"
        ).fit(cov_type="HC3")

        adjusted_effect = model.params["treatment"]

        p_value = model.pvalues["treatment"]

        confidence_interval = model.conf_int(
            alpha=alpha
        ).loc["treatment"]

        control_mean = outcome[
            features["treatment"] == 0
        ].mean()

        treatment_mean = outcome[
            features["treatment"] == 1
        ].mean()

        unadjusted_effect = treatment_mean - control_mean

        results.append({
            "metric": metric,
            "observations": int(model.nobs),
            "unadjusted_effect": unadjusted_effect,
            "adjusted_effect": adjusted_effect,
            "adjustment_difference": (
                adjusted_effect - unadjusted_effect
            ),
            "ci_lower": confidence_interval.iloc[0],
            "ci_upper": confidence_interval.iloc[1],
            "p_value": p_value,
            "r_squared": model.rsquared
        })

    adjusted_results = pd.DataFrame(results)

    print("\nBaseline-adjusted treatment effects")

    print(
        adjusted_results.to_string(
            index=False,
            float_format=lambda x: f"{x:.6g}"
        )
    )

    return adjusted_results

def apply_multiple_testing_correction(results):

    corrected = results.copy()

    p_values = corrected["p_value"]

    if p_values.isna().any():
        raise ValueError("Missing p-values")

    if not p_values.between(0, 1).all():
        raise ValueError("Invalid p-values")

    reject, adjusted_p_values, _, _ = multipletests(
        p_values,
        alpha=alpha,
        method="holm"
    )

    corrected["holm_p_value"] = adjusted_p_values

    corrected["significant_before"] = p_values < alpha

    corrected["significant_after"] = reject

    return corrected

def create_experiment_summary(
    conversion_results,
    frequency_results,
    aov_results,
    variable_margin_results,
    combined_margin_results
):

    results = [
        conversion_results,
        frequency_results,
        aov_results,
        variable_margin_results,
        combined_margin_results
    ]

    summary = pd.DataFrame(results)

    summary = apply_multiple_testing_correction(summary)

    return summary


def validate_experiment_results(
    users,
    experiment_summary,
    adjusted_results,
    weekly_results,
    novelty_results,
    decomposition_results
):

    print("\nFinal experiment validation")

    if users["customer_id"].duplicated().any():
        raise ValueError("Duplicate customers found")

    if len(experiment_summary) != 5:
        raise ValueError("Incorrect number of experiment metrics")

    if len(adjusted_results) != 5:
        raise ValueError("Incorrect number of regression metrics")

    if sorted(weekly_results["launch_week"].tolist()) != list(range(1, 9)):
        raise ValueError("Incorrect experiment weeks")

    if not adjusted_results["observations"].eq(len(users)).all():
        raise ValueError("Regression population mismatch")

    result_tables = [
        experiment_summary,
        adjusted_results,
        weekly_results
    ]

    for table in result_tables:

        if not table["p_value"].between(0, 1).all():
            raise ValueError("Invalid original p-values")

        if not table["holm_p_value"].between(0, 1).all():
            raise ValueError("Invalid corrected p-values")

        if (table["holm_p_value"] < table["p_value"]).any():
            raise ValueError("Incorrect Holm correction")

        if not (table["ci_lower"] <= table["ci_upper"]).all():
            raise ValueError("Invalid confidence intervals")

    # Weekly frequency differences should reconcile with overall results
    control = users[
        users["experiment_group"] == "control"
    ]

    treatment = users[
        users["experiment_group"] == "free_delivery"
    ]

    frequency_difference = (
        treatment["night_orders"].mean()
        - control["night_orders"].mean()
    )

    if not np.isclose(
        weekly_results["difference"].sum(),
        frequency_difference
    ):
        raise ValueError("Weekly frequency reconciliation failed")

    margin_difference = (
        treatment["night_variable_margin"].mean()
        - control["night_variable_margin"].mean()
    )

    if not np.isclose(
        weekly_results["margin_difference"].sum(),
        margin_difference
    ):
        raise ValueError("Weekly margin reconciliation failed")

    if not np.isclose(
        decomposition_results["net_impact"],
        margin_difference
    ):
        raise ValueError("Financial decomposition mismatch")

    early_effect = weekly_results.loc[
        weekly_results["launch_week"] <= 4,
        "difference"
    ].mean()

    late_effect = weekly_results.loc[
        weekly_results["launch_week"] > 4,
        "difference"
    ].mean()

    if not np.isclose(
        late_effect - early_effect,
        novelty_results["effect_change"]
    ):
        raise ValueError("Novelty effect reconciliation failed")

    print("Experiment population validation passed")
    print("Statistical results validation passed")
    print("Weekly frequency reconciliation passed")
    print("Weekly margin reconciliation passed")
    print("Novelty effect reconciliation passed")
    print("Financial decomposition validation passed")

def export_experiment_reports(reports):

    reports_dir.mkdir(parents=True, exist_ok=True)

    print("\nExporting experiment reports")

    for filename, data in reports.items():

        if data.empty:
            raise ValueError(f"Empty report: {filename}")

        file_path = reports_dir / filename

        data.to_csv(file_path, index=False)

        # Read the saved report to verify the export
        exported = pd.read_csv(file_path)

        pd.testing.assert_frame_equal(
            data.reset_index(drop=True),
            exported,
            check_dtype=False,
            check_exact=False,
            rtol=1e-10,
            atol=0
        )

        print(filename, "-", len(exported), "rows")

    print("All experiment reports exported successfully")

def export_experiment_datasets(users, weekly_users):

    processed_dir.mkdir(parents=True, exist_ok=True)

    datasets = {
        "experiment_users.parquet": users,
        "weekly_users.parquet": weekly_users
    }

    print("\nExporting experiment datasets")

    for filename, data in datasets.items():

        file_path = processed_dir / filename

        data.to_parquet(file_path, index=False)

        exported = pd.read_parquet(file_path)

        pd.testing.assert_frame_equal(
            data.reset_index(drop=True),
            exported,
            check_dtype=False
        )

        print(filename, "-", len(exported), "rows")

    print("Experiment dataset validation passed")

def create_assignment_report(users):

    control = users[
        users["experiment_group"] == "control"
    ]

    treatment = users[
        users["experiment_group"] == "free_delivery"
    ]

    control_count = len(control)
    treatment_count = len(treatment)

    expected = len(users) / 2

    srm = stats.chisquare(
        f_obs=[control_count, treatment_count],
        f_exp=[expected, expected]
    )

    active_counts = [
        treatment["pre_active"].sum(),
        control["pre_active"].sum()
    ]

    group_counts = [
        treatment_count,
        control_count
    ]

    _, activity_p_value = proportions_ztest(
        active_counts,
        group_counts
    )

    city_table = pd.crosstab(
        users["city"],
        users["experiment_group"]
    )

    city_test = stats.chi2_contingency(city_table)

    return pd.DataFrame([{
        "total_users": len(users),
        "control_users": control_count,
        "treatment_users": treatment_count,
        "non_night_users": (users["night_orders"] == 0).sum(),
        "srm_p_value": srm.pvalue,
        "city_balance_p_value": city_test.pvalue,
        "control_pre_active": control["pre_active"].mean(),
        "treatment_pre_active": treatment["pre_active"].mean(),
        "activity_p_value": activity_p_value
    }])


def main():

    experiment, customers, orders, economics = load_data()

    print("Total customers:", len(customers))

    print("Total experiment assignments:", len(experiment))

    print("Cleaned delivered orders:", len(orders))

    print("Post-launch economic records:", len(economics))

    validate_assignments(experiment, customers)

    chi_square, p_value = check_sample_ratio(experiment)

    baseline = create_baseline_data(
        experiment,
        customers,
        orders
    )

    print("\nBaseline dataset")

    print("Total baseline customers:", len(baseline))

    print("Total pre-launch orders:",
          baseline["pre_orders"].sum())

    print("Customers with no pre-launch orders:",
          (baseline["pre_orders"] == 0).sum())

    baseline_results = check_baseline_metrics(baseline)

    print("\nBaseline purchase behaviour")

    print(baseline_results.round(6).to_string(index=False))

    check_baseline_activity(baseline)

    check_city_balance(baseline)

    users = create_user_dataset(
        baseline,
        economics
    )

    print("\nUser-level experiment dataset")

    print("Total users:", len(users))

    print("Unique users:", users["customer_id"].nunique())

    print("Total night orders:", users["night_orders"].sum())

    print("Total day orders:", users["post_day_orders"].sum())

    print("Night customers:", users["night_converted"].sum())

    print("Repeat night customers:", users["night_repeat"].sum())

    print("Users without night orders:",
          (~users["night_converted"]).sum())

    print("\nUser dataset validation passed")

    conversion_results = analyze_conversion(users)

    frequency_results = analyze_frequency(users)

    behavior_results = analyze_customer_behavior(users)
    aov_results = analyze_aov(users)
    variable_margin_results = analyze_margin(
        users,
        "night_variable_margin",
        "Night variable margin per assigned user"
    )

    allocated_margin_results = analyze_margin(
        users,
        "night_margin",
        "Night allocated margin per assigned user"
    )

    # Include daytime contribution to check for financial spillovers
    users["combined_variable_margin"] = (
        users["night_variable_margin"]
        + users["post_day_margin"]
    )

    combined_margin_results = analyze_margin(
        users,
        "combined_variable_margin",
        "Combined variable margin per assigned user"
    )
    decomposition_results = decompose_margin_impact(
        users,
        economics
    )
    weekly_users = create_weekly_dataset(
        users,
        economics
    )

    validate_weekly_dataset(weekly_users, users)

    print("\nWeekly experiment population")

    weekly_population = weekly_users.groupby(
        ["launch_week", "experiment_group"]
    ).agg(
        assigned_users=("customer_id", "size"),
        converted_users=("night_converted", "sum"),
        total_night_orders=("night_orders", "sum"),
        orders_per_user=("night_orders", "mean"),
        variable_margin_per_user=("night_variable_margin", "mean")
    )

    print(weekly_population.round(4).to_string())
    weekly_results = analyze_weekly_effects(
        weekly_users
    )

    novelty_results = test_novelty_effect(
        weekly_users
    )
    adjusted_results = analyze_adjusted_effects(
        users
    )
    experiment_summary = create_experiment_summary(
        conversion_results,
        frequency_results,
        aov_results,
        variable_margin_results,
        combined_margin_results
    )

    adjusted_results = apply_multiple_testing_correction(
        adjusted_results
    )

    weekly_results = apply_multiple_testing_correction(
        weekly_results
    )

    print("\nMultiple testing correction")

    columns = [
        "metric",
        "p_value",
        "holm_p_value",
        "significant_before",
        "significant_after"
    ]

    print("\nMain experiment outcomes")

    print(
        experiment_summary[columns].to_string(
            index=False,
            float_format=lambda x: f"{x:.6g}"
        )
    )

    print("\nBaseline-adjusted outcomes")

    print(
        adjusted_results[columns].to_string(
            index=False,
            float_format=lambda x: f"{x:.6g}"
        )
    )

    print("\nWeekly frequency outcomes")

    weekly_columns = [
        "launch_week",
        "relative_lift_pct",
        "p_value",
        "holm_p_value",
        "significant_before",
        "significant_after"
    ]

    print(
        weekly_results[weekly_columns].to_string(
            index=False,
            float_format=lambda x: f"{x:.6g}"
        )
    )
    validate_experiment_results(
        users,
        experiment_summary,
        adjusted_results,
        weekly_results,
        novelty_results,
        decomposition_results
    )

    reports = {
        "experiment_assignment_summary.csv": create_assignment_report(users),
        "experiment_summary.csv": experiment_summary,
        "adjusted_effects.csv": adjusted_results,
        "weekly_effects.csv": weekly_results,
        "novelty_effect.csv": pd.DataFrame([novelty_results]),
        "margin_decomposition.csv": pd.DataFrame(
            [decomposition_results]
        ),
        "customer_behavior.csv": behavior_results.reset_index(),
        "baseline_balance.csv": baseline_results,
        "allocated_margin.csv": pd.DataFrame(
            [allocated_margin_results]
        )
    }

    export_experiment_reports(reports)

    export_experiment_datasets(users, weekly_users)
if __name__ == "__main__":
    main()