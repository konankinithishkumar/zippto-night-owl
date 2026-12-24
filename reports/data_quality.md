# Data Quality Assessment

## 1. Initial Dataset Overview

| Dataset               |    Rows | Columns |
| --------------------- | ------: | ------: |
| Orders                | 340,249 |      15 |
| Customers             |  42,000 |       3 |
| Stores                |      28 |       3 |
| Riders                |     240 |       2 |
| Experiment Assignment |  42,000 |       3 |
| Rider Cost            |      24 |       2 |

## 2. Missing Value Analysis

### Promotional Codes

- Missing values: 280,899 (82.56%).
- Among delivered records, 263,588 had no promo code.
- All 57,740 delivered records with positive discounts
  had a corresponding promotional code.
- No inconsistencies were observed between promo code
  availability and positive discounts among delivered records.

Decision: Retained missing promotional codes without
imputation because promotional codes are optional.

Rows removed: 0.

### Delivery Duration

- Missing values: 18,921 (5.56%).
- Cancelled records: 8,793.
- Refund records: 10,128.
- Delivered records with missing duration: 0.

Decision: Missing delivery durations are structurally
expected for cancelled and refund records. Delivery
performance will be calculated using cleaned delivered orders.

Rows removed due to missing duration: 0.

### Supporting Datasets

No missing values were detected in customers, stores,
riders, experiment assignments or hourly rider costs.

### Row Reconciliation

| Stage                          |    Rows |
| ------------------------------ | ------: |
| Initial raw records            | 340,249 |
| After missing value assessment | 340,249 |

## 3. Duplicate Analysis

| Metric                           |   Count |
| -------------------------------- | ------: |
| Raw records                      | 340,249 |
| Exact duplicate rows             |   1,133 |
| Additional duplicate candidates  |   2,569 |
| Total excess records by order ID |   3,702 |
| Unique transaction IDs           | 336,547 |

Some repeated transactions have different timestamp formats,
source systems and city representations.

The cleaning pipeline will standardize timestamps and city
names, validate business-field consistency and retain one
record per transaction ID.

## 4. Refund Reconciliation

Refund transactions are represented as separate negative
GMV records with an '-R' suffix in their order IDs.

The original order ID was derived by removing this suffix.

| Validation                     |  Count |
| ------------------------------ | -----: |
| Raw refund records             | 10,128 |
| Duplicate refund records       |    123 |
| Unique refund records          | 10,005 |
| Matched delivered orders       | 10,005 |
| Orphan refunds                 |      0 |
| Multiple refunds per order     |      0 |
| Customer mismatches            |      0 |
| Store mismatches               |      0 |
| Refunds exceeding original GMV |      0 |
| Full refunds                   |     66 |
| Partial refunds                |  9,939 |

Decision: Retain the original delivered transaction and
associate its refund amount using the original order ID.

Refunds will be attributed to the original order's placement
date, hour band and city for analytical reporting.

## 5. Timestamp Standardization

The dataset contains timestamps from two source systems.

| Source system | Timezone | Raw rows |
| ------------- | -------- | -------: |
| app           | IST      |  238,025 |
| legacy_pos    | UTC      |  102,224 |

UTC timestamps were identified using the Z suffix and
converted to Asia/Kolkata. Local timestamps were
localized to the same timezone.

### Impact of Timezone Correction

| Metric                           | Affected raw rows |
| -------------------------------- | ----------------: |
| Calendar date changed            |            10,423 |
| Night/day classification changed |            17,710 |
| Launch classification changed    |               201 |

These impact categories overlap.

All 340,249 timestamps were successfully processed.
All 2,569 remaining duplicate pairs had identical
timestamps after timezone normalization.

Night orders are defined using the interval
[00:00, 04:00) IST.

Launch cutoff: 28 September 2026, 00:00 IST.

Rows removed during timestamp conversion: 0.

## 6. City Standardization

The raw dataset contained 13 city labels representing
four operational cities.

City names were standardized by removing whitespace,
normalizing capitalization and mapping known aliases.

| Metric                |   Count |
| --------------------- | ------: |
| Original city labels  |      13 |
| Standardized cities   |       4 |
| Records corrected     | 102,359 |
| Unmapped cities       |       0 |
| Store-city mismatches |       0 |

The standardized city names were independently validated
against the stores dimension.

Rows removed during city standardization: 0.

## 7. Duplicate Consistency Validation

After timestamp and city standardization, all 2,569
remaining duplicate pairs were compared across 13
business attributes.

No conflicting business attributes were identified.

| Duplicate type             | Excess rows |
| -------------------------- | ----------: |
| Exact duplicates           |       1,133 |
| Representation differences |       2,569 |
| Total duplicates           |       3,702 |

Decision: Retain one record per transaction ID after
validating business-field consistency.

## 8. Test Orders and Row Reconciliation

The raw dataset contained 917 test records.
After deduplication, 900 unique test transactions remained,
including 870 delivered and 30 cancelled transactions.

Seventeen excess test records were already accounted
for during duplicate removal.

| Cleaning stage         | Removed or separated | Remaining |
| ---------------------- | -------------------: | --------: |
| Raw dataset            |                    0 |   340,249 |
| Duplicate removal      |                3,702 |   336,547 |
| Test order removal     |                  900 |   335,647 |
| Cancellation exclusion |                8,661 |   326,986 |
| Refund separation      |               10,005 |   316,981 |

