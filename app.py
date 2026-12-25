from datetime import date, timedelta

import streamlit as st

from dashboard.data_loader import load_dashboard_data

from dashboard.styles import apply_styles
from dashboard.unit_economics_page import render_unit_economics
from dashboard.experiment_page import render_experiment_page
from dashboard.customer_page import render_customer_page
from dashboard.forecast_page import render_forecast_page
from dashboard.ask_data_page import render_ask_page
from dashboard.metrics import (
    filter_data,
    filter_calendar,
    calculate_kpis,
    calculate_unallocated_cost,
    summarize_performance,
    format_currency
)

from dashboard.charts import (
    weekly_demand_chart,
    city_profitability_chart,
    order_composition_chart,
    delivery_performance_chart
)


st.set_page_config(
    page_title="Zippto | Night Owl Analytics",
    page_icon="🌙",
    layout="wide",
    initial_sidebar_state="expanded"
)


CHART_CONFIG = {
    "displayModeBar": False,
    "responsive": True
}

def render_sidebar(metrics, calendar):

    with st.sidebar:

        st.markdown(
            '<div class="brand">Zippto</div>',
            unsafe_allow_html=True
        )

        st.markdown(
            '<div class="brand-caption">NIGHT OWL ANALYTICS</div>',
            unsafe_allow_html=True
        )

        st.divider()

        page = st.radio(
            "Navigation",
            options=[
                "Executive Overview",
                "Unit Economics",
                "Experiment Analysis",
                "Customer Behaviour",
                "Demand Forecast",
                "Ask the Data",
            ],
            label_visibility="collapsed"
        )

        st.divider()
        if page == "Ask the Data":

            st.caption("ANALYSIS COVERAGE")

            st.write(
                "28 Sep – 22 Nov 2026"
            )

            st.caption(
                "Eight weeks of post-launch "
                "business performance."
            )

            st.divider()

            st.caption("AVAILABLE CITIES")

            st.write("Bengaluru")

            st.write("Mumbai")

            st.write("Gurugram")

            st.write("Hyderabad")

            st.divider()

            st.caption("QUESTION ENGINE")

            st.write(
                "Rule-based analytics"
            )

            st.caption(
                "Questions are matched to "
                "predefined business metrics "
                "and calculated from project data."
            )

            st.divider()

            st.caption("DATA PRIVACY")

            st.caption(
                "No external language model "
                "or third-party API is used "
                "to process questions."
            )

            return (
                page,
                None,
                None,
                None,
                None,
                None,
            )
        # Experiment results use the entire randomized population
        if page == "Experiment Analysis":

            st.caption("EXPERIMENT POPULATION")

            st.write("All assigned customers")

            st.caption(
                "Transaction filters are disabled on this page "
                "to preserve the randomized population."
            )

            st.divider()

            st.caption("EXPERIMENT PERIOD")

            st.write("28 Sep – 22 Nov 2026")

            return page, None, None, None, None, None

        # Customer comparisons use complete observation periods
        if page == "Customer Behaviour":

            st.caption("CUSTOMER POPULATION")

            st.write("All assigned customers")

            st.caption(
                "Includes both active and inactive customers "
                "to preserve the original customer population."
            )

            st.divider()

            st.caption("BEFORE LAUNCH")

            st.write("3 Aug – 27 Sep 2026")

            st.caption("AFTER LAUNCH")

            st.write("28 Sep – 22 Nov 2026")

            return page, None, None, None, None, None

        # Forecast page uses its own city selection
        if page == "Demand Forecast":

            st.caption("HISTORICAL PERIOD")

            st.write("28 Sep – 22 Nov 2026")

            st.caption("FORECAST PERIOD")

            st.write("23 Nov – 20 Dec 2026")

            st.divider()

            st.caption("SELECTED MODEL")

            st.write("14-day moving average")

            st.divider()

            return page, None, None, None, None, None

        # Transaction filters for overview and unit economics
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

        if hour_band == "Night":

            available_stores = calendar[
                calendar["city"].isin(cities)
            ]

        elif hour_band == "Day":

            available_stores = available_stores[
                available_stores["hour_band"] == "Day"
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

        st.caption("DATA COVERAGE")

        st.write("28 Sep – 22 Nov 2026")

        st.caption("8 weeks · 4 cities · 28 stores")

        st.caption(
            "Night delivery covers orders placed "
            "from midnight to 4 AM IST, excluding 4 AM."
        )

        return page, cities, hour_band, weeks, experiment_group, stores

def render_header(page,cities, hour_band, weeks, experiment_group):

    launch_date = date(2026, 9, 28)

    start_date = launch_date + timedelta(
        weeks=weeks[0] - 1
    )

    end_date = launch_date + timedelta(
        weeks=weeks[-1],
        days=-1
    )

    period = (
        f"{start_date.strftime('%d %b')} – "
        f"{end_date.strftime('%d %b %Y')}"
    )

    if len(cities) == 4:
        city_label = "All cities"
    elif len(cities) == 1:
        city_label = cities[0]
    else:
        city_label = f"{len(cities)} cities"

    if hour_band == "All":
        band_label = "All hours"
    else:
        band_label = f"{hour_band} orders"

    group_labels = {
        "All": "All groups",
        "control": "Control",
        "free_delivery": "Free delivery"
    }

    group_label = group_labels[experiment_group]

    st.markdown(
        '<div class="section-label">BUSINESS PERFORMANCE</div>',
        unsafe_allow_html=True
    )

    st.markdown(
        f'<div class="dashboard-title">{page}</div>',
        unsafe_allow_html=True
    )

    st.caption(
        f"{period}  ·  {city_label}  ·  "
        f"{band_label}  ·  {group_label}"
    )

    st.write("")


def render_kpis(kpis):

    first, second, third = st.columns(3)

    first.metric(
        label="Delivered orders",
        value=f"{kpis['orders']:,}",
        help="Total delivered orders within the selected filters."
    )

    second.metric(
        label="Gross merchandise value",
        value=format_currency(kpis["gmv"]),
        help="Total GMV before discounts and refunds."
    )

    third.metric(
        label="Average order value",
        value=format_currency(kpis["aov"]),
        help="Total GMV divided by delivered orders."
    )

    fourth, fifth, sixth = st.columns(3)

    margin = kpis["cm_per_order"]

    if margin < 0:
        margin_color = "#DC4C64"
    elif margin > 0:
        margin_color = "#059669"
    else:
        margin_color = "#172033"

    with fourth:

        st.markdown(
            f"""
            <div style="
                background-color: white;
                border: 1px solid #E5E7EB;
                border-radius: 14px;
                padding: 18px 20px;
                box-shadow: 0 2px 5px rgba(15,23,42,0.035);
            ">
                <div style="
                    color: #64748B;
                    font-size: 14px;
                    margin-bottom: 5px;
                ">
                    Contribution per order
                </div>
                <div style="
                    color: {margin_color};
                    font-size: 30px;
                    font-weight: 650;
                ">
                    {format_currency(margin)}
                </div>
            </div>
            """,
            unsafe_allow_html=True
        )

    fifth.metric(
        label="Repeat customer rate",
        value=f"{kpis['repeat_rate']:.2f}%",
        help=(
            "Percentage of purchasing customers with "
            "two or more orders within the selection."
        )
    )

    sixth.metric(
        label="On-time delivery",
        value=f"{kpis['on_time_pct']:.2f}%",
        help=(
            "Percentage of orders delivered within "
            "their individual promised duration."
        )
    )

def render_business_insight(kpis, city_summary):

    margin = kpis["total_margin"]
    margin_per_order = kpis["cm_per_order"]

    valid_cities = city_summary.dropna(
        subset=["cm_per_order"]
    )

    if margin < 0:

        message = (
            f"The selected orders generated a contribution loss of "
            f"<b>{format_currency(abs(margin))}</b>, "
            f"averaging "
            f"<b>{format_currency(abs(margin_per_order))}</b> "
            f"per order."
        )

    elif margin > 0:

        message = (
            f"The selected orders generated "
            f"<b>{format_currency(margin)}</b> in contribution, "
            f"averaging "
            f"<b>{format_currency(margin_per_order)}</b> "
            f"per order."
        )

    else:

        message = "The selected orders are at contribution break-even."

    if len(valid_cities) > 1:

        best = valid_cities.loc[
            valid_cities["cm_per_order"].idxmax()
        ]

        worst = valid_cities.loc[
            valid_cities["cm_per_order"].idxmin()
        ]

        loss_count = (
            valid_cities["cm_per_order"] < 0
        ).sum()

        if loss_count == len(valid_cities):

            message += (
                f" All {len(valid_cities)} selected cities "
                f"are loss-making. "
                f"<b>{best['city']}</b> is closest to "
                f"break-even at "
                f"<b>{format_currency(best['cm_per_order'])}</b> "
                f"per order, while "
                f"<b>{worst['city']}</b> records the largest "
                f"loss per order at "
                f"<b>{format_currency(worst['cm_per_order'])}</b>."
            )

        elif loss_count == 0:

            message += (
                f" All selected cities have non-negative contribution. "
                f"<b>{best['city']}</b> leads at "
                f"<b>{format_currency(best['cm_per_order'])}</b> "
                f"per order."
            )

        else:

            message += (
                f" {loss_count} of {len(valid_cities)} "
                f"selected cities are loss-making. "
                f"<b>{best['city']}</b> leads at "
                f"<b>{format_currency(best['cm_per_order'])}</b> "
                f"per order, while "
                f"<b>{worst['city']}</b> records the lowest "
                f"contribution at "
                f"<b>{format_currency(worst['cm_per_order'])}</b>."
            )

    st.markdown(
        f"""
        <div class="insight-box">
            <b>Key insight</b><br>
            {message}
        </div>
        """,
        unsafe_allow_html=True
    )

def render_performance_charts(metrics, city_summary):

    st.subheader("Demand and profitability")

    left, right = st.columns([1.2, 1])

    with left:

        with st.container(border=True):

            st.markdown("#### Weekly order trend")

            st.caption(
                "Delivered orders across selected launch weeks"
            )

            figure = weekly_demand_chart(metrics)

            st.plotly_chart(
                figure,
                width="stretch",
                config=CHART_CONFIG
            )

    with right:

        with st.container(border=True):

            st.markdown("#### City profitability")

            st.caption(
                "Contribution margin per delivered order"
            )

            chart_data = city_summary.dropna(
                subset=["cm_per_order"]
            )

            if not chart_data.empty:

                figure = city_profitability_chart(
                    chart_data
                )

                st.plotly_chart(
                    figure,
                    width="stretch",
                    config=CHART_CONFIG
                )

            else:

                st.info("No city profitability data available.")


def render_operational_charts(metrics):

    st.subheader("Order mix and delivery performance")

    left, right = st.columns([1, 1.4])

    with left:

        with st.container(border=True):

            figure, chart_title = order_composition_chart(
                metrics
            )

            st.markdown(f"#### {chart_title}")

            st.caption(
                "Distribution of orders within the current selection"
            )

            st.plotly_chart(
                figure,
                width="stretch",
                config=CHART_CONFIG
            )

    with right:

        with st.container(border=True):

            st.markdown("#### On-time delivery by city")

            st.caption(
                "Percentage delivered within the promised duration"
            )

            figure = delivery_performance_chart(metrics)

            st.plotly_chart(
                figure,
                width="stretch",
                config=CHART_CONFIG
            )

    st.caption(
        "Delivery promises differ by hour band. "
        "Day orders have a 10-minute promise and "
        "night orders have a 15-minute promise."
    )


def render_financial_summary(kpis):

    st.subheader("Financial and customer summary")

    first, second, third, fourth = st.columns(4)

    first.metric(
        "Unique customers",
        f"{kpis['customers']:,}"
    )

    second.metric(
        "Net GMV",
        format_currency(kpis["net_gmv"]),
        help="Gross merchandise value after refunds."
    )

    third.metric(
        "Total contribution",
        format_currency(kpis["total_margin"])
    )

    fourth.metric(
        "Refund rate",
        f"{kpis['refund_rate']:.2f}%",
        help="Refunded GMV as a percentage of total GMV."
    )


def render_store_performance(store_summary):

    st.subheader("Store performance")

    st.caption(
        "Compare individual stores or select a store "
        "from the sidebar for a detailed view."
    )

    data = store_summary[
        [
            "city",
            "store_id",
            "orders",
            "gmv",
            "aov",
            "contribution_margin",
            "cm_per_order",
            "on_time_pct",
            "refund_rate_pct"
        ]
    ].copy()

    data = data.sort_values(
        "cm_per_order",
        ascending=True
    ).reset_index(drop=True)

    st.dataframe(
        data,
        width="stretch",
        hide_index=True,
        column_config={

            "city": st.column_config.TextColumn(
                "City"
            ),

            "store_id": st.column_config.TextColumn(
                "Store ID"
            ),

            "orders": st.column_config.NumberColumn(
                "Orders",
                format="%d"
            ),

            "gmv": st.column_config.NumberColumn(
                "GMV",
                format="₹%.2f"
            ),

            "aov": st.column_config.NumberColumn(
                "AOV",
                format="₹%.2f"
            ),

            "contribution_margin": st.column_config.NumberColumn(
                "Contribution",
                format="₹%.2f"
            ),

            "cm_per_order": st.column_config.NumberColumn(
                "CM / Order",
                format="₹%.2f"
            ),

            "on_time_pct": st.column_config.ProgressColumn(
                "On-time",
                format="%.2f%%",
                min_value=0,
                max_value=100
            ),

            "refund_rate_pct": st.column_config.NumberColumn(
                "Refund rate",
                format="%.2f%%"
            )
        }
    )

    st.download_button(
        label="Download store performance",
        data=data.to_csv(index=False).encode("utf-8-sig"),
        file_name="zippto_store_performance.csv",
        mime="text/csv"
    )


def render_metric_definitions():

    with st.expander("Metric definitions and methodology"):

        st.markdown(
            """
            **Delivered orders**

            Unique delivered orders after removing duplicates,
            test transactions and cancellations.

            **Gross merchandise value**

            Total merchandise value before discounts and refunds.

            **Net GMV**

            Gross merchandise value minus reconciled refunds.

            **Average order value**

            Total GMV divided by delivered orders.

            **Contribution margin**

            22% of discounted GMV plus delivery fees,
            less rider costs, packaging and night store expenses.
            The primary calculation follows the supplied cost sheet.

            **Repeat customer rate**

            Customers placing at least two orders divided by all
            purchasing customers within the selected filters.

            **On-time delivery**

            Orders delivered within their individual promised
            duration divided by total delivered orders.

            **Refund rate**

            Refunded merchandise value divided by total GMV.

            **Night delivery**

            Orders placed from 00:00 inclusive to 04:00 exclusive,
            using Indian Standard Time.

            **Experiment group**

            Financial metrics filtered by experiment group use
            allocated store costs. Experiment treatment effects
            are evaluated separately using all assigned customers.
            """
        )


def main():

    apply_styles()

    try:

        metrics, customers, calendar = load_dashboard_data()

    except FileNotFoundError:

        st.error(
            "Dashboard data is unavailable. "
            "Run the dashboard preparation script."
        )

        st.stop()

    (
        page,
        cities,
        hour_band,
        weeks,
        experiment_group,
        stores
    ) = render_sidebar(metrics, calendar)
    if page == "Ask the Data":

        render_ask_page(
            metrics,
            customers,
            calendar,
        )

        return
    if page == "Demand Forecast":

        render_forecast_page()

        st.caption(
            "Zippto Night Owl Analytics · "
            "Four-week night demand forecast"
        )

        return

    if page == "Customer Behaviour":

        render_customer_page()

        st.caption(
            "Zippto Night Owl Analytics · "
            "Customer behaviour and daytime spillover analysis"
        )

        return

    if page == "Experiment Analysis":

        render_experiment_page()

        st.caption(
            "Zippto Night Owl Analytics · "
            "Randomized experiment · "
            "28 September – 22 November 2026"
        )

        return

    if not cities:

        st.info("Select at least one city to view results.")

        st.stop()
    if not cities:

        st.info("Select at least one city to view results.")

        st.stop()

    render_header(
        page,
        cities,
        hour_band,
        weeks,
        experiment_group
    )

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

    filtered_calendar = filter_calendar(
        calendar,
        cities,
        weeks,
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

        st.info("No delivered orders match the selected filters.")

        if unallocated_cost > 0:

            st.warning(
                "Fixed night operating expenses still apply. "
                f"Total expense is {format_currency(unallocated_cost)}."
            )

        st.stop()

    include_unallocated_cost = (
        hour_band != "Day"
        and experiment_group == "All"
    )

    city_summary = summarize_performance(
        filtered_metrics,
        filtered_calendar,
        ["city"],
        include_unallocated_cost
    )

    if page == "Executive Overview":

        store_summary = summarize_performance(
            filtered_metrics,
            filtered_calendar,
            ["city", "store_id"],
            include_unallocated_cost
        )

        render_kpis(kpis)

        render_business_insight(
            kpis,
            city_summary
        )

        render_performance_charts(
            filtered_metrics,
            city_summary
        )

        render_operational_charts(
            filtered_metrics
        )

        render_financial_summary(kpis)

        st.divider()

        render_store_performance(
            store_summary
        )

        st.divider()

        render_metric_definitions()

    elif page == "Unit Economics":

        render_unit_economics(
            filtered_metrics,
            city_summary,
            filtered_calendar,
            unallocated_cost,
            experiment_group,
            hour_band
        )

    st.caption(
        "Zippto Night Owl Analytics · "
        "28 September – 22 November 2026 · "
        "All monetary values in INR"
    )


if __name__ == "__main__":
    main()