-- Q5: On-time delivery percentage since launch

WITH delivery_summary AS (

    SELECT
        hour_band,

        COUNT(*) AS total_orders,

        COUNT(
            CASE
                WHEN delivered_minutes <= promised_minutes
                THEN 1
            END
        ) AS on_time_orders,

        ROUND(
            AVG(delivered_minutes), 2
        ) AS avg_delivery_minutes

    FROM orders

    WHERE is_post_launch = TRUE

    GROUP BY hour_band
)

SELECT
    hour_band,
    total_orders,
    on_time_orders,
    avg_delivery_minutes,

    ROUND(
        100.0 * on_time_orders /
        NULLIF(total_orders, 0),
        2
    ) AS on_time_pct

FROM delivery_summary

ORDER BY hour_band;