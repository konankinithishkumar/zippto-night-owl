-- Calculate contribution margin by city and hour band

CREATE OR REPLACE VIEW city_band_margin AS

WITH order_totals AS (

    SELECT
        o.city,
        o.hour_band,

        COUNT(*) AS order_count,

        SUM(
            c.gross_margin_on_goods *
            (o.gmv - o.discount)
            + o.delivery_fee
            - r.rider_cost_per_order
            - c.packaging_cost_per_order
        ) AS contribution

    FROM orders o

    INNER JOIN rider_rates r
        ON o.order_hour = r.hour

    CROSS JOIN costs c

    WHERE o.is_post_launch = TRUE

    GROUP BY
        o.city,
        o.hour_band
),

store_nights AS (

    SELECT
        s.city,
        s.store_id,
        d.night_date,

        c.night_store_cost_per_store_per_night_inr
            AS store_cost

    FROM stores s

    CROSS JOIN generate_series(
        DATE '2026-09-28',
        DATE '2026-11-22',
        INTERVAL 1 DAY
    ) AS d(night_date)

    CROSS JOIN costs c

    WHERE s.night_enabled = TRUE
),

entries AS (

    SELECT
        city,
        hour_band,
        order_count,
        contribution

    FROM order_totals

    UNION ALL

    SELECT
        city,
        'Night' AS hour_band,
        0 AS order_count,
        -store_cost AS contribution

    FROM store_nights
)

SELECT
    city,
    hour_band,

    SUM(order_count) AS total_orders,

    SUM(contribution) AS total_cm

FROM entries

GROUP BY
    city,
    hour_band;