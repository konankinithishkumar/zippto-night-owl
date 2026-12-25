import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from src.daytime_analysis import (
    create_customer_segments,
    summarize_daytime_behavior,
    compare_customer_groups,
    validate_daytime_summary
)
class TestCustomerSegmentation(unittest.TestCase):

    def setUp(self):

        self.users = pd.DataFrame({
            "customer_id": ["C001", "C002", "C003", "C004"],
            "night_orders": [2, 0, 1, 0],
            "night_converted": [True, False, True, False],
            "pre_orders": [4, 3, 0, 0],
            "post_day_orders": [5, 2, 2, 0],
            "pre_gmv": [2000, 1500, 0, 0],
            "post_day_gmv": [2500, 1000, 800, 0],
            "post_day_margin": [400, 200, 100, 0],
            "pre_active": [True, True, False, False]
        })

    def test_customer_classification(self):

        data = create_customer_segments(self.users)

        expected = [
            "Night users",
            "Non-night users",
            "Night users",
            "Non-night users"
        ]

        self.assertEqual(
            data["customer_segment"].tolist(),
            expected
        )

    def test_order_change(self):

        data = create_customer_segments(self.users)

        self.assertEqual(
            data["day_order_change"].tolist(),
            [1, -1, 2, 0]
        )

    def test_gmv_change(self):

        data = create_customer_segments(self.users)

        self.assertEqual(
            data["day_gmv_change"].tolist(),
            [500, -500, 800, 0]
        )

    def test_duplicate_customers(self):

        self.users.loc[1, "customer_id"] = "C001"

        with self.assertRaises(ValueError):
            create_customer_segments(self.users)

    def test_inconsistent_conversion(self):

        self.users.loc[0, "night_converted"] = False

        with self.assertRaises(ValueError):
            create_customer_segments(self.users)

    def test_inactive_customer_retained(self):

        data = create_customer_segments(self.users)

        self.assertEqual(len(data), 4)

        customer = data[
            data["customer_id"] == "C004"
        ].iloc[0]

        self.assertFalse(customer["post_day_active"])
        self.assertEqual(customer["day_order_change"], 0)

    def test_segment_summary(self):

        data = create_customer_segments(self.users)

        summary = summarize_daytime_behavior(data)

        validate_daytime_summary(data, summary)

        night = summary[
            summary["customer_segment"] == "Night users"
        ].iloc[0]

        self.assertEqual(night["total_customers"], 2)
        self.assertAlmostEqual(night["pre_orders_per_user"], 2)
        self.assertAlmostEqual(night["post_orders_per_user"], 3.5)
        self.assertAlmostEqual(night["avg_order_change"], 1.5)
        self.assertAlmostEqual(night["order_growth_pct"], 75)
class TestDaytimeStatistics(unittest.TestCase):

    def test_identical_groups(self):

        group_a = pd.DataFrame({
            "orders": [1, 2, 3, 4, 5]
        })

        group_b = group_a.copy()

        result = compare_customer_groups(
            group_a,
            group_b,
            "orders",
            "Day orders"
        )

        self.assertAlmostEqual(result["difference"], 0)
        self.assertAlmostEqual(result["p_value"], 1)

    def test_positive_difference(self):

        group_a = pd.DataFrame({
            "orders": [10, 11, 12, 13, 14]
        })

        group_b = pd.DataFrame({
            "orders": [1, 2, 3, 4, 5]
        })

        result = compare_customer_groups(
            group_a,
            group_b,
            "orders",
            "Day orders"
        )

        self.assertAlmostEqual(result["difference"], 9)
        self.assertLess(result["p_value"], 0.05)
        self.assertGreater(result["ci_lower"], 0)

    def test_insufficient_customers(self):

        group_a = pd.DataFrame({"orders": [2]})
        group_b = pd.DataFrame({"orders": [1, 2, 3]})

        with self.assertRaises(ValueError):

            compare_customer_groups(
                group_a,
                group_b,
                "orders",
                "Day orders"
            )

    def test_missing_values(self):

        group_a = pd.DataFrame({
            "orders": [1, np.nan, 3]
        })

        group_b = pd.DataFrame({
            "orders": [1, 2, 3]
        })

        with self.assertRaises(ValueError):

            compare_customer_groups(
                group_a,
                group_b,
                "orders",
                "Day orders"
            )
class TestDaytimeBenchmarks(unittest.TestCase):

    @classmethod
    def setUpClass(cls):

        base_dir = Path(__file__).resolve().parent.parent

        reports_dir = base_dir / "reports"

        cls.summary = pd.read_csv(
            reports_dir / "daytime_summary.csv"
        )

        cls.segment_results = pd.read_csv(
            reports_dir / "daytime_segment_tests.csv"
        ).set_index("metric")

        cls.spillover_results = pd.read_csv(
            reports_dir / "daytime_spillover.csv"
        ).set_index("metric")

    def test_customer_population(self):

        self.assertEqual(
            self.summary["total_customers"].sum(),
            42000
        )

        self.assertEqual(
            self.summary["pre_total_orders"].sum(),
            143255
        )

        self.assertEqual(
            self.summary["post_total_orders"].sum(),
            144383
        )

    def test_daytime_frequency(self):

        result = self.segment_results.loc[
            "Post-launch day orders"
        ]

        self.assertAlmostEqual(
            result["difference"],
            0.00181364,
            places=7
        )

        self.assertGreater(result["holm_p_value"], 0.05)

    def test_daytime_margin_spillover(self):

        result = self.spillover_results.loc[
            "Post-launch day margin"
        ]

        self.assertAlmostEqual(
            result["difference"],
            5.01236,
            places=5
        )

        self.assertGreater(result["holm_p_value"], 0.05)


if __name__ == "__main__":
    unittest.main()