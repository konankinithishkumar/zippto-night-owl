import unittest
import pandas as pd
from unittest.mock import patch
from pathlib import Path

from src.data_cleaning import (
    standardize_timestamps,
    create_features,
    remove_duplicates,
    remove_tests_and_cancellations,
    reconcile_refunds
)

class TestTimestamps(unittest.TestCase):

    def test_utc_conversion(self):

        orders = pd.DataFrame({
            "created_at": ["2026-09-28T01:00:00Z"]
        })

        result = standardize_timestamps(orders)

        expected = pd.Timestamp(
            "2026-09-28 06:30:00",
            tz="Asia/Kolkata"
        )

        self.assertEqual(result.loc[0, "created_ist"], expected)

    def test_midnight_conversion(self):

        orders = pd.DataFrame({
            "created_at": ["2026-09-27T18:30:00Z"]
        })

        result = standardize_timestamps(orders)

        expected = pd.Timestamp(
            "2026-09-28 00:00:00",
            tz="Asia/Kolkata"
        )

        self.assertEqual(result.loc[0, "created_ist"], expected)

    def test_local_timestamp(self):

        orders = pd.DataFrame({
            "created_at": ["2026-09-28 02:15:00"]
        })

        result = standardize_timestamps(orders)

        expected = pd.Timestamp(
            "2026-09-28 02:15:00",
            tz="Asia/Kolkata"
        )

        self.assertEqual(result.loc[0, "created_ist"], expected)
class TestBusinessBoundaries(unittest.TestCase):

    def setUp(self):

        self.orders = pd.DataFrame({
            "customer_id": ["C1", "C1", "C1", "C1"],
            "created_ist": pd.to_datetime([
                "2026-09-27 23:59:59",
                "2026-09-28 00:00:00",
                "2026-09-28 03:59:59",
                "2026-09-28 04:00:00"
            ]).tz_localize("Asia/Kolkata"),
            "delivered_minutes": [10, 12, 15, 11],
            "promised_minutes": [10, 15, 15, 10],
            "refund_amount": [0, 0, 0, 0]
        })

        experiment = pd.DataFrame({
            "customer_id": ["C1"],
            "experiment_group": ["control"]
        })

        with patch("src.data_cleaning.pd.read_csv",
                   return_value=experiment):

            self.result = create_features(self.orders)

    def test_night_boundary(self):

        expected = ["Day", "Night", "Night", "Day"]

        self.assertEqual(
            self.result["hour_band"].tolist(),
            expected
        )

    def test_launch_boundary(self):

        expected = [False, True, True, True]

        self.assertEqual(
            self.result["is_post_launch"].tolist(),
            expected
        )
class TestDuplicates(unittest.TestCase):

    def setUp(self):

        self.orders = pd.DataFrame({
            "order_id": ["O1", "O1"],
            "customer_id": ["C1", "C1"],
            "store_id": ["S1", "S1"],
            "rider_id": ["R1", "R1"],
            "city_clean": ["Mumbai", "Mumbai"],
            "created_ist": pd.to_datetime([
                "2026-09-28 01:00:00",
                "2026-09-28 01:00:00"
            ]).tz_localize("Asia/Kolkata"),
            "status": ["DELIVERED", "DELIVERED"],
            "gmv": [500, 500],
            "discount": [0, 0],
            "delivery_fee": [25, 25],
            "promo_code": [None, None],
            "promised_minutes": [15, 15],
            "delivered_minutes": [12, 12],
            "is_test": [False, False]
        })

    def test_exact_duplicates(self):

        result = remove_duplicates(self.orders)

        self.assertEqual(len(result), 1)

    def test_conflicting_duplicates(self):

        self.orders.loc[1, "gmv"] = 700

        with self.assertRaisesRegex(ValueError, "conflicting"):
            remove_duplicates(self.orders)
class TestTransactionFiltering(unittest.TestCase):

    def test_remove_tests_and_cancellations(self):

        orders = pd.DataFrame({
            "order_id": ["O1", "O2", "O3", "O4", "O5"],
            "status": [
                "DELIVERED",
                "CANCELLED",
                "DELIVERED",
                "REFUNDED",
                "CANCELLED"
            ],
            "is_test": [False, False, True, False, True]
        })

        result = remove_tests_and_cancellations(orders)

        self.assertEqual(len(result), 2)

        self.assertEqual(
            result["order_id"].tolist(),
            ["O1", "O4"]
        )
class TestRefunds(unittest.TestCase):

    def setUp(self):

        self.orders = pd.DataFrame({
            "order_id": ["O1", "O2", "O1-R"],
            "customer_id": ["C1", "C2", "C1"],
            "store_id": ["S1", "S2", "S1"],
            "status": [
                "DELIVERED",
                "DELIVERED",
                "REFUNDED"
            ],
            "gmv": [500.0, 800.0, -100.0]
        })

    def test_partial_refund(self):

        result = reconcile_refunds(self.orders)

        self.assertEqual(len(result), 2)

        self.assertEqual(result.loc[0, "refund_amount"], 100)

        self.assertEqual(result.loc[0, "net_gmv"], 400)

        self.assertEqual(result.loc[1, "refund_amount"], 0)

        self.assertEqual(result.loc[1, "net_gmv"], 800)

    def test_full_refund(self):

        self.orders.loc[2, "gmv"] = -500

        result = reconcile_refunds(self.orders)

        self.assertEqual(len(result), 2)

        self.assertEqual(result.loc[0, "net_gmv"], 0)

    def test_excessive_refund(self):

        self.orders.loc[2, "gmv"] = -600

        with self.assertRaisesRegex(ValueError, "exceeds"):
            reconcile_refunds(self.orders)

    def test_orphan_refund(self):

        self.orders.loc[2, "order_id"] = "O999-R"

        with self.assertRaisesRegex(ValueError, "without original"):
            reconcile_refunds(self.orders)
class TestCleanedDataset(unittest.TestCase):

    def test_dataset_benchmarks(self):

        base_dir = Path(__file__).resolve().parent.parent

        file_path = (
            base_dir / "data" / "processed" /
            "cleaned_orders.parquet"
        )

        orders = pd.read_parquet(file_path)

        self.assertEqual(len(orders), 316981)

        self.assertEqual(len(orders.columns), 23)

        self.assertTrue(orders["order_id"].is_unique)

        self.assertEqual(orders["is_refunded"].sum(), 10005)

        self.assertEqual(orders["is_post_launch"].sum(), 173726)

        night_orders = orders[
            orders["hour_band"] == "Night"
        ]

        self.assertEqual(len(night_orders), 29343)

        self.assertAlmostEqual(
            orders["refund_amount"].sum(),
            3374553.45,
            places=2
        )
if __name__ == "__main__":
    unittest.main()