from pathlib import Path

import numpy as np
import pandas as pd


base_dir = Path(__file__).resolve().parent.parent

processed_dir = base_dir / "data" / "processed"
reports_dir = base_dir / "reports"

forecast_days = 28


def load_night_orders():

    file_path = processed_dir / "order_economics.parquet"

    if not file_path.exists():
        raise FileNotFoundError(
            "Run unit_economics.py before forecasting"
        )

    columns = [
        "order_id",
        "order_date",
        "city",
        "store_id",
        "hour_band",
        "launch_week",
        "margin_before_store"
    ]

    orders = pd.read_parquet(
        file_path,
        columns=columns
    )

    night_orders = orders[
        orders["hour_band"] == "Night"
    ].copy()

    night_orders["order_date"] = pd.to_datetime(
        night_orders["order_date"]
    ).dt.normalize()

    if night_orders.empty:
        raise ValueError("No historical night orders found")

    if night_orders["order_id"].duplicated().any():
        raise ValueError("Duplicate night orders found")

    if night_orders.isna().any().any():
        raise ValueError("Missing values in historical night orders")

    return night_orders


def create_daily_demand(night_orders):

    calendar = pd.read_parquet(
        processed_dir / "store_nights.parquet",
        columns=["store_id", "city", "order_date", "store_cost"]
    )

    calendar["order_date"] = pd.to_datetime(
        calendar["order_date"]
    ).dt.normalize()

    if calendar.duplicated(["store_id", "order_date"]).any():
        raise ValueError("Duplicate store-night records")

    if calendar.isna().any().any():
        raise ValueError("Missing store calendar values")

    if (calendar["store_cost"] <= 0).any():
        raise ValueError("Invalid store operating cost")

    # Preserve operating dates even when demand is zero
    operating_dates = calendar.groupby(
        ["order_date", "city"]
    ).agg(
        operating_stores=("store_id", "nunique"),
        store_cost=("store_cost", "sum")
    ).reset_index()

    daily_orders = night_orders.groupby(
        ["order_date", "city"]
    ).agg(
        night_orders=("order_id", "size"),
        variable_margin=("margin_before_store", "sum")
    ).reset_index()

    daily_demand = operating_dates.merge(
        daily_orders,
        on=["order_date", "city"],
        how="left",
        validate="one_to_one"
    )

    daily_demand["night_orders"] = (
        daily_demand["night_orders"].fillna(0).astype(int)
    )

    daily_demand["variable_margin"] = (
        daily_demand["variable_margin"].fillna(0)
    )

    # Store expenses apply even on zero-demand nights
    daily_demand["contribution_margin"] = (
        daily_demand["variable_margin"]
        - daily_demand["store_cost"]
    )

    daily_demand = daily_demand.sort_values(
        ["city", "order_date"]
    ).reset_index(drop=True)

    daily_demand["day_name"] = (
        daily_demand["order_date"].dt.day_name()
    )

    daily_demand["day_of_week"] = (
        daily_demand["order_date"].dt.day_of_week
    )

    daily_demand["is_weekend"] = (
        daily_demand["day_of_week"] >= 5
    )

    return daily_demand


