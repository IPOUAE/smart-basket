-- These corrections use the full legacy snapshot. Current analytic queries use the scoped cohort.

-- check: historical_pair_frequency_corrected
WITH presence AS (
    SELECT DISTINCT order_id, product_id FROM order_items
)
SELECT a.product_id AS product_a, b.product_id AS product_b, COUNT(*) AS shared_orders
FROM presence a JOIN presence b ON a.order_id = b.order_id AND a.product_id < b.product_id
GROUP BY a.product_id, b.product_id
ORDER BY shared_orders DESC, product_a, product_b;

-- check: historical_monthly_growth_corrected
WITH RECURSIVE bounds AS (
    SELECT date(MIN(order_purchase_timestamp), 'start of month') AS first_month,
           date(MAX(order_purchase_timestamp), 'start of month') AS last_month FROM orders
), calendar(month) AS (
    SELECT first_month FROM bounds WHERE first_month IS NOT NULL
    UNION ALL SELECT date(month, '+1 month') FROM calendar, bounds WHERE month < last_month
), actual AS (
    SELECT date(order_purchase_timestamp, 'start of month') AS month, COUNT(*) AS orders FROM orders GROUP BY 1
), prior AS (
    SELECT month, COALESCE(orders, 0) AS orders, LAG(COALESCE(orders, 0)) OVER (ORDER BY month) AS previous_orders
    FROM calendar LEFT JOIN actual USING (month)
)
SELECT month, orders, previous_orders, orders * 1.0 / NULLIF(previous_orders, 0) - 1 AS mom FROM prior ORDER BY month;

-- check: category_thresholds
WITH cohort AS (
    SELECT order_id FROM orders
    WHERE order_status = 'delivered' AND order_purchase_timestamp >= :start AND order_purchase_timestamp < :end
), presence AS (
    SELECT DISTINCT order_id, product_category_name AS item
    FROM cohort JOIN order_items USING (order_id) JOIN products USING (product_id)
    WHERE product_category_name IS NOT NULL
), marginals AS (
    SELECT item, COUNT(*) AS orders FROM presence GROUP BY item
), pairs AS (
    SELECT a.item AS a, b.item AS b, COUNT(*) AS shared
    FROM presence a JOIN presence b ON a.order_id = b.order_id AND a.item < b.item GROUP BY 1, 2
), thresholds(min_shared) AS (VALUES (2), (3), (5), (10)),
positive AS (
    SELECT shared FROM pairs JOIN marginals a ON a.item = pairs.a JOIN marginals b ON b.item = pairs.b
    WHERE shared * (SELECT COUNT(*) FROM cohort) > a.orders * b.orders
)
SELECT min_shared, COUNT(shared) AS pairs_above_one
FROM thresholds LEFT JOIN positive ON shared >= min_shared GROUP BY min_shared ORDER BY min_shared;
