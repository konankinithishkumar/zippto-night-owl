import plotly.graph_objects as go


PRIMARY = "#4F46E5"
DAY_COLOR = "#0EA5A4"
NIGHT_COLOR = "#6366F1"
POSITIVE = "#059669"
NEGATIVE = "#DC4C64"
TEXT = "#334155"
GRID = "#E8EDF4"
def format_chart(fig, height=320):

    fig.update_layout(
        height=height,
        margin=dict(l=15, r=20, t=20, b=20),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(
            family="Arial, sans-serif",
            size=13,
            color=TEXT
        ),
        hoverlabel=dict(
            bgcolor="white",
            font_size=13,
            font_color=TEXT
        ),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0
        )
    )

    fig.update_xaxes(
        showgrid=False,
        zeroline=False,
        automargin=True
    )

    fig.update_yaxes(
        gridcolor=GRID,
        zeroline=False,
        automargin=True
    )

    return fig
def weekly_demand_chart(metrics):

    weekly = metrics.groupby(
        ["launch_week", "hour_band"]
    )["total_orders"].sum().reset_index()

    fig = go.Figure()

    colors = {
        "Day": DAY_COLOR,
        "Night": NIGHT_COLOR
    }

    for band in ["Day", "Night"]:

        data = weekly[
            weekly["hour_band"] == band
        ].sort_values("launch_week")

        if data.empty:
            continue

        fig.add_trace(
            go.Scatter(
                x=data["launch_week"],
                y=data["total_orders"],
                name=band,
                mode="lines+markers",
                line=dict(
                    color=colors[band],
                    width=3
                ),
                marker=dict(size=7),
                hovertemplate=(
                    "Week %{x}<br>"
                    "Orders: %{y:,}"
                    "<extra>%{fullData.name}</extra>"
                )
            )
        )

    fig = format_chart(fig)

    fig.update_xaxes(
        title="Launch week",
        tickmode="linear",
        dtick=1
    )

    if weekly["hour_band"].nunique() == 1:

        minimum = weekly["total_orders"].min()
        maximum = weekly["total_orders"].max()

        padding = max(
            (maximum - minimum) * 0.25,
            maximum * 0.03,
            1
        )

        fig.update_yaxes(
            title="Delivered orders",
            tickformat=",",
            range=[
                max(0, minimum - padding),
                maximum + padding
            ]
        )

    else:

        fig.update_yaxes(
            title="Delivered orders",
            tickformat=",",
            rangemode="tozero"
        )

    fig.update_layout(
        hovermode="x unified"
    )

    return fig
def city_profitability_chart(city_summary):

    data = city_summary.sort_values(
        "cm_per_order"
    )

    colors = [
        POSITIVE if value >= 0 else NEGATIVE
        for value in data["cm_per_order"]
    ]

    labels = [
        f"₹{value:,.2f}" if value >= 0
        else f"-₹{abs(value):,.2f}"
        for value in data["cm_per_order"]
    ]

    fig = go.Figure()

    fig.add_trace(
        go.Bar(
            x=data["cm_per_order"],
            y=data["city"],
            orientation="h",
            marker_color=colors,
            text=labels,
            textposition="outside",
            cliponaxis=False,
            hovertemplate=(
                "%{y}<br>"
                "Contribution/order: ₹%{x:,.2f}"
                "<extra></extra>"
            )
        )
    )

    fig = format_chart(fig)

    maximum = max(data["cm_per_order"].abs().max(), 1)

    lower = min(data["cm_per_order"].min(), 0)
    upper = max(data["cm_per_order"].max(), 0)

    fig.update_xaxes(
        title="Contribution per order (₹)",
        range=[
            lower - maximum * 0.25,
            upper + maximum * 0.25
        ],
        zeroline=True,
        zerolinecolor="#94A3B8",
        zerolinewidth=1,
        showgrid=True,
        gridcolor=GRID
    )

    fig.update_yaxes(showgrid=False)

    return fig
