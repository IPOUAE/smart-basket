-- Final independent checks. Older SQL and exports retain their original definitions.

-- check: growth
WITH RECURSIVE calendar(month) AS (
    SELECT date(:start, 'start of month')
    UNION ALL SELECT date(month, '+1 month') FROM calendar WHERE date(month, '+1 month') < :end
), actual AS (
    SELECT date(order_purchase_timestamp, 'start of month') AS month, COUNT(*) AS orders
    FROM orders WHERE order_purchase_timestamp >= :start AND order_purchase_timestamp < :end
    GROUP BY 1
), periods AS (
    SELECT calendar.month, COALESCE(actual.orders, 0) AS orders FROM calendar LEFT JOIN actual USING (month)
), compared AS (
    SELECT month, orders,
           LAG(orders, 1) OVER (ORDER BY month) AS previous,
           LAG(orders, 12) OVER (ORDER BY month) AS year_ago
    FROM periods
)
SELECT substr(month, 1, 7) AS month, orders, previous, year_ago,
       orders * 1.0 / NULLIF(previous, 0) - 1 AS growth,
       orders * 1.0 / NULLIF(year_ago, 0) - 1 AS yoy
FROM compared ORDER BY month;

-- check: basket_bins
WITH counts AS (
    SELECT COUNT(*) AS positions, COUNT(DISTINCT i.product_id) AS products
    FROM orders o JOIN order_items i ON o.order_id = i.order_id
    WHERE o.order_purchase_timestamp >= :start AND o.order_purchase_timestamp < :end
      AND o.order_status = 'delivered'
    GROUP BY o.order_id
), bins AS (
    SELECT 'units' AS measure, min(positions, 5) AS size, COUNT(*) AS orders FROM counts GROUP BY 2
    UNION ALL
    SELECT 'unique_products' AS measure, min(products, 5) AS size, COUNT(*) AS orders FROM counts GROUP BY 2
), measures(measure) AS (VALUES ('units'), ('unique_products')),
sizes(size) AS (VALUES (1), (2), (3), (4), (5))
SELECT measures.measure, sizes.size, COALESCE(orders, 0) AS orders,
       COALESCE(orders * 1.0 / NULLIF((SELECT COUNT(*) FROM counts), 0), 0.0) AS share
FROM measures CROSS JOIN sizes LEFT JOIN bins ON bins.measure = measures.measure AND bins.size = sizes.size
ORDER BY measures.measure, sizes.size;

-- check: timing_summary
WITH delivered AS (
    SELECT order_id, order_purchase_timestamp AS purchased, order_delivered_customer_date AS received,
           order_estimated_delivery_date AS estimated
    FROM orders WHERE order_status = 'delivered'
      AND order_purchase_timestamp >= :start AND order_purchase_timestamp < :end
), review_rank AS (
    SELECT r.order_id, r.review_score, ROW_NUMBER() OVER (
        PARTITION BY r.order_id ORDER BY r.review_answer_timestamp DESC, r.review_id DESC, r.review_score DESC
    ) AS sequence
    FROM order_reviews r JOIN delivered d USING (order_id)
    WHERE r.review_score BETWEEN 1 AND 5 AND datetime(r.review_answer_timestamp) IS NOT NULL AND r.review_id IS NOT NULL
), per_order AS (
    SELECT CASE WHEN datetime(received) IS NULL OR datetime(estimated) IS NULL OR datetime(received) < datetime(purchased)
                THEN 'Timing unavailable'
                WHEN date(received) > date(estimated) THEN 'Late' ELSE 'On time or early' END AS timing,
           (unixepoch(received) - unixepoch(purchased)) / 86400.0 AS elapsed,
           r.review_score
    FROM delivered d LEFT JOIN review_rank r ON d.order_id = r.order_id AND r.sequence = 1
), duration_rank AS (
    SELECT timing, elapsed, ROW_NUMBER() OVER (PARTITION BY timing ORDER BY elapsed) AS rn,
           COUNT(*) OVER (PARTITION BY timing) AS n
    FROM per_order WHERE timing <> 'Timing unavailable'
), median AS (
    SELECT timing, AVG(elapsed) AS median_days FROM duration_rank WHERE rn IN ((n + 1) / 2, (n + 2) / 2)
    GROUP BY timing
), totals AS (
    SELECT timing, COUNT(*) AS orders, COUNT(review_score) AS reviews,
           SUM(CASE WHEN review_score BETWEEN 1 AND 2 THEN 1 ELSE 0 END) AS low_reviews,
           AVG(review_score) AS average_score
    FROM per_order GROUP BY timing
)
SELECT timing, orders, reviews, low_reviews, average_score, median_days,
       low_reviews * 1.0 / NULLIF(reviews, 0) AS low_share,
       reviews * 1.0 / orders AS review_coverage
FROM totals LEFT JOIN median USING(timing) ORDER BY timing;
