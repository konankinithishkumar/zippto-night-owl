import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest


BASE_DIR = Path(__file__).resolve().parent.parent

APP_FILE = BASE_DIR / "app.py"

TIMEOUT = 60


DASHBOARD_PAGES = [
    "Executive Overview",
    "Unit Economics",
    "Experiment Analysis",
    "Customer Behaviour",
    "Demand Forecast",
    "Ask the Data",
]


class DashboardTestBase(unittest.TestCase):

    def setUp(self):

        self.app = AppTest.from_file(
            str(APP_FILE),
            default_timeout=TIMEOUT,
        )

        self.app.run()

        self.assert_no_errors()

    def assert_no_errors(self):

        exceptions = [
            str(error.value)
            for error in self.app.exception
        ]

        self.assertEqual(
            len(exceptions),
            0,
            msg=f"Dashboard exceptions: {exceptions}",
        )

        errors = [
            str(error.value)
            for error in self.app.error
        ]

        self.assertEqual(
            len(errors),
            0,
            msg=f"Dashboard errors: {errors}",
        )

    def navigate(self, page):

        navigation = self.app.sidebar.radio[0]

        self.assertIn(
            page,
            navigation.options,
        )

        navigation.set_value(page).run()

        self.assert_no_errors()

        self.assertEqual(
            self.app.sidebar.radio[0].value,
            page,
        )

    def get_metric(self, label):

        for metric in self.app.metric:

            if metric.label == label:
                return str(metric.value)

        available = [
            metric.label
            for metric in self.app.metric
        ]

        self.fail(
            f"Metric '{label}' was not found. "
            f"Available metrics: {available}"
        )

    def get_metric_values(self):

        return [
            str(metric.value)
            for metric in self.app.metric
        ]

    def get_markdown_text(self):

        return "\n".join(
            str(element.value)
            for element in self.app.markdown
        )

    def get_sidebar_widget(
        self,
        widget_type,
        label,
    ):

        widgets = getattr(
            self.app.sidebar,
            widget_type,
        )

        for widget in widgets:

            if widget.label == label:
                return widget

        available = [
            widget.label
            for widget in widgets
        ]

        self.fail(
            f"Widget '{label}' was not found. "
            f"Available widgets: {available}"
        )


class TestDashboardNavigation(DashboardTestBase):

    def test_application_startup(self):

        self.assert_no_errors()

        self.assertGreater(
            len(self.app.sidebar.radio),
            0,
        )

    def test_default_page(self):

        self.assertEqual(
            self.app.sidebar.radio[0].value,
            "Executive Overview",
        )

    def test_navigation_options(self):

        options = list(
            self.app.sidebar.radio[0].options
        )

        self.assertEqual(
            options,
            DASHBOARD_PAGES,
        )

    def test_all_dashboard_pages(self):

        for page in DASHBOARD_PAGES:

            with self.subTest(page=page):

                self.navigate(page)

                self.assertGreater(
                    len(self.app.title)
                    + len(self.app.header)
                    + len(self.app.subheader),
                    0,
                )

    def test_return_to_overview(self):

        self.navigate("Demand Forecast")

        self.navigate("Ask the Data")

        self.navigate("Executive Overview")

        self.assertGreater(
            len(self.app.metric),
            0,
        )

    def test_repeated_navigation(self):

        pages = [
            "Unit Economics",
            "Experiment Analysis",
            "Customer Behaviour",
            "Demand Forecast",
            "Ask the Data",
            "Unit Economics",
            "Executive Overview",
        ]

        for page in pages:

            with self.subTest(page=page):

                self.navigate(page)


