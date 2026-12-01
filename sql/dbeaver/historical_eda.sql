SELECT
    COUNT(*) AS total_orders
FROM
    orders;

SELECT
    name
FROM
    sqlite_master
WHERE
    TYPE = 'table';

PRAGMA database_list;

SELECT
    COUNT(*) AS total_orders
FROM
    orders;

SELECT
    *
FROM
    orders
LIMIT
    10;

SELECT
    COUNT(*) AS delivered_orders
FROM
    orders
WHERE
    order_status = 'delivered';

SELECT
    order_status,
    COUNT(*) AS total_orders
FROM
    orders
GROUP BY
    order_status;

SELECT
    ROUND(
        100.0 * SUM(
            CASE
                WHEN order_status = 'canceled' THEN 1
                ELSE 0
            END
        ) / COUNT(*),
        2
    ) AS cancellation_rate
FROM
    orders;

SELECT
    ROUND(
        100.0 * SUM(
            CASE
                WHEN order_status = 'delivered' THEN 1
                ELSE 0
            END
        ) / COUNT(*),
        2
    ) AS delivery_rate
FROM
    orders;

SELECT
    COUNT(*) AS total_orders,
    SUM(
        CASE
            WHEN order_status = 'canceled'
            OR order_status = 'unavailable' THEN 1
            ELSE 0
        END
    ) AS problem_orders,
    ROUND(
        100.0 * SUM(
            CASE
                WHEN order_status = 'canceled'
                OR order_status = 'unavailable' THEN 1
                ELSE 0
            END
        ) / COUNT(*),
        2
    ) AS problem_rate
FROM
    orders;

SELECT
    order_status,
    COUNT(*) AS total_orders
FROM
    orders
WHERE
    order_status = 'canceled'
    OR order_status = 'unavailable'
GROUP BY
    order_status
ORDER BY
    total_orders DESC;

SELECT
    order_status,
    COUNT(*) AS total_orders,
    100.0 * COUNT(*) / SUM(COUNT(*)) OVER () AS status_pct
FROM
    orders
WHERE
    order_status = 'canceled'
    OR order_status = 'unavailable'
GROUP BY
    order_status;

SELECT
    strftime ('%Y-%m', order_purchase_timestamp) AS MONTH,
    COUNT(*) AS total_orders
FROM
    orders
GROUP BY
    strftime ('%Y-%m', order_purchase_timestamp)
ORDER BY
    MONTH ASC;

WITH
    monthly_orders AS (
        SELECT
            strftime ('%Y-%m', order_purchase_timestamp) AS MONTH,
            COUNT(*) AS total_orders
        FROM
            orders
        GROUP BY
            MONTH
    )
SELECT
    MONTH,
    total_orders,
    LAG (total_orders) OVER (
        ORDER BY
            MONTH
    ) AS previous_orders
FROM
    monthly_orders
ORDER BY
    MONTH;

WITH
    monthly_orders AS (
        SELECT
            strftime ('%Y-%m', order_purchase_timestamp) AS MONTH,
            COUNT(*) AS total_orders
        FROM
            orders
        GROUP BY
            MONTH
    ),
    orders_with_lag AS (
        SELECT
            MONTH,
            total_orders,
            LAG (total_orders) OVER (
                ORDER BY
                    MONTH
            ) AS previous_orders
        FROM
            monthly_orders
    )
SELECT
    *
FROM
    orders_with_lag
ORDER BY
    MONTH;

SELECT
    MIN(order_purchase_timestamp) AS first_order,
    MAX(order_purchase_timestamp) AS last_order,
    COUNT(*) AS total_orders
FROM
    orders;

SELECT
    DATE(order_purchase_timestamp) AS order_date,
    COUNT(*) AS total_orders
FROM
    orders
WHERE
    order_purchase_timestamp >= '2018-09-01'
    AND order_purchase_timestamp < '2018-10-01'
GROUP BY
    DATE(order_purchase_timestamp)
ORDER BY
    order_date;

SELECT
    order_status,
    COUNT(*) AS total_orders
FROM
    orders
WHERE
    order_purchase_timestamp >= '2018-09-01'
    AND order_purchase_timestamp < '2018-10-01'
