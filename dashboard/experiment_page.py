import pandas as pd
import streamlit as st

from dashboard.data_loader import load_report

from dashboard.metrics import format_currency

from dashboard.charts import (
    experiment_comparison_chart,
    novelty_effect_chart,
    fee_recovery_chart
)


CHART_CONFIG = {
    "displayModeBar": False,
    "responsive": True
}


def format_p_value(value):

    if value < 0.0001:
        return f"{value:.2e}"

    return f"{value:.4f}"


def render_experiment_header(assignment):

    st.markdown(
        '<div class="section-label">A/B TESTING</div>',
        unsafe_allow_html=True
    )

    st.markdown(
        '<div class="dashboard-title">Experiment Analysis</div>',
        unsafe_allow_html=True
    )

    st.caption(
        "28 Sep – 22 Nov 2026 · "
        "Free night delivery versus standard delivery fees"
    )

    st.write("")

    first, second, third, fourth = st.columns(4)

    first.metric(
        "Assigned customers",
        f"{int(assignment['total_users']):,}"
    )

    second.metric(
        "Control group",
        f"{int(assignment['control_users']):,}"
    )

    third.metric(
        "Free delivery group",
        f"{int(assignment['treatment_users']):,}"
    )

    fourth.metric(
        "Customers without night orders",
        f"{int(assignment['non_night_users']):,}"
    )

    st.caption(
        "All assigned customers are retained in the experiment, "
        "including customers who placed zero night orders."
    )


def render_experiment_kpis(summary):

    conversion = summary.loc["Conversion rate"]

    frequency = summary.loc[
        "Night orders per assigned user"
    ]

    aov = summary.loc[
        "Night average order value"
    ]

    margin = summary.loc[
        "Night variable margin per assigned user"
    ]

    st.subheader("Treatment impact")

    first, second, third, fourth = st.columns(4)

    first.metric(
        "Conversion change",
        f"{conversion['difference'] * 100:+.2f} pp",
        help="Absolute difference in conversion percentage points."
    )

    second.metric(
        "Order frequency lift",
        f"{frequency['relative_lift_pct']:+.2f}%",
        help="Relative change in night orders per assigned user."
    )

    third.metric(
        "AOV change",
        format_currency(aov["difference"]),
        help="Change in average night order value."
    )

    fourth.metric(
        "Night margin impact / user",
        format_currency(margin["difference"]),
        help=(
            "Difference in night variable contribution "
            "per assigned customer between free delivery "
            "and control, before fixed store expenses."
        )
    )

    st.markdown(
        f"""
        <div class="insight-box">
            <b>Experiment finding</b><br>
            Free delivery increased night order frequency by
            <b>{frequency['relative_lift_pct']:.2f}%</b>
            while reducing night variable contribution by
            <b>{abs(margin['relative_lift_pct']):.2f}%</b>.
            Neither conversion nor average order value showed
            a statistically significant improvement.
        </div>
        """,
        unsafe_allow_html=True
    )


def render_metric_comparison(summary):

    st.subheader("Control versus free delivery")

    metric_options = {
        "Conversion rate": (
            "Conversion rate", "%"
        ),
        "Night orders per user": (
            "Night orders per assigned user", "orders"
        ),
        "Average order value": (
            "Night average order value", "₹"
        ),
        "Night variable margin": (
            "Night variable margin per assigned user", "₹"
        ),
        "Combined variable margin": (
            "Combined variable margin per assigned user", "₹"
        )
    }

    selected = st.selectbox(
        "Select comparison metric",
        options=list(metric_options),
        index=1
    )

    metric_name, unit = metric_options[selected]

    result = summary.loc[metric_name]

    multiplier = 100 if unit == "%" else 1

    control = result["control"] * multiplier
    treatment = result["treatment"] * multiplier

    difference = result["difference"] * multiplier

    lower = result["ci_lower"] * multiplier
    upper = result["ci_upper"] * multiplier

    left, right = st.columns([1.5, 1])

    with left:

        with st.container(border=True):

            st.markdown(f"#### {selected}")

            figure = experiment_comparison_chart(
                control,
                treatment,
                unit
            )

            st.plotly_chart(
                figure,
                width="stretch",
                config=CHART_CONFIG
            )

    with right:

        with st.container(border=True):

            st.markdown("#### Statistical evidence")

            if unit == "%":

                difference_text = f"{difference:+.3f} pp"

                interval_text = (
                    f"{lower:.3f} to {upper:.3f} pp"
                )

            elif unit == "₹":

                difference_text = format_currency(difference)

                interval_text = (
                    f"{format_currency(lower)} to "
                    f"{format_currency(upper)}"
                )

            else:

                difference_text = f"{difference:+.4f}"

                interval_text = (
                    f"{lower:.4f} to {upper:.4f}"
                )

            st.write("**Absolute treatment effect**")
            st.write(difference_text)

            st.write("**95% confidence interval**")
            st.write(interval_text)

            st.write("**Original p-value**")
            st.write(format_p_value(result["p_value"]))

            st.write("**Holm-adjusted p-value**")
            st.write(format_p_value(result["holm_p_value"]))

            if result["holm_p_value"] < 0.05:

                st.success(
                    "Statistically significant after correction"
                )

            else:

                st.info(
                    "Insufficient evidence after correction"
                )

    st.caption(
        "Confidence intervals represent individual 95% intervals. "
        "Significance decisions use Holm-adjusted p-values "
        "across five experiment outcomes."
    )


