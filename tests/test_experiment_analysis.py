import unittest
from pathlib import Path
import numpy as np
import pandas as pd

from src.experiment_analysis import (
    calculate_aov_statistics,
    apply_multiple_testing_correction,
    create_weekly_dataset,
    test_novelty_effect as analyze_novelty,
    decompose_margin_impact
)

class TestAverageOrderValue(unittest.TestCase):

    def test_order_weighted_aov(self):

        users = pd.DataFrame({
            "night_orders": [2, 3, 0],
            "night_gmv": [1200, 1300, 0]
        })

        aov, variance = calculate_aov_statistics(users)

        self.assertAlmostEqual(aov, 500)
        self.assertAlmostEqual(variance, 4800)

    def test_zero_orders(self):

        users = pd.DataFrame({
            "night_orders": [0, 0, 0],
            "night_gmv": [0, 0, 0]
        })

        with self.assertRaises(ValueError):
            calculate_aov_statistics(users)

    def test_single_customer(self):

        users = pd.DataFrame({
            "night_orders": [2],
            "night_gmv": [1000]
        })

        with self.assertRaises(ValueError):
            calculate_aov_statistics(users)

class TestMultipleTesting(unittest.TestCase):

    def test_holm_correction(self):

        results = pd.DataFrame({
            "p_value": [0.01, 0.03, 0.04]
        })

        corrected = apply_multiple_testing_correction(
            results
        )

        expected = [0.03, 0.06, 0.06]

        np.testing.assert_allclose(
            corrected["holm_p_value"],
            expected
        )

        self.assertEqual(
            corrected["significant_after"].tolist(),
            [True, False, False]
        )

    def test_invalid_p_values(self):

        results = pd.DataFrame({
            "p_value": [0.02, 1.20, -0.01]
        })

        with self.assertRaises(ValueError):
            apply_multiple_testing_correction(results)

    def test_missing_p_values(self):

        results = pd.DataFrame({
            "p_value": [0.01, np.nan, 0.04]
        })

        with self.assertRaises(ValueError):
            apply_multiple_testing_correction(results)

    def test_original_results_preserved(self):

        results = pd.DataFrame({
            "p_value": [0.01, 0.03, 0.04]
        })

        original = results.copy()

        apply_multiple_testing_correction(results)

        pd.testing.assert_frame_equal(results, original)

class TestWeeklyDataset(unittest.TestCase):

    def setUp(self):

        self.users = pd.DataFrame({
            "customer_id": ["C001", "C002", "C003"],
            "experiment_group": [
                "control",
                "free_delivery",
                "control"
            ]
        })

        self.economics = pd.DataFrame({
            "order_id": ["O001", "O002", "O003", "O004"],
            "customer_id": ["C001", "C001", "C002", "C003"],
            "hour_band": ["Night", "Night", "Night", "Day"],
            "launch_week": [1, 1, 2, 1],
            "gmv": [500, 300, 400, 600],
            "margin_before_store": [50, 30, 40, 80],
            "contribution_margin": [-20, -40, -30, 80]
        })

        self.weekly_users = create_weekly_dataset(
            self.users,
            self.economics
        )

    def test_customer_week_population(self):

        self.assertEqual(len(self.weekly_users), 24)

        weeks = self.weekly_users.groupby(
            "customer_id"
        )["launch_week"].nunique()

        self.assertTrue(weeks.eq(8).all())

    def test_zero_order_customer_retained(self):

        customer = self.weekly_users[
            self.weekly_users["customer_id"] == "C003"
        ]

        self.assertEqual(len(customer), 8)
        self.assertEqual(customer["night_orders"].sum(), 0)
        self.assertEqual(customer["night_gmv"].sum(), 0)
        self.assertFalse(customer["night_converted"].any())

    def test_multiple_orders_same_week(self):

        customer = self.weekly_users[
            (self.weekly_users["customer_id"] == "C001")
            & (self.weekly_users["launch_week"] == 1)
        ].iloc[0]

        self.assertEqual(customer["night_orders"], 2)
        self.assertAlmostEqual(customer["night_gmv"], 800)
        self.assertAlmostEqual(customer["night_variable_margin"], 80)
        self.assertAlmostEqual(customer["night_margin"], -60)

    def test_day_orders_excluded(self):

        self.assertEqual(
            self.weekly_users["night_orders"].sum(),
            3
        )

        self.assertAlmostEqual(
            self.weekly_users["night_gmv"].sum(),
            1200
        )

    def test_unique_customer_week(self):

        duplicates = self.weekly_users.duplicated(
            ["customer_id", "launch_week"]
        )

        self.assertFalse(duplicates.any())