GROUP BY
    order_status
ORDER BY
    total_orders DESC;

SELECT
    strftime ('%Y-%m', order_purchase_timestamp) AS MONTH,
    order_status,
    COUNT(*) AS total_orders
FROM
    orders
WHERE
    order_purchase_timestamp >= '2018-08-01'
    AND order_purchase_timestamp < '2018-10-01'
GROUP BY
    MONTH,
    order_status
ORDER BY
    MONTH,
    total_orders DESC;

SELECT
    STRFTIME ('%Y-%m', order_purchase_timestamp) AS MONTH,
    COUNT(*) AS total_orders
FROM
    orders
WHERE
    order_purchase_timestamp >= '2018-05-01'
    AND order_purchase_timestamp < '2018-10-01'
GROUP BY
    MONTH
ORDER BY
    MONTH;

SELECT
    strftime ('%Y-%m', order_purchase_timestamp) AS MONTH,
    COUNT(*) AS total_orders
FROM
    orders
GROUP BY
    MONTH
ORDER BY
    MONTH;

SELECT
    strftime ('%Y-%m', order_purchase_timestamp) AS MONTH,
    COUNT(*) AS total_orders
FROM
    orders
WHERE
    order_purchase_timestamp >= '2017-01-01'
    AND order_purchase_timestamp < '2018-09-01'
GROUP BY
    MONTH
ORDER BY
    MONTH;

SELECT
    MIN(order_purchase_timestamp) AS first_order,
    MAX(order_purchase_timestamp) AS last_order,
    COUNT(*) AS total_orders
FROM
    orders;

SELECT
    order_status,
    COUNT(*) AS total_orders
FROM
    orders
WHERE
    order_purchase_timestamp >= '2017-01-01'
    AND order_purchase_timestamp < '2018-09-01'
GROUP BY
    order_status
ORDER BY
    total_orders DESC;

SELECT
    COUNT(*) AS total_orders,
    SUM(
        CASE
            WHEN order_status = 'canceled' THEN 1
            ELSE 0
        END
    ) AS canceled_orders,
    ROUND(
        100.0 * SUM(
            CASE
                WHEN order_status = 'canceled' THEN 1
                ELSE 0
            END
        ) / COUNT(*),
        2
    ) AS cancellation_rate
FROM
    orders
WHERE
    order_purchase_timestamp >= '2017-01-01'
    AND order_purchase_timestamp < '2018-09-01';

SELECT
    COUNT(*) AS total_orders,
    SUM(
        CASE
            WHEN order_status IN ('canceled', 'unavailable') THEN 1
            ELSE 0
        END
    ) AS problem_orders
FROM
    orders
WHERE
    order_purchase_timestamp >= '2017-01-01'
    AND order_purchase_timestamp < '2018-09-01';

SELECT
    strftime ('%Y-%m', order_purchase_timestamp) AS MONTH,
    COUNT(*) AS total_orders,
    SUM(
        CASE
            WHEN order_status IN ('canceled', 'unavailable') THEN 1
            ELSE 0
        END
    ) AS problem_orders,
    ROUND(
        100.0 * SUM(
            CASE
                WHEN order_status IN ('canceled', 'unavailable') THEN 1
                ELSE 0
            END
        ) / COUNT(*),
        2
    ) AS problem_rate
FROM
    orders
WHERE
    order_purchase_timestamp >= '2017-01-01'
    AND order_purchase_timestamp < '2018-09-01'
GROUP BY
    MONTH
ORDER BY
    problem_rate DESC;

SELECT
    name
FROM
    sqlite_master
WHERE
    TYPE = 'table'
ORDER BY
    name;

PRAGMA table_info (order_items);

SELECT
    order_id,
    COUNT(*) AS total_items
FROM
    order_items
GROUP BY
    order_id
ORDER BY
    total_items DESC;

SELECT
    order_id,
    COUNT(*) AS total_items,
    COUNT(DISTINCT product_id) AS unique_products
FROM
    order_items
GROUP BY
    order_id
ORDER BY
    unique_products DESC;

WITH
    order_baskets AS (
        SELECT
            order_id,
            COUNT(DISTINCT product_id) AS unique_products
        FROM
            order_items
        GROUP BY
            order_id
    )