def validate_daily_demand(daily_demand, night_orders):

    print("\nHistorical demand validation")

    if daily_demand.duplicated(["city", "order_date"]).any():
        raise ValueError("Duplicate city-day records")

    if daily_demand.isna().any().any():
        raise ValueError("Missing values in daily demand")

    if (daily_demand["night_orders"] < 0).any():
        raise ValueError("Negative demand detected")

    if (daily_demand["operating_stores"] <= 0).any():
        raise ValueError("Invalid operating store count")

    expected_dates = pd.date_range(
        start="2026-09-28",
        end="2026-11-22",
        freq="D"
    )

    # Each city must contain all 56 historical dates
    for city, data in daily_demand.groupby("city"):

        actual_dates = pd.DatetimeIndex(
            data["order_date"].sort_values()
        )

        if not actual_dates.equals(expected_dates):
            raise ValueError(f"Incomplete dates for {city}")

    if daily_demand["night_orders"].sum() != len(night_orders):
        raise ValueError("Historical order count mismatch")

    if not np.isclose(
        daily_demand["variable_margin"].sum(),
        night_orders["margin_before_store"].sum(),
        rtol=0,
        atol=0.01
    ):
        raise ValueError("Variable margin mismatch")

    # Reconcile city-level demand with individual orders
    original_orders = night_orders.groupby("city").size()

    aggregated_orders = daily_demand.groupby(
        "city"
    )["night_orders"].sum()

    original_orders = original_orders.reindex(
        aggregated_orders.index,
        fill_value=0
    )

    if not original_orders.equals(aggregated_orders):
        raise ValueError("City-level order reconciliation failed")

    print("Total calendar days:", len(expected_dates))
    print("Total city-day records:", len(daily_demand))

    print(
        "Total store-nights:",
        daily_demand["operating_stores"].sum()
    )

    print(
        "Total historical demand:",
        daily_demand["night_orders"].sum()
    )

    print(
        "Zero-demand city-days:",
        (daily_demand["night_orders"] == 0).sum()
    )

    print(
        "Total variable margin:",
        round(daily_demand["variable_margin"].sum(), 2)
    )

    print(
        "Total store cost:",
        round(daily_demand["store_cost"].sum(), 2)
    )

    print(
        "Total contribution margin:",
        round(daily_demand["contribution_margin"].sum(), 2)
    )

    print("Historical demand validation passed")


def summarize_historical_demand(daily_demand):

    city_summary = daily_demand.groupby("city").agg(
        historical_days=("order_date", "nunique"),
        total_orders=("night_orders", "sum"),
        average_daily_orders=("night_orders", "mean"),
        minimum_daily_orders=("night_orders", "min"),
        maximum_daily_orders=("night_orders", "max"),
        demand_std=("night_orders", "std")
    )

    print("\nCity-wise demand summary")
    print(city_summary.round(2).to_string())

    network_demand = daily_demand.groupby(
        "order_date"
    )["night_orders"].sum()

    print("\nNetwork daily demand summary")
    print(network_demand.describe().round(2).to_string())

    return city_summary


def analyze_weekday_demand(daily_demand):

    network = daily_demand.groupby(
        "order_date"
    )["night_orders"].sum().reset_index()

    network["day_of_week"] = (
        network["order_date"].dt.day_of_week
    )

    network["day_name"] = (
        network["order_date"].dt.day_name()
    )

    weekday_summary = network.groupby(
        ["day_of_week", "day_name"]
    ).agg(
        observations=("night_orders", "size"),
        average_orders=("night_orders", "mean"),
        minimum_orders=("night_orders", "min"),
        maximum_orders=("night_orders", "max"),
        demand_std=("night_orders", "std")
    ).reset_index()

    overall_average = network["night_orders"].mean()

    if overall_average == 0:
        raise ValueError("Cannot calculate seasonality with zero demand")

    weekday_summary["seasonality_index"] = (
        weekday_summary["average_orders"]
        / overall_average
    )

    weekday_summary["difference_pct"] = (
        weekday_summary["seasonality_index"] - 1
    ) * 100

    print("\nWeekday demand analysis")

    print(
        weekday_summary.round(3).to_string(index=False)
    )

    return weekday_summary


def analyze_weekly_trend(daily_demand):

    data = daily_demand.copy()

    start_date = data["order_date"].min()

    data["launch_week"] = (
        (data["order_date"] - start_date).dt.days // 7
    ) + 1

    weekly = data.groupby("launch_week").agg(
        total_orders=("night_orders", "sum"),
        operating_days=("order_date", "nunique"),
        variable_margin=("variable_margin", "sum"),
        store_cost=("store_cost", "sum"),
        contribution_margin=("contribution_margin", "sum")
    ).reset_index()

    if not weekly["operating_days"].eq(7).all():
        raise ValueError("Incomplete historical week")

    weekly["average_daily_orders"] = (
        weekly["total_orders"] / weekly["operating_days"]
    )

    weekly["weekly_growth_pct"] = (
        weekly["total_orders"].pct_change() * 100
    )

    weekly["margin_per_order"] = (
        weekly["contribution_margin"]
        / weekly["total_orders"].replace(0, np.nan)
    )

    first_half = weekly.iloc[:4]["average_daily_orders"].mean()

    second_half = weekly.iloc[4:]["average_daily_orders"].mean()

    if first_half == 0:
        raise ValueError("Invalid initial demand")

    demand_change = (
        (second_half - first_half) / first_half
    ) * 100

    print("\nWeekly demand trend")

    print(weekly.round(3).to_string(index=False))

    print(
        "\nFirst four weeks average daily demand:",
        round(first_half, 2)
    )

    print(
        "Last four weeks average daily demand:",
        round(second_half, 2)
    )

    print(
        "Change in average daily demand:",
        round(demand_change, 2),
        "%"
    )

    return weekly

