import unittest
from pathlib import Path

import pandas as pd

from dashboard.question_engine import (
    QuestionEngine,
    QueryResult,
    SUGGESTED_QUESTIONS,
    identify_cities,
    identify_hour_band,
    normalize_question,
    format_money,
)


BASE_DIR = Path(__file__).resolve().parent.parent


class TestQuestionNormalization(unittest.TestCase):

    def test_lowercase_conversion(self):

        result = normalize_question(
            "WHAT IS THE NIGHT REPEAT RATE?"
        )

        self.assertEqual(
            result,
            "what is the night repeat rate",
        )

    def test_extra_spaces(self):

        result = normalize_question(
            "   How   many   night   orders?   "
        )

        self.assertEqual(
            result,
            "how many night orders",
        )

    def test_hyphen_removal(self):

        result = normalize_question(
            "What is the break-even requirement?"
        )

        self.assertEqual(
            result,
            "what is the break even requirement",
        )

    def test_percentage_conversion(self):

        result = normalize_question(
            "What is the on-time %?"
        )

        self.assertEqual(
            result,
            "what is the on time percent",
        )

    def test_currency_formatting(self):

        self.assertEqual(
            format_money(1250.5),
            "₹1,250.50",
        )

        self.assertEqual(
            format_money(-21.52),
            "-₹21.52",
        )


class TestQuestionRecognition(unittest.TestCase):

    def test_bengaluru_alias(self):

        cities = identify_cities(
            "night orders in bangalore"
        )

        self.assertEqual(
            cities,
            ["Bengaluru"],
        )

    def test_gurugram_alias(self):

        cities = identify_cities(
            "night orders in gurgaon"
        )

        self.assertEqual(
            cities,
            ["Gurugram"],
        )

    def test_multiple_cities(self):

        cities = identify_cities(
            "compare mumbai and hyderabad"
        )

        self.assertEqual(
            set(cities),
            {"Mumbai", "Hyderabad"},
        )

    def test_duplicate_city_aliases(self):

        cities = identify_cities(
            "bangalore and bengaluru"
        )

        self.assertEqual(
            cities,
            ["Bengaluru"],
        )

    def test_night_identification(self):

        self.assertEqual(
            identify_hour_band("night orders"),
            "Night",
        )

    def test_day_identification(self):

        self.assertEqual(
            identify_hour_band("daytime orders"),
            "Day",
        )

    def test_both_hour_bands(self):

        self.assertEqual(
            identify_hour_band(
                "compare day and night orders"
            ),
            "Both",
        )

    def test_no_hour_band(self):

        self.assertEqual(
            identify_hour_band("total orders"),
            "All",
        )


