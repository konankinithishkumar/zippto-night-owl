import re
from dataclasses import dataclass

import pandas as pd


@dataclass
class QueryResult:
    title: str
    answer: str
    source: str
    evidence: pd.DataFrame | None = None
    supported: bool = True


CITY_ALIASES = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "hyderabad": "Hyderabad",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
}


SUGGESTED_QUESTIONS = [
    "How many night orders were delivered?",
    "Which city has the worst night margin per order?",
    "What is the night repeat rate?",
    "What is the average night order value?",
    "What is the night order share?",
    "Did free delivery increase order frequency?",
    "Did free delivery improve night profitability?",
    "How much delivery fee was recovered?",
    "What is the four week demand forecast?",
    "How many additional orders are required to break even?",
    "Which city is closest to break even?",
    "What is the night refund rate in Mumbai?",
]


def normalize_question(question):

    question = str(question).lower().strip()

    question = question.replace("-", " ")
    question = question.replace("_", " ")
    question = question.replace("%", " percent ")

    question = re.sub(r"[^\w\s]", " ", question)
    question = re.sub(r"\s+", " ", question)

    return question.strip()


def format_money(value):

    if value < 0:
        return f"-₹{abs(value):,.2f}"

    return f"₹{value:,.2f}"


def identify_cities(question):

    cities = []

    for alias, city in CITY_ALIASES.items():

        if re.search(rf"\b{alias}\b", question):

            if city not in cities:
                cities.append(city)

    return cities


def identify_hour_band(question):

    night = bool(
        re.search(
            r"\b(night|nighttime|midnight|overnight)\b",
            question,
        )
    )

    day = bool(
        re.search(
            r"\b(day|daytime)\b",
            question,
        )
    )

    if night and day:
        return "Both"

    if night:
        return "Night"

    if day:
        return "Day"

    return "All"


def unsupported_question(message=None):

    if message is None:
        message = (
            "I could not identify a supported business metric. "
            "Try asking about orders, average order value, "
            "profitability, repeat customers, free delivery "
            "or demand forecasting."
        )

    return QueryResult(
        title="Question needs clarification",
        answer=message,
        source="Supported business metrics",
        supported=False,
    )


def filter_dataset(data, city=None, hour_band="All"):

    filtered = data

    if city is not None:
        filtered = filtered.loc[
            filtered["city"] == city
        ]

    if hour_band in ["Day", "Night"]:
        filtered = filtered.loc[
            filtered["hour_band"] == hour_band
        ]

    return filtered

def validate_location(question):

    location_pattern = (
        r"\b(?:in|from|for|across|within|at)\s+"
        r"([a-z]+)\b"
    )

    matches = re.findall(
        location_pattern,
        question,
    )

    non_location_words = {
        "the",
        "all",
        "each",
        "both",
        "every",
        "these",
        "this",
        "last",
        "next",
        "first",
        "final",
        "four",
        "eight",
        "one",
        "week",
        "weeks",
        "day",
        "days",
        "daytime",
        "night",
        "nighttime",
        "midnight",
        "orders",
        "order",
        "customers",
        "users",
        "control",
        "treatment",
        "free",
        "delivery",
        "experiment",
        "city",
        "cities",
        "total",
        "average",
        "profitability",
        "demand",
        "launch",
        "revenue",
        "break",
        "gmv",
        "aov",
        "refunds",
        "contribution",
        "assigned",
        "our",
        "current",
    }

    for word in matches:

        if word in CITY_ALIASES:
            continue

        if word in non_location_words:
            continue

        return (
            "I could not recognise the requested "
            "location or filter. Available cities are "
            "Bengaluru, Mumbai, Gurugram and Hyderabad."
        )

    return None