SELECT
    *
FROM
    order_baskets
WHERE
    unique_products >= 2
ORDER BY
    unique_products DESC;

WITH
    order_baskets AS (
        SELECT
            order_id,
            COUNT(DISTINCT product_id) AS unique_products
        FROM
            order_items
        GROUP BY
            order_id
    ),
    basket_distribution AS (
        SELECT
            unique_products,
            COUNT(*) AS orders_count
        FROM
            order_baskets
        GROUP BY
            unique_products
    )
SELECT
    *
FROM
    basket_distribution
ORDER BY
    unique_products ASC;

WITH
    order_baskets AS (
        SELECT
            order_id,
            COUNT(DISTINCT product_id) AS unique_products
        FROM
            order_items
        GROUP BY
            order_id
    ),
    basket_distribution AS (
        SELECT
            unique_products,
            COUNT(*) AS order_count
        FROM
            order_baskets
        GROUP BY
            unique_products
    )
SELECT
    unique_products,
    order_count,
    ROUND(order_count * 100.0 / SUM(order_count) OVER (), 2) AS percentage
FROM
    basket_distribution
ORDER BY
    unique_products ASC;

SELECT
    order_id,
    COUNT(*) AS items_count
FROM
    order_items
GROUP BY
    order_id;

SELECT
    a.order_id,
    a.product_id AS product_a,
    b.product_id AS product_b
FROM
    order_items a
    JOIN order_items b ON a.order_id = b.order_id
    AND a.product_id < b.product_id;

SELECT
    a.product_id AS product_a,
    b.product_id AS product_b,
    COUNT(*) AS pair_count
FROM
    order_items a
    JOIN order_items b ON a.order_id = b.order_id
    AND a.product_id < b.product_id
GROUP BY
    a.product_id,
    b.product_id
ORDER BY
    pair_count DESC;

WITH
    total_orders AS (
        SELECT
            COUNT(DISTINCT order_id) AS total_count
        FROM
            orders
        WHERE
            order_status = 'delivered'
            AND order_purchase_timestamp >= '2017-01-01'
            AND order_purchase_timestamp < '2018-09-01'
    ),
    product_pairs AS (
        SELECT
            a.product_id AS product_a,
            b.product_id AS product_b,
            COUNT(DISTINCT a.order_id) AS pair_count
        FROM
            order_items a
            JOIN order_items b ON a.order_id = b.order_id
            AND a.product_id < b.product_id
            JOIN orders o ON a.order_id = o.order_id
        WHERE
            o.order_status = 'delivered'
            AND o.order_purchase_timestamp >= '2017-01-01'
            AND o.order_purchase_timestamp < '2018-09-01'
        GROUP BY
            a.product_id,
            b.product_id
    )
SELECT
    product_a,
    product_b,
    pair_count,
    ROUND(pair_count * 100.0 / total_count, 4) AS support_pct
FROM
    product_pairs
    CROSS JOIN total_orders
ORDER BY
    support_pct DESC;

WITH
    product_orders AS (
        SELECT
            oi.product_id,
            COUNT(DISTINCT oi.order_id) AS order_count
        FROM
            order_items oi
            JOIN orders o ON oi.order_id = o.order_id
        WHERE
            o.order_status = 'delivered'
            AND o.order_purchase_timestamp >= '2017-01-01'
            AND o.order_purchase_timestamp < '2018-09-01'
        GROUP BY
            oi.product_id
    ),
    product_pairs AS (
        SELECT
            a.product_id AS product_a,
            b.product_id AS product_b,
            COUNT(DISTINCT a.order_id) AS pair_count
        FROM
            order_items a
            JOIN order_items b ON a.order_id = b.order_id
            AND a.product_id < b.product_id
            JOIN orders o ON a.order_id = o.order_id
        WHERE
            o.order_status = 'delivered'
            AND o.order_purchase_timestamp >= '2017-01-01'
            AND o.order_purchase_timestamp < '2018-09-01'
        GROUP BY
            a.product_id,
            b.product_id
    ),
    confidence_results AS (
        SELECT
            p.product_a,
            p.product_b,
            p.pair_count,
            po.order_count AS product_a_orders,
            ROUND(p.pair_count * 100.0 / po.order_count, 4) AS confidence_pct
        FROM
            product_pairs p
            JOIN product_orders po ON p.product_a = po.product_id
        UNION ALL
        SELECT
            p.product_b AS product_a,
            p.product_a AS product_b,
            p.pair_count,
            po.order_count AS product_a_orders,
            ROUND(p.pair_count * 100.0 / po.order_count, 4) AS confidence_pct
        FROM
            product_pairs p
            JOIN product_orders po ON p.product_b = po.product_id
    )