def order_composition_chart(metrics):

    colors = [
        "#4F46E5",
        "#0EA5A4",
        "#F59E0B",
        "#8B5CF6",
        "#0284C7",
        "#EC4899",
        "#64748B"
    ]

    if metrics["hour_band"].nunique() > 1:

        composition = metrics.groupby(
            "hour_band"
        )["total_orders"].sum()

        title = "Day and night order share"

        chart_colors = [
            DAY_COLOR if label == "Day" else NIGHT_COLOR
            for label in composition.index
        ]

    elif metrics["city"].nunique() > 1:

        composition = metrics.groupby(
            "city"
        )["total_orders"].sum().sort_values(ascending=False)

        title = "Order distribution by city"

        chart_colors = colors

    elif metrics["store_id"].nunique() > 1:

        composition = metrics.groupby(
            "store_id"
        )["total_orders"].sum().sort_values(ascending=False)

        title = "Order distribution by store"

        chart_colors = colors

    else:

        total_orders = metrics["total_orders"].sum()

        on_time = metrics["on_time_orders"].sum()

        late = total_orders - on_time

        composition = {
            "On time": on_time,
            "Late": late
        }

        title = "Delivery performance split"

        chart_colors = [POSITIVE, NEGATIVE]

    if isinstance(composition, dict):

        labels = list(composition.keys())
        values = list(composition.values())

    else:

        labels = composition.index.tolist()
        values = composition.tolist()

    total_orders = sum(values)

    fig = go.Figure()

    fig.add_trace(
        go.Pie(
            labels=labels,
            values=values,
            hole=0.68,
            sort=False,
            textinfo="percent",
            textfont_size=13,
            marker=dict(
                colors=chart_colors,
                line=dict(
                    color="white",
                    width=3
                )
            ),
            hovertemplate=(
                "%{label}<br>"
                "Orders: %{value:,}<br>"
                "Share: %{percent}"
                "<extra></extra>"
            )
        )
    )

    fig.update_layout(
        annotations=[
            dict(
                text=f"<b>{total_orders:,}</b><br>Orders",
                x=0.5,
                y=0.5,
                font_size=19,
                showarrow=False
            )
        ]
    )

    return format_chart(fig), title
def delivery_performance_chart(metrics):

    performance = metrics.groupby(
        ["city", "hour_band"]
    ).agg(
        orders=("total_orders", "sum"),
        on_time=("on_time_orders", "sum")
    ).reset_index()

    performance["on_time_pct"] = (
        performance["on_time"]
        / performance["orders"]
        * 100
    )

    colors = {
        "Day": DAY_COLOR,
        "Night": NIGHT_COLOR
    }

    fig = go.Figure()

    for band in ["Day", "Night"]:

        data = performance[
            performance["hour_band"] == band
        ]

        if data.empty:
            continue

        fig.add_trace(
            go.Bar(
                x=data["city"],
                y=data["on_time_pct"],
                name=band,
                marker_color=colors[band],
                text=data["on_time_pct"].round(1),
                texttemplate="%{text}%",
                textposition="outside",
                hovertemplate=(
                    "%{x}<br>"
                    "On-time delivery: %{y:.2f}%"
                    "<extra>%{fullData.name}</extra>"
                )
            )
        )

    fig = format_chart(fig)

    fig.update_layout(
        barmode="group",
        bargap=0.3
    )

    fig.update_yaxes(
        title="On-time delivery (%)",
        range=[0, 110],
        ticksuffix="%"
    )

    return fig
