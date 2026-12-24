-- Q9: Refunded GMV as a percentage of total GMV

WITH refund_summary AS (

    SELECT
        hour_band,

        SUM(
            CAST(gmv AS DECIMAL(18, 2))
        ) AS total_gmv,

        SUM(
            CAST(refund_amount AS DECIMAL(18, 2))
        ) AS refunded_gmv

    FROM orders

    WHERE is_post_launch = TRUE

    GROUP BY hour_band
)

SELECT
    hour_band,
    total_gmv,
    refunded_gmv,

    ROUND(
        100.0 * refunded_gmv /
        NULLIF(total_gmv, 0),
        2
    ) AS refund_rate_pct

FROM refund_summary

ORDER BY hour_band;