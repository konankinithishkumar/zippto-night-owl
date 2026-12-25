# Zippto Night Owl

[Live dashboard](https://zippto-night-owl-konanki.streamlit.app/) · [Report and one-page CFO memo](reports/Zippto_Night_Owl_Report.pdf) · [12 answers with SQL](reports/answer_table.csv)

Zippto launched midnight delivery in four Indian cities and waived the ₹25 delivery fee for a randomly selected half of its customers. Did the extra orders pay for the offer? And would customers keep ordering once the offer ended?

**Night delivery lost ₹6.32 lakh in its first eight weeks.** Free delivery increased night orders per assigned customer by 14.85%, but the additional contribution recovered only ₹23.23 of every ₹100 in fees forgone. The experiment ended before it could measure whether customers would keep buying after the fee returned.

**I recommend restoring the standard fee with a small randomized holdout.** Keep the current overnight footprint in Bengaluru and Mumbai. In Gurugram and Hyderabad, test whether fewer stores can cover demand without increasing late deliveries or refunds.

## Where the loss came from

Between 28 September and 22 November 2026, Zippto delivered 29,343 night orders, 16.89% of all deliveries. The average night order generated ₹113.71 in net revenue. After ₹58 for the rider and ₹7 for packaging, ₹48.71 remained to cover ₹70.23 in store costs.

| City | Night deliveries | Contribution per night order | More deliveries needed to break even |
|---|---:|---:|---:|
| Bengaluru | 10,070 | −₹1.77 | 361 |
| Mumbai | 8,973 | −₹9.41 | 1,759 |
| Gurugram | 5,239 | −₹50.65 | 5,566 |
| Hyderabad | 5,061 | −₹52.14 | 5,315 |

Each city operated four stores overnight at ₹2,300 per store per night. Bengaluru spread that cost over nearly twice as many orders as Hyderabad. Across all cities, contribution averaged **−₹21.52 at night and +₹97.17 by day**. The city targets assume unchanged variable contribution per order and store costs.

The [margin calculation](sql/create_margin_view.sql) applies a 22% goods margin to GMV after discounts, adds delivery fees and deducts hourly rider charges and packaging. A separate store calendar charges every scheduled night, even with zero orders. Refunds reduce net GMV. The report also shows how charging refunds against contribution changes the result.

## Did free delivery build a habit?

The [experiment](reports/experiment_summary.csv) retained all 42,000 assigned customers, including 33,032 who placed no night orders. This keeps the randomized comparison intact.

| Eight-week outcome | Standard fee | Free delivery | Difference and 95% confidence interval |
|---|---:|---:|---:|
| Night conversion | 21.18% | 21.53% | +0.35 pp (−0.43 to +1.14) |
| Night orders per assigned customer | 0.6501 | 0.7467 | +0.0966 (+0.0670 to +0.1262) |
| Night average order value | ₹474.54 | ₹475.54 | +₹0.99 (−₹4.21 to +₹6.19) |
| Night variable margin per assigned customer | ₹40.30 | ₹27.82 | −₹12.48 (−₹14.16 to −₹10.80) |

Differences use unrounded values. After Holm correction for multiple comparisons, the increase in order frequency and decrease in night variable margin remained statistically significant. Conversion and basket value were inconclusive. A [baseline-adjusted analysis](reports/adjusted_effects.csv) gave similar estimates for frequency and night margin.

The [frequency lift](reports/novelty_effect.csv) fell from 22.37% in weeks 1–4 to 7.46% in weeks 5–8. Although 85.72% of night buyers ordered at least twice, that repeat rate alone cannot establish that the waiver created a lasting habit.

## Explore the dashboard

Start in **Executive Overview**, select **Night** and leave the other filters at their defaults. The order count should change from 173,726 to 29,343. Choose Bengaluru to see 10,070 deliveries, then drill down by store.

| Page | What to explore |
|---|---|
| Executive Overview | Filter orders, GMV, AOV, contribution, repeat rate and on-time delivery by city, hour band, week, group and store. |
| Unit Economics | Follow one order from goods margin to final contribution and compare city break-even volumes. |
| Experiment Analysis | Compare the randomized groups, confidence intervals, weekly effects and fee recovery. |
| Customer Behaviour | Compare daytime ordering before and after launch. The [randomized comparison](reports/daytime_spillover.csv) found no clear increase in daytime orders. |
| Demand Forecast | Test changes to the four-week forecast of 14,210 orders. Under the forecast city mix, the network needs [20,882 orders to break even](reports/forecast_break_even.csv). |
| Ask the Data | Try “Which city has the worst night margin per order?” and inspect the supporting figures. The tool matches questions to predefined calculations and needs no API key. |

## Run the dashboard locally

The repository includes the prepared Parquet files and CSV reports. The dashboard runs without the raw dataset. These commands use Python 3.12 and Windows Command Prompt.

```bat
git clone https://github.com/konankinithishkumar/zippto-night-owl.git
cd zippto-night-owl
py -3.12 -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

On macOS or Linux, create the environment with `python3.12 -m venv .venv` and activate it with `source .venv/bin/activate`.

## Reproduce the analysis

Extract the [original v1.1 dataset](https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip) directly into `data/raw/` so that `data/raw/orders.csv` sits alongside the other CSV files and `cost_sheet.json`. From the repository root, with the environment active, run the following commands to regenerate the analytical outputs and dashboard data.

```bat
python -m pip install -r requirements-analysis.txt
python src/data_cleaning.py
python src/unit_economics.py
python src/run_queries.py
python src/experiment_analysis.py
python src/daytime_analysis.py
python src/demand_forecast.py
python src/prepare_dashboard_data.py
python -m unittest discover -s tests -b -q
```

The [cleaning pipeline](src/data_cleaning.py) reconciles 340,249 raw rows to 316,981 delivered orders over 16 weeks. It standardizes city names, converts UTC timestamps to IST, removes duplicate and test records, excludes cancellations and links refunds to their original orders. Night starts at 00:00 IST and ends just before 04:00 IST.

See the [data quality report](reports/data_quality.md) for counts at each step, the [DuckDB queries](sql/) for the twelve business answers and the [tests](tests/) for boundary cases, benchmark checks and dashboard interactions.
