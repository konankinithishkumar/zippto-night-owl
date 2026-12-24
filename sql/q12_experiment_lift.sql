-- Q12: Night orders per assigned user and percentage lift

WITH night_orders AS (

    SELECT
        customer_id,
        COUNT(*) AS order_count

    FROM orders

    WHERE is_post_launch = TRUE
      AND hour_band = 'Night'

    GROUP BY customer_id
),

user_activity AS (

    SELECT
        e.customer_id,
        e.experiment_group,
        COALESCE(n.order_count, 0) AS night_order_count

    FROM experiment e

    LEFT JOIN night_orders n
        ON e.customer_id = n.customer_id
),

group_summary AS (

    SELECT
        experiment_group,

        COUNT(*) AS assigned_users,

        SUM(night_order_count) AS total_night_orders,

        AVG(night_order_count) AS orders_per_user

    FROM user_activity

    GROUP BY experiment_group
),

comparison AS (

    SELECT
        MAX(
            CASE
                WHEN experiment_group = 'free_delivery'
                THEN orders_per_user
            END
        ) AS treatment_rate,

        MAX(
            CASE
                WHEN experiment_group = 'control'
                THEN orders_per_user
            END
        ) AS control_rate

    FROM group_summary
)

SELECT
    ROUND(treatment_rate, 6)
        AS free_delivery_orders_per_user,

    ROUND(control_rate, 6)
        AS control_orders_per_user,

    ROUND(
        100.0 * (treatment_rate - control_rate)
        / NULLIF(control_rate, 0),
        2
    ) AS lift_pct

FROM comparison;