class TestExecutiveOverview(DashboardTestBase):

    def test_overview_kpi_availability(self):

        self.assertGreaterEqual(
            len(self.app.metric),
            6,
        )

    def test_night_order_benchmark(self):

        hour_band = self.get_sidebar_widget(
            "radio",
            "Hour band",
        )

        hour_band.set_value("Night").run()

        self.assert_no_errors()

        self.assertEqual(
            self.get_metric("Delivered orders"),
            "29,343",
        )

    def test_day_order_benchmark(self):

        hour_band = self.get_sidebar_widget(
            "radio",
            "Hour band",
        )

        hour_band.set_value("Day").run()

        self.assert_no_errors()

        self.assertEqual(
            self.get_metric("Delivered orders"),
            "144,383",
        )

    def test_all_order_benchmark(self):

        hour_band = self.get_sidebar_widget(
            "radio",
            "Hour band",
        )

        hour_band.set_value("All").run()

        self.assert_no_errors()

        self.assertEqual(
            self.get_metric("Delivered orders"),
            "173,726",
        )

    def test_night_average_order_value(self):

        hour_band = self.get_sidebar_widget(
            "radio",
            "Hour band",
        )

        hour_band.set_value("Night").run()

        self.assert_no_errors()

        self.assertEqual(
            self.get_metric("Average order value"),
            "₹475.08",
        )

    def test_night_repeat_rate(self):

        hour_band = self.get_sidebar_widget(
            "radio",
            "Hour band",
        )

        hour_band.set_value("Night").run()

        self.assert_no_errors()

        self.assertEqual(
            self.get_metric("Repeat customer rate"),
            "85.72%",
        )

    def test_night_delivery_performance(self):

        hour_band = self.get_sidebar_widget(
            "radio",
            "Hour band",
        )

        hour_band.set_value("Night").run()

        self.assert_no_errors()

        self.assertEqual(
            self.get_metric("On-time delivery"),
            "80.31%",
        )

    def test_bengaluru_filter(self):

        hour_band = self.get_sidebar_widget(
            "radio",
            "Hour band",
        )

        hour_band.set_value("Night").run()

        city = self.get_sidebar_widget(
            "multiselect",
            "City",
        )

        city.set_value(["Bengaluru"]).run()

        self.assert_no_errors()

        self.assertEqual(
            self.get_metric("Delivered orders"),
            "10,070",
        )

    def test_week_filter(self):

        hour_band = self.get_sidebar_widget(
            "radio",
            "Hour band",
        )

        hour_band.set_value("Night").run()

        week_slider = self.get_sidebar_widget(
            "slider",
            "Launch week",
        )

        week_slider.set_value((1, 4)).run()

        self.assert_no_errors()

        expected_orders = (
            3946 + 3766 + 3791 + 3560
        )

        self.assertEqual(
            self.get_metric("Delivered orders"),
            f"{expected_orders:,}",
        )

    def test_empty_city_selection(self):

        city = self.get_sidebar_widget(
            "multiselect",
            "City",
        )

        city.set_value([]).run()

        self.assert_no_errors()

        messages = (
            len(self.app.info)
            + len(self.app.warning)
        )

        self.assertGreater(
            messages,
            0,
        )


class TestUnitEconomicsDashboard(
    DashboardTestBase
):

    def setUp(self):

        super().setUp()

        self.navigate("Unit Economics")

        hour_band = self.get_sidebar_widget(
            "radio",
            "Hour band",
        )

        hour_band.set_value("Night").run()

        self.assert_no_errors()

    def test_unit_economics_metrics(self):

        self.assertGreaterEqual(
            len(self.app.metric),
            4,
        )

    def test_net_revenue_per_order(self):

        self.assertEqual(
            self.get_metric("Net revenue / order"),
            "₹113.71",
        )

    def test_variable_contribution(self):

        self.assertEqual(
            self.get_metric("Variable contribution"),
            "₹48.71",
        )

    def test_store_cost_per_order(self):

        self.assertEqual(
            self.get_metric("Store cost / order"),
            "₹70.23",
        )

    def test_final_contribution_margin(self):

        self.assertEqual(
            self.get_metric("Final CM / order"),
            "-₹21.52",
        )

    def test_daytime_unit_economics(self):

        hour_band = self.get_sidebar_widget(
            "radio",
            "Hour band",
        )

        hour_band.set_value("Day").run()

        self.assert_no_errors()

        self.assertEqual(
            self.get_metric("Final CM / order"),
            "₹97.17",
        )


class TestExperimentDashboard(DashboardTestBase):

    def setUp(self):

        super().setUp()

        self.navigate("Experiment Analysis")

    def test_assigned_population(self):

        self.assertEqual(
            self.get_metric("Assigned customers"),
            "42,000",
        )

    def test_control_population(self):

        self.assertEqual(
            self.get_metric("Control group"),
            "20,902",
        )

    def test_treatment_population(self):

        self.assertEqual(
            self.get_metric("Free delivery group"),
            "21,098",
        )

    def test_zero_order_population(self):

        self.assertEqual(
            self.get_metric(
                "Customers without night orders"
            ),
            "33,032",
        )

    def test_frequency_lift(self):

        self.assertEqual(
            self.get_metric("Order frequency lift"),
            "+14.85%",
        )

    def test_night_margin_impact(self):

        self.assertEqual(
            self.get_metric(
                "Night margin impact / user"
            ),
            "-₹12.48",
        )

    def test_transaction_filters_disabled(self):

        self.assertEqual(
            len(self.app.sidebar.multiselect),
            0,
        )

        self.assertEqual(
            len(self.app.sidebar.slider),
            0,
        )

    def test_metric_selection(self):

        self.assertGreater(
            len(self.app.selectbox),
            0,
        )

        selector = self.app.selectbox[0]

        self.assertGreater(
            len(selector.options),
            1,
        )

        selector.select_index(1).run()

        self.assert_no_errors()


class TestCustomerDashboard(DashboardTestBase):

    def setUp(self):

        super().setUp()

        self.navigate("Customer Behaviour")

    def test_customer_page_content(self):

        element_count = (
            len(self.app.metric)
            + len(self.app.dataframe)
            + len(self.app.subheader)
        )

        self.assertGreater(
            element_count,
            0,
        )

    def test_customer_population_filters(self):

        self.assertEqual(
            len(self.app.sidebar.multiselect),
            0,
        )

        self.assertEqual(
            len(self.app.sidebar.slider),
            0,
        )