class TestQuestionCalculations(unittest.TestCase):

    def setUp(self):

        self.metrics = pd.DataFrame(
            {
                "city": [
                    "Bengaluru",
                    "Bengaluru",
                    "Mumbai",
                ],
                "hour_band": [
                    "Night",
                    "Day",
                    "Night",
                ],
                "total_orders": [10, 20, 5],
                "total_gmv": [
                    5000.0,
                    12000.0,
                    2000.0,
                ],
                "total_refunds": [
                    100.0,
                    120.0,
                    100.0,
                ],
                "net_gmv": [
                    4900.0,
                    11880.0,
                    1900.0,
                ],
                "on_time_orders": [8, 15, 4],
                "contribution_margin": [
                    500.0,
                    2000.0,
                    -100.0,
                ],
            }
        )

        self.customers = pd.DataFrame(
            {
                "customer_key": [1, 1, 2, 3, 4],
                "city": [
                    "Bengaluru",
                    "Bengaluru",
                    "Bengaluru",
                    "Mumbai",
                    "Mumbai",
                ],
                "hour_band": [
                    "Night",
                    "Night",
                    "Night",
                    "Night",
                    "Night",
                ],
                "order_count": [1, 1, 8, 1, 4],
            }
        )

        self.calendar = pd.DataFrame(
            {
                "city": [
                    "Bengaluru",
                    "Mumbai",
                ],
                "unallocated_store_cost": [
                    200.0,
                    0.0,
                ],
            }
        )

        self.engine = QuestionEngine(
            self.metrics,
            self.customers,
            self.calendar,
            {},
        )

    def test_total_orders(self):

        result = self.engine.order_metrics(
            "orders"
        )

        self.assertEqual(
            result.evidence.iloc[0][
                "Delivered orders"
            ],
            35,
        )

    def test_night_orders(self):

        result = self.engine.order_metrics(
            "orders",
            hour_band="Night",
        )

        self.assertEqual(
            result.evidence.iloc[0][
                "Delivered orders"
            ],
            15,
        )

    def test_city_filter(self):

        result = self.engine.order_metrics(
            "orders",
            city="Mumbai",
            hour_band="Night",
        )

        self.assertEqual(
            result.evidence.iloc[0][
                "Delivered orders"
            ],
            5,
        )

    def test_weighted_average_order_value(self):

        result = self.engine.order_metrics(
            "aov",
            hour_band="Night",
        )

        expected = round(7000 / 15, 2)

        self.assertAlmostEqual(
            result.evidence.iloc[0][
                "Average order value"
            ],
            expected,
        )

    def test_refund_rate(self):

        result = self.engine.order_metrics(
            "refund_rate",
            city="Mumbai",
            hour_band="Night",
        )

        self.assertAlmostEqual(
            result.evidence.iloc[0][
                "Refund rate percentage"
            ],
            5.0,
        )

    def test_on_time_rate(self):

        result = self.engine.order_metrics(
            "on_time",
            hour_band="Night",
        )

        self.assertAlmostEqual(
            result.evidence.iloc[0][
                "On-time percentage"
            ],
            80.0,
        )

    def test_net_gmv(self):

        result = self.engine.order_metrics(
            "net_gmv",
            hour_band="Night",
        )

        self.assertAlmostEqual(
            result.evidence.iloc[0]["Net GMV"],
            6800.0,
        )

    def test_unallocated_store_cost(self):

        result = self.engine.order_metrics(
            "margin",
            hour_band="Night",
        )

        expected = 500 - 100 - 200

        self.assertAlmostEqual(
            result.evidence.iloc[0][
                "Contribution margin"
            ],
            expected,
        )

    def test_day_excludes_store_cost(self):

        result = self.engine.order_metrics(
            "margin",
            hour_band="Day",
        )

        self.assertAlmostEqual(
            result.evidence.iloc[0][
                "Contribution margin"
            ],
            2000.0,
        )

    def test_repeat_customer_aggregation(self):

        result = self.engine.repeat_rate(
            hour_band="Night"
        )

        evidence = result.evidence.iloc[0]

        self.assertEqual(
            evidence["Customers"],
            4,
        )

        self.assertEqual(
            evidence["Repeat customers"],
            3,
        )

        self.assertAlmostEqual(
            evidence["Repeat rate percentage"],
            75.0,
        )

    def test_night_order_share(self):

        result = self.engine.night_order_share()

        expected = round(
            100 * 15 / 35,
            2,
        )

        self.assertAlmostEqual(
            result.evidence.iloc[0][
                "Night share percentage"
            ],
            expected,
        )

    def test_missing_city(self):

        result = self.engine.order_metrics(
            "orders",
            city="Unknown",
        )

        self.assertFalse(result.supported)

    def test_zero_gmv(self):

        self.metrics["total_gmv"] = 0.0

        result = self.engine.order_metrics(
            "refund_rate"
        )

        self.assertFalse(result.supported)

    def test_missing_report(self):

        with self.assertRaises(ValueError):

            self.engine.get_report(
                "missing_report"
            )

    def test_empty_report(self):

        self.engine.reports["empty"] = (
            pd.DataFrame()
        )

        with self.assertRaises(ValueError):

            self.engine.get_report("empty")


