import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from src.demand_forecast import (
    seasonal_naive,
    moving_average,
    weekday_average,
    calculate_forecast_metrics,
    backtest_models,
    select_best_model,
    calculate_network_break_even
)
class TestForecastModels(unittest.TestCase):

    def setUp(self):

        dates = pd.date_range(
            start="2026-09-28",
            periods=28,
            freq="D"
        )

        self.history = pd.DataFrame({
            "order_date": dates,
            "day_of_week": [date.weekday() for date in dates],
            "night_orders": np.arange(1, 29)
        })

        self.future_dates = pd.date_range(
            start="2026-10-26",
            periods=7,
            freq="D"
        )

    def test_seasonal_naive(self):

        predictions = seasonal_naive(
            self.history,
            self.future_dates
        )

        expected = [22, 23, 24, 25, 26, 27, 28]

        np.testing.assert_allclose(predictions, expected)

    def test_moving_average(self):

        predictions = moving_average(
            self.history,
            self.future_dates
        )

        np.testing.assert_allclose(
            predictions,
            np.full(7, 21.5)
        )

    def test_weekday_average(self):

        predictions = weekday_average(
            self.history,
            self.future_dates
        )

        expected = [
            11.5, 12.5, 13.5, 14.5,
            15.5, 16.5, 17.5
        ]

        np.testing.assert_allclose(predictions, expected)

    def test_insufficient_history(self):

        with self.assertRaises(ValueError):
            seasonal_naive(
                self.history.head(6),
                self.future_dates
            )

        with self.assertRaises(ValueError):
            moving_average(
                self.history.head(13),
                self.future_dates
            )

        with self.assertRaises(ValueError):
            weekday_average(
                self.history.head(27),
                self.future_dates
            )

class TestForecastMetrics(unittest.TestCase):

    def test_perfect_forecast(self):

        actual = [100, 200, 300]
        predicted = [100, 200, 300]

        result = calculate_forecast_metrics(
            actual,
            predicted
        )

        self.assertAlmostEqual(result["mae"], 0)
        self.assertAlmostEqual(result["rmse"], 0)
        self.assertAlmostEqual(result["wape_pct"], 0)
        self.assertAlmostEqual(result["bias"], 0)

    def test_forecast_error_calculation(self):

        actual = [100, 200]
        predicted = [110, 180]

        result = calculate_forecast_metrics(
            actual,
            predicted
        )

        self.assertAlmostEqual(result["mae"], 15)
        self.assertAlmostEqual(result["rmse"], np.sqrt(250))
        self.assertAlmostEqual(result["wape_pct"], 10)
        self.assertAlmostEqual(result["bias"], -5)

    def test_zero_actual_demand(self):

        result = calculate_forecast_metrics(
            [0, 0],
            [2, 3]
        )

        self.assertTrue(np.isnan(result["wape_pct"]))

    def test_negative_predictions(self):

        with self.assertRaises(ValueError):

            calculate_forecast_metrics(
                [10, 20],
                [15, -5]
            )

    def test_prediction_length_mismatch(self):

        with self.assertRaises(ValueError):

            calculate_forecast_metrics(
                [10, 20, 30],
                [10, 20]
            )
class TestBacktesting(unittest.TestCase):

    def setUp(self):

        dates = pd.date_range(
            start="2026-09-28",
            periods=56,
            freq="D"
        )

        self.data = pd.DataFrame({
            "city": ["Bengaluru"] * 56,
            "order_date": dates,
            "day_of_week": [date.weekday() for date in dates],
            "night_orders": np.arange(100, 156)
        })

    def test_training_dates_precede_forecast(self):

        results = backtest_models(
            self.data,
            horizon=7
        )

        self.assertTrue(
            (results["training_end"] < results["forecast_date"]).all()
        )

    def test_weekly_backtest_population(self):

        results = backtest_models(
            self.data,
            horizon=7
        )

        self.assertEqual(len(results), 84)

        self.assertEqual(
            results["training_end"].nunique(),
            4
        )

    def test_future_data_leakage(self):

        original = backtest_models(
            self.data,
            horizon=28
        )

        modified_data = self.data.copy()

        modified_data.loc[28:, "night_orders"] = 9999

        modified = backtest_models(
            modified_data,
            horizon=28
        )

        np.testing.assert_allclose(
            original["predicted_orders"],
            modified["predicted_orders"]
        )

    def test_invalid_forecast_horizon(self):

        with self.assertRaises(ValueError):

            backtest_models(
                self.data,
                horizon=10
            )

    def test_model_selection(self):

        accuracy = pd.DataFrame({
            "model": [
                "Seasonal naive",
                "Moving average 14 days",
                "Weekday average"
            ],
            "mae": [12, 8, 10],
            "rmse": [15, 11, 13],
            "wape_pct": [10, 6, 8],
            "bias": [1, 2, 3]
        })

        selected = select_best_model(accuracy)

        self.assertEqual(
            selected,
            "Moving average 14 days"
        )
class TestForecastFinancials(unittest.TestCase):

    def test_network_break_even(self):

        forecast = pd.DataFrame({
            "predicted_orders": [100, 100],
            "predicted_variable_margin": [5000, 5000],
            "total_store_cost": [6000, 6000]
        })

        result = calculate_network_break_even(forecast)

        self.assertEqual(result["break_even_orders"], 240)

        self.assertAlmostEqual(
            result["additional_orders_required"],
            40
        )

        self.assertAlmostEqual(
            result["required_growth_pct"],
            20
        )

    def test_negative_variable_margin(self):

        forecast = pd.DataFrame({
            "predicted_orders": [100],
            "predicted_variable_margin": [-500],
            "total_store_cost": [1000]
        })

        with self.assertRaises(ValueError):
            calculate_network_break_even(forecast)


class TestForecastBenchmarks(unittest.TestCase):

    @classmethod
    def setUpClass(cls):

        base_dir = Path(__file__).resolve().parent.parent

        reports_dir = base_dir / "reports"

        cls.forecast = pd.read_csv(
            reports_dir / "forecast_daily.csv"
        )

        cls.scenarios = pd.read_csv(
            reports_dir / "forecast_scenarios.csv"
        )

        cls.break_even = pd.read_csv(
            reports_dir / "forecast_break_even.csv"
        ).iloc[0]

    def test_forecast_population(self):

        self.assertEqual(len(self.forecast), 112)

        self.assertEqual(
            self.forecast["forecast_date"].nunique(),
            28
        )

        self.assertEqual(
            self.forecast["city"].nunique(),
            4
        )

    def test_forecast_demand(self):

        self.assertAlmostEqual(
            self.forecast["predicted_orders"].sum(),
            14210
        )

    def test_forecast_profitability(self):

        self.assertAlmostEqual(
            self.forecast["predicted_contribution_margin"].sum(),
            -329198.95,
            places=2
        )

    def test_break_even_benchmark(self):

        self.assertEqual(
            self.break_even["break_even_orders"],
            20882
        )

    def test_base_scenario(self):

        base = self.scenarios[
            self.scenarios["demand_change_pct"] == 0
        ].iloc[0]

        self.assertAlmostEqual(
            base["total_orders"],
            14210
        )

        self.assertAlmostEqual(
            base["contribution_margin"],
            -329198.95,
            places=2
        )


if __name__ == "__main__":
    unittest.main()