def summarize_performance(
    metrics,
    calendar,
    dimensions,
    include_unallocated_cost
):

    summary = metrics.groupby(
        dimensions
    ).agg(
        orders=("total_orders", "sum"),
        gmv=("total_gmv", "sum"),
        contribution_margin=("contribution_margin", "sum"),
        on_time_orders=("on_time_orders", "sum"),
        refunds=("total_refunds", "sum")
    ).reset_index()

    if include_unallocated_cost:

        costs = calendar.groupby(
            dimensions
        )["unallocated_store_cost"].sum().reset_index()

        summary = summary.merge(
            costs,
            on=dimensions,
            how="outer",
            validate="one_to_one"
        )

        numeric_columns = [
            "orders",
            "gmv",
            "contribution_margin",
            "on_time_orders",
            "refunds",
            "unallocated_store_cost"
        ]

        summary[numeric_columns] = (
            summary[numeric_columns].fillna(0)
        )

        summary["contribution_margin"] = (
            summary["contribution_margin"]
            - summary["unallocated_store_cost"]
        )

    valid_orders = summary["orders"].replace(0, np.nan)

    summary["aov"] = (
        summary["gmv"] / valid_orders
    )

    summary["cm_per_order"] = (
        summary["contribution_margin"] / valid_orders
    )

    summary["on_time_pct"] = (
        summary["on_time_orders"] / valid_orders * 100
    )

    summary["refund_rate_pct"] = (
        summary["refunds"]
        / summary["gmv"].replace(0, np.nan)
        * 100
    )

    return summary


def filter_calendar(calendar, cities, weeks, stores):

    return calendar[
        calendar["city"].isin(cities)
        & calendar["launch_week"].isin(weeks)
        & calendar["store_id"].isin(stores)
    ].copy()

def contribution_waterfall(financials):

    labels = [
        "Goods<br>margin",
        "Delivery<br>fee",
        "Net<br>revenue",
        "Rider<br>cost",
        "Packaging",
        "Variable<br>contribution",
        "Store<br>cost",
        "Final<br>contribution"
    ]

    values = [
        financials["goods_margin"],
        financials["delivery_fee"],
        0,
        -financials["rider_cost"],
        -financials["packaging_cost"],
        0,
        -financials["store_cost"],
        0
    ]

    measures = [
        "relative",
        "relative",
        "total",
        "relative",
        "relative",
        "total",
        "relative",
        "total"
    ]

    display_values = [
        financials["goods_margin"],
        financials["delivery_fee"],
        financials["net_revenue"],
        -financials["rider_cost"],
        -financials["packaging_cost"],
        financials["variable_margin"],
        -financials["store_cost"],
        financials["contribution_margin"]
    ]

    text_labels = [
        f"₹{value:.2f}" if value >= 0
        else f"-₹{abs(value):.2f}"
        for value in display_values
    ]

    fig = go.Figure()

    fig.add_trace(
        go.Waterfall(
            x=labels,
            y=values,
            measure=measures,
            text=text_labels,
            textposition="outside",
            cliponaxis=False,
            connector=dict(
                line=dict(
                    color="#CBD5E1",
                    width=1.5
                )
            ),
            increasing=dict(
                marker=dict(color=POSITIVE)
            ),
            decreasing=dict(
                marker=dict(color=NEGATIVE)
            ),
            totals=dict(
                marker=dict(color=PRIMARY)
            ),
            hovertemplate=(
                "%{x}<br>"
                "%{text}"
                "<extra></extra>"
            )
        )
    )

    fig = format_chart(fig, height=420)

    fig.update_layout(
        showlegend=False,
        waterfallgap=0.32
    )

    fig.update_yaxes(
        title="INR per delivered order",
        zeroline=True,
        zerolinecolor="#64748B",
        zerolinewidth=1
    )

    return fig

def break_even_chart(summary):

    fig = go.Figure()

    fig.add_trace(
        go.Bar(
            x=summary["city"],
            y=summary["actual_orders"],
            name="Actual night orders",
            marker_color=PRIMARY,
            text=summary["actual_orders"],
            texttemplate="%{text:,.0f}",
            textposition="outside",
            cliponaxis=False,
            hovertemplate=(
                "%{x}<br>"
                "Actual orders: %{y:,.0f}"
                "<extra></extra>"
            )
        )
    )

    fig.add_trace(
        go.Bar(
            x=summary["city"],
            y=summary["break_even_orders"],
            name="Break-even orders",
            marker_color="#F59E0B",
            text=summary["break_even_orders"],
            texttemplate="%{text:,.0f}",
            textposition="outside",
            cliponaxis=False,
            hovertemplate=(
                "%{x}<br>"
                "Break-even orders: %{y:,.0f}"
                "<extra></extra>"
            )
        )
    )

    fig = format_chart(fig, height=380)

    maximum = summary[
        ["actual_orders", "break_even_orders"]
    ].max().max()

    fig.update_layout(
        barmode="group",
        bargap=0.3,
        bargroupgap=0.08
    )

    fig.update_yaxes(
        title="Night orders",
        tickformat=",",
        range=[0, max(maximum * 1.18, 1)]
    )

    return fig