class QuestionEngineBenchmarkBase(unittest.TestCase):

    @classmethod
    def setUpClass(cls):

        dashboard_dir = (
            BASE_DIR / "dashboard_data"
        )

        reports_dir = BASE_DIR / "reports"

        metrics = pd.read_parquet(
            dashboard_dir
            / "dashboard_metrics.parquet"
        )

        customers = pd.read_parquet(
            dashboard_dir
            / "dashboard_customers.parquet"
        )

        calendar = pd.read_parquet(
            dashboard_dir
            / "dashboard_store_nights.parquet"
        )

        report_names = [
            "experiment_summary",
            "margin_decomposition",
            "novelty_effect",
            "forecast_city",
            "forecast_break_even",
        ]

        reports = {
            name: pd.read_csv(
                reports_dir / f"{name}.csv"
            )
            for name in report_names
        }

        cls.engine = QuestionEngine(
            metrics,
            customers,
            calendar,
            reports,
        )


class TestBusinessBenchmarks(
    QuestionEngineBenchmarkBase
):

    def test_suggested_questions(self):

        for question in SUGGESTED_QUESTIONS:

            with self.subTest(question=question):

                result = (
                    self.engine.answer_question(
                        question
                    )
                )

                self.assertIsInstance(
                    result,
                    QueryResult,
                )

                self.assertTrue(result.supported)

                self.assertTrue(
                    result.answer.strip()
                )

                self.assertTrue(
                    result.source.strip()
                )

                self.assertIsNotNone(
                    result.evidence
                )

                self.assertFalse(
                    result.evidence.empty
                )

    def test_total_post_launch_orders(self):

        result = self.engine.answer_question(
            "How many total orders were delivered?"
        )

        self.assertIn(
            "173,726",
            result.answer,
        )

    def test_night_order_benchmark(self):

        result = self.engine.answer_question(
            "How many night orders were delivered?"
        )

        self.assertIn(
            "29,343",
            result.answer,
        )

    def test_day_order_benchmark(self):

        result = self.engine.answer_question(
            "How many day orders were delivered?"
        )

        self.assertIn(
            "144,383",
            result.answer,
        )

    def test_night_average_order_value(self):

        result = self.engine.answer_question(
            "What is the night AOV?"
        )

        self.assertIn(
            "₹475.08",
            result.answer,
        )

    def test_day_average_order_value(self):

        result = self.engine.answer_question(
            "What is the day AOV?"
        )

        self.assertIn(
            "₹575.30",
            result.answer,
        )

    def test_night_margin(self):

        result = self.engine.answer_question(
            "What is the night contribution "
            "margin per order?"
        )

        self.assertIn(
            "-₹21.52",
            result.answer,
        )

    def test_day_margin(self):

        result = self.engine.answer_question(
            "What is the day margin per order?"
        )

        self.assertIn(
            "₹97.17",
            result.answer,
        )

    def test_night_repeat_rate(self):

        result = self.engine.answer_question(
            "What is the night repeat rate?"
        )

        self.assertIn(
            "85.72%",
            result.answer,
        )

    def test_night_share(self):

        result = self.engine.answer_question(
            "What is the night order share?"
        )

        self.assertIn(
            "16.89%",
            result.answer,
        )

    def test_night_refund_rate(self):

        result = self.engine.answer_question(
            "What is the night refund rate?"
        )

        self.assertIn(
            "2.72%",
            result.answer,
        )

    def test_mumbai_refund_rate(self):

        result = self.engine.answer_question(
            "What is the night refund rate in Mumbai?"
        )

        data = self.engine.metrics

        selected = data.loc[
            (data["city"] == "Mumbai")
            & (data["hour_band"] == "Night")
        ]

        expected = round(
            100
            * selected["total_refunds"].sum()
            / selected["total_gmv"].sum(),
            2,
        )

        self.assertAlmostEqual(
            result.evidence.iloc[0][
                "Refund rate percentage"
            ],
            expected,
        )

    def test_worst_city_per_order(self):

        result = self.engine.answer_question(
            "Which city has the worst "
            "night margin per order?"
        )

        self.assertIn(
            "Hyderabad",
            result.answer,
        )

        self.assertIn(
            "-₹52.14",
            result.answer,
        )

    def test_largest_total_night_loss(self):

        result = self.engine.answer_question(
            "Which city has the highest "
            "total night losses?"
        )

        self.assertIn(
            "Gurugram",
            result.answer,
        )

    def test_experiment_frequency(self):

        result = self.engine.answer_question(
            "Did free delivery increase "
            "order frequency?"
        )

        self.assertIn(
            "14.85%",
            result.answer,
        )

    def test_experiment_margin(self):

        result = self.engine.answer_question(
            "Did free delivery improve "
            "night profitability?"
        )

        self.assertIn(
            "-₹12.48",
            result.answer,
        )

    def test_fee_recovery(self):

        result = self.engine.answer_question(
            "How much delivery fee was recovered?"
        )

        self.assertIn(
            "23.23%",
            result.answer,
        )

    def test_novelty_effect(self):

        result = self.engine.answer_question(
            "Did the free delivery effect persist?"
        )

        self.assertIn(
            "22.37%",
            result.answer,
        )

        self.assertIn(
            "7.46%",
            result.answer,
        )

    def test_network_forecast(self):

        result = self.engine.answer_question(
            "What is the four week "
            "demand forecast?"
        )

        self.assertIn(
            "14,210",
            result.answer,
        )

        self.assertIn(
            "-₹329,198.95",
            result.answer,
        )

    def test_city_forecast(self):

        result = self.engine.answer_question(
            "What is the demand forecast "
            "for Bangalore?"
        )

        self.assertIn(
            "4,794",
            result.answer,
        )

    def test_network_break_even(self):

        result = self.engine.answer_question(
            "How many orders are required "
            "to break even?"
        )

        self.assertIn(
            "20,882",
            result.answer,
        )

        self.assertIn(
            "46.95%",
            result.answer,
        )

    def test_closest_city_to_break_even(self):

        result = self.engine.answer_question(
            "Which city is closest to break even?"
        )

        self.assertIn(
            "Bengaluru",
            result.answer,
        )

        self.assertIn(
            "8.43%",
            result.answer,
        )


