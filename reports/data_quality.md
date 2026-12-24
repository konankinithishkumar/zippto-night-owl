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
