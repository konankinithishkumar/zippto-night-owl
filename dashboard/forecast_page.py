import numpy as np
import pandas as pd
import streamlit as st

from dashboard.data_loader import load_report

from dashboard.metrics import format_currency

from dashboard.charts import (
    demand_forecast_chart,
    model_accuracy_chart,
    scenario_profitability_chart
)


CHART_CONFIG = {
    "displayModeBar": False,
    "responsive": True
}


def render_forecast_header():

    st.markdown(
        '<div class="section-label">DEMAND PLANNING</div>',
        unsafe_allow_html=True
    )

    st.markdown(
        '<div class="dashboard-title">Demand Forecast</div>',
        unsafe_allow_html=True
    )

    st.caption(
        "Four-week night demand forecast · "
        "23 November – 20 December 2026"
    )

    st.write("")


def render_forecast_kpis(forecast):

    orders = forecast["predicted_orders"].sum()

    margin = forecast[
        "predicted_contribution_margin"
    ].sum()

    store_cost = forecast["daily_store_cost"].sum()

    days = forecast["forecast_date"].nunique()

    first, second, third, fourth = st.columns(4)

    first.metric(
        "Forecast orders",
        f"{orders:,.0f}"
    )

    second.metric(
        "Average daily demand",
        f"{orders / days:,.1f}"
    )

    third.metric(
        "Forecast contribution",
        format_currency(margin)
    )

    fourth.metric(
        "Contribution / order",
        format_currency(margin / orders)
        if orders > 0 else "N/A"
    )

    if margin < 0:

        message = (
            f"Under current operating assumptions, "
            f"the selected network is projected to lose "
            f"<b>{format_currency(abs(margin))}</b> "
            f"over four weeks, with fixed operating expenses "
            f"of <b>{format_currency(store_cost)}</b>."
        )

    else:

        message = (
            f"The selected network is projected to generate "
            f"<b>{format_currency(margin)}</b> in contribution "
            f"over four weeks."
        )

    st.markdown(
        f"""
        <div class="insight-box">
            <b>Forecast outlook</b><br>
            {message}
        </div>
        """,
        unsafe_allow_html=True
    )


def render_demand_trend(historical, forecast):

    st.subheader("Historical demand and four-week forecast")

    with st.container(border=True):

        figure = demand_forecast_chart(
            historical,
            forecast
        )

        st.plotly_chart(
            figure,
            width="stretch",
            config=CHART_CONFIG
        )

    st.caption(
        "The orange shaded area indicates the forecast period. "
        "The selected 14-day moving average produces a constant "
        "daily forecast until new observations become available."
    )


def render_model_comparison(accuracy, errors):

    st.subheader("Forecast model evaluation")

    st.caption(
        "Network-wide model evaluation across all four cities. "
        "Lower error values indicate better historical performance."
    )

    selected = accuracy[
        (accuracy["horizon_days"] == 28)
        & (accuracy["selected"])
    ].iloc[0]

    network_wape = (
        errors["absolute_error"].sum()
        / errors["actual_orders"].sum()
        * 100
    )

    total_bias = (
        (
            errors["predicted_orders"].sum()
            - errors["actual_orders"].sum()
        )
        / errors["actual_orders"].sum()
        * 100
    )

    first, second, third = st.columns(3)

    first.metric(
        "City-day WAPE",
        f"{selected['wape_pct']:.2f}%"
    )

    second.metric(
        "Network daily WAPE",
        f"{network_wape:.2f}%"
    )

    third.metric(
        "Network forecast bias",
        f"{total_bias:+.2f}%"
    )

    with st.container(border=True):

        figure = model_accuracy_chart(accuracy)

        st.plotly_chart(
            figure,
            width="stretch",
            config=CHART_CONFIG
        )

    st.success(
        f"Selected model — {selected['model']}. "
        "It achieved the lowest historical WAPE "
        "across both evaluation horizons."
    )

    with st.expander("Detailed backtesting metrics"):

        data = accuracy[
            [
                "model",
                "horizon_days",
                "observations",
                "mae",
                "rmse",
                "wape_pct",
                "bias"
            ]
        ].copy()

        data.columns = [
            "Model",
            "Horizon",
            "Observations",
            "MAE",
            "RMSE",
            "WAPE (%)",
            "Bias"
        ]

        st.dataframe(
            data.round(4),
            hide_index=True,
            width="stretch"
        )

    st.warning(
        "Only eight weeks of historical demand are available. "
        "The 28-day evaluation uses one complete holdout window. "
        "Future forecast accuracy may differ."
    )