SELECT
    *
FROM
    confidence_results
ORDER BY
    confidence_pct DESC,
    pair_count DESC;

WITH
    total_orders AS (
        SELECT
            COUNT(DISTINCT order_id) AS total_count
        FROM
            orders
        WHERE
            order_status = 'delivered'
            AND order_purchase_timestamp >= '2017-01-01'
            AND order_purchase_timestamp < '2018-09-01'
    ),
    product_orders AS (
        SELECT
            oi.product_id,
            COUNT(DISTINCT oi.order_id) AS order_count
        FROM
            order_items oi
            JOIN orders o ON oi.order_id = o.order_id
        WHERE
            o.order_status = 'delivered'
            AND o.order_purchase_timestamp >= '2017-01-01'
            AND o.order_purchase_timestamp < '2018-09-01'
        GROUP BY
            oi.product_id
    ),
    product_pairs AS (
        SELECT
            a.product_id AS product_a,
            b.product_id AS product_b,
            COUNT(DISTINCT a.order_id) AS pair_count
        FROM
            order_items a
            JOIN order_items b ON a.order_id = b.order_id
            AND a.product_id < b.product_id
            JOIN orders o ON a.order_id = o.order_id
        WHERE
            o.order_status = 'delivered'
            AND o.order_purchase_timestamp >= '2017-01-01'
            AND o.order_purchase_timestamp < '2018-09-01'
        GROUP BY
            a.product_id,
            b.product_id
    )
SELECT
    p.product_a,
    p.product_b,
    p.pair_count,
    pa.order_count AS orders_a,
    pb.order_count AS orders_b,
    ROUND(
        p.pair_count * 1.0 * t.total_count / (pa.order_count * pb.order_count),
        4
    ) AS lift
FROM
    product_pairs p
    JOIN product_orders pa ON p.product_a = pa.product_id
    JOIN product_orders pb ON p.product_b = pb.product_id
    CROSS JOIN total_orders t
ORDER BY
    lift DESC,
    p.pair_count DESC;

WITH
    total_orders AS (
        SELECT
            COUNT(DISTINCT order_id) AS total_count
        FROM
            orders
        WHERE
            order_status = 'delivered'
            AND order_purchase_timestamp >= '2017-01-01'
            AND order_purchase_timestamp < '2018-09-01'
    ),
    product_orders AS (
        SELECT
            oi.product_id,
            COUNT(DISTINCT oi.order_id) AS order_count
        FROM
            order_items oi
            JOIN orders o ON oi.order_id = o.order_id
        WHERE
            o.order_status = 'delivered'
            AND o.order_purchase_timestamp >= '2017-01-01'
            AND o.order_purchase_timestamp < '2018-09-01'
        GROUP BY
            oi.product_id
    ),
    product_pairs AS (
        SELECT
            a.product_id AS product_a,
            b.product_id AS product_b,
            COUNT(DISTINCT a.order_id) AS pair_count
        FROM
            order_items a
            JOIN order_items b ON a.order_id = b.order_id
            AND a.product_id < b.product_id
            JOIN orders o ON a.order_id = o.order_id
        WHERE
            o.order_status = 'delivered'
            AND o.order_purchase_timestamp >= '2017-01-01'
            AND o.order_purchase_timestamp < '2018-09-01'
        GROUP BY
            a.product_id,
            b.product_id
        HAVING
            COUNT(DISTINCT a.order_id) >= 5
    )
SELECT
    p.product_a,
    p.product_b,
    p.pair_count,
    pa.order_count AS orders_a,
    pb.order_count AS orders_b,
    ROUND(
        p.pair_count * 1.0 * t.total_count / (pa.order_count * pb.order_count),
        4
    ) AS lift