class TestNoveltyEffect(unittest.TestCase):

    def create_sample_data(self, treatment_late):

        records = []

        control_early = [1, 2, 1, 2]
        control_late = [2, 1, 1, 2]

        treatment_early = [5, 6, 5, 6]

        for i in range(4):

            for week in range(1, 9):

                if week <= 4:
                    control_orders = control_early[i]
                    treatment_orders = treatment_early[i]
                else:
                    control_orders = control_late[i]
                    treatment_orders = treatment_late[i]

                records.append({
                    "customer_id": f"C{i}",
                    "experiment_group": "control",
                    "launch_week": week,
                    "night_orders": control_orders
                })

                records.append({
                    "customer_id": f"T{i}",
                    "experiment_group": "free_delivery",
                    "launch_week": week,
                    "night_orders": treatment_orders
                })

        return pd.DataFrame(records)

    def test_declining_treatment_effect(self):

        weekly_users = self.create_sample_data(
            [2, 1, 1, 2]
        )

        result = analyze_novelty(weekly_users)

        self.assertAlmostEqual(result["early_difference"], 4)
        self.assertAlmostEqual(result["late_difference"], 0)
        self.assertAlmostEqual(result["effect_change"], -4)

        self.assertLess(result["p_value"], 0.05)
        self.assertLess(result["ci_upper"], 0)

    def test_stable_treatment_effect(self):

        weekly_users = self.create_sample_data(
            [6, 5, 5, 6]
        )

        result = analyze_novelty(weekly_users)

        self.assertAlmostEqual(result["early_difference"], 4)
        self.assertAlmostEqual(result["late_difference"], 4)
        self.assertAlmostEqual(result["effect_change"], 0)

        self.assertGreater(result["p_value"], 0.05)
class TestFinancialDecomposition(unittest.TestCase):

    def setUp(self):

        self.users = pd.DataFrame({
            "customer_id": ["C001", "C002", "C003", "C004"],
            "experiment_group": [
                "control",
                "control",
                "free_delivery",
                "free_delivery"
            ],
            "night_orders": [1, 1, 2, 1],
            "night_variable_margin": [75, 75, 80, 40]
        })

        self.economics = pd.DataFrame({
            "customer_id": [
                "C001", "C002", "C003", "C003", "C004"
            ],
            "hour_band": ["Night"] * 5,
            "delivery_fee": [25, 25, 0, 0, 0]
        })

    def test_margin_decomposition(self):

        result = decompose_margin_impact(
            self.users,
            self.economics
        )

        self.assertAlmostEqual(
            result["additional_contribution"], 10
        )

        self.assertAlmostEqual(
            result["fee_revenue_lost"], 25
        )

        self.assertAlmostEqual(
            result["net_impact"], -15
        )

        self.assertAlmostEqual(
            result["recovery_pct"], 40
        )

    def test_missing_delivery_fee(self):

        self.economics["delivery_fee"] = (
            self.economics["delivery_fee"].astype(float)
        )

        self.economics.loc[0, "delivery_fee"] = np.nan

        with self.assertRaises(ValueError):
            decompose_margin_impact(
                self.users,
                self.economics
            )

    def test_unmatched_delivery_fee(self):

        self.economics.loc[0, "customer_id"] = "UNKNOWN"

        with self.assertRaises(ValueError):
            decompose_margin_impact(
                self.users,
                self.economics
            )

class TestExperimentBenchmarks(unittest.TestCase):

    @classmethod
    def setUpClass(cls):

        base_dir = Path(__file__).resolve().parent.parent

        reports_dir = base_dir / "reports"

        cls.summary = pd.read_csv(
            reports_dir / "experiment_summary.csv"
        ).set_index("metric")

        cls.weekly = pd.read_csv(
            reports_dir / "weekly_effects.csv"
        )

        cls.novelty = pd.read_csv(
            reports_dir / "novelty_effect.csv"
        ).iloc[0]

        cls.decomposition = pd.read_csv(
            reports_dir / "margin_decomposition.csv"
        ).iloc[0]

    def test_frequency_benchmark(self):

        frequency = self.summary.loc[
            "Night orders per assigned user"
        ]

        self.assertAlmostEqual(
            frequency["control"], 0.650129, places=6
        )

        self.assertAlmostEqual(
            frequency["treatment"], 0.746706, places=6
        )

        self.assertAlmostEqual(
            frequency["relative_lift_pct"], 14.855, places=3
        )

        self.assertLess(frequency["holm_p_value"], 0.05)

    def test_margin_benchmark(self):

        margin = self.summary.loc[
            "Night variable margin per assigned user"
        ]

        self.assertAlmostEqual(
            margin["difference"], -12.4774, places=4
        )

        self.assertLess(margin["ci_upper"], 0)
        self.assertLess(margin["holm_p_value"], 0.05)

    def test_weekly_benchmark(self):

        self.assertEqual(len(self.weekly), 8)

        self.assertEqual(
            self.weekly["launch_week"].tolist(),
            list(range(1, 9))
        )

        self.assertTrue(
            (self.weekly["margin_difference"] < 0).all()
        )

    def test_novelty_benchmark(self):

        self.assertAlmostEqual(
            self.novelty["early_lift_pct"],
            22.3723,
            places=4
        )

        self.assertAlmostEqual(
            self.novelty["late_lift_pct"],
            7.4595,
            places=4
        )

        self.assertLess(self.novelty["effect_change"], 0)
        self.assertLess(self.novelty["p_value"], 0.05)

    def test_financial_recovery_benchmark(self):

        self.assertAlmostEqual(
            self.decomposition["recovery_pct"],
            23.23,
            places=2
        )

        self.assertAlmostEqual(
            self.decomposition["net_impact"],
            -12.4774,
            places=4
        )
if __name__ == "__main__":
    unittest.main()