def validate_forecast_period(question):

    period_pattern = (
        r"\b(\d+|one|two|three|four|five|six|seven|"
        r"eight|nine|ten|eleven|twelve|fourteen|"
        r"twenty eight|thirty)\s+"
        r"(days?|weeks?|months?|years?)\b"
    )

    periods = re.findall(
        period_pattern,
        question,
    )

    allowed_periods = {
        ("4", "week"),
        ("4", "weeks"),
        ("four", "week"),
        ("four", "weeks"),
        ("28", "day"),
        ("28", "days"),
        ("twenty eight", "day"),
        ("twenty eight", "days"),
    }

    for number, unit in periods:

        if (number, unit) not in allowed_periods:

            return (
                "The available demand forecast covers "
                "four weeks (28 days), from "
                "23 November to 20 December 2026. "
                "Forecasts for other durations "
                "are unavailable."
            )

    unsupported_periods = [
        "next month",
        "next year",
        "next quarter",
        "tomorrow",
        "next week",
        "annual forecast",
        "yearly forecast",
        "quarterly forecast",
    ]

    for period in unsupported_periods:

        if re.search(
            rf"\b{re.escape(period)}\b",
            question,
        ):

            return (
                "Only the four-week night demand "
                "forecast is currently available."
            )

    return None


def validate_forecast_topic(question):

    supported_topics = [
        "demand",
        "orders",
        "order volume",
        "order count",
        "profitability",
        "contribution",
        "margin",
        "loss",
        "losses",
        "break even",
        "breakeven",
        "night delivery",
    ]

    for topic in supported_topics:

        if re.search(
            rf"\b{re.escape(topic)}\b",
            question,
        ):
            return None

    return (
        "I can provide forecasts for night order "
        "demand, contribution margin and break-even "
        "requirements. Please specify one of "
        "these business metrics."
    )