def experiment_comparison_chart(control, treatment, unit):

    values = [control, treatment]

    labels = ["Control", "Free delivery"]

    if unit == "%":

        text_labels = [
            f"{value:.2f}%" for value in values
        ]

    elif unit == "₹":

        text_labels = [
            f"₹{value:.2f}" if value >= 0
            else f"-₹{abs(value):.2f}"
            for value in values
        ]

    else:

        text_labels = [
            f"{value:.4f}" for value in values
        ]

    fig = go.Figure()

    fig.add_trace(
        go.Bar(
            x=labels,
            y=values,
            marker_color=[DAY_COLOR, PRIMARY],
            text=text_labels,
            textposition="outside",
            cliponaxis=False,
            width=0.48,
            hovertemplate=(
                "%{x}<br>"
                "%{text}"
                "<extra></extra>"
            )
        )
    )

    fig = format_chart(fig, height=330)

    maximum = max(abs(control), abs(treatment), 0.01)

    lower = min(0, control, treatment)
    upper = max(0, control, treatment)

    fig.update_yaxes(
        range=[
            lower - maximum * 0.12,
            upper + maximum * 0.18
        ],
        zeroline=True,
        zerolinecolor="#94A3B8"
    )

    fig.update_layout(showlegend=False)

    return fig

def novelty_effect_chart(weekly):

    data = weekly.sort_values("launch_week")

    fig = go.Figure()

    fig.add_trace(
        go.Scatter(
            x=data["launch_week"],
            y=data["relative_lift_pct"],
            mode="lines+markers+text",
            name="Frequency lift",
            line=dict(
                color=PRIMARY,
                width=3
            ),
            marker=dict(
                size=9,
                color=PRIMARY
            ),
            text=[
                f"{value:.2f}%"
                for value in data["relative_lift_pct"]
            ],
            textposition="top center",
            fill="tozeroy",
            fillcolor="rgba(79,70,229,0.08)",
            hovertemplate=(
                "Week %{x}<br>"
                "Frequency lift: %{y:.2f}%"
                "<extra></extra>"
            )
        )
    )

    fig.add_vline(
        x=4.5,
        line_width=1.5,
        line_dash="dash",
        line_color="#94A3B8"
    )

    fig.add_hline(
        y=0,
        line_width=1,
        line_color="#64748B"
    )

    fig = format_chart(fig, height=380)

    fig.update_xaxes(
        title="Launch week",
        tickmode="linear",
        dtick=1,
        range=[0.6, 8.4]
    )

    minimum = min(data["relative_lift_pct"].min(), 0)
    maximum = max(data["relative_lift_pct"].max(), 0)

    fig.update_yaxes(
        title="Relative frequency lift",
        ticksuffix="%",
        range=[minimum - 4, maximum + 7]
    )

    fig.update_layout(showlegend=False)

    return fig

def fee_recovery_chart(recovery_pct):

    unrecovered = 100 - recovery_pct

    fig = go.Figure()

    fig.add_trace(
        go.Pie(
            labels=[
                "Recovered contribution",
                "Unrecovered fee revenue"
            ],
            values=[
                recovery_pct,
                unrecovered
            ],
            hole=0.70,
            sort=False,
            textinfo="percent",
            marker=dict(
                colors=[POSITIVE, NEGATIVE],
                line=dict(
                    color="white",
                    width=3
                )
            ),
            hovertemplate=(
                "%{label}<br>"
                "%{percent}"
                "<extra></extra>"
            )
        )
    )

    fig.update_layout(
        annotations=[
            dict(
                text=(
                    f"<b>{recovery_pct:.2f}%</b>"
                    "<br>Recovered"
                ),
                x=0.5,
                y=0.5,
                font_size=19,
                showarrow=False
            )
        ]
    )

    return format_chart(fig, height=350)

