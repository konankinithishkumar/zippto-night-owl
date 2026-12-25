import pandas as pd
import streamlit as st

from dashboard.metrics import (
    calculate_unit_economics,
    calculate_city_break_even,
    format_currency
)

from dashboard.charts import (
    contribution_waterfall,
    city_profitability_chart,
    break_even_chart
)

CHART_CONFIG = {
    "displayModeBar": False,
    "responsive": True
}


def render_financial_cards(financials):

    first, second, third, fourth = st.columns(4)

    first.metric(
        "Net revenue / order",
        format_currency(financials["net_revenue"]),
        help="Goods margin after discounts plus delivery fees."
    )

    second.metric(
        "Variable contribution",
        format_currency(financials["variable_margin"]),
        help="Revenue remaining after rider and packaging expenses."
    )

    third.metric(
        "Store cost / order",
        format_currency(financials["store_cost"]),
        help="Allocated night store operating expenses per order."
    )

    fourth.metric(
        "Final CM / order",
        format_currency(financials["contribution_margin"]),
        help="Contribution after all supplied operating costs."
    )


def render_financial_insight(financials):

    variable = financials["variable_margin"]

    store_cost = financials["store_cost"]

    margin = financials["contribution_margin"]

    if margin < 0 and variable > 0:

        message = (
            f"Each order contributes "
            f"<b>{format_currency(variable)}</b> before store costs. "
            f"Operating expenses of "
            f"<b>{format_currency(store_cost)}</b> per order "
            f"result in a final loss of "
            f"<b>{format_currency(abs(margin))}</b> per order."
        )

    elif margin < 0:

        message = (
            "The selected orders generate negative variable "
            "contribution before fixed store costs. "
            "Improving pricing or reducing variable expenses "
            "is necessary to improve profitability."
        )

    elif margin > 0:

        message = (
            f"The selected orders generate "
            f"<b>{format_currency(margin)}</b> in contribution "
            f"per order after all supplied operating costs."
        )

    else:

        message = "The selected orders are at contribution break-even."

    st.markdown(
        f"""
        <div class="insight-box">
            <b>Profitability insight</b><br>
            {message}
        </div>
        """,
        unsafe_allow_html=True
    )


def render_waterfall(financials):

    st.subheader("Contribution margin breakdown")

    with st.container(border=True):

        st.caption(
            "Revenue and operating expenses per delivered order"
        )

        figure = contribution_waterfall(financials)

        st.plotly_chart(
            figure,
            width="stretch",
            config=CHART_CONFIG
        )

    st.caption(
        "Green represents revenue components, red represents "
        "expenses and indigo represents financial subtotals."
    )


def render_cost_breakdown(financials):

    components = [
        "Gross merchandise value",
        "Discount",
        "Discounted GMV",
        "Goods margin",
        "Delivery fee",
        "Net revenue",
        "Rider cost",
        "Packaging cost",
        "Variable contribution",
        "Night store cost",
        "Final contribution"
    ]

    values = [
        financials["gmv"],
        -financials["discount"],
        financials["gmv"] - financials["discount"],
        financials["goods_margin"],
        financials["delivery_fee"],
        financials["net_revenue"],
        -financials["rider_cost"],
        -financials["packaging_cost"],
        financials["variable_margin"],
        -financials["store_cost"],
        financials["contribution_margin"]
    ]

    breakdown = pd.DataFrame({
        "Financial component": components,
        "Per order": values
    })

    breakdown["Total amount"] = (
        breakdown["Per order"] * financials["orders"]
    )

    st.subheader("Detailed financial breakdown")

    st.dataframe(
        breakdown,
        hide_index=True,
        width="stretch",
        height=425,
        column_config={

            "Per order": st.column_config.NumberColumn(
                "Per order (₹)",
                format="%.2f"
            ),

            "Total amount": st.column_config.NumberColumn(
                "Total amount (₹)",
                format="%.2f"
            )
        }
    )

    st.download_button(
        label="Download financial breakdown",
        data=breakdown.to_csv(index=False).encode("utf-8-sig"),
        file_name="zippto_financial_breakdown.csv",
        mime="text/csv"
    )


def render_city_financials(city_summary):

    st.subheader("City-level economics")

    chart_data = city_summary.dropna(
        subset=["cm_per_order"]
    )

    if chart_data.empty:

        st.info("No city-level data available.")

        return

    with st.container(border=True):

        figure = city_profitability_chart(chart_data)

        st.plotly_chart(
            figure,
            width="stretch",
            config=CHART_CONFIG
        )


