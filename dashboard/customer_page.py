import streamlit as st

from dashboard.data_loader import load_report

from dashboard.metrics import format_currency

from dashboard.charts import (
    customer_behavior_chart,
    repeat_behavior_chart
)


CHART_CONFIG = {
    "displayModeBar": False,
    "responsive": True
}


def render_customer_header():

    st.markdown(
        '<div class="section-label">CUSTOMER ANALYTICS</div>',
        unsafe_allow_html=True
    )

    st.markdown(
        '<div class="dashboard-title">Customer Behaviour</div>',
        unsafe_allow_html=True
    )

    st.caption(
        "Purchase frequency, repeat behaviour and "
        "daytime demand before and after night delivery."
    )

    st.write("")


def render_customer_kpis(summary, behavior):

    total_customers = summary["total_customers"].sum()

    night_customers = behavior["converted_customers"].sum()

    repeat_customers = behavior["repeat_customers"].sum()

    total_night_orders = behavior["total_night_orders"].sum()

    adoption_rate = night_customers / total_customers * 100

    repeat_rate = repeat_customers / night_customers * 100

    orders_per_buyer = total_night_orders / night_customers

    first, second, third, fourth = st.columns(4)

    first.metric(
        "Night customers",
        f"{int(night_customers):,}",
        help="Customers with at least one delivered night order."
    )

    second.metric(
        "Night adoption rate",
        f"{adoption_rate:.2f}%",
        help="Night customers divided by all assigned customers."
    )

    third.metric(
        "Night repeat rate",
        f"{repeat_rate:.2f}%",
        help="Night customers with two or more night orders."
    )

    fourth.metric(
        "Orders per night buyer",
        f"{orders_per_buyer:.2f}",
        help="Total night orders divided by unique night buyers."
    )

    st.markdown(
        f"""
        <div class="insight-box">
            <b>Customer engagement</b><br>
            Of the <b>{int(night_customers):,}</b> customers
            who tried night delivery,
            <b>{int(repeat_customers):,}</b> placed at least
            two night orders. Repeat purchasing was common
            among adopters, although its long-term persistence
            remains unknown.
        </div>
        """,
        unsafe_allow_html=True
    )


def render_daytime_comparison(summary):

    st.subheader("Do night customers order more during the day?")

    st.caption(
        "Comparison of two equal eight-week observation periods."
    )

    selected_metric = st.radio(
        "Comparison metric",
        options=[
            "Daytime orders",
            "Daytime GMV",
            "Active customer rate"
        ],
        horizontal=True
    )

    with st.container(border=True):

        figure = customer_behavior_chart(
            summary,
            selected_metric
        )

        st.plotly_chart(
            figure,
            width="stretch",
            config=CHART_CONFIG
        )

    segments = summary.set_index("customer_segment")

    night = segments.loc["Night users"]

    non_night = segments.loc["Non-night users"]

    order_difference = (
        night["post_orders_per_user"]
        - non_night["post_orders_per_user"]
    )

    gmv_difference = (
        night["post_gmv_per_user"]
        - non_night["post_gmv_per_user"]
    )

    margin_difference = (
        night["post_margin_per_user"]
        - non_night["post_margin_per_user"]
    )

    st.markdown("#### Post-launch daytime differences")

    first, second, third = st.columns(3)

    first.metric(
        "Orders per customer",
        f"{order_difference:+.4f}",
        help="Night users minus non-night users."
    )

    second.metric(
        "GMV per customer",
        format_currency(gmv_difference),
        help="Difference in daytime spending."
    )

    third.metric(
        "Contribution per customer",
        format_currency(margin_difference),
        help="Difference in daytime contribution."
    )

    st.caption(
        "Differences are calculated as night users minus "
        "non-night users. Customer segments are observational."
    )

    st.info(
        "Night users and non-night users showed nearly identical "
        "daytime purchase frequency after launch."
    )


def render_customer_segments(summary):

    st.subheader("Customer segment comparison")

    columns = [
        "customer_segment",
        "total_customers",
        "pre_orders_per_user",
        "post_orders_per_user",
        "order_growth_pct",
        "pre_gmv_per_user",
        "post_gmv_per_user",
        "gmv_growth_pct"
    ]

    data = summary[columns].copy()

    data.columns = [
        "Customer segment",
        "Customers",
        "Orders before",
        "Orders after",
        "Order growth (%)",
        "GMV before (₹)",
        "GMV after (₹)",
        "GMV growth (%)"
    ]

    st.dataframe(
        data.round(3),
        hide_index=True,
        width="stretch"
    )

    st.caption(
        "Orders and GMV are measured per customer over "
        "each eight-week period, including zero-order customers."
    )

    st.download_button(
        label="Download customer segment analysis",
        data=summary.to_csv(index=False).encode("utf-8-sig"),
        file_name="zippto_customer_segments.csv",
        mime="text/csv"
    )