FROM
    product_pairs p
    JOIN product_orders pa ON p.product_a = pa.product_id
    JOIN product_orders pb ON p.product_b = pb.product_id
    CROSS JOIN total_orders t
ORDER BY
    lift DESC,
    p.pair_count DESC;

WITH
    total_orders AS (
        SELECT
            COUNT(DISTINCT order_id) AS total_count
        FROM
            orders
        WHERE
            order_status = 'delivered'
            AND order_purchase_timestamp >= '2017-01-01'
            AND order_purchase_timestamp < '2018-09-01'
    ),
    product_orders AS (
        SELECT
            oi.product_id,
            COUNT(DISTINCT oi.order_id) AS order_count
        FROM
            order_items oi
            JOIN orders o ON oi.order_id = o.order_id
        WHERE
            o.order_status = 'delivered'
            AND o.order_purchase_timestamp >= '2017-01-01'
            AND o.order_purchase_timestamp < '2018-09-01'
        GROUP BY
            oi.product_id
    ),
    product_pairs AS (
        SELECT
            a.product_id AS product_a,
            b.product_id AS product_b,
            COUNT(DISTINCT a.order_id) AS pair_count
        FROM
            order_items a
            JOIN order_items b ON a.order_id = b.order_id
            AND a.product_id < b.product_id
            JOIN orders o ON a.order_id = o.order_id
        WHERE
            o.order_status = 'delivered'
            AND o.order_purchase_timestamp >= '2017-01-01'
            AND o.order_purchase_timestamp < '2018-09-01'
        GROUP BY
            a.product_id,
            b.product_id
        HAVING
            COUNT(DISTINCT a.order_id) >= 3
    )
SELECT
    p.product_a,
    p.product_b,
    p.pair_count,
    pa.order_count AS orders_a,
    pb.order_count AS orders_b,
    ROUND(
        p.pair_count * 1.0 * t.total_count / (pa.order_count * pb.order_count),
        4
    ) AS lift
FROM
    product_pairs p
    JOIN product_orders pa ON p.product_a = pa.product_id
    JOIN product_orders pb ON p.product_b = pb.product_id
    CROSS JOIN total_orders t
ORDER BY
    lift DESC,
    p.pair_count DESC;

WITH
    total_orders AS (
        SELECT
            COUNT(DISTINCT order_id) AS total_count
        FROM
            orders
        WHERE
            order_status = 'delivered'
            AND order_purchase_timestamp >= '2017-01-01'
            AND order_purchase_timestamp < '2018-09-01'
    ),
    product_orders AS (
        SELECT
            oi.product_id,
            COUNT(DISTINCT oi.order_id) AS order_count
        FROM
            order_items oi
            JOIN orders o ON oi.order_id = o.order_id
        WHERE
            o.order_status = 'delivered'
            AND o.order_purchase_timestamp >= '2017-01-01'
            AND o.order_purchase_timestamp < '2018-09-01'
        GROUP BY
            oi.product_id
    ),
    product_pairs AS (
        SELECT
            a.product_id AS product_a,
            b.product_id AS product_b,
            COUNT(DISTINCT a.order_id) AS pair_count
        FROM
            order_items a
            JOIN order_items b ON a.order_id = b.order_id
            AND a.product_id < b.product_id
            JOIN orders o ON a.order_id = o.order_id
        WHERE
            o.order_status = 'delivered'
            AND o.order_purchase_timestamp >= '2017-01-01'
            AND o.order_purchase_timestamp < '2018-09-01'
        GROUP BY
            a.product_id,
            b.product_id
    )
SELECT
    pair_count,
    COUNT(*) AS number_of_pairs
FROM
    product_pairs
GROUP BY
    pair_count
ORDER BY
    pair_count ASC;