def seasonal_naive(history, future_dates):

    if len(history) < 7:
        raise ValueError("At least seven days of history required")

    last_week = history.tail(7)

    weekday_orders = last_week.set_index(
        "day_of_week"
    )["night_orders"]

    if weekday_orders.index.nunique() != 7:
        raise ValueError("Incomplete historical week")

    predictions = [
        weekday_orders.loc[date.weekday()]
        for date in future_dates
    ]

    return np.array(predictions, dtype=float)


def moving_average(history, future_dates):

    if len(history) < 14:
        raise ValueError("At least fourteen days of history required")

    recent_average = history["night_orders"].tail(14).mean()

    predictions = np.full(
        len(future_dates),
        recent_average
    )

    return predictions


def weekday_average(history, future_dates):

    if len(history) < 28:
        raise ValueError("At least twenty-eight days of history required")

    recent_history = history.tail(28)

    weekday_orders = recent_history.groupby(
        "day_of_week"
    )["night_orders"].mean()

    if len(weekday_orders) != 7:
        raise ValueError("Incomplete weekday coverage")

    predictions = [
        weekday_orders.loc[date.weekday()]
        for date in future_dates
    ]

    return np.array(predictions, dtype=float)

def calculate_forecast_metrics(actual, predicted):

    actual = np.asarray(actual, dtype=float)
    predicted = np.asarray(predicted, dtype=float)

    if actual.shape != predicted.shape:
        raise ValueError("Actual and predicted values do not match")

    if actual.size == 0:
        raise ValueError("Empty forecast evaluation data")

    if not np.isfinite(actual).all():
        raise ValueError("Invalid actual demand")

    if not np.isfinite(predicted).all():
        raise ValueError("Invalid predicted demand")

    if (actual < 0).any() or (predicted < 0).any():
        raise ValueError("Demand cannot be negative")

    errors = actual - predicted

    mae = np.mean(np.abs(errors))

    rmse = np.sqrt(np.mean(errors ** 2))

    total_demand = actual.sum()

    if total_demand > 0:
        wape = (
            np.abs(errors).sum() / total_demand
        ) * 100
    else:
        wape = np.nan

    bias = np.mean(predicted - actual)

    return {
        "mae": mae,
        "rmse": rmse,
        "wape_pct": wape,
        "bias": bias
    }

def backtest_models(daily_demand, horizon=7):

    models = {
        "Seasonal naive": seasonal_naive,
        "Moving average 14 days": moving_average,
        "Weekday average": weekday_average
    }

    results = []

    if horizon not in [7, 28]:
        raise ValueError("Forecast horizon must be 7 or 28 days")

    for city, data in daily_demand.groupby("city"):

        data = data.sort_values(
            "order_date"
        ).reset_index(drop=True)

        minimum_history = 28

        if len(data) < minimum_history + horizon:
            raise ValueError(
                f"Insufficient historical data for {city}"
            )

        for split in range(
            minimum_history,
            len(data) - horizon + 1,
            7
        ):

            train = data.iloc[:split].copy()

            test = data.iloc[
                split:split + horizon
            ].copy()

            if train["order_date"].max() >= test["order_date"].min():
                raise ValueError("Training and testing dates overlap")

            future_dates = test["order_date"].tolist()

            actual = test["night_orders"].to_numpy()

            for model_name, model in models.items():

                predicted = model(train, future_dates)

                if len(predicted) != len(actual):
                    raise ValueError("Incorrect prediction count")

                for date, observed, forecast in zip(
                    future_dates,
                    actual,
                    predicted,
                    strict=True
                ):

                    results.append({
                        "city": city,
                        "model": model_name,
                        "horizon": horizon,
                        "training_end": train["order_date"].max(),
                        "forecast_date": date,
                        "actual_orders": observed,
                        "predicted_orders": forecast,
                        "error": observed - forecast
                    })

    return pd.DataFrame(results)

