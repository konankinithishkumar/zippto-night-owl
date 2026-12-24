-- Q2: Rank cities by net GMV since launch

WITH city_revenue AS (
    SELECT
        city,
        SUM(CAST(gmv AS DECIMAL(18, 2))) -
        SUM(CAST(refund_amount AS DECIMAL(18, 2))) AS net_gmv
    FROM orders
    WHERE is_post_launch = TRUE
    GROUP BY city
)

SELECT
    RANK() OVER (ORDER BY net_gmv DESC) AS city_rank,
    city,
    net_gmv
FROM city_revenue
ORDER BY city_rank, city;