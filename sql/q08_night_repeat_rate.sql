-- Q8: Percentage of night customers with repeat orders

WITH customer_orders AS (

    SELECT
        customer_id,
        COUNT(*) AS night_orders

    FROM orders

    WHERE is_post_launch = TRUE
      AND hour_band = 'Night'

    GROUP BY customer_id
)

SELECT
    COUNT(*) AS total_night_customers,

    COUNT(
        CASE
            WHEN night_orders >= 2
            THEN 1
        END
    ) AS repeat_customers,

    ROUND(
        100.0 * COUNT(
            CASE
                WHEN night_orders >= 2
                THEN 1
            END
        ) / NULLIF(COUNT(*), 0),
        2
    ) AS night_repeat_rate_pct

FROM customer_orders;