def evaluate_models(backtest_results):

    results = []

    for model_name, data in backtest_results.groupby("model"):

        metrics = calculate_forecast_metrics(
            data["actual_orders"],
            data["predicted_orders"]
        )

        results.append({
            "model": model_name,
            "observations": len(data),
            "mae": metrics["mae"],
            "rmse": metrics["rmse"],
            "wape_pct": metrics["wape_pct"],
            "bias": metrics["bias"]
        })

    summary = pd.DataFrame(results)

    summary = summary.sort_values(
        ["wape_pct", "rmse"]
    ).reset_index(drop=True)

    return summary


def select_best_model(monthly_accuracy):

    if monthly_accuracy.empty:
        raise ValueError("No model evaluation results available")

    metrics = ["wape_pct", "rmse"]

    if not np.isfinite(monthly_accuracy[metrics].to_numpy()).all():
        raise ValueError("Invalid model accuracy metrics")

    ranked_models = monthly_accuracy.sort_values(
        ["wape_pct", "rmse"]
    )

    best_model = ranked_models.iloc[0]

    print("\nSelected forecasting model")

    print("Model:", best_model["model"])
    print("MAE:", round(best_model["mae"], 4))
    print("RMSE:", round(best_model["rmse"], 4))
    print("WAPE:", round(best_model["wape_pct"], 4), "%")
    print("Bias:", round(best_model["bias"], 4))

    return best_model["model"]

def generate_forecast(daily_demand, selected_model):

    models = {
        "Seasonal naive": seasonal_naive,
        "Moving average 14 days": moving_average,
        "Weekday average": weekday_average
    }

    if selected_model not in models:
        raise ValueError("Unknown forecasting model")

    model = models[selected_model]

    last_date = daily_demand["order_date"].max()

    future_dates = pd.date_range(
        start=last_date + pd.Timedelta(days=1),
        periods=forecast_days,
        freq="D"
    )

    forecasts = []

    for city, history in daily_demand.groupby("city"):

        history = history.sort_values(
            "order_date"
        ).reset_index(drop=True)

        predictions = model(history, future_dates)

        if len(predictions) != forecast_days:
            raise ValueError(f"Incorrect forecast length for {city}")

        if not np.isfinite(predictions).all():
            raise ValueError(f"Invalid predictions for {city}")

        if (predictions < 0).any():
            raise ValueError(f"Negative demand forecast for {city}")

        city_forecast = pd.DataFrame({
            "forecast_date": future_dates,
            "city": city,
            "predicted_orders": predictions,
            "model": selected_model
        })

        forecasts.append(city_forecast)

    forecast = pd.concat(
        forecasts,
        ignore_index=True
    )

    forecast["forecast_week"] = (
        (forecast["forecast_date"] - future_dates[0]).dt.days // 7
    ) + 1

    forecast["day_name"] = (
        forecast["forecast_date"].dt.day_name()
    )

    return forecast

def calculate_forecast_profitability(forecast, daily_demand):

    financial_inputs = []

    for city, history in daily_demand.groupby("city"):

        history = history.sort_values("order_date")

        recent = history.tail(14)

        if len(recent) != 14:
            raise ValueError(f"Insufficient recent history for {city}")

        total_orders = recent["night_orders"].sum()

        if total_orders <= 0:
            raise ValueError(f"No recent demand for {city}")

        variable_margin_per_order = (
            recent["variable_margin"].sum() / total_orders
        )

        # Assume the most recent operating capacity continues
        latest_day = history.iloc[-1]

        financial_inputs.append({
            "city": city,
            "variable_margin_per_order": variable_margin_per_order,
            "operating_stores": latest_day["operating_stores"],
            "daily_store_cost": latest_day["store_cost"]
        })

    financial_inputs = pd.DataFrame(financial_inputs)

    forecast = forecast.merge(
        financial_inputs,
        on="city",
        how="left",
        validate="many_to_one"
    )

    required_columns = [
        "variable_margin_per_order",
        "operating_stores",
        "daily_store_cost"
    ]

    if forecast[required_columns].isna().any().any():
        raise ValueError("Missing forecast financial inputs")

    forecast["predicted_variable_margin"] = (
        forecast["predicted_orders"]
        * forecast["variable_margin_per_order"]
    )

    forecast["predicted_contribution_margin"] = (
        forecast["predicted_variable_margin"]
        - forecast["daily_store_cost"]
    )

    forecast["predicted_cm_per_order"] = (
        forecast["predicted_contribution_margin"]
        / forecast["predicted_orders"].replace(0, np.nan)
    )

    return forecast