def render_repeat_behavior(behavior):

    st.subheader("Repeat purchasing among night customers")

    data = behavior.set_index("experiment_group")

    control = data.loc["control"]

    treatment = data.loc["free_delivery"]

    repeat_difference = (
        treatment["repeat_rate_pct"]
        - control["repeat_rate_pct"]
    )

    left, right = st.columns([1.4, 1])

    with left:

        with st.container(border=True):

            st.markdown("#### Repeat purchase rate")

            figure = repeat_behavior_chart(behavior)

            st.plotly_chart(
                figure,
                width="stretch",
                config=CHART_CONFIG
            )

    with right:

        st.metric(
            "Control orders per night buyer",
            f"{control['avg_orders_per_buyer']:.2f}"
        )

        st.metric(
            "Free delivery orders per night buyer",
            f"{treatment['avg_orders_per_buyer']:.2f}"
        )

        st.metric(
            "Observed repeat rate difference",
            f"{repeat_difference:+.2f} pp"
        )

    st.warning(
        "This comparison includes only customers who placed "
        "night orders. Free delivery may influence who becomes "
        "a buyer, so the observed repeat difference cannot "
        "establish a causal habit-building effect."
    )


def render_statistical_results(results, comparison_type):

    if comparison_type == "segments":

        group_columns = [
            "night_users",
            "non_night_users"
        ]

        group_labels = [
            "Night users",
            "Non-night users"
        ]

    else:

        group_columns = [
            "free_delivery",
            "control"
        ]

        group_labels = [
            "Free delivery",
            "Control"
        ]

    columns = [
        "metric",
        *group_columns,
        "difference",
        "ci_lower",
        "ci_upper",
        "p_value",
        "holm_p_value",
        "significant"
    ]

    data = results[columns].copy()

    data["significant"] = data["significant"].map({
        True: "Yes",
        False: "No"
    })

    data.columns = [
        "Metric",
        *group_labels,
        "Difference",
        "CI lower",
        "CI upper",
        "P-value",
        "Holm p-value",
        "Significant"
    ]

    st.dataframe(
        data.round(4),
        width="stretch",
        hide_index=True
    )

    st.caption(
        "Individual 95% confidence intervals are shown. "
        "Significance decisions use Holm-adjusted p-values "
        "within each comparison family."
    )


def render_spillover_analysis(spillover):

    st.subheader("Did free night delivery influence daytime demand?")

    st.caption(
        "Randomized comparison across all assigned customers, "
        "including customers without night purchases."
    )

    results = spillover.set_index("metric")

    orders = results.loc["Post-launch day orders"]

    gmv = results.loc["Post-launch day GMV"]

    margin = results.loc["Post-launch day margin"]

    first, second, third = st.columns(3)

    first.metric(
        "Daytime order impact / user",
        f"{orders['difference']:+.4f}"
    )

    second.metric(
        "Daytime GMV impact / user",
        format_currency(gmv["difference"])
    )

    third.metric(
        "Daytime margin impact / user",
        format_currency(margin["difference"])
    )

    render_statistical_results(
        spillover,
        "spillover"
    )

    if not spillover["significant"].any():

        st.info(
            "None of the five daytime spillover comparisons "
            "remained significant after multiple-testing correction. "
            "Daytime financial benefits remain uncertain."
        )


def render_customer_page():

    summary = load_report("daytime_summary.csv")

    behavior = load_report("customer_behavior.csv")

    segment_results = load_report(
        "daytime_segment_tests.csv"
    )

    spillover = load_report(
        "daytime_spillover.csv"
    )

    render_customer_header()

    render_customer_kpis(summary, behavior)

    st.divider()

    render_daytime_comparison(summary)

    render_customer_segments(summary)

    with st.expander("Customer segment statistical evidence"):

        render_statistical_results(
            segment_results,
            "segments"
        )

    st.divider()

    render_repeat_behavior(behavior)

    st.divider()

    render_spillover_analysis(spillover)

    st.divider()

    st.subheader("Business implication")

    st.warning(
        "Exclude assumed daytime demand benefits from the "
        "base-case financial justification for night delivery. "
        "The current evidence establishes neither a reliable "
        "daytime uplift nor clear daytime cannibalisation."
    )

    with st.expander("Analysis methodology"):

        st.markdown(
            """
            **Night users**

            Customers with at least one delivered night order
            during the post-launch period.

            **Non-night users**

            Assigned customers with zero delivered night orders.

            **Pre-launch period**

            3 August to 27 September 2026.

            **Post-launch period**

            28 September to 22 November 2026.

            **Behavioural comparison**

            Customer-level daytime orders and spending are
            compared before and after launch.

            **Randomized spillover analysis**

            Daytime outcomes are compared between the original
            free-delivery and control assignments.

            **Statistical methodology**

            Welch's independent two-sample t-tests with individual
            95% confidence intervals and Holm correction.

            **Limitations**

            Night delivery adoption is self-selected.
            The randomized experiment identifies the effect
            of offering free night delivery. A separate rollout
            comparison would be needed to identify the causal
            effect of launching night delivery.
            """
        )