def customer_behavior_chart(summary, metric):

    if metric == "Daytime orders":

        pre_column = "pre_orders_per_user"
        post_column = "post_orders_per_user"
        axis_title = "Daytime orders per customer"
        text_format = "%{y:.3f}"

    elif metric == "Daytime GMV":

        pre_column = "pre_gmv_per_user"
        post_column = "post_gmv_per_user"
        axis_title = "Daytime GMV per customer (₹)"
        text_format = "₹%{y:,.2f}"

    elif metric == "Active customer rate":

        pre_column = "pre_active_pct"
        post_column = "post_active_pct"
        axis_title = "Active customers (%)"
        text_format = "%{y:.2f}%"

    else:

        raise ValueError("Unknown customer behaviour metric")

    fig = go.Figure()

    fig.add_trace(
        go.Bar(
            x=summary["customer_segment"],
            y=summary[pre_column],
            name="Before launch",
            marker_color=DAY_COLOR,
            texttemplate=text_format,
            textposition="outside",
            cliponaxis=False,
            hovertemplate=(
                "%{x}<br>"
                + text_format
                + "<extra>Before launch</extra>"
            )
        )
    )

    fig.add_trace(
        go.Bar(
            x=summary["customer_segment"],
            y=summary[post_column],
            name="After launch",
            marker_color=PRIMARY,
            texttemplate=text_format,
            textposition="outside",
            cliponaxis=False,
            hovertemplate=(
                "%{x}<br>"
                + text_format
                + "<extra>After launch</extra>"
            )
        )
    )

    fig = format_chart(fig, height=370)

    maximum = max(
        summary[pre_column].max(),
        summary[post_column].max()
    )

    fig.update_layout(
        barmode="group",
        bargap=0.40,
        bargroupgap=0.08
    )

    fig.update_yaxes(
        title=axis_title,
        range=[0, max(maximum * 1.20, 1)]
    )

    return fig

def repeat_behavior_chart(behavior):

    data = behavior.copy()

    data["group_label"] = data["experiment_group"].map({
        "control": "Control",
        "free_delivery": "Free delivery"
    })

    colors = {
        "control": DAY_COLOR,
        "free_delivery": PRIMARY
    }

    fig = go.Figure()

    fig.add_trace(
        go.Bar(
            x=data["group_label"],
            y=data["repeat_rate_pct"],
            marker_color=[
                colors[group]
                for group in data["experiment_group"]
            ],
            texttemplate="%{y:.2f}%",
            textposition="outside",
            cliponaxis=False,
            width=0.48,
            hovertemplate=(
                "%{x}<br>"
                "Repeat rate: %{y:.2f}%"
                "<extra></extra>"
            )
        )
    )

    fig = format_chart(fig, height=330)

    fig.update_yaxes(
        title="Repeat rate among night buyers",
        ticksuffix="%",
        range=[0, 105]
    )

    fig.update_layout(showlegend=False)

    return fig