class TestForecastDashboard(DashboardTestBase):

    def setUp(self):

        super().setUp()

        self.navigate("Demand Forecast")

    def test_forecast_orders(self):

        self.assertEqual(
            self.get_metric("Forecast orders"),
            "14,210",
        )

    def test_average_daily_demand(self):

        self.assertEqual(
            self.get_metric("Average daily demand"),
            "507.5",
        )

    def test_break_even_orders(self):

        self.assertEqual(
            self.get_metric("Break-even orders"),
            "20,882",
        )

    def test_required_demand_growth(self):

        self.assertEqual(
            self.get_metric("Required demand growth"),
            "46.95%",
        )

    def test_additional_orders(self):

        self.assertEqual(
            self.get_metric(
                "Additional orders required"
            ),
            "6,672",
        )

    def test_base_scenario(self):

        self.assertEqual(
            self.get_metric("Scenario orders"),
            "14,210",
        )

    def test_positive_demand_scenario(self):

        self.assertGreater(
            len(self.app.slider),
            0,
        )

        self.app.slider[0].set_value(50).run()

        self.assert_no_errors()

        self.assertEqual(
            self.get_metric("Scenario orders"),
            "21,315",
        )

        self.assertEqual(
            self.get_metric("Profitable cities"),
            "2 / 4",
        )

    def test_negative_demand_scenario(self):

        self.app.slider[0].set_value(-20).run()

        self.assert_no_errors()

        self.assertEqual(
            self.get_metric("Scenario orders"),
            "11,368",
        )

    def test_forecast_city_selection(self):

        selector = self.app.multiselect(
            key="forecast_cities"
        )

        selector.set_value(["Mumbai"]).run()

        self.assert_no_errors()

        self.assertEqual(
            self.get_metric("Forecast orders"),
            "4,438",
        )


class TestAskDataDashboard(DashboardTestBase):

    def setUp(self):

        super().setUp()

        self.navigate("Ask the Data")

    def test_chat_input_available(self):

        self.assertEqual(
            len(self.app.chat_input),
            1,
        )

    def test_suggested_questions_available(self):

        questions = [
            button
            for button in self.app.button
            if button.key
            and button.key.startswith(
                "suggested_question_"
            )
        ]

        self.assertEqual(
            len(questions),
            12,
        )

    def test_suggested_question(self):

        self.app.button(
            key="suggested_question_0"
        ).click().run()

        self.assert_no_errors()

        history = self.app.session_state[
            "ask_data_history"
        ]

        self.assertEqual(
            len(history),
            1,
        )

        self.assertTrue(
            history[0]["supported"]
        )

        self.assertIn(
            "29,343",
            history[0]["answer"],
        )

        self.assertIn(
            "29,343",
            self.get_markdown_text(),
        )

    def test_custom_question(self):

        self.app.chat_input[0].set_value(
            "What is the night repeat rate?"
        ).run()

        self.assert_no_errors()

        history = self.app.session_state[
            "ask_data_history"
        ]

        self.assertEqual(
            len(history),
            1,
        )

        self.assertIn(
            "85.72%",
            history[0]["answer"],
        )

    def test_supporting_evidence(self):

        self.app.chat_input[0].set_value(
            "What is the night AOV?"
        ).run()

        self.assert_no_errors()

        self.assertGreater(
            len(self.app.dataframe),
            0,
        )

        history = self.app.session_state[
            "ask_data_history"
        ]

        self.assertFalse(
            history[0]["evidence"].empty
        )

    def test_unsupported_question(self):

        self.app.chat_input[0].set_value(
            "What is the weather forecast?"
        ).run()

        self.assert_no_errors()

        self.assertGreater(
            len(self.app.warning),
            0,
        )

        history = self.app.session_state[
            "ask_data_history"
        ]

        self.assertFalse(
            history[0]["supported"]
        )

    def test_conversation_history(self):

        self.app.chat_input[0].set_value(
            "How many night orders were delivered?"
        ).run()

        self.app.chat_input[0].set_value(
            "What is the night repeat rate?"
        ).run()

        self.assert_no_errors()

        history = self.app.session_state[
            "ask_data_history"
        ]

        self.assertEqual(
            len(history),
            2,
        )

        self.assertIn(
            "29,343",
            history[0]["answer"],
        )

        self.assertIn(
            "85.72%",
            history[1]["answer"],
        )

    def test_clear_conversation(self):

        self.app.chat_input[0].set_value(
            "What is the night repeat rate?"
        ).run()

        self.app.button(
            key="clear_ask_data_history"
        ).click().run()

        self.assert_no_errors()

        history = self.app.session_state[
            "ask_data_history"
        ]

        self.assertEqual(
            len(history),
            0,
        )


if __name__ == "__main__":
    unittest.main()