def render_refund_sensitivity(financials):

    st.subheader("Refund sensitivity")

    base_margin = financials["contribution_margin"]

    refund_per_order = financials["refund_amount"]

    goods_adjusted = (
        base_margin - 0.22 * refund_per_order
    )

    full_refund_adjusted = (
        base_margin - refund_per_order
    )

    first, second, third = st.columns(3)

    first.metric(
        "Cost sheet CM / order",
        format_currency(base_margin)
    )

    second.metric(
        "Goods-adjusted CM / order",
        format_currency(goods_adjusted)
    )

    third.metric(
        "Full refund CM / order",
        format_currency(full_refund_adjusted)
    )

    st.caption(
        "The primary calculation follows the supplied cost sheet. "
        "Alternative scenarios reverse 22% or 100% of refunded GMV "
        "to illustrate sensitivity to refund accounting."
    )

def render_break_even(metrics, calendar):

    st.subheader("Night demand and break-even")

    st.caption(
        "Actual night orders compared with the volume "
        "required to cover store operating expenses."
    )

    summary = calculate_city_break_even(
        metrics,
        calendar
    )

    if summary.empty:

        st.info(
            "No night-enabled stores are available "
            "for this selection."
        )

        return

    valid = summary.dropna(
        subset=["break_even_orders"]
    )

    if not valid.empty:

        with st.container(border=True):

            figure = break_even_chart(valid)

            st.plotly_chart(
                figure,
                width="stretch",
                config=CHART_CONFIG
            )

    columns = [
        "city",
        "actual_orders",
        "break_even_orders",
        "additional_orders",
        "required_growth_pct",
        "current_orders_per_store_night",
        "required_orders_per_store_night"
    ]

    st.dataframe(
        summary[columns],
        hide_index=True,
        width="stretch",
        column_config={

            "city": "City",

            "actual_orders": st.column_config.NumberColumn(
                "Actual orders",
                format="%d"
            ),

            "break_even_orders": st.column_config.NumberColumn(
                "Break-even orders",
                format="%d"
            ),

            "additional_orders": st.column_config.NumberColumn(
                "Additional orders",
                format="%d"
            ),

            "required_growth_pct": st.column_config.NumberColumn(
                "Growth required",
                format="%.2f%%"
            ),

            "current_orders_per_store_night":
                st.column_config.NumberColumn(
                    "Current / store-night",
                    format="%.2f"
                ),

            "required_orders_per_store_night":
                st.column_config.NumberColumn(
                    "Required / store-night",
                    format="%.2f"
                )
        }
    )

    if not valid.empty:

        closest = valid.iloc[0]

        if closest["required_growth_pct"] > 0:

            st.info(
                f"{closest['city']} is closest to break-even, "
                f"requiring approximately "
                f"{closest['additional_orders']:,.0f} additional "
                f"night orders "
                f"({closest['required_growth_pct']:.2f}% growth)."
            )

        else:

            st.success(
                f"{closest['city']} has reached "
                "contribution break-even."
            )

    if len(valid) < len(summary):

        st.warning(
            "Some selections have insufficient demand "
            "or non-positive variable contribution. "
            "A finite break-even target cannot be estimated."
        )

    st.caption(
        "Assumes unchanged variable contribution per order, "
        "store operating costs and sufficient delivery capacity."
    )
def render_unit_economics(
    metrics,
    city_summary,
    calendar,
    unallocated_cost,
    experiment_group,
    hour_band
):

    financials = calculate_unit_economics(
        metrics,
        unallocated_cost
    )

    render_financial_cards(financials)

    render_financial_insight(financials)

    render_waterfall(financials)

    st.divider()

    render_cost_breakdown(financials)

    st.divider()

    render_city_financials(city_summary)

    st.divider()

    if hour_band != "Day" and experiment_group == "All":

        render_break_even(metrics, calendar)

    else:

        st.info(
            "Select Night or All hours and All groups "
            "to view night store break-even requirements."
        )

    st.divider()

    render_refund_sensitivity(financials)

    if experiment_group != "All":

        st.info(
            "Group-specific profitability includes allocated "
            "store expenses. Incremental treatment effects are "
            "evaluated separately using variable contribution."
        )

    st.divider()

    with st.expander("Financial methodology"):

        st.markdown(
            """
            **Goods margin**

            22% of GMV after discounts.

            **Net revenue**

            Goods margin plus delivery fees.

            **Variable contribution**

            Net revenue less hourly rider expenses and packaging.

            **Night store expenses**

            ₹2,300 per operating store per night, including
            operating nights without delivered orders.

            **Contribution margin**

            Variable contribution less applicable store expenses.

            **Break-even demand**

            Total night store expenses divided by average
            variable contribution per night order, rounded
            upwards to the nearest whole order.

            **Limitations**

            Forecasted demand growth assumes unchanged unit
            economics and sufficient operating capacity.
            Corporate overheads and other unprovided expenses
            are excluded.
            """
        )