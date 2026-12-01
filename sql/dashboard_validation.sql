-- Independent dashboard reconciliation against the original SQLite database.
-- src.validate_research supplies :start and :end (exclusive).

-- check: monthly_orders
WITH RECURSIVE calendar(month) AS (
    SELECT date(:start, 'start of month') WHERE :start < :end
    UNION ALL SELECT date(month, '+1 month') FROM calendar WHERE date(month, '+1 month') < :end
), actual AS (
    SELECT date(order_purchase_timestamp, 'start of month') AS month, COUNT(*) AS orders
    FROM orders WHERE order_purchase_timestamp >= :start AND order_purchase_timestamp < :end GROUP BY 1
)
SELECT substr(month, 1, 7) AS month, COALESCE(orders, 0) AS orders
FROM calendar LEFT JOIN actual USING (month) ORDER BY month;

-- check: status
SELECT order_status AS status, COUNT(*) AS orders
FROM orders
WHERE order_purchase_timestamp >= :start AND order_purchase_timestamp < :end
GROUP BY status ORDER BY status;

-- check: monthly_sales
WITH RECURSIVE calendar(month) AS (
    SELECT date(:start, 'start of month') WHERE :start < :end
    UNION ALL SELECT date(month, '+1 month') FROM calendar WHERE date(month, '+1 month') < :end
), actual AS (
    SELECT date(o.order_purchase_timestamp, 'start of month') AS month,
           SUM(CAST(ROUND(i.price * 100) AS INTEGER)) AS value_cents,
           COUNT(DISTINCT o.order_id) AS orders, COUNT(*) AS item_lines
    FROM orders o JOIN order_items i USING (order_id)
    WHERE o.order_status = 'delivered' AND o.order_purchase_timestamp >= :start AND o.order_purchase_timestamp < :end
    GROUP BY 1
)
SELECT substr(month, 1, 7) AS month, COALESCE(value_cents, 0) AS value_cents,
       COALESCE(orders, 0) AS orders, COALESCE(item_lines, 0) AS item_lines
FROM calendar LEFT JOIN actual USING (month) ORDER BY month;

-- check: category_sales
SELECT p.product_category_name AS category_code,
       SUM(CAST(ROUND(i.price * 100) AS INTEGER)) AS value_cents, COUNT(*) AS item_lines,
       COUNT(DISTINCT o.order_id) AS orders
FROM orders o JOIN order_items i ON i.order_id = o.order_id
LEFT JOIN products p ON p.product_id = i.product_id
WHERE o.order_status = 'delivered' AND o.order_purchase_timestamp >= :start AND o.order_purchase_timestamp < :end
GROUP BY p.product_category_name;

-- check: product_sales
SELECT i.product_id, SUM(CAST(ROUND(i.price * 100) AS INTEGER)) AS value_cents,
       COUNT(*) AS item_lines, COUNT(DISTINCT o.order_id) AS orders
FROM orders o JOIN order_items i ON i.order_id = o.order_id
WHERE o.order_status = 'delivered' AND o.order_purchase_timestamp >= :start AND o.order_purchase_timestamp < :end
GROUP BY i.product_id;

-- check: baskets
SELECT o.order_id, COUNT(*) AS units, COUNT(DISTINCT i.product_id) AS unique_products
FROM orders o JOIN order_items i ON i.order_id = o.order_id
WHERE o.order_status = 'delivered' AND o.order_purchase_timestamp >= :start AND o.order_purchase_timestamp < :end
GROUP BY o.order_id ORDER BY o.order_id;

-- check: product_associations
WITH cohort AS (
    SELECT order_id, substr(order_purchase_timestamp, 1, 4) AS year FROM orders
    WHERE order_status = 'delivered' AND order_purchase_timestamp >= :start AND order_purchase_timestamp < :end
), presence AS (
    SELECT DISTINCT c.order_id, c.year, i.product_id AS item
    FROM cohort c JOIN order_items i ON c.order_id = i.order_id
), marginal AS (
    SELECT item, COUNT(*) AS orders FROM presence GROUP BY item
), paired AS (
    SELECT a.item AS item_a, b.item AS item_b, COUNT(*) AS pair_count,
           SUM(a.year = '2017') AS shared_2017, SUM(a.year = '2018') AS shared_2018
    FROM presence a JOIN presence b ON a.order_id = b.order_id AND a.item < b.item
    GROUP BY a.item, b.item
)
SELECT paired.*, a.orders AS orders_a, b.orders AS orders_b,
       1.0 * pair_count / (SELECT COUNT(*) FROM cohort) AS support,
       1.0 * pair_count / a.orders AS confidence_ab, 1.0 * pair_count / b.orders AS confidence_ba,
       1.0 * pair_count * (SELECT COUNT(*) FROM cohort) / (a.orders * b.orders) AS lift
FROM paired JOIN marginal a ON a.item = item_a JOIN marginal b ON b.item = item_b;

