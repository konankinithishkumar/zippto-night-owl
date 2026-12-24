-- Q3: Percentage of post-launch orders placed at night

SELECT
    COUNT(*) AS total_orders,

    SUM(
        CASE
            WHEN hour_band = 'Night' THEN 1
            ELSE 0
        END
    ) AS night_orders,

    ROUND(
        100.0 * SUM(
            CASE
                WHEN hour_band = 'Night' THEN 1
                ELSE 0
            END
        ) / NULLIF(COUNT(*), 0),
        2
    ) AS night_order_share_pct

FROM orders
WHERE is_post_launch = TRUE;