class TestUnsupportedQuestions(
    QuestionEngineBenchmarkBase
):

    def test_empty_question(self):

        result = self.engine.answer_question("")

        self.assertFalse(result.supported)

    def test_invalid_input_type(self):

        result = self.engine.answer_question(None)

        self.assertFalse(result.supported)

    def test_unrelated_question(self):

        result = self.engine.answer_question(
            "What is the capital of India?"
        )

        self.assertFalse(result.supported)

    def test_multiple_city_question(self):

        result = self.engine.answer_question(
            "Compare night orders "
            "in Mumbai and Bengaluru"
        )

        self.assertFalse(result.supported)

    def test_unsupported_city(self):

        result = self.engine.answer_question(
            "How many night orders were "
            "delivered in Delhi?"
        )

        self.assertFalse(result.supported)

    def test_unknown_city(self):

        result = self.engine.answer_question(
            "How many night orders were "
            "delivered in Jaipur?"
        )

        self.assertFalse(result.supported)

    def test_unsupported_week(self):

        result = self.engine.answer_question(
            "How many night orders "
            "were delivered in week 3?"
        )

        self.assertFalse(result.supported)

    def test_city_level_experiment(self):

        result = self.engine.answer_question(
            "Did free delivery increase "
            "order frequency in Mumbai?"
        )

        self.assertFalse(result.supported)

    def test_daytime_forecast(self):

        result = self.engine.answer_question(
            "What is the daytime demand forecast?"
        )

        self.assertFalse(result.supported)

    def test_unsupported_forecast_period(self):

        result = self.engine.answer_question(
            "What is the demand forecast "
            "for the next 12 weeks?"
        )

        self.assertFalse(result.supported)

    def test_cancelled_orders(self):

        result = self.engine.answer_question(
            "How many cancelled orders were there?"
        )

        self.assertFalse(result.supported)

    def test_excessively_long_question(self):

        result = self.engine.answer_question(
            "night orders " * 100
        )

        self.assertFalse(result.supported)

    def test_unrelated_forecast(self):

        result = self.engine.answer_question(
            "What is the weather forecast?"
        )

        self.assertFalse(result.supported)

    def test_unsupported_customer_metric(self):

        result = self.engine.answer_question(
            "What is the customer acquisition cost?"
        )

        self.assertFalse(result.supported)


if __name__ == "__main__":
    unittest.main()