import streamlit as st

from dashboard.data_loader import load_dashboard_data

from dashboard.metrics import (
    filter_data,
    calculate_kpis,
    calculate_unallocated_cost,
    format_currency
)


st.set_page_config(
    page_title="Zippto | Night Owl Analytics",
    page_icon="🌙",
    layout="wide",
    initial_sidebar_state="expanded"
)


def render_sidebar(metrics):

    with st.sidebar:

        st.title("Zippto")
        st.caption("NIGHT OWL ANALYTICS")

        st.divider()

        st.subheader("Filters")

        city_options = sorted(
            metrics["city"].unique().tolist()
        )

        cities = st.multiselect(
            "City",
            options=city_options,
            default=city_options
        )

        hour_band = st.radio(
            "Hour band",
            options=["All", "Day", "Night"],
            horizontal=True
        )

        week_range = st.slider(
            "Launch week",
            min_value=1,
            max_value=8,
            value=(1, 8)
        )

        weeks = list(
            range(week_range[0], week_range[1] + 1)
        )

        group_labels = {
            "All": "All groups",
            "control": "Control",
            "free_delivery": "Free delivery"
        }

        experiment_group = st.selectbox(
            "Experiment group",
            options=list(group_labels),
            format_func=lambda value: group_labels[value]
        )

        available_stores = metrics[
            metrics["city"].isin(cities)
        ]

        if hour_band != "All":
            available_stores = available_stores[
                available_stores["hour_band"] == hour_band
            ]

        store_options = sorted(
            available_stores["store_id"].unique().tolist()
        )

        selected_store = st.selectbox(
            "Store drill-down",
            options=["All stores"] + store_options
        )

        if selected_store == "All stores":
            stores = store_options
        else:
            stores = [selected_store]

        st.divider()

        st.caption("Observation period")
        st.write("28 Sep – 22 Nov 2026")

        st.caption(
            "Night orders are placed between "
            "00:00 and 04:00 IST, excluding 04:00."
        )

    return cities, hour_band, weeks, experiment_group, stores


def render_kpis(kpis):

    first, second, third = st.columns(3)

    first.metric(
        label="Delivered orders",
        value=f"{kpis['orders']:,}",
        border=True,
        help="Total delivered orders in the selected period."
    )

    second.metric(
        label="Gross merchandise value",
        value=format_currency(kpis["gmv"]),
        border=True,
        help="Total order value before discounts and refunds."
    )

    third.metric(
        label="Average order value",
        value=format_currency(kpis["aov"]),
        border=True,
        help="Gross merchandise value divided by orders."
    )

    fourth, fifth, sixth = st.columns(3)

    fourth.metric(
        label="Contribution per order",
        value=format_currency(kpis["cm_per_order"]),
        border=True,
        help="Contribution after rider, packaging and store costs."
    )

    fifth.metric(
        label="Repeat customer rate",
        value=f"{kpis['repeat_rate']:.2f}%",
        border=True,
        help="Customers with at least two orders in the selection."
    )

    sixth.metric(
        label="On-time delivery",
        value=f"{kpis['on_time_pct']:.2f}%",
        border=True,
        help="Orders delivered within their individual promise."
    )


def render_summary(kpis):

    st.subheader("Financial and customer summary")

    first, second, third, fourth = st.columns(4)

    first.metric(
        "Unique customers",
        f"{kpis['customers']:,}"
    )

    second.metric(
        "Net GMV",
        format_currency(kpis["net_gmv"])
    )

    third.metric(
        "Total contribution",
        format_currency(kpis["total_margin"])
    )

    fourth.metric(
        "Refund rate",
        f"{kpis['refund_rate']:.2f}%"
    )


def main():

    try:

        metrics, customers, calendar = load_dashboard_data()

    except FileNotFoundError:

        st.error(
            "Dashboard data is unavailable. "
            "Run the dashboard preparation script."
        )

        st.stop()

    cities, hour_band, weeks, experiment_group, stores = (
        render_sidebar(metrics)
    )

    st.title("Executive Overview")

    st.caption(
        "Post-launch performance across demand, "
        "profitability and customer behaviour."
    )

    if not cities:

        st.info("Select at least one city to view results.")

        st.stop()

    filtered_metrics = filter_data(
        metrics,
        cities,
        hour_band,
        weeks,
        experiment_group,
        stores
    )

    filtered_customers = filter_data(
        customers,
        cities,
        hour_band,
        weeks,
        experiment_group,
        stores
    )

    unallocated_cost = calculate_unallocated_cost(
        calendar,
        cities,
        hour_band,
        weeks,
        experiment_group,
        stores
    )

    kpis = calculate_kpis(
        filtered_metrics,
        filtered_customers,
        unallocated_cost
    )

    if kpis is None:

        st.info("No orders match the selected filters.")

        st.stop()

    st.divider()

    render_kpis(kpis)

    st.divider()

    render_summary(kpis)

    st.divider()

    st.caption(
        "Financial values are in INR. "
        "All metrics use cleaned, delivered orders."
    )


if __name__ == "__main__":
    main()