def demand_forecast_chart(historical, forecast):

    history = historical.groupby(
        "order_date"
    )["night_orders"].sum().reset_index()

    predictions = forecast.groupby(
        "forecast_date"
    )["predicted_orders"].sum().reset_index()

    history = history.sort_values("order_date")

    predictions = predictions.sort_values("forecast_date")

    fig = go.Figure()

    fig.add_trace(
        go.Scatter(
            x=history["order_date"],
            y=history["night_orders"],
            name="Historical demand",
            mode="lines+markers",
            line=dict(
                color=PRIMARY,
                width=2.5
            ),
            marker=dict(size=4),
            hovertemplate=(
                "%{x|%d %b %Y}<br>"
                "Actual orders: %{y:,.0f}"
                "<extra></extra>"
            )
        )
    )

    fig.add_trace(
        go.Scatter(
            x=history["order_date"],
            y=history["night_orders"].rolling(7).mean(),
            name="7-day historical average",
            mode="lines",
            line=dict(
                color=DAY_COLOR,
                width=3
            ),
            hovertemplate=(
                "%{x|%d %b %Y}<br>"
                "Average orders: %{y:,.1f}"
                "<extra></extra>"
            )
        )
    )

    fig.add_trace(
        go.Scatter(
            x=predictions["forecast_date"],
            y=predictions["predicted_orders"],
            name="Forecast demand",
            mode="lines",
            line=dict(
                color="#F59E0B",
                width=3,
                dash="dash"
            ),
            hovertemplate=(
                "%{x|%d %b %Y}<br>"
                "Forecast orders: %{y:,.1f}"
                "<extra></extra>"
            )
        )
    )

    fig.add_vrect(
        x0=predictions["forecast_date"].min(),
        x1=predictions["forecast_date"].max(),
        fillcolor="#F59E0B",
        opacity=0.06,
        line_width=0,
        layer="below"
    )

    fig = format_chart(fig, height=420)

    fig.update_xaxes(
        title="Order date",
        tickformat="%d %b"
    )

    fig.update_yaxes(
        title="Night orders",
        tickformat=","
    )

    fig.update_layout(
        hovermode="x unified"
    )

    return fig

def model_accuracy_chart(accuracy):

    fig = go.Figure()

    colors = {
        7: DAY_COLOR,
        28: PRIMARY
    }

    for horizon in [7, 28]:

        data = accuracy[
            accuracy["horizon_days"] == horizon
        ].sort_values("model")

        fig.add_trace(
            go.Bar(
                x=data["model"],
                y=data["wape_pct"],
                name=f"{horizon}-day horizon",
                marker_color=colors[horizon],
                texttemplate="%{y:.2f}%",
                textposition="outside",
                cliponaxis=False,
                hovertemplate=(
                    "%{x}<br>"
                    "WAPE: %{y:.2f}%"
                    "<extra>%{fullData.name}</extra>"
                )
            )
        )

    fig = format_chart(fig, height=360)

    fig.update_layout(
        barmode="group",
        bargap=0.32
    )

    fig.update_yaxes(
        title="Weighted absolute percentage error",
        ticksuffix="%",
        range=[0, accuracy["wape_pct"].max() * 1.25]
    )

    return fig

def scenario_profitability_chart(scenarios):

    data = scenarios.sort_values(
        "demand_change_pct"
    ).copy()

    colors = [
        POSITIVE if value >= 0 else NEGATIVE
        for value in data["contribution_margin"]
    ]

    labels = [
        f"{value:+.0f}%"
        for value in data["demand_change_pct"]
    ]

    fig = go.Figure()

    fig.add_trace(
        go.Bar(
            x=labels,
            y=data["contribution_margin"],
            marker_color=colors,
            text=[
                f"₹{value / 100000:.2f} L"
                if value >= 0
                else f"-₹{abs(value) / 100000:.2f} L"
                for value in data["contribution_margin"]
            ],
            textposition="outside",
            cliponaxis=False,
            hovertemplate=(
                "Demand change: %{x}<br>"
                "Contribution: ₹%{y:,.2f}"
                "<extra></extra>"
            )
        )
    )

    fig = format_chart(fig, height=380)

    maximum = max(
        data["contribution_margin"].abs().max(),
        1
    )

    fig.update_yaxes(
        title="Forecast contribution (₹)",
        zeroline=True,
        zerolinecolor="#64748B",
        range=[
            min(data["contribution_margin"].min(), 0)
            - maximum * 0.15,
            max(data["contribution_margin"].max(), 0)
            + maximum * 0.15
        ]
    )

    fig.update_xaxes(
        title="Demand change from base forecast"
    )

    return fig