WITH
    total_orders AS (
        SELECT
            COUNT(DISTINCT order_id) AS total_count
        FROM
            orders
        WHERE
            order_status = 'delivered'
            AND order_purchase_timestamp >= '2017-01-01'
            AND order_purchase_timestamp < '2018-09-01'
    ),
    product_orders AS (
        SELECT
            oi.product_id,
            COUNT(DISTINCT oi.order_id) AS order_count
        FROM
            order_items oi
            JOIN orders o ON oi.order_id = o.order_id
        WHERE
            o.order_status = 'delivered'
            AND o.order_purchase_timestamp >= '2017-01-01'
            AND o.order_purchase_timestamp < '2018-09-01'
        GROUP BY
            oi.product_id
    ),
    product_pairs AS (
        SELECT
            a.product_id AS product_a,
            b.product_id AS product_b,
            COUNT(DISTINCT a.order_id) AS pair_count
        FROM
            order_items a
            JOIN order_items b ON a.order_id = b.order_id
            AND a.product_id < b.product_id
            JOIN orders o ON a.order_id = o.order_id
        WHERE
            o.order_status = 'delivered'
            AND o.order_purchase_timestamp >= '2017-01-01'
            AND o.order_purchase_timestamp < '2018-09-01'
        GROUP BY
            a.product_id,
            b.product_id
    )
SELECT
    pair_count,
    COUNT(*) AS numbers_of_pairs,
    SUM(COUNT(*)) OVER (
        ORDER BY
            pair_count DESC
    ) AS pairs_at_least
FROM
    product_pairs
GROUP BY
    pair_count
ORDER BY
    pair_count DESC;

WITH
    basket_sizes AS (
        SELECT
            oi.order_id,
            COUNT(DISTINCT product_id) AS product_count
        FROM
            order_items oi
            JOIN orders o ON oi.order_id = o.order_id
        WHERE
            o.order_status = 'delivered'
            AND o.order_purchase_timestamp >= '2017-01-01'
            AND o.order_purchase_timestamp < '2018-09-01'
        GROUP BY
            oi.order_id
    )
SELECT
    product_count,
    COUNT(*) AS number_of_orders
FROM
    basket_sizes
GROUP BY
    product_count
ORDER BY
    product_count ASC;

WITH
    order_categories AS (
        SELECT DISTINCT
            oi.order_id,
            p.product_category_name
        FROM
            order_items oi
            JOIN products p ON oi.product_id = p.product_id
            JOIN orders o ON oi.order_id = o.order_id
        WHERE
            o.order_status = 'delivered'
            AND o.order_purchase_timestamp >= '2017-01-01'
            AND o.order_purchase_timestamp < '2018-09-01'
            AND p.product_category_name IS NOT NULL
    ),
    category_pairs AS (
        SELECT
            a.product_category_name AS category_a,
            b.product_category_name AS category_b,
            COUNT(*) AS pair_count
        FROM
            order_categories a
            JOIN order_categories b ON a.order_id = b.order_id
            AND a.product_category_name < b.product_category_name
        GROUP BY
            a.product_category_name,
            b.product_category_name
    )
SELECT
    category_a,
    category_b,
    pair_count
FROM
    category_pairs
ORDER BY
    pair_count DESC;

WITH
    total_orders AS (
        SELECT
            COUNT(*) AS total_count
        FROM
            orders
        WHERE
            order_status = 'delivered'
            AND order_purchase_timestamp >= '2017-01-01'
            AND order_purchase_timestamp < '2018-09-01'
    ),
    order_categories AS (
        SELECT DISTINCT
            oi.order_id,
            p.product_category_name
        FROM
            order_items oi
            JOIN products p ON oi.product_id = p.product_id
            JOIN orders o ON oi.order_id = o.order_id
        WHERE
            o.order_status = 'delivered'
            AND o.order_purchase_timestamp >= '2017-01-01'
            AND o.order_purchase_timestamp < '2018-09-01'
            AND p.product_category_name IS NOT NULL
    ),
    category_orders AS (
        SELECT
            product_category_name,
            COUNT(*) AS order_count
        FROM
            order_categories
        GROUP BY
            product_category_name
    ),
    category_pairs AS (
        SELECT
            a.product_category_name AS category_a,
            b.product_category_name AS category_b,
            COUNT(*) AS pair_count
        FROM
            order_categories a
            JOIN order_categories b ON a.order_id = b.order_id
            AND a.product_category_name < b.product_category_name
        GROUP BY
            a.product_category_name,
            b.product_category_name
    ),
    pair_metrics AS (
        SELECT
            cp.category_a,
            cp.category_b,
            cp.pair_count,
            ROUND(
                cp.pair_count * 1.0 * t.total_count / (ca.order_count * 1.0 * cb.order_count),
                3
            ) AS lift
        FROM
            category_pairs cp
            JOIN category_orders ca ON cp.category_a = ca.product_category_name
            JOIN category_orders cb ON cp.category_b = cb.product_category_name
            CROSS JOIN total_orders t
    ),
    thresholds AS (
        SELECT
            2 AS min_pair_count
        UNION ALL
        SELECT
            3
        UNION ALL
        SELECT
            5
        UNION ALL
        SELECT
            10
    )