def summarize_city_forecast(forecast):

    summary = forecast.groupby("city").agg(
        forecast_days=("forecast_date", "nunique"),
        predicted_orders=("predicted_orders", "sum"),
        predicted_variable_margin=("predicted_variable_margin", "sum"),
        total_store_cost=("daily_store_cost", "sum"),
        predicted_contribution_margin=(
            "predicted_contribution_margin", "sum"
        ),
        variable_margin_per_order=(
            "variable_margin_per_order", "first"
        )
    ).reset_index()

    summary["predicted_cm_per_order"] = (
        summary["predicted_contribution_margin"]
        / summary["predicted_orders"].replace(0, np.nan)
    )

    positive_margin = summary["variable_margin_per_order"] > 0

    summary["break_even_orders"] = np.nan

    summary.loc[positive_margin, "break_even_orders"] = np.ceil(
        summary.loc[positive_margin, "total_store_cost"]
        / summary.loc[positive_margin, "variable_margin_per_order"]
    )

    summary["additional_orders_required"] = (
        summary["break_even_orders"]
        - summary["predicted_orders"]
    ).clip(lower=0)

    summary["required_growth_pct"] = (
        summary["additional_orders_required"]
        / summary["predicted_orders"].replace(0, np.nan)
        * 100
    )

    return summary

def summarize_weekly_forecast(forecast):

    weekly = forecast.groupby("forecast_week").agg(
        start_date=("forecast_date", "min"),
        end_date=("forecast_date", "max"),
        predicted_orders=("predicted_orders", "sum"),
        predicted_variable_margin=("predicted_variable_margin", "sum"),
        total_store_cost=("daily_store_cost", "sum"),
        predicted_contribution_margin=(
            "predicted_contribution_margin", "sum"
        )
    ).reset_index()

    weekly["predicted_cm_per_order"] = (
        weekly["predicted_contribution_margin"]
        / weekly["predicted_orders"].replace(0, np.nan)
    )

    return weekly

def validate_forecast(
    forecast,
    daily_demand,
    city_forecast,
    weekly_forecast
):

    print("\nForecast validation")

    total_cities = daily_demand["city"].nunique()

    expected_rows = total_cities * forecast_days

    if len(forecast) != expected_rows:
        raise ValueError("Incorrect forecast population")

    if forecast.duplicated(["city", "forecast_date"]).any():
        raise ValueError("Duplicate forecast records")

    last_observed_date = daily_demand["order_date"].max()

    expected_dates = pd.date_range(
        start=last_observed_date + pd.Timedelta(days=1),
        periods=forecast_days,
        freq="D"
    )

    for city, data in forecast.groupby("city"):

        actual_dates = pd.DatetimeIndex(
            data["forecast_date"].sort_values()
        )

        if not actual_dates.equals(expected_dates):
            raise ValueError(f"Incorrect forecast dates for {city}")

    if set(forecast["city"]) != set(daily_demand["city"]):
        raise ValueError("Forecast city mismatch")

    if forecast["forecast_week"].nunique() != 4:
        raise ValueError("Incorrect forecast week count")

    if not np.isfinite(forecast["predicted_orders"]).all():
        raise ValueError("Invalid forecast demand")

    if (forecast["predicted_orders"] < 0).any():
        raise ValueError("Negative forecasts detected")

    columns = [
        "predicted_orders",
        "predicted_variable_margin",
        "predicted_contribution_margin"
    ]

    for column in columns:

        daily_total = forecast[column].sum()
        city_total = city_forecast[column].sum()
        weekly_total = weekly_forecast[column].sum()

        if not np.isclose(
            daily_total,
            city_total,
            rtol=0,
            atol=0.01
        ):
            raise ValueError(f"City reconciliation failed for {column}")

        if not np.isclose(
            daily_total,
            weekly_total,
            rtol=0,
            atol=0.01
        ):
            raise ValueError(f"Weekly reconciliation failed for {column}")

    total_orders = forecast["predicted_orders"].sum()

    total_margin = forecast[
        "predicted_contribution_margin"
    ].sum()

    total_store_cost = forecast["daily_store_cost"].sum()

    total_variable_margin = forecast[
        "predicted_variable_margin"
    ].sum()

    if not np.isclose(
        total_variable_margin - total_store_cost,
        total_margin,
        rtol=0,
        atol=0.01
    ):
        raise ValueError("Forecast financial reconciliation failed")

    print("Forecast start:", forecast["forecast_date"].min())
    print("Forecast end:", forecast["forecast_date"].max())
    print("Forecast city-day records:", len(forecast))
    print("Total forecast orders:", round(total_orders, 2))

    print(
        "Predicted variable margin:",
        round(total_variable_margin, 2)
    )

    print("Predicted store cost:", round(total_store_cost, 2))
    print("Predicted contribution margin:", round(total_margin, 2))

    if total_orders > 0:
        print(
            "Predicted margin per order:",
            round(total_margin / total_orders, 2)
        )

    print("Forecast validation passed")

