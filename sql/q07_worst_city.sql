-- Q7: City with the lowest contribution margin per night order

SELECT
    city,

    CAST(total_orders AS BIGINT) AS night_orders,

    ROUND(
        total_cm,
        2
    ) AS total_contribution_margin,

    ROUND(
        total_cm / total_orders,
        2
    ) AS cm_per_night_order

FROM city_band_margin

WHERE hour_band = 'Night'
  AND total_orders > 0

ORDER BY
    total_cm / total_orders ASC,
    city ASC

LIMIT 1;