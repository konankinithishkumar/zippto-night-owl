-- Q4: Average order value by hour band since launch

SELECT
    hour_band,

    COUNT(*) AS total_orders,

    ROUND(SUM(gmv), 2) AS total_gmv,

    ROUND(AVG(gmv), 2) AS average_order_value

FROM orders

WHERE is_post_launch = TRUE

GROUP BY hour_band

ORDER BY hour_band;