def analyze_forecast_errors(backtest_results, selected_model):

    selected = backtest_results[
        backtest_results["model"] == selected_model
    ].copy()

    if selected.empty:
        raise ValueError("No backtesting results for selected model")

    # Aggregate city predictions before measuring network errors
    network = selected.groupby("forecast_date").agg(
        actual_orders=("actual_orders", "sum"),
        predicted_orders=("predicted_orders", "sum")
    ).reset_index()

    network["error"] = (
        network["actual_orders"] - network["predicted_orders"]
    )

    network["absolute_error"] = network["error"].abs()

    metrics = calculate_forecast_metrics(
        network["actual_orders"],
        network["predicted_orders"]
    )

    actual_total = network["actual_orders"].sum()
    predicted_total = network["predicted_orders"].sum()

    if actual_total <= 0:
        raise ValueError("Invalid historical demand total")

    total_error_pct = (
        (predicted_total - actual_total) / actual_total
    ) * 100

    print("\nNetwork forecast error analysis")

    print("Evaluation days:", len(network))
    print("Actual total orders:", actual_total)
    print("Predicted total orders:", round(predicted_total, 2))
    print("Total forecast error percentage:", round(total_error_pct, 2))
    print("Network MAE:", round(metrics["mae"], 4))
    print("Network RMSE:", round(metrics["rmse"], 4))
    print("Network WAPE:", round(metrics["wape_pct"], 4))
    print("Network bias:", round(metrics["bias"], 4))

    return network

def analyze_demand_scenarios(city_forecast):

    scenarios = {
        "Severe downside": -0.20,
        "Moderate downside": -0.10,
        "Base forecast": 0.00,
        "Moderate upside": 0.10,
        "Strong upside": 0.20,
        "High growth": 0.30,
        "Aggressive growth": 0.50
    }

    results = []

    for scenario, growth in scenarios.items():

        data = city_forecast.copy()

        data["scenario"] = scenario
        data["demand_change_pct"] = growth * 100

        data["scenario_orders"] = (
            data["predicted_orders"] * (1 + growth)
        )

        data["scenario_variable_margin"] = (
            data["scenario_orders"]
            * data["variable_margin_per_order"]
        )

        data["scenario_contribution_margin"] = (
            data["scenario_variable_margin"]
            - data["total_store_cost"]
        )

        data["scenario_cm_per_order"] = (
            data["scenario_contribution_margin"]
            / data["scenario_orders"].replace(0, np.nan)
        )

        data["profitable"] = (
            data["scenario_contribution_margin"] > 0
        )

        results.append(data)

    city_scenarios = pd.concat(
        results,
        ignore_index=True
    )

    network_scenarios = city_scenarios.groupby(
        ["scenario", "demand_change_pct"],
        sort=False
    ).agg(
        total_orders=("scenario_orders", "sum"),
        variable_margin=("scenario_variable_margin", "sum"),
        store_cost=("total_store_cost", "sum"),
        contribution_margin=("scenario_contribution_margin", "sum"),
        profitable_cities=("profitable", "sum")
    ).reset_index()

    network_scenarios["cm_per_order"] = (
        network_scenarios["contribution_margin"]
        / network_scenarios["total_orders"].replace(0, np.nan)
    )

    print("\nDemand sensitivity analysis")

    print(
        network_scenarios.round(2).to_string(index=False)
    )

    return city_scenarios, network_scenarios