Final delivered orders: 316,981.

Refund transactions were retained separately for
financial reconciliation.

Validation confirmed zero unaccounted records,
zero duplicate delivered order IDs and zero remaining
test transactions.

## 9. Relationship Integrity

Primary key uniqueness and foreign key coverage were
validated before combining transactional and supporting
datasets.

| Dimension  | Unique keys | Missing keys | Duplicate keys |
| ---------- | ----------: | -----------: | -------------: |
| Customers  |      42,000 |            0 |              0 |
| Stores     |          28 |            0 |              0 |
| Riders     |         240 |            0 |              0 |
| Experiment |      42,000 |            0 |              0 |
| Rider cost |          24 |            0 |              0 |

All delivered orders matched valid customers, stores,
riders and experiment assignments.

All 24 hours had a corresponding positive rider cost.

Experiment assignment coverage was verified in both
directions. Every customer had exactly one assignment.

1,666 assigned customers had no delivered orders across
the observation period. These customers will be retained
in the experiment analysis to preserve the randomized
population.

Rows removed: 0.

## 10. Numerical and Business Rule Validation

Financial values, delivery durations, customer chronology,
night operations and experiment compliance were validated
on cleaned delivered orders.

| Validation                           | Violations |
| ------------------------------------ | ---------: |
| Non-positive GMV                     |          0 |
| Negative discounts                   |          0 |
| Discounts exceeding GMV              |          0 |
| Negative delivery fees               |          0 |
| Invalid delivery durations           |          0 |
| Orders before customer signup        |          0 |
| Night orders before launch           |          0 |
| Night orders from disabled stores    |          0 |
| Treatment night orders charged a fee |          0 |
| Control night orders with zero fee   |          0 |

No additional records were removed.

### Delivery Performance

Delivery promises vary by hour band.

- Day orders have a 10-minute promise.
- Night orders have a 15-minute promise.

On-time performance is evaluated against each order's
individual promised duration.

Plausible extreme values were retained to avoid
introducing selection bias.

### Experiment Compliance

All 15,754 observed treatment night orders received
free delivery.

All 13,589 observed control night orders incurred
a delivery fee of INR 25.

No fee compliance violations were observed among
delivered night orders.

### Final Dataset Summary

- Raw transaction records: 340,249
- Cleaned delivered orders: 316,981
- Reconciled refund transactions: 10,005
- Unaccounted records: 0
- Observation period: 3 August to 22 November 2026
- Launch date: 28 September 2026

## 11. Automated Testing and Export Validation

The cleaning pipeline was validated using Python's
unittest framework.

| Test category         | Tests | Passed |
| --------------------- | ----: | -----: |
| Timestamp conversion  |     3 |      3 |
| Business boundaries   |     2 |      2 |
| Duplicate handling    |     2 |      2 |
| Transaction filtering |     1 |      1 |
| Refund reconciliation |     4 |      4 |
| Dataset regression    |     1 |      1 |
| Total                 |    13 |     13 |

Controlled test cases covered midnight rollover,
launch boundaries, conflicting duplicates, overlapping
test and cancelled records, partial refunds, full refunds,
excessive refunds and orphan refunds.

The cleaned dataset was exported in Parquet format
using PyArrow and Snappy compression.

Round-trip validation confirmed that the exported
dataset preserved the original validated DataFrame's
values, column names and data types.

### Final Export

| Metric                 |           Result |
| ---------------------- | ---------------: |
| Delivered orders       |          316,981 |
| Columns                |               23 |
| File size              |         9.48 MiB |
| Duplicate order IDs    |                0 |
| Reconciled refunds     |           10,005 |
| Total refund amount    | INR 3,374,553.45 |
| Automated tests passed |            13/13 |

The regression test requires the cleaned Parquet file.
Run the cleaning pipeline before executing the test suite.

## 12. Financial Validation and Automated Testing

The unit economics pipeline was validated through
financial reconciliation and controlled test cases.

### Store Cost Validation

| Metric                           |        Result |
| -------------------------------- | ------------: |
| Night-enabled stores             |            16 |
| Operating nights                 |            56 |
| Eligible store-nights            |           896 |
| Zero-order store-nights observed |             0 |
| Total night operating cost       | INR 2,060,800 |

A complete store-night calendar was generated using
a cross join between eligible stores and operating dates.

A synthetic zero-order store-night test confirmed that
operating expenses remain included even when a store
receives no orders.

### Financial Reconciliation

| Aggregation method         | Contribution margin (INR) |
| -------------------------- | ------------------------: |
| Order-level adjusted total |             13,398,800.33 |
| Hour-band total            |             13,398,800.33 |
| City-level total           |             13,398,800.33 |

All three aggregation methods reconciled within the
defined numerical tolerance.

### Financial Test Coverage

| Test category        | Passed |
| -------------------- | -----: |
| Order economics      |      4 |
| Store economics      |      3 |
| Break-even analysis  |      2 |
| Financial regression |      1 |

The complete project test suite passed all 23 tests,
including 13 data cleaning tests and 10 financial tests.

Financial regression tests require the processed
datasets to be generated before test execution.