SELECT
    th.min_pair_count,
    COUNT(pm.pair_count) AS pairs_with_lift_above_1
FROM
    thresholds th
    LEFT JOIN pair_metrics pm ON pm.pair_count >= th.min_pair_count
    AND pm.lift > 1
GROUP BY
    th.min_pair_count
ORDER BY
    th.min_pair_count;

SELECT
    COUNT(*) AS total_orders,
    SUM(
        CASE
            WHEN order_status IS NULL THEN 1
            ELSE 0
        END
    ) AS null_status_count,
    SUM(
        CASE
            WHEN order_purchase_timestamp IS NULL THEN 1
            ELSE 0
        END
    ) AS null_purchase_date_count
FROM
    orders;

SELECT
    COUNT(*) AS total_rows,
    COUNT(DISTINCT order_id) AS unique_orders
FROM
    orders;

SELECT
    COUNT(*) AS orphan_items
FROM
    order_items oi
    LEFT JOIN orders o ON oi.order_id = o.order_id
WHERE
    o.order_id IS NULL;

WITH
    basket_sizes AS (
        SELECT
            oi.order_id,
            COUNT(DISTINCT oi.product_id) AS product_count
        FROM
            order_items oi
            INNER JOIN orders o ON oi.order_id = o.order_id
        WHERE
            o.order_status = 'delivered'
            AND o.order_purchase_timestamp >= '2017-01-01'
            AND o.order_purchase_timestamp < '2018-09-01'
        GROUP BY
            oi.order_id
    )
SELECT
    COUNT(*) AS total_baskets,
    SUM(
        CASE
            WHEN product_count = 1 THEN 1
            ELSE 0
        END
    ) AS single_product_baskets,
    SUM(
        CASE
            WHEN product_count > 1 THEN 1
            ELSE 0
        END
    ) AS multi_product_baskets,
    ROUND(
        100.0 * SUM(
            CASE
                WHEN product_count = 1 THEN 1
                ELSE 0
            END
        ) / COUNT(*),
        2
    ) AS single_product_pct,
    ROUND(
        100.0 * SUM(
            CASE
                WHEN product_count > 1 THEN 1
                ELSE 0
            END
        ) / COUNT(*),
        2
    ) AS multi_product_pct
FROM
    basket_sizes;

WITH
    quality_checks AS (
        SELECT
            'orders_total' AS metric,
            COUNT(*) AS value
        FROM
            orders
        UNION ALL
        SELECT
            'orders_missing_id',
            COUNT(*)
        FROM
            orders
        WHERE
            order_id IS NULL
        UNION ALL
        SELECT
            'orders_duplicate_ids',
            COUNT(*) - COUNT(DISTINCT order_id)
        FROM
            orders
        UNION ALL
        SELECT
            'orders_missing_status',
            COUNT(*)
        FROM
            orders
        WHERE
            order_status IS NULL
        UNION ALL
        SELECT
            'orders_missing_purchase_date',
            COUNT(*)
        FROM
            orders
        WHERE
            order_purchase_timestamp IS NULL
        UNION ALL
        SELECT
            'order_items_total',
            COUNT(*)
        FROM
            order_items
        UNION ALL
        SELECT
            'order_items_missing_product_id',
            COUNT(*)
        FROM
            order_items
        WHERE
            product_id IS NULL
        UNION ALL
        SELECT
            'order_items_missing_order_id',
            COUNT(*)
        FROM
            order_items
        WHERE
            order_id IS NULL
        UNION ALL
        SELECT
            'orphan_order_items',
            COUNT(*)
        FROM
            order_items oi
            LEFT JOIN orders o ON oi.order_id = o.order_id
        WHERE
            o.order_id IS NULL
        UNION ALL
        SELECT
            'orphan_product_references',
            COUNT(*)
        FROM
            order_items oi
            LEFT JOIN products p ON oi.product_id = p.product_id
        WHERE
            p.product_id IS NULL
        UNION ALL
        SELECT
            'products_total',
            COUNT(*)
        FROM
            products
        UNION ALL
        SELECT
            'products_missing_category',
            COUNT(*)
        FROM
            products
        WHERE
            product_category_name IS NULL
        UNION ALL
        SELECT
            'products_duplicate_ids',
            COUNT(*) - COUNT(DISTINCT product_id)
        FROM
            products
    )