def calculate_network_break_even(city_forecast):

    predicted_orders = city_forecast["predicted_orders"].sum()

    variable_margin = city_forecast[
        "predicted_variable_margin"
    ].sum()

    store_cost = city_forecast["total_store_cost"].sum()

    if predicted_orders <= 0:
        raise ValueError("Invalid forecast demand")

    margin_per_order = variable_margin / predicted_orders

    if margin_per_order <= 0:
        raise ValueError(
            "Break-even is impossible with non-positive variable margin"
        )

    break_even_orders = int(
        np.ceil(store_cost / margin_per_order)
    )

    additional_orders = max(
        0,
        break_even_orders - predicted_orders
    )

    growth_required = (
        additional_orders / predicted_orders
    ) * 100

    daily_break_even = break_even_orders / forecast_days

    results = {
        "predicted_orders": predicted_orders,
        "variable_margin_per_order": margin_per_order,
        "total_store_cost": store_cost,
        "break_even_orders": break_even_orders,
        "additional_orders_required": additional_orders,
        "required_growth_pct": growth_required,
        "daily_break_even_orders": daily_break_even
    }

    print("\nNetwork break-even analysis")

    print("Forecast orders:", round(predicted_orders, 2))

    print(
        "Variable margin per order:",
        round(margin_per_order, 2)
    )

    print("Break-even orders:", break_even_orders)

    print(
        "Additional orders required:",
        round(additional_orders, 2)
    )

    print(
        "Required demand growth:",
        round(growth_required, 2),
        "%"
    )

    print(
        "Daily break-even orders:",
        round(daily_break_even, 2)
    )

    return results

def validate_scenarios(
    city_forecast,
    city_scenarios,
    network_scenarios
):

    print("\nScenario validation")

    expected_rows = len(city_forecast) * len(network_scenarios)

    if len(city_scenarios) != expected_rows:
        raise ValueError("Incorrect scenario population")

    if city_scenarios.duplicated(["city", "scenario"]).any():
        raise ValueError("Duplicate city scenarios")

    base = network_scenarios[
        network_scenarios["demand_change_pct"] == 0
    ]

    if len(base) != 1:
        raise ValueError("Missing or duplicate base scenario")

    base = base.iloc[0]

    if not np.isclose(
        base["total_orders"],
        city_forecast["predicted_orders"].sum(),
        rtol=0,
        atol=0.01
    ):
        raise ValueError("Base scenario demand mismatch")

    if not np.isclose(
        base["contribution_margin"],
        city_forecast["predicted_contribution_margin"].sum(),
        rtol=0,
        atol=0.01
    ):
        raise ValueError("Base scenario margin mismatch")

    if not np.allclose(
        network_scenarios["store_cost"],
        base["store_cost"],
        rtol=0,
        atol=0.01
    ):
        raise ValueError("Fixed operating costs changed unexpectedly")

    ordered = network_scenarios.sort_values(
        "demand_change_pct"
    )

    if not ordered["total_orders"].is_monotonic_increasing:
        raise ValueError("Scenario demand ordering failed")

    if base["variable_margin"] > 0:

        if not ordered["contribution_margin"].is_monotonic_increasing:
            raise ValueError("Scenario profitability ordering failed")

    print("Base forecast reconciliation passed")
    print("Fixed operating cost validation passed")
    print("Scenario ordering validation passed")
    print("Scenario validation completed successfully")

def export_forecast_reports(reports):

    reports_dir.mkdir(parents=True, exist_ok=True)

    print("\nExporting forecast reports")

    for filename, data in reports.items():

        if data.empty:
            raise ValueError(f"Empty forecast report: {filename}")

        export_data = data.copy()

        # Store dates in a consistent format for the dashboard
        date_columns = export_data.select_dtypes(
            include=["datetime"]
        ).columns

        for column in date_columns:
            export_data[column] = (
                export_data[column].dt.strftime("%Y-%m-%d")
            )

        file_path = reports_dir / filename

        export_data.to_csv(file_path, index=False)

        exported = pd.read_csv(file_path)

        pd.testing.assert_frame_equal(
            export_data.reset_index(drop=True),
            exported,
            check_dtype=False,
            check_exact=False,
            rtol=1e-10,
            atol=1e-12
        )

        print(filename, "-", len(exported), "rows")

    print("All forecast reports exported successfully")