def render_city_forecast(city_forecast):

    st.subheader("City-level financial outlook")

    columns = [
        "city",
        "predicted_orders",
        "predicted_contribution_margin",
        "predicted_cm_per_order",
        "break_even_orders",
        "additional_orders_required",
        "required_growth_pct"
    ]

    data = city_forecast[columns].copy()

    data = data.sort_values(
        "required_growth_pct"
    )

    st.dataframe(
        data,
        hide_index=True,
        width="stretch",
        column_config={

            "city": "City",

            "predicted_orders": st.column_config.NumberColumn(
                "Forecast orders",
                format="%.0f"
            ),

            "predicted_contribution_margin":
                st.column_config.NumberColumn(
                    "Contribution",
                    format="₹%.2f"
                ),

            "predicted_cm_per_order":
                st.column_config.NumberColumn(
                    "CM / order",
                    format="₹%.2f"
                ),

            "break_even_orders":
                st.column_config.NumberColumn(
                    "Break-even orders",
                    format="%.0f"
                ),

            "additional_orders_required":
                st.column_config.NumberColumn(
                    "Additional orders",
                    format="%.0f"
                ),

            "required_growth_pct":
                st.column_config.NumberColumn(
                    "Growth required",
                    format="%.2f%%"
                )
        }
    )

    st.download_button(
        label="Download city forecast",
        data=data.to_csv(index=False).encode("utf-8-sig"),
        file_name="zippto_city_forecast.csv",
        mime="text/csv"
    )


def calculate_scenario(city_forecast, growth_pct):

    data = city_forecast.copy()

    growth_factor = 1 + growth_pct / 100

    data["scenario_orders"] = (
        data["predicted_orders"] * growth_factor
    )

    data["scenario_variable_margin"] = (
        data["scenario_orders"]
        * data["variable_margin_per_order"]
    )

    data["scenario_contribution"] = (
        data["scenario_variable_margin"]
        - data["total_store_cost"]
    )

    orders = data["scenario_orders"].sum()

    contribution = data["scenario_contribution"].sum()

    profitable_cities = (
        data["scenario_contribution"] > 0
    ).sum()

    return {
        "orders": orders,
        "contribution": contribution,
        "cm_per_order": (
            contribution / orders
            if orders > 0 else np.nan
        ),
        "profitable_cities": profitable_cities
    }


def render_scenario_simulator(city_forecast):

    st.subheader("Interactive demand simulator")

    st.caption(
        "Adjust forecast demand to explore the impact "
        "on financial performance."
    )

    with st.container(border=True):

        growth_pct = st.slider(
            "Demand change from forecast (%)",
            min_value=-50,
            max_value=150,
            value=0,
            step=1,
            format="%d%%"
        )

        result = calculate_scenario(
            city_forecast,
            growth_pct
        )

        base_orders = city_forecast["predicted_orders"].sum()

        base_margin = city_forecast[
            "predicted_contribution_margin"
        ].sum()

        order_change = result["orders"] - base_orders

        margin_change = (
            result["contribution"] - base_margin
        )

        first, second, third, fourth = st.columns(4)

        first.metric(
            "Scenario orders",
            f"{result['orders']:,.0f}",
            delta=f"{order_change:+,.0f}"
        )

        second.metric(
            "Scenario contribution",
            format_currency(result["contribution"]),
            delta=f"{margin_change:+,.0f} INR"
        )

        third.metric(
            "Contribution / order",
            format_currency(result["cm_per_order"])
        )

        fourth.metric(
            "Profitable cities",
            f"{result['profitable_cities']} / {len(city_forecast)}"
        )

        if result["contribution"] < 0:

            st.warning(
                f"At {growth_pct:+d}% demand change, "
                f"the selected operations would still lose "
                f"{format_currency(abs(result['contribution']))}."
            )

        else:

            st.success(
                f"At {growth_pct:+d}% demand change, "
                f"the selected operations would generate "
                f"{format_currency(result['contribution'])} "
                "in contribution."
            )

    st.caption(
        "Illustrative scenarios assume unchanged variable "
        "contribution per order, fixed operating expenses, "
        "city mix and sufficient delivery capacity."
    )


