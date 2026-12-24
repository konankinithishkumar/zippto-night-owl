import unittest
import pandas as pd
from pathlib import Path
from unittest.mock import patch

from src.unit_economics import (
    calculate_net_revenue,
    calculate_variable_costs,
    create_store_calendar,
    allocate_store_costs,
    calculate_contribution_margin,
    profitability_summary,
    calculate_break_even
)


class TestOrderEconomics(unittest.TestCase):

    def setUp(self):

        self.cost_sheet = {
            "gross_margin_on_goods": 0.22,
            "packaging_cost_per_order": 7,
            "night_store_cost_per_store_per_night_inr": 2300
        }

        self.rider_cost = pd.DataFrame({
            "hour": list(range(24)),
            "rider_cost_per_order": (
                [58] * 4 +
                [42] * 2 +
                [34] * 16 +
                [42] * 2
            )
        })

    def test_net_revenue(self):

        orders = pd.DataFrame({
            "gmv": [500.0],
            "discount": [50.0],
            "delivery_fee": [25.0]
        })

        result = calculate_net_revenue(
            orders, self.cost_sheet
        )

        self.assertAlmostEqual(
            result.loc[0, "net_revenue"], 124.0
        )

    def test_hourly_rider_cost(self):

        orders = pd.DataFrame({
            "order_hour": [0, 3, 4, 5, 6, 21, 22, 23]
        })

        result = calculate_variable_costs(
            orders,
            self.rider_cost,
            self.cost_sheet
        )

        expected = [58, 58, 42, 42, 34, 34, 42, 42]

        self.assertEqual(
            result["rider_cost"].tolist(),
            expected
        )

        self.assertTrue(
            (result["packaging_cost"] == 7).all()
        )

    def test_missing_rider_hour(self):

        orders = pd.DataFrame({
            "order_hour": [3]
        })

        incomplete_cost = self.rider_cost[
            self.rider_cost["hour"] != 3
        ]

        with self.assertRaisesRegex(ValueError, "hours"):

            calculate_variable_costs(
                orders,
                incomplete_cost,
                self.cost_sheet
            )

    def test_contribution_margin(self):

        orders = pd.DataFrame({
            "margin_before_store": [80.0, 40.0],
            "store_cost_per_order": [50.0, 70.0]
        })

        result = calculate_contribution_margin(orders)

        self.assertEqual(
            result["contribution_margin"].tolist(),
            [30.0, -30.0]
        )
class TestStoreEconomics(unittest.TestCase):

    def setUp(self):

        self.cost_sheet = {
            "night_store_cost_per_store_per_night_inr": 2300
        }

        self.stores = pd.DataFrame({
            "store_id": ["S1", "S2", "S3"],
            "city": ["Mumbai", "Mumbai", "Mumbai"],
            "night_enabled": [True, True, False]
        })

        self.orders = pd.DataFrame({
            "order_id": ["O1", "O2", "O3"],
            "store_id": ["S1", "S1", "S1"],
            "city": ["Mumbai", "Mumbai", "Mumbai"],
            "order_date": pd.to_datetime([
                "2026-09-28",
                "2026-09-28",
                "2026-09-28"
            ]),
            "hour_band": ["Night", "Night", "Day"],
            "gmv": [500, 500, 500],
            "discount": [0, 0, 0],
            "delivery_fee": [25, 25, 15],
            "net_revenue": [135, 135, 125],
            "rider_cost": [58, 58, 34],
            "packaging_cost": [7, 7, 7],
            "margin_before_store": [70, 70, 84]
        })

        with patch(
            "src.unit_economics.end_date",
            pd.Timestamp("2026-09-28")
        ):

            self.calendar = create_store_calendar(
                self.orders,
                self.stores,
                self.cost_sheet
            )

    def test_zero_order_store_night(self):

        self.assertEqual(len(self.calendar), 2)

        self.assertEqual(
            self.calendar["store_cost"].sum(),
            4600
        )

        empty_stores = self.calendar[
            self.calendar["night_orders"] == 0
        ]

        self.assertEqual(len(empty_stores), 1)

        self.assertEqual(
            empty_stores["store_id"].iloc[0],
            "S2"
        )

        summary = profitability_summary(
            self.orders,
            self.calendar,
            ["hour_band"]
        )

        night = summary[
            summary["hour_band"] == "Night"
        ].iloc[0]

        self.assertEqual(
            night["total_contribution_margin"],
            -4460
        )

        self.assertEqual(
            night["cm_per_order"],
            -2230
        )

    def test_store_cost_allocation(self):

        result = allocate_store_costs(
            self.orders,
            self.calendar
        )

        night = result[result["hour_band"] == "Night"]

        self.assertEqual(
            night["store_cost_per_order"].tolist(),
            [1150.0, 1150.0]
        )

        self.assertEqual(
            night["store_cost_per_order"].sum(),
            2300
        )

    def test_day_store_cost(self):

        result = allocate_store_costs(
            self.orders,
            self.calendar
        )

        day = result[result["hour_band"] == "Day"]

        self.assertEqual(
            day["store_cost_per_order"].iloc[0],
            0
        )
class TestBreakEven(unittest.TestCase):

    def setUp(self):

        self.calendar = pd.DataFrame({
            "city": ["Mumbai"]
        })

    def test_break_even_rounding(self):

        summary = pd.DataFrame({
            "city": ["Mumbai"],
            "hour_band": ["Night"],
            "total_orders": [30],
            "margin_before_store": [1800.0],
            "total_store_cost": [2300.0]
        })

        result = calculate_break_even(
            summary,
            self.calendar
        )

        self.assertEqual(
            result["break_even_orders"].iloc[0],
            39
        )

        self.assertEqual(
            result["additional_orders_required"].iloc[0],
            9
        )

    def test_negative_variable_contribution(self):

        summary = pd.DataFrame({
            "city": ["Mumbai"],
            "hour_band": ["Night"],
            "total_orders": [30],
            "margin_before_store": [-300.0],
            "total_store_cost": [2300.0]
        })

        result = calculate_break_even(
            summary,
            self.calendar
        )

        self.assertTrue(
            pd.isna(result["break_even_orders"].iloc[0])
        )
class TestFinancialResults(unittest.TestCase):

    def test_financial_benchmarks(self):

        base_dir = Path(__file__).resolve().parent.parent

        processed_dir = base_dir / "data" / "processed"

        summary = pd.read_csv(
            processed_dir / "overall_profitability.csv"
        )

        calendar = pd.read_parquet(
            processed_dir / "store_nights.parquet"
        )

        day = summary[
            summary["hour_band"] == "Day"
        ].iloc[0]

        night = summary[
            summary["hour_band"] == "Night"
        ].iloc[0]

        self.assertEqual(len(calendar), 896)

        self.assertEqual(
            calendar["store_cost"].sum(),
            2060800
        )

        self.assertEqual(day["total_orders"], 144383)

        self.assertEqual(night["total_orders"], 29343)

        self.assertAlmostEqual(
            day["cm_per_order"],
            97.17,
            places=2
        )

        self.assertAlmostEqual(
            night["cm_per_order"],
            -21.52,
            places=2
        )

        self.assertAlmostEqual(
            night["total_contribution_margin"],
            -631513.43,
            places=2
        )


if __name__ == "__main__":
    unittest.main()