def main():

    night_orders = load_night_orders()

    print("Total night orders:", len(night_orders))

    print(
        "Historical start date:",
        night_orders["order_date"].min()
    )

    print(
        "Historical end date:",
        night_orders["order_date"].max()
    )

    print(
        "Total cities:",
        night_orders["city"].nunique()
    )

    daily_demand = create_daily_demand(night_orders)

    validate_daily_demand(
        daily_demand,
        night_orders
    )

    city_summary = summarize_historical_demand(
        daily_demand
    )

    weekday_summary = analyze_weekday_demand(
        daily_demand
    )

    weekly_trend = analyze_weekly_trend(
        daily_demand
    )

    # Evaluate one-week forecasts with expanding training windows
    weekly_backtest = backtest_models(
        daily_demand,
        horizon=7
    )

    weekly_accuracy = evaluate_models(
        weekly_backtest
    )

    print("\nSeven-day backtesting results")

    print(
        weekly_accuracy.round(4).to_string(index=False)
    )

    # Evaluate the full business forecast horizon
    monthly_backtest = backtest_models(
        daily_demand,
        horizon=forecast_days
    )

    monthly_accuracy = evaluate_models(
        monthly_backtest
    )

    print("\nTwenty-eight-day backtesting results")

    print(
        monthly_accuracy.round(4).to_string(index=False)
    )

    print("\nBacktesting validation")

    print(
        "Weekly backtest predictions:",
        len(weekly_backtest)
    )

    print(
        "Full-horizon backtest predictions:",
        len(monthly_backtest)
    )

    print(
        "Weekly training windows:",
        weekly_backtest["training_end"].nunique()
    )

    print(
        "Full-horizon training windows:",
        monthly_backtest["training_end"].nunique()
    )

    print("\nSample historical predictions")

    print(
        weekly_backtest.head(10).to_string(
            index=False,
            float_format=lambda x: f"{x:.2f}"
        )
    )
    selected_model = select_best_model(monthly_accuracy)

    forecast = generate_forecast(
        daily_demand,
        selected_model
    )

    forecast = calculate_forecast_profitability(
        forecast,
        daily_demand
    )

    city_forecast = summarize_city_forecast(forecast)

    weekly_forecast = summarize_weekly_forecast(forecast)

    print("\nCity-wise four-week forecast")

    city_columns = [
        "city",
        "predicted_orders",
        "total_store_cost",
        "predicted_contribution_margin",
        "predicted_cm_per_order",
        "break_even_orders",
        "additional_orders_required",
        "required_growth_pct"
    ]

    print(
        city_forecast[city_columns].round(2).to_string(index=False)
    )

    print("\nWeekly network forecast")

    print(
        weekly_forecast.to_string(
            index=False,
            float_format=lambda x: f"{x:.2f}"
        )
    )

    validate_forecast(
        forecast,
        daily_demand,
        city_forecast,
        weekly_forecast
    )
    forecast_errors = analyze_forecast_errors(
        monthly_backtest,
        selected_model
    )

    city_scenarios, network_scenarios = analyze_demand_scenarios(
        city_forecast
    )

    network_break_even = calculate_network_break_even(
        city_forecast
    )

    validate_scenarios(
        city_forecast,
        city_scenarios,
        network_scenarios
    )
    weekly_accuracy = weekly_accuracy.copy()
    monthly_accuracy = monthly_accuracy.copy()

    weekly_accuracy["horizon_days"] = 7
    monthly_accuracy["horizon_days"] = forecast_days

    model_accuracy = pd.concat(
        [weekly_accuracy, monthly_accuracy],
        ignore_index=True
    )

    model_accuracy["selected"] = (
        model_accuracy["model"] == selected_model
    )

    reports = {
        "forecast_daily.csv": forecast,
        "forecast_weekly.csv": weekly_forecast,
        "forecast_city.csv": city_forecast,
        "forecast_model_accuracy.csv": model_accuracy,
        "forecast_errors.csv": forecast_errors,
        "forecast_scenarios.csv": network_scenarios,
        "forecast_city_scenarios.csv": city_scenarios,
        "forecast_break_even.csv": pd.DataFrame(
            [network_break_even]
        ),
        "historical_demand.csv": daily_demand
    }

    export_forecast_reports(reports)

if __name__ == "__main__":
    main()