def render_novelty_analysis(weekly, novelty):

    st.subheader("Did the treatment effect persist?")

    with st.container(border=True):

        st.markdown("#### Weekly night order frequency lift")

        st.caption(
            "Relative difference in orders per assigned user "
            "between free delivery and control."
        )

        figure = novelty_effect_chart(weekly)

        st.plotly_chart(
            figure,
            width="stretch",
            config=CHART_CONFIG
        )

    first, second, third = st.columns(3)

    first.metric(
        "Early lift · Weeks 1–4",
        f"{novelty['early_lift_pct']:.2f}%"
    )

    second.metric(
        "Late lift · Weeks 5–8",
        f"{novelty['late_lift_pct']:.2f}%"
    )

    third.metric(
        "Effect change p-value",
        format_p_value(novelty["p_value"])
    )

    st.markdown(
        f"""
        <div class="insight-box">
            <b>Novelty effect</b><br>
            Frequency lift declined from
            <b>{novelty['early_lift_pct']:.2f}%</b>
            in the first four weeks to
            <b>{novelty['late_lift_pct']:.2f}%</b>
            in the final four weeks.
            The decline is statistically significant.
            Persistent habit formation remains unproven.
        </div>
        """,
        unsafe_allow_html=True
    )

    with st.expander("Weekly statistical results"):

        columns = [
            "launch_week",
            "control_orders_per_user",
            "treatment_orders_per_user",
            "relative_lift_pct",
            "difference",
            "ci_lower",
            "ci_upper",
            "holm_p_value"
        ]

        data = weekly[columns].copy()

        data["holm_p_value"] = (
            data["holm_p_value"].apply(format_p_value)
        )

        data.columns = [
            "Week",
            "Control",
            "Free delivery",
            "Lift (%)",
            "Difference",
            "CI lower",
            "CI upper",
            "Holm p-value"
        ]

        st.dataframe(
            data.round(5),
            hide_index=True,
            width="stretch"
        )

        st.caption(
            "Confidence intervals apply to the absolute difference "
            "in weekly orders per assigned user."
        )


def render_financial_impact(decomposition):

    st.subheader("Did additional demand recover the delivery fees?")

    left, right = st.columns([1, 1.2])

    with left:

        with st.container(border=True):

            st.markdown("#### Delivery fee recovery")

            recovery = decomposition["recovery_pct"]

            if 0 <= recovery <= 100:

                figure = fee_recovery_chart(recovery)

                st.plotly_chart(
                    figure,
                    width="stretch",
                    config=CHART_CONFIG
                )

            else:

                st.metric(
                    "Fee recovery",
                    f"{recovery:.2f}%"
                )

    with right:

        st.metric(
            "Additional contribution excluding delivery fees",
            format_currency(
                decomposition["additional_contribution"]
            )
        )

        st.metric(
            "Delivery fee revenue forgone",
            format_currency(
                decomposition["fee_revenue_lost"]
            )
        )

        st.metric(
            "Net night contribution impact",
            format_currency(
                decomposition["net_impact"]
            )
        )

    st.caption(
        "Financial differences are measured per assigned user "
        "over eight weeks, before shared fixed store costs."
    )

    st.warning(
        f"For every ₹100 of delivery fee revenue forgone, "
        f"approximately ₹{recovery:.2f} was recovered through "
        f"additional contribution."
    )


