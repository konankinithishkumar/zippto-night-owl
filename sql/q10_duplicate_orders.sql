-- Q10: Duplicate transaction rows removed before test filtering

SELECT
    COUNT(*) AS raw_rows,

    COUNT(DISTINCT order_id) AS unique_transaction_ids,

    COUNT(*) - COUNT(DISTINCT order_id)
        AS duplicate_rows_removed

FROM raw_orders;