def render_break_even_outlook(city_forecast):

    orders = city_forecast["predicted_orders"].sum()

    variable_margin = city_forecast[
        "predicted_variable_margin"
    ].sum()

    store_cost = city_forecast["total_store_cost"].sum()

    st.subheader("Break-even requirements")

    if orders <= 0 or variable_margin <= 0:

        st.warning(
            "A finite break-even demand cannot be estimated "
            "under the selected conditions."
        )

        return

    variable_per_order = variable_margin / orders

    required_orders = int(
        np.ceil(store_cost / variable_per_order)
    )

    additional_orders = max(
        0,
        required_orders - orders
    )

    required_growth = (
        additional_orders / orders * 100
    )

    first, second, third = st.columns(3)

    first.metric(
        "Break-even orders",
        f"{required_orders:,}"
    )

    second.metric(
        "Additional orders required",
        f"{additional_orders:,.0f}"
    )

    third.metric(
        "Required demand growth",
        f"{required_growth:.2f}%"
    )

    if additional_orders > 0:

        st.info(
            f"Demand must increase by approximately "
            f"{required_growth:.2f}% to cover projected "
            "store operating expenses under the current "
            "city mix and unit economics."
        )

    else:

        st.success(
            "The selected forecast reaches contribution break-even."
        )


def render_scenario_chart(city_scenarios):

    st.subheader("Profitability under alternative demand scenarios")

    scenarios = city_scenarios.groupby(
        "demand_change_pct"
    )["scenario_contribution_margin"].sum().reset_index()

    scenarios = scenarios.rename(columns={
        "scenario_contribution_margin": "contribution_margin"
    })

    with st.container(border=True):

        figure = scenario_profitability_chart(
            scenarios
        )

        st.plotly_chart(
            figure,
            width="stretch",
            config=CHART_CONFIG
        )

    st.caption(
        "Scenario changes are illustrative stress tests. "
        "They do not represent statistical prediction intervals."
    )


def render_forecast_page():

    historical = load_report("historical_demand.csv").copy()

    forecast = load_report("forecast_daily.csv").copy()

    city_forecast = load_report("forecast_city.csv").copy()

    accuracy = load_report(
        "forecast_model_accuracy.csv"
    )

    errors = load_report("forecast_errors.csv")

    city_scenarios = load_report(
        "forecast_city_scenarios.csv"
    )

    historical["order_date"] = pd.to_datetime(
        historical["order_date"]
    )

    forecast["forecast_date"] = pd.to_datetime(
        forecast["forecast_date"]
    )

    city_options = sorted(
        city_forecast["city"].unique().tolist()
    )

    selected_cities = st.sidebar.multiselect(
        "Forecast cities",
        options=city_options,
        default=city_options,
        key="forecast_cities"
    )

    render_forecast_header()

    if not selected_cities:

        st.info("Select at least one city.")

        return

    historical = historical[
        historical["city"].isin(selected_cities)
    ]

    forecast = forecast[
        forecast["city"].isin(selected_cities)
    ]

    city_forecast = city_forecast[
        city_forecast["city"].isin(selected_cities)
    ]

    city_scenarios = city_scenarios[
        city_scenarios["city"].isin(selected_cities)
    ]

    render_forecast_kpis(forecast)

    render_demand_trend(
        historical,
        forecast
    )

    st.divider()

    render_city_forecast(city_forecast)

    st.divider()

    render_scenario_simulator(city_forecast)

    render_break_even_outlook(city_forecast)

    render_scenario_chart(city_scenarios)

    st.divider()

    render_model_comparison(
        accuracy,
        errors
    )

    st.divider()

    with st.expander("Forecast methodology and limitations"):

        st.markdown(
            """
            **Historical period**

            28 September to 22 November 2026.

            **Forecast period**

            23 November to 20 December 2026.

            **Models evaluated**

            Seasonal naive, 14-day moving average and
            weekday-specific moving average.

            **Model evaluation**

            Four expanding-window seven-day evaluations
            and one complete twenty-eight-day holdout.

            **Model selection**

            Lowest twenty-eight-day WAPE, with RMSE
            used as a tie-breaker.

            **Financial assumptions**

            Recent fourteen-day variable contribution per order
            and unchanged operating capacity.

            **Limitations**

            The historical period contains only eight weeks.
            Holiday effects, policy changes, changes in customer
            behaviour and capacity constraints could affect
            actual future demand.

            The model assumes continuation of recent operating
            conditions. Scenario analysis illustrates the
            sensitivity of profitability to alternative demand
            levels.
            """
        )