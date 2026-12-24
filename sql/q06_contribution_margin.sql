-- Q6: Contribution margin per order since launch

SELECT
    hour_band,

    CAST(SUM(total_orders) AS BIGINT) AS total_orders,

    ROUND(
        SUM(total_cm),
        2
    ) AS total_contribution_margin,

    ROUND(
        SUM(total_cm) /
        NULLIF(SUM(total_orders), 0),
        2
    ) AS cm_per_order

FROM city_band_margin

GROUP BY hour_band

ORDER BY hour_band;