def render_randomization_checks(assignment, baseline):

    st.subheader("Randomisation and baseline checks")

    first, second, third = st.columns(3)

    first.metric(
        "Sample ratio p-value",
        format_p_value(assignment["srm_p_value"])
    )

    second.metric(
        "City balance p-value",
        format_p_value(assignment["city_balance_p_value"])
    )

    third.metric(
        "Pre-launch activity p-value",
        format_p_value(assignment["activity_p_value"])
    )

    activity_difference = (
        assignment["treatment_pre_active"]
        - assignment["control_pre_active"]
    ) * 100

    st.info(
        f"Assignment proportions and city distribution showed "
        f"no significant imbalance. Pre-launch activity differed "
        f"by {activity_difference:.2f} percentage points. "
        f"Baseline-adjusted regression was used to check "
        f"the sensitivity of the findings."
    )

    with st.expander("Baseline purchase behaviour"):

        data = baseline.copy()

        data["metric"] = data["metric"].replace({
            "pre_orders": "Pre-launch orders",
            "pre_gmv": "Pre-launch GMV"
        })

        data.columns = [
            "Metric",
            "Control",
            "Free delivery",
            "Difference",
            "SMD",
            "P-value"
        ]

        st.dataframe(
            data.round(5),
            width="stretch",
            hide_index=True
        )


def render_regression_results(adjusted):

    st.subheader("Robustness to baseline adjustment")

    data = adjusted[
        [
            "metric",
            "unadjusted_effect",
            "adjusted_effect",
            "ci_lower",
            "ci_upper",
            "holm_p_value",
            "significant_after"
        ]
    ].copy()

    data["holm_p_value"] = (
        data["holm_p_value"].apply(format_p_value)
    )

    data["significant_after"] = (
        data["significant_after"].map({
            True: "Yes",
            False: "No"
        })
    )

    data.columns = [
        "Metric",
        "Original effect",
        "Adjusted effect",
        "CI lower",
        "CI upper",
        "Holm p-value",
        "Significant"
    ]

    st.dataframe(
        data.round(5),
        width="stretch",
        hide_index=True
    )

    st.caption(
        "Conversion effects are expressed as proportions. "
        "Frequency effects are orders per assigned user. "
        "Financial effects are INR per assigned user."
    )

    st.info(
        "The frequency increase and night contribution decline "
        "remain significant after baseline adjustment. "
        "The combined contribution result is sensitive to "
        "the statistical specification."
    )


def render_experiment_page():

    assignment = load_report(
        "experiment_assignment_summary.csv"
    ).iloc[0]

    summary = load_report(
        "experiment_summary.csv"
    ).set_index("metric")

    weekly = load_report("weekly_effects.csv")

    novelty = load_report(
        "novelty_effect.csv"
    ).iloc[0]

    decomposition = load_report(
        "margin_decomposition.csv"
    ).iloc[0]

    adjusted = load_report("adjusted_effects.csv")

    baseline = load_report("baseline_balance.csv")

    render_experiment_header(assignment)

    st.divider()

    render_experiment_kpis(summary)

    render_metric_comparison(summary)

    st.divider()

    render_novelty_analysis(weekly, novelty)

    st.divider()

    render_financial_impact(decomposition)

    st.divider()

    render_randomization_checks(
        assignment,
        baseline
    )

    st.divider()

    render_regression_results(adjusted)

    st.divider()

    st.subheader("Business recommendation")

    st.warning(
        "Discontinue the blanket free-delivery promotion. "
        "Evaluate targeted incentives through a new randomized "
        "experiment with contribution per assigned user as "
        "the primary financial outcome."
    )

    with st.expander("Statistical methodology"):

        st.markdown(
            """
            **Experiment population**

            All assigned customers, including customers with
            zero night orders, are retained.

            **Conversion**

            Two-proportion z-test.

            **Order frequency and contribution**

            Customer-level Welch's independent two-sample t-test.

            **Average order value**

            Ratio estimation using customer-level delta
            method variance.

            **Multiple testing**

            Holm correction applied separately within the main,
            weekly and baseline-adjusted test families.

            **Novelty effect**

            Customer-level changes in average weekly ordering
            frequency between the first and second halves
            of the experiment.

            **Sensitivity analysis**

            Regression adjustment for pre-launch order count,
            GMV, purchase activity and city using HC3 robust
            standard errors.

            **Limitations**

            Eight weeks of observations cannot establish
            permanent habit formation. The experiment estimates
            the impact of the fee waiver. The causal effect
            of launching night delivery remains unidentified.
            """
        )