-- check: category_associations
WITH cohort AS (
    SELECT order_id, substr(order_purchase_timestamp, 1, 4) AS year FROM orders
    WHERE order_status = 'delivered' AND order_purchase_timestamp >= :start AND order_purchase_timestamp < :end
), presence AS (
    SELECT DISTINCT c.order_id, c.year, p.product_category_name AS item
    FROM cohort c JOIN order_items i ON c.order_id = i.order_id JOIN products p ON p.product_id = i.product_id
    WHERE p.product_category_name IS NOT NULL
), marginal AS (
    SELECT item, COUNT(*) AS orders FROM presence GROUP BY item
), paired AS (
    SELECT a.item AS item_a, b.item AS item_b, COUNT(*) AS pair_count,
           SUM(a.year = '2017') AS shared_2017, SUM(a.year = '2018') AS shared_2018
    FROM presence a JOIN presence b ON a.order_id = b.order_id AND a.item < b.item
    GROUP BY a.item, b.item
)
SELECT paired.*, a.orders AS orders_a, b.orders AS orders_b,
       1.0 * pair_count / (SELECT COUNT(*) FROM cohort) AS support,
       1.0 * pair_count / a.orders AS confidence_ab, 1.0 * pair_count / b.orders AS confidence_ba,
       1.0 * pair_count * (SELECT COUNT(*) FROM cohort) / (a.orders * b.orders) AS lift
FROM paired JOIN marginal a ON a.item = item_a JOIN marginal b ON b.item = item_b;

-- check: reviews
WITH cohort AS (
    SELECT order_id, order_purchase_timestamp AS purchase, order_delivered_customer_date AS received,
           order_estimated_delivery_date AS estimate
    FROM orders
    WHERE order_status = 'delivered' AND order_purchase_timestamp >= :start AND order_purchase_timestamp < :end
), ranked AS (
    SELECT c.order_id, r.review_score, r.review_answer_timestamp,
           ROW_NUMBER() OVER (
               PARTITION BY c.order_id ORDER BY r.review_answer_timestamp DESC, r.review_id DESC, r.review_score DESC
           ) AS rn
    FROM cohort c JOIN order_reviews r ON c.order_id = r.order_id
    WHERE r.review_score IN (1, 2, 3, 4, 5) AND datetime(r.review_answer_timestamp) IS NOT NULL AND r.review_id IS NOT NULL
)
SELECT c.order_id,
       CASE WHEN datetime(received) IS NULL OR datetime(estimate) IS NULL OR datetime(received) < datetime(purchase)
            THEN 'Timing unavailable'
            WHEN date(received) > date(estimate) THEN 'Late' ELSE 'On time or early' END AS timing,
       r.review_score,
       CASE WHEN r.review_score IS NULL THEN 'No valid review'
            WHEN datetime(received) IS NULL OR datetime(received) < datetime(purchase) THEN 'Receipt time unavailable'
            WHEN datetime(r.review_answer_timestamp) < datetime(received) THEN 'Before receipt'
            ELSE 'At or after receipt' END AS review_phase
FROM cohort c LEFT JOIN ranked r ON r.order_id = c.order_id AND r.rn = 1 ORDER BY c.order_id;

-- check: integrity
SELECT
    (SELECT COUNT(*) FROM orders) AS orders,
    (SELECT COUNT(*) FROM orders GROUP BY order_id HAVING COUNT(*) > 1 LIMIT 1) IS NULL AS unique_orders,
    (SELECT COUNT(*) FROM order_items GROUP BY order_id, order_item_id HAVING COUNT(*) > 1 LIMIT 1) IS NULL AS unique_item_keys,
    (SELECT COUNT(*) FROM products GROUP BY product_id HAVING COUNT(*) > 1 LIMIT 1) IS NULL AS unique_products,
    (SELECT COUNT(*) FROM product_category_name_translation GROUP BY product_category_name HAVING COUNT(*) > 1 LIMIT 1)
        IS NULL AS unique_translation_keys,
    (SELECT COUNT(*) FROM order_items i LEFT JOIN orders o ON i.order_id = o.order_id WHERE o.order_id IS NULL) AS orphan_orders,
    (SELECT COUNT(*) FROM order_items i LEFT JOIN products p ON i.product_id = p.product_id WHERE p.product_id IS NULL) AS orphan_products,
    (SELECT COUNT(*) FROM order_payments GROUP BY order_id, payment_sequential HAVING COUNT(*) > 1 LIMIT 1)
        IS NULL AS unique_payment_keys,
    (SELECT COUNT(*) FROM (SELECT order_id FROM order_payments GROUP BY order_id HAVING COUNT(*) > 1)) AS orders_with_multiple_payments,
    (SELECT COUNT(*) FROM order_reviews r LEFT JOIN orders o ON r.order_id = o.order_id WHERE o.order_id IS NULL) AS orphan_review_rows,
    (SELECT COUNT(*) FROM orders WHERE datetime(order_purchase_timestamp) IS NULL) AS invalid_purchase_timestamps;