class QuestionEngine:

    def __init__(
        self,
        metrics,
        customers,
        calendar,
        reports,
    ):

        self.metrics = metrics
        self.customers = customers
        self.calendar = calendar
        self.reports = reports

    def get_report(self, name):

        if name not in self.reports:
            raise ValueError(
                f"Required report is missing: {name}"
            )

        report = self.reports[name]

        if report.empty:
            raise ValueError(
                f"Report contains no records: {name}"
            )

        return report

    def calculate_store_adjustment(
        self,
        city,
        hour_band,
    ):

        if hour_band == "Day":
            return 0.0

        calendar = self.calendar

        if city is not None:
            calendar = calendar.loc[
                calendar["city"] == city
            ]

        return float(
            calendar["unallocated_store_cost"].sum()
        )

    def order_metrics(
        self,
        metric,
        city=None,
        hour_band="All",
    ):

        if hour_band == "Both":

            day_result = self.order_metrics(
                metric,
                city,
                "Day",
            )

            night_result = self.order_metrics(
                metric,
                city,
                "Night",
            )

            if not day_result.supported:
                return day_result

            if not night_result.supported:
                return night_result

            return QueryResult(
                title="Day versus night comparison",
                answer=(
                    f"{day_result.answer}\n\n"
                    f"{night_result.answer}"
                ),
                source=day_result.source,
                evidence=pd.concat(
                    [
                        day_result.evidence,
                        night_result.evidence,
                    ],
                    ignore_index=True,
                ),
            )

        data = filter_dataset(
            self.metrics,
            city,
            hour_band,
        )

        orders = int(data["total_orders"].sum())

        if orders == 0:
            return unsupported_question(
                "No delivered orders were found "
                "for this selection."
            )

        gmv = float(data["total_gmv"].sum())
        refunds = float(data["total_refunds"].sum())
        net_gmv = float(data["net_gmv"].sum())

        on_time = int(
            data["on_time_orders"].sum()
        )

        contribution = float(
            data["contribution_margin"].sum()
        )

        contribution -= self.calculate_store_adjustment(
            city,
            hour_band,
        )

        location = city or "The network"

        band_label = {
            "All": "All delivered orders",
            "Day": "Day orders",
            "Night": "Night orders",
        }[hour_band]

        scope = f"{location} · {band_label}"

        source = "dashboard_metrics.parquet"

        if metric == "orders":

            title = "Delivered orders"

            answer = (
                f"{scope} recorded "
                f"{orders:,} delivered orders "
                "during the eight weeks since launch."
            )

            evidence = {
                "Delivered orders": orders,
            }

        elif metric == "gmv":

            title = "Gross merchandise value"

            answer = (
                f"{scope} generated "
                f"{format_money(gmv)} in GMV."
            )

            evidence = {
                "Delivered orders": orders,
                "GMV": round(gmv, 2),
            }

        elif metric == "net_gmv":

            title = "Net merchandise value"

            answer = (
                f"{scope} generated net GMV of "
                f"{format_money(net_gmv)} "
                "after deducting refunds."
            )

            evidence = {
                "GMV": round(gmv, 2),
                "Refunds": round(refunds, 2),
                "Net GMV": round(net_gmv, 2),
            }

        elif metric == "aov":

            title = "Average order value"

            aov = gmv / orders

            answer = (
                f"{scope} had an average order "
                f"value of {format_money(aov)}."
            )

            evidence = {
                "Delivered orders": orders,
                "GMV": round(gmv, 2),
                "Average order value": round(aov, 2),
            }

        elif metric == "on_time":

            title = "On-time delivery rate"

            rate = 100 * on_time / orders

            answer = (
                f"{scope} achieved an on-time "
                f"delivery rate of {rate:.2f}%."
            )

            evidence = {
                "Delivered orders": orders,
                "On-time orders": on_time,
                "On-time percentage": round(rate, 2),
            }

        elif metric == "refund_rate":

            if gmv <= 0:
                return unsupported_question(
                    "Refund rate cannot be calculated "
                    "because GMV is zero or negative."
                )

            title = "Refund rate"

            rate = 100 * refunds / gmv

            answer = (
                f"{scope} had a refund rate of "
                f"{rate:.2f}% of GMV."
            )

            evidence = {
                "GMV": round(gmv, 2),
                "Refunded GMV": round(refunds, 2),
                "Refund rate percentage": round(rate, 2),
            }

        elif metric == "margin":

            title = "Total contribution margin"

            answer = (
                f"{scope} recorded a total "
                f"contribution margin of "
                f"{format_money(contribution)}."
            )

            evidence = {
                "Delivered orders": orders,
                "Contribution margin": round(
                    contribution, 2
                ),
            }

            source += " and dashboard_store_nights.parquet"

        elif metric == "margin_per_order":

            title = "Contribution margin per order"

            margin_per_order = contribution / orders

            answer = (
                f"{scope} recorded a contribution "
                f"margin of "
                f"{format_money(margin_per_order)} "
                "per delivered order."
            )

            evidence = {
                "Delivered orders": orders,
                "Contribution margin": round(
                    contribution, 2
                ),
                "Margin per order": round(
                    margin_per_order, 2
                ),
            }

            source += " and dashboard_store_nights.parquet"

        else:
            return unsupported_question()

        evidence = {
            "City": location,
            "Hour band": hour_band,
            **evidence,
        }

        return QueryResult(
            title=title,
            answer=answer,
            source=source,
            evidence=pd.DataFrame([evidence]),
        )

    def night_order_share(self, city=None):

        data = filter_dataset(
            self.metrics,
            city,
        )

        total_orders = int(
            data["total_orders"].sum()
        )

        night_orders = int(
            data.loc[
                data["hour_band"] == "Night",
                "total_orders",
            ].sum()
        )

        if total_orders == 0:
            return unsupported_question(
                "There are no delivered orders "
                "for this selection."
            )

        share = 100 * night_orders / total_orders

        location = city or "All cities"

        evidence = pd.DataFrame(
            [
                {
                    "City": location,
                    "Total orders": total_orders,
                    "Night orders": night_orders,
                    "Night share percentage": round(
                        share, 2
                    ),
                }
            ]
        )

        return QueryResult(
            title="Night order share",
            answer=(
                f"Night orders represented {share:.2f}% "
                f"of delivered orders in {location}. "
                f"There were {night_orders:,} night orders "
                f"out of {total_orders:,} total orders "
                "since launch."
            ),
            source="dashboard_metrics.parquet",
            evidence=evidence,
        )

    def repeat_rate(
        self,
        city=None,
        hour_band="Night",
    ):

        if hour_band == "Both":
            return unsupported_question(
                "Please ask about day and night "
                "repeat rates separately."
            )

        data = filter_dataset(
            self.customers,
            city,
            hour_band,
        )

        customer_orders = (
            data.groupby("customer_key")["order_count"]
            .sum()
        )

        customer_orders = customer_orders.loc[
            customer_orders > 0
        ]

        total_customers = len(customer_orders)

        if total_customers == 0:
            return unsupported_question(
                "No customers were found "
                "for this selection."
            )

        repeat_customers = int(
            (customer_orders >= 2).sum()
        )

        rate = (
            100
            * repeat_customers
            / total_customers
        )

        location = city or "All cities"

        evidence = pd.DataFrame(
            [
                {
                    "City": location,
                    "Hour band": hour_band,
                    "Customers": total_customers,
                    "Repeat customers": repeat_customers,
                    "Repeat rate percentage": round(
                        rate, 2
                    ),
                }
            ]
        )

        return QueryResult(
            title="Repeat customer rate",
            answer=(
                f"{location} · {hour_band} orders had "
                f"a repeat customer rate of {rate:.2f}%. "
                f"Of {total_customers:,} customers, "
                f"{repeat_customers:,} placed at least "
                "two orders during the selected period."
            ),
            source="dashboard_customers.parquet",
            evidence=evidence,
        )

    def city_ranking(
        self,
        metric,
        hour_band="Night",
        ascending=True,
    ):

        if hour_band == "Both":
            return unsupported_question(
                "Please select one hour band "
                "for city rankings."
            )

        data = filter_dataset(
            self.metrics,
            hour_band=hour_band,
        )

        summary = (
            data.groupby("city", as_index=False)
            .agg(
                orders=("total_orders", "sum"),
                net_gmv=("net_gmv", "sum"),
                contribution=(
                    "contribution_margin",
                    "sum",
                ),
            )
        )

        if summary.empty:
            return unsupported_question(
                "No city records were found."
            )

        if hour_band != "Day":

            adjustments = (
                self.calendar.groupby("city")[
                    "unallocated_store_cost"
                ].sum()
            )

            summary["contribution"] -= (
                summary["city"]
                .map(adjustments)
                .fillna(0)
            )

        summary = summary.loc[
            summary["orders"] > 0
        ].copy()

        if summary.empty:
            return unsupported_question(
                "No cities have delivered orders."
            )

        summary["margin_per_order"] = (
            summary["contribution"]
            / summary["orders"]
        )

        summary = summary.sort_values(
            metric,
            ascending=ascending,
        ).reset_index(drop=True)

        first = summary.iloc[0]

        city = first["city"]

        position = (
            "lowest" if ascending else "highest"
        )

        if metric == "margin_per_order":

            title = "City contribution per order"

            answer = (
                f"{city} recorded the {position} "
                f"contribution margin per order at "
                f"{format_money(first[metric])} "
                f"for the {hour_band.lower()} "
                "order selection."
            )

        elif metric == "contribution":

            title = "City contribution ranking"

            answer = (
                f"{city} recorded the {position} "
                f"total contribution margin at "
                f"{format_money(first[metric])} "
                f"for the {hour_band.lower()} "
                "order selection."
            )

        elif metric == "net_gmv":

            title = "City net GMV ranking"

            answer = (
                f"{city} recorded the {position} "
                f"net GMV at "
                f"{format_money(first[metric])} "
                "since launch."
            )

        elif metric == "orders":

            title = "City order ranking"

            answer = (
                f"{city} recorded the {position} "
                f"order volume with "
                f"{int(first[metric]):,} "
                f"{hour_band.lower()} orders."
            )

        else:
            return unsupported_question()

        evidence = summary.rename(
            columns={
                "city": "City",
                "orders": "Orders",
                "net_gmv": "Net GMV",
                "contribution": "Contribution",
                "margin_per_order": "CM per order",
            }
        )

        return QueryResult(
            title=title,
            answer=answer,
            source=(
                "dashboard_metrics.parquet and "
                "dashboard_store_nights.parquet"
            ),
            evidence=evidence.round(2),
        )

    def experiment_result(self, metric):

        report = self.get_report(
            "experiment_summary"
        )

        metric_names = {
            "frequency": (
                "Night orders per assigned user"
            ),
            "conversion": "Conversion rate",
            "aov": "Night average order value",
            "night_margin": (
                "Night variable margin per assigned user"
            ),
            "combined_margin": (
                "Combined variable margin per assigned user"
            ),
        }

        rows = report.loc[
            report["metric"] == metric_names[metric]
        ]

        if len(rows) != 1:
            return unsupported_question(
                "The requested experimental result "
                "is unavailable or duplicated."
            )

        row = rows.iloc[0]

        control = float(row["control"])
        treatment = float(row["treatment"])
        difference = float(row["difference"])
        lift = float(row["relative_lift_pct"])
        adjusted_p = float(row["holm_p_value"])

        if metric == "frequency":

            title = "Free delivery and order frequency"

            answer = (
                f"The free delivery group placed "
                f"{treatment:.4f} night orders per "
                f"assigned user, compared with "
                f"{control:.4f} in the control group. "
                f"The relative change was {lift:+.2f}%."
            )

        elif metric == "conversion":

            title = "Free delivery and conversion"

            answer = (
                f"Night conversion was "
                f"{100 * treatment:.2f}% for free "
                f"delivery and {100 * control:.2f}% "
                f"for control. The difference was "
                f"{100 * difference:+.2f} "
                "percentage points."
            )

        elif metric == "aov":

            title = "Free delivery and order value"

            answer = (
                f"Average night order value was "
                f"{format_money(treatment)} for free "
                f"delivery and {format_money(control)} "
                f"for control. The difference was "
                f"{format_money(difference)}."
            )

        elif metric == "night_margin":

            title = "Night profitability impact"

            answer = (
                f"Night variable contribution per "
                f"assigned user changed from "
                f"{format_money(control)} to "
                f"{format_money(treatment)}. "
                f"The financial impact was "
                f"{format_money(difference)} "
                f"per assigned user ({lift:+.2f}%)."
            )

        else:

            title = "Combined profitability impact"

            answer = (
                f"Combined day and night variable "
                f"contribution changed by "
                f"{format_money(difference)} "
                "per assigned user."
            )

        if adjusted_p < 0.05:

            answer += (
                " The difference was statistically "
                "significant after Holm correction."
            )

        else:

            answer += (
                " The difference was not statistically "
                "significant after Holm correction."
            )

        evidence = rows[
            [
                "metric",
                "control",
                "treatment",
                "difference",
                "relative_lift_pct",
                "ci_lower",
                "ci_upper",
                "p_value",
                "holm_p_value",
            ]
        ].copy()

        return QueryResult(
            title=title,
            answer=answer,
            source="reports/experiment_summary.csv",
            evidence=evidence,
        )

    def fee_recovery(self):

        report = self.get_report(
            "margin_decomposition"
        )

        row = report.iloc[0]

        recovered = row["additional_contribution"]
        lost = row["fee_revenue_lost"]
        impact = row["net_impact"]
        recovery = row["recovery_pct"]

        return QueryResult(
            title="Delivery fee recovery",
            answer=(
                f"Additional contribution recovered "
                f"{recovery:.2f}% of forgone delivery "
                f"fee revenue. Each assigned user "
                f"generated {format_money(recovered)} "
                f"of additional contribution against "
                f"{format_money(lost)} of lost fees. "
                f"The net night impact was "
                f"{format_money(impact)} per user."
            ),
            source="reports/margin_decomposition.csv",
            evidence=report.copy(),
        )

    def novelty_effect(self):

        report = self.get_report("novelty_effect")

        row = report.iloc[0]

        early = row["early_lift_pct"]
        late = row["late_lift_pct"]
        p_value = row["p_value"]

        answer = (
            f"Night order frequency lift was "
            f"{early:.2f}% during weeks 1–4 and "
            f"{late:.2f}% during weeks 5–8."
        )

        if p_value < 0.05 and row["effect_change"] < 0:

            answer += (
                " The decline in treatment effect "
                "was statistically significant. "
                "Persistent habit formation remains "
                "unproven."
            )

        elif p_value < 0.05:

            answer += (
                " The change in treatment effect "
                "was statistically significant."
            )

        else:

            answer += (
                " There was insufficient evidence "
                "of a change in treatment effect."
            )

        return QueryResult(
            title="Persistence of free delivery impact",
            answer=answer,
            source="reports/novelty_effect.csv",
            evidence=report.copy(),
        )

    def demand_forecast(self, city=None):

        report = self.get_report("forecast_city")

        if city is not None:

            report = report.loc[
                report["city"] == city
            ]

        if report.empty:
            return unsupported_question(
                "No forecast is available "
                "for this city."
            )

        if report["forecast_days"].nunique() != 1:
            raise ValueError(
                "Forecast periods must match."
            )

        days = int(report["forecast_days"].iloc[0])

        orders = report["predicted_orders"].sum()

        contribution = report[
            "predicted_contribution_margin"
        ].sum()

        if days <= 0 or orders <= 0:
            return unsupported_question(
                "Forecast demand is unavailable."
            )

        average = orders / days

        margin_per_order = contribution / orders

        location = city or "All cities"

        evidence = report[
            [
                "city",
                "predicted_orders",
                "predicted_contribution_margin",
                "predicted_cm_per_order",
            ]
        ].copy()

        return QueryResult(
            title="Four-week night demand forecast",
            answer=(
                f"{location} is projected to receive "
                f"{orders:,.0f} night orders over "
                f"{days} days, averaging "
                f"{average:,.1f} orders per day. "
                f"Projected contribution is "
                f"{format_money(contribution)}, "
                f"equivalent to "
                f"{format_money(margin_per_order)} "
                "per order."
            ),
            source="reports/forecast_city.csv",
            evidence=evidence.round(2),
        )

    def break_even(self, city=None):

        if city is None:

            report = self.get_report(
                "forecast_break_even"
            )

            location = "The network"

            source = "reports/forecast_break_even.csv"

        else:

            report = self.get_report(
                "forecast_city"
            )

            report = report.loc[
                report["city"] == city
            ]

            location = city

            source = "reports/forecast_city.csv"

        if len(report) != 1:
            return unsupported_question(
                "A unique break-even result "
                "is unavailable."
            )

        row = report.iloc[0]

        required = row["break_even_orders"]
        additional = row["additional_orders_required"]
        growth = row["required_growth_pct"]

        if pd.isna(required):
            return unsupported_question(
                "Break-even cannot be calculated "
                "under the current contribution assumptions."
            )

        return QueryResult(
            title="Forecast break-even requirement",
            answer=(
                f"{location} requires "
                f"{required:,.0f} night orders to "
                f"break even over four weeks. "
                f"This represents "
                f"{additional:,.0f} additional orders "
                f"and {growth:.2f}% demand growth "
                "under the forecast assumptions."
            ),
            source=source,
            evidence=report.round(2),
        )

    def closest_to_break_even(self):

        report = self.get_report(
            "forecast_city"
        )

        ranked = (
            report.dropna(
                subset=["required_growth_pct"]
            )
            .sort_values("required_growth_pct")
            .reset_index(drop=True)
        )

        if ranked.empty:
            return unsupported_question(
                "No valid break-even estimates exist."
            )

        first = ranked.iloc[0]

        evidence = ranked[
            [
                "city",
                "predicted_orders",
                "break_even_orders",
                "additional_orders_required",
                "required_growth_pct",
            ]
        ]

        return QueryResult(
            title="Closest city to forecast break-even",
            answer=(
                f"{first['city']} requires the least "
                "additional demand growth to break even "
                f"at {first['required_growth_pct']:.2f}%. "
                f"It requires "
                f"{first['additional_orders_required']:,.0f} "
                "additional orders over four weeks."
            ),
            source="reports/forecast_city.csv",
            evidence=evidence.round(2),
        )

    def answer_question(self, question):

        if not isinstance(question, str):
            return unsupported_question()

        question = normalize_question(question)

        if not question:
            return unsupported_question(
                "Please enter a business question."
            )

        if len(question) > 300:
            return unsupported_question(
                "Please use a shorter question."
            )

        cities = identify_cities(question)

        if len(cities) > 1:
            return unsupported_question(
                "Please ask about one city at a time."
            )

        city = cities[0] if cities else None

        hour_band = identify_hour_band(question)

        def contains(*phrases):

            return any(
                re.search(
                    rf"\b{re.escape(phrase)}\b",
                    question,
                )
                for phrase in phrases
            )

        if contains(
            "last week",
            "yesterday",
            "today",
            "tomorrow",
            "last month",
            "pre launch",
            "before launch",
            "16 weeks",
            "this week",
            "next year",
            "next month",
            "store id",
            "store wise",
            "by store",
        ) or re.search(
            r"\bweeks?\s+\d+\b",
            question,
        ):

            return unsupported_question(
                "Historical questions currently cover "
                "all eight post-launch weeks. Forecast "
                "questions cover the following four weeks."
            )

        location_error = validate_location(question)

        if location_error:
            return unsupported_question(
                location_error
            )
        experiment = contains(
            "free delivery",
            "free night delivery",
            "experiment",
            "treatment",
            "control group",
            "delivery fee waiver",
        )

        forecast = contains(
            "forecast",
            "predicted",
            "prediction",
            "projected",
            "next four weeks",
            "next 4 weeks",
        )

        break_even = contains(
            "break even",
            "breakeven",
        )
        if forecast or break_even:

            period_error = validate_forecast_period(
                question
            )

            if period_error:
                return unsupported_question(
                    period_error
                )

        if forecast:

            topic_error = validate_forecast_topic(
                question
            )

            if topic_error:
                return unsupported_question(
                    topic_error
                )
        ranking = contains(
            "which city",
            "rank cities",
            "rank the cities",
            "by city",
            "city wise",
        )

        profitability = contains(
            "margin",
            "profit",
            "profitability",
            "loss",
            "losses",
            "contribution",
        )

        per_order = contains(
            "per order",
            "per night order",
            "per delivered order",
        )

        if contains(
            "novelty",
            "habit formation",
            "persist",
            "persistent",
            "persistence",
            "sustainable lift",
        ):

            if city:
                return unsupported_question(
                    "The novelty analysis is available "
                    "for the full experiment population."
                )

            return self.novelty_effect()

        if (
            contains("recovered", "recovery", "recover")
            and contains(
                "fee",
                "fees",
                "delivery",
                "revenue",
            )
        ):

            if city:
                return unsupported_question(
                    "Fee recovery is available for "
                    "the full experiment population."
                )

            return self.fee_recovery()

        if experiment:

            if city or forecast or break_even:
                return unsupported_question(
                    "Experiment results cover all "
                    "assigned users across four cities. "
                    "City-level experimental effects and "
                    "policy-specific forecasts are unavailable."
                )

            if contains("conversion", "convert"):
                return self.experiment_result(
                    "conversion"
                )

            if contains(
                "aov",
                "average order value",
                "basket size",
            ):
                return self.experiment_result("aov")

            if profitability:

                if contains(
                    "combined",
                    "overall",
                    "day and night",
                ):
                    return self.experiment_result(
                        "combined_margin"
                    )

                if hour_band == "Day":
                    return unsupported_question(
                        "Daytime experiment effects are "
                        "available on the Customer "
                        "Behaviour page."
                    )

                return self.experiment_result(
                    "night_margin"
                )

            if contains(
                "frequency",
                "orders per user",
                "orders per assigned user",
                "increase orders",
                "order lift",
                "lift",
            ):

                return self.experiment_result(
                    "frequency"
                )

            return unsupported_question(
                "Please specify conversion, order "
                "frequency, average order value, "
                "night profitability or fee recovery."
            )

        if break_even:

            if hour_band in ["Day", "Both"]:
                return unsupported_question(
                    "Forecast break-even estimates "
                    "cover night operations only."
                )

            if contains(
                "closest",
                "nearest",
                "least growth",
            ):

                if city:
                    return unsupported_question(
                        "Ask which city is closest to "
                        "break even without naming a city."
                    )

                return self.closest_to_break_even()

            return self.break_even(city)

        if forecast:

            if hour_band in ["Day", "Both"]:
                return unsupported_question(
                    "The demand forecast covers "
                    "night operations only."
                )

            if contains(
                "accuracy",
                "wape",
                "error",
                "bias",
                "scenario",
                "percent",
                "growth",
            ):
                return unsupported_question(
                    "Use the Demand Forecast page "
                    "for model evaluation and "
                    "interactive demand scenarios."
                )

            return self.demand_forecast(city)

        if ranking:

            if city:
                return unsupported_question(
                    "City rankings compare all four "
                    "cities. Please remove the city name."
                )

            if contains("net gmv"):
                return self.city_ranking(
                    "net_gmv",
                    hour_band,
                    ascending=contains(
                        "lowest",
                        "least",
                    ),
                )

            if profitability:

                if hour_band == "All":
                    hour_band = "Night"

                metric = (
                    "margin_per_order"
                    if per_order
                    else "contribution"
                )

                highest = contains(
                    "highest",
                    "best",
                    "most profitable",
                )

                if contains(
                    "loss",
                    "losses",
                    "worst",
                    "negative",
                ):
                    highest = False

                return self.city_ranking(
                    metric,
                    hour_band,
                    ascending=not highest,
                )

            if contains("orders", "demand"):

                return self.city_ranking(
                    "orders",
                    hour_band,
                    ascending=contains(
                        "lowest",
                        "fewest",
                        "least",
                    ),
                )

            return unsupported_question()

        if (
            contains("night", "nighttime")
            and contains(
                "share",
                "proportion",
                "percentage of orders",
                "percent of orders",
            )
        ):

            return self.night_order_share(city)

        if contains(
            "repeat rate",
            "repeat customer rate",
            "repeat customers",
            "repeat purchase rate",
        ):

            return self.repeat_rate(
                city,
                hour_band,
            )

        if contains(
            "refund rate",
            "refund percentage",
            "refunded gmv percentage",
        ):

            return self.order_metrics(
                "refund_rate",
                city,
                hour_band,
            )

        if contains(
            "on time",
            "on time delivery",
            "punctuality",
        ):

            return self.order_metrics(
                "on_time",
                city,
                hour_band,
            )

        if contains(
            "average order value",
            "average night order value",
            "average day order value",
            "aov",
            "basket size",
        ):

            return self.order_metrics(
                "aov",
                city,
                hour_band,
            )

        if profitability:

            if contains(
                "variable margin",
                "variable contribution",
                "before store costs",
            ):
                return unsupported_question(
                    "Please ask for total contribution "
                    "margin or contribution per order."
                )

            metric = (
                "margin_per_order"
                if per_order
                else "margin"
            )

            return self.order_metrics(
                metric,
                city,
                hour_band,
            )

        if contains("net gmv"):

            return self.order_metrics(
                "net_gmv",
                city,
                hour_band,
            )

        if contains(
            "gmv",
            "gross merchandise value",
        ):

            return self.order_metrics(
                "gmv",
                city,
                hour_band,
            )

        if (
            contains("orders", "order count")
            and contains(
                "how many",
                "total",
                "number of",
                "order count",
            )
            and not contains(
                "cancelled",
                "duplicate",
                "duplicates",
                "refunded",
                "late",
                "raw",
                "test",
                "additional",
            )
        ):

            return self.order_metrics(
                "orders",
                city,
                hour_band,
            )

        return unsupported_question()