-- Q11: Count raw transaction timestamps recorded in UTC

SELECT
    COUNT(*) AS raw_utc_rows

FROM raw_orders

WHERE created_at LIKE '%Z';