SELECT
    metric,
    value
FROM
    quality_checks
ORDER BY
    metric;

WITH
    valid_orders AS (
        SELECT
            order_id
        FROM
            orders
        WHERE
            order_status = 'delivered'
            AND order_purchase_timestamp >= '2017-01-01'
            AND order_purchase_timestamp < '2018-09-01'
    ),
    order_baskets AS (
        SELECT
            oi.order_id,
            COUNT(*) AS item_count,
            COUNT(DISTINCT oi.product_id) AS unique_products,
            SUM(oi.price) AS basket_revenue,
            SUM(oi.freight_value) AS freight_revenue
        FROM
            order_items oi
            JOIN valid_orders vo ON oi.order_id = vo.order_id
        GROUP BY
            oi.order_id
    ),
    basket_summary AS (
        SELECT
            COUNT(*) AS total_baskets,
            SUM(item_count) AS total_items,
            SUM(basket_revenue) AS total_revenue,
            SUM(freight_revenue) AS total_freight,
            AVG(basket_revenue) AS avg_basket_value,
            AVG(item_count * 1.0) AS avg_items_per_basket,
            AVG(unique_products * 1.0) AS avg_unique_products,
            SUM(
                CASE
                    WHEN unique_products = 1 THEN 1
                    ELSE 0
                END
            ) AS single_product_baskets,
            SUM(
                CASE
                    WHEN unique_products > 1 THEN 1
                    ELSE 0
                END
            ) AS multi_product_baskets
        FROM
            order_baskets
    ),
    final_metrics AS (
        SELECT
            'total_delivered_orders' AS metric,
            COUNT(*) * 1.0 AS value
        FROM
            valid_orders
        UNION ALL
        SELECT
            'total_baskets',
            total_baskets * 1.0
        FROM
            basket_summary
        UNION ALL
        SELECT
            'total_items_sold',
            total_items * 1.0
        FROM
            basket_summary
        UNION ALL
        SELECT
            'total_product_revenue',
            ROUND(total_revenue, 2)
        FROM
            basket_summary
        UNION ALL
        SELECT
            'total_freight_revenue',
            ROUND(total_freight, 2)
        FROM
            basket_summary
        UNION ALL
        SELECT
            'average_basket_value',
            ROUND(avg_basket_value, 2)
        FROM
            basket_summary
        UNION ALL
        SELECT
            'average_items_per_basket',
            ROUND(avg_items_per_basket, 2)
        FROM
            basket_summary
        UNION ALL
        SELECT
            'average_unique_products_per_basket',
            ROUND(avg_unique_products, 2)
        FROM
            basket_summary
        UNION ALL
        SELECT
            'single_product_baskets',
            single_product_baskets * 1.0
        FROM
            basket_summary
        UNION ALL
        SELECT
            'multi_product_baskets',
            multi_product_baskets * 1.0
        FROM
            basket_summary
        UNION ALL
        SELECT
            'single_product_basket_pct',
            ROUND(
                100.0 * single_product_baskets / NULLIF(total_baskets, 0),
                2
            )
        FROM
            basket_summary
        UNION ALL
        SELECT
            'multi_product_basket_pct',
            ROUND(
                100.0 * multi_product_baskets / NULLIF(total_baskets, 0),
                2
            )
        FROM
            basket_summary
    )
SELECT
    metric,
    value
FROM
    final_metrics
ORDER BY
    metric;
