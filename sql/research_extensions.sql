-- check: customer_cohorts
WITH RECURSIVE bounds(first_month, after_last) AS (
    SELECT CASE WHEN date(:start) = date(:start, 'start of month')
                THEN date(:start) ELSE date(:start, 'start of month', '+1 month') END,
           date(:end, 'start of month')
), months(month) AS (
    SELECT first_month FROM bounds WHERE first_month < after_last
    UNION ALL
    SELECT date(month, '+1 month') FROM months, bounds WHERE date(month, '+1 month') < after_last
), item_orders AS MATERIALIZED (
    SELECT DISTINCT order_id FROM order_items
), history AS (
    SELECT DISTINCT c.customer_unique_id AS buyer, date(o.order_purchase_timestamp, 'start of month') AS month
    FROM orders o JOIN customers c USING (customer_id) JOIN item_orders USING (order_id) CROSS JOIN bounds
    WHERE o.order_status = 'delivered' AND o.order_purchase_timestamp < after_last
), first_purchase AS (
    SELECT buyer, MIN(month) AS cohort FROM history GROUP BY buyer
), cohort_size AS (
    SELECT cohort, COUNT(*) AS size FROM first_purchase GROUP BY cohort
), cohort_activity AS (
    SELECT cohort, month, COUNT(*) AS buyers FROM history JOIN first_purchase USING (buyer) GROUP BY cohort, month
), grid AS (
    SELECT m.month AS cohort_month, r.month AS offset_month,
           (CAST(strftime('%Y', r.month) AS INTEGER) - CAST(strftime('%Y', first_month) AS INTEGER)) * 12
                + CAST(strftime('%m', r.month) AS INTEGER) - CAST(strftime('%m', first_month) AS INTEGER) AS offset
    FROM months m CROSS JOIN months r CROSS JOIN bounds
)
SELECT cohort_month, offset, date(cohort_month, '+' || offset || ' months') < after_last AS observed,
       COALESCE(size, 0) AS cohort_size,
       CASE WHEN date(cohort_month, '+' || offset || ' months') < after_last THEN COALESCE(buyers, 0) END AS buyers,
       CASE WHEN date(cohort_month, '+' || offset || ' months') < after_last
            THEN COALESCE(buyers, 0) * 1.0 / NULLIF(size, 0) END AS retention
FROM grid CROSS JOIN bounds
LEFT JOIN cohort_size ON cohort_size.cohort = cohort_month
LEFT JOIN cohort_activity ON cohort_activity.cohort = cohort_month
                         AND cohort_activity.month = date(cohort_month, '+' || offset || ' months')
ORDER BY cohort_month, offset;

-- check: customer_window
WITH bounds(first_month, after_last) AS (
    SELECT CASE WHEN date(:start) = date(:start, 'start of month')
                THEN date(:start) ELSE date(:start, 'start of month', '+1 month') END,
           date(:end, 'start of month')
), orders_with_value AS (
    SELECT c.customer_unique_id AS buyer, o.order_id, o.order_purchase_timestamp AS purchased,
           SUM(CAST(ROUND(i.price * 100) AS INTEGER)) AS cents
    FROM orders o JOIN customers c USING (customer_id) JOIN order_items i USING (order_id), bounds
    WHERE o.order_status = 'delivered' AND o.order_purchase_timestamp < after_last
    GROUP BY o.order_id
), ranked AS (
    SELECT *, ROW_NUMBER() OVER (PARTITION BY buyer ORDER BY purchased, order_id) AS sequence FROM orders_with_value
), active AS (
    SELECT * FROM ranked, bounds WHERE purchased >= first_month
), buyer_counts AS (
    SELECT COUNT(*) AS n FROM active GROUP BY buyer
)
SELECT 'unique_buyers' AS metric, COUNT(*) AS value FROM buyer_counts
UNION ALL SELECT 'repeat_buyers', COUNT(*) FROM buyer_counts WHERE n >= 2
UNION ALL SELECT 'first_orders', COUNT(*) FROM active WHERE sequence = 1
UNION ALL SELECT 'repeat_orders', COUNT(*) FROM active WHERE sequence > 1
UNION ALL SELECT 'first_merchandise_cents', COALESCE(SUM(cents), 0) FROM active WHERE sequence = 1
UNION ALL SELECT 'repeat_merchandise_cents', COALESCE(SUM(cents), 0) FROM active WHERE sequence > 1;

-- check: customer_monthly
WITH RECURSIVE bounds(first_month, after_last) AS (
    SELECT CASE WHEN date(:start) = date(:start, 'start of month')
                THEN date(:start) ELSE date(:start, 'start of month', '+1 month') END,
           date(:end, 'start of month')
), months(month) AS (
    SELECT first_month FROM bounds WHERE first_month < after_last
    UNION ALL
    SELECT date(month, '+1 month') FROM months, bounds WHERE date(month, '+1 month') < after_last
), item_orders AS MATERIALIZED (
    SELECT DISTINCT order_id FROM order_items
), activity AS (
    SELECT DISTINCT c.customer_unique_id AS buyer, date(o.order_purchase_timestamp, 'start of month') AS month
    FROM orders o JOIN customers c USING (customer_id) JOIN item_orders USING (order_id) CROSS JOIN bounds
    WHERE o.order_status = 'delivered' AND o.order_purchase_timestamp < after_last
), classified AS (
    SELECT month, month = MIN(month) OVER (PARTITION BY buyer) AS first_month
    FROM activity
)
SELECT months.month, COUNT(classified.month) AS active_buyers, COALESCE(SUM(first_month), 0) AS new_buyers,
       COUNT(classified.month) - COALESCE(SUM(first_month), 0) AS returning_buyers
FROM months LEFT JOIN classified USING (month) GROUP BY months.month ORDER BY months.month;

-- check: temporal_rule_counts
WITH cohort AS (
    SELECT order_id, CASE WHEN order_purchase_timestamp < :holdout THEN 0 ELSE 1 END AS period
    FROM orders
    WHERE order_status = 'delivered' AND order_purchase_timestamp >= :start AND order_purchase_timestamp < :end
), item_presence AS (
    SELECT DISTINCT period, order_id, product_id FROM cohort JOIN order_items USING (order_id)
), presence AS (
    SELECT 'Products' AS level, period, order_id, product_id AS item FROM item_presence
    UNION ALL
    SELECT DISTINCT 'Categories', period, order_id, product_category_name
    FROM item_presence JOIN products USING (product_id) WHERE product_category_name IS NOT NULL
), totals AS (
    SELECT SUM(period = 0) AS discovery_orders, SUM(period = 1) AS holdout_orders FROM cohort
), marginals AS (
    SELECT level, item, SUM(period = 0) AS train_count, SUM(period = 1) AS test_count
    FROM presence GROUP BY level, item
), joint AS (
    SELECT a.level, a.item AS item_a, b.item AS item_b,
           SUM(a.period = 0) AS discovery_shared, SUM(a.period = 1) AS holdout_shared
    FROM presence a JOIN presence b
         ON a.order_id = b.order_id AND a.level = b.level AND a.item < b.item
    GROUP BY a.level, a.item, b.item
), frozen AS (
    SELECT joint.*, totals.*,
           a.train_count AS a_train, b.train_count AS b_train,
           a.test_count AS a_test, b.test_count AS b_test
    FROM joint
    JOIN marginals a ON a.level = joint.level AND a.item = item_a
    JOIN marginals b ON b.level = joint.level AND b.item = item_b
    CROSS JOIN totals
    WHERE discovery_shared >= :minimum_shared AND MIN(a.train_count, b.train_count) >= :minimum_marginal
      AND discovery_shared * discovery_orders > a.train_count * b.train_count
), directed AS (
    SELECT level, CASE WHEN a_train <= b_train THEN item_a ELSE item_b END AS source_id,
           CASE WHEN a_train <= b_train THEN item_b ELSE item_a END AS target_id,
           discovery_orders, MIN(a_train, b_train) AS discovery_source, MAX(a_train, b_train) AS discovery_target,
           discovery_shared, holdout_orders,
           CASE WHEN a_train <= b_train THEN a_test ELSE b_test END AS holdout_source,
           CASE WHEN a_train <= b_train THEN b_test ELSE a_test END AS holdout_target,
           holdout_shared
    FROM frozen
), calculated AS (
    SELECT directed.*,
           discovery_shared * 1.0 / discovery_source AS discovery_confidence,
           discovery_shared * 1.0 * discovery_orders / (discovery_source * discovery_target) AS discovery_lift,
           sb_wilson_low(discovery_shared, discovery_source) AS discovery_low,
           sb_wilson_high(discovery_shared, discovery_source) AS discovery_high,
           holdout_shared * 1.0 / NULLIF(holdout_orders, 0) AS holdout_support,
           holdout_shared * 1.0 / NULLIF(holdout_source, 0) AS holdout_confidence,
           holdout_target * 1.0 / NULLIF(holdout_orders, 0) AS holdout_base,
           holdout_shared * 1.0 * holdout_orders / NULLIF(holdout_source * holdout_target, 0) AS holdout_lift,
           sb_wilson_low(holdout_shared, holdout_source) AS holdout_low,
           sb_wilson_high(holdout_shared, holdout_source) AS holdout_high,
           sb_fisher(holdout_shared, holdout_source, holdout_target, holdout_orders) AS p_value
    FROM directed
), ranked AS (
    SELECT calculated.*,
           ROW_NUMBER() OVER (ORDER BY p_value, level, source_id, target_id) AS test_rank,
           COUNT(*) OVER () AS family_size
    FROM calculated
), adjusted AS (
    SELECT ranked.*,
           MAX(MIN(1.0, p_value * (family_size + 1 - test_rank))) OVER (ORDER BY test_rank) AS p_adjusted
    FROM ranked
)
SELECT level, source_id, target_id, discovery_orders, discovery_source, discovery_target, discovery_shared,
       holdout_orders, holdout_source, holdout_target, holdout_shared,
       discovery_confidence, discovery_lift, discovery_low, discovery_high,
       holdout_support, holdout_confidence, holdout_base, holdout_lift, holdout_low, holdout_high,
       holdout_confidence - discovery_confidence AS confidence_delta, p_value, p_adjusted,
       COALESCE(p_adjusted <= 0.05 AND holdout_lift > 1, 0) AS replicated
FROM adjusted ORDER BY level, source_id, target_id;


-- check: delivery_review_phases
WITH timings(timing) AS (VALUES ('Late'), ('On time or early'), ('Timing unavailable')),
phases(review_phase) AS (
    VALUES ('At or after receipt'), ('Before receipt'), ('No valid review'), ('Receipt time unavailable')
), orders_with_reviews AS (
    SELECT o.order_id, o.order_purchase_timestamp AS purchase, o.order_delivered_customer_date AS received,
           o.order_estimated_delivery_date AS estimate, r.review_score, r.review_answer_timestamp AS answered,
           ROW_NUMBER() OVER (
               PARTITION BY o.order_id ORDER BY r.review_answer_timestamp DESC, r.review_id DESC, r.review_score DESC
           ) AS rank
    FROM orders o LEFT JOIN order_reviews r
       ON r.order_id = o.order_id AND r.review_score BETWEEN 1 AND 5
          AND datetime(r.review_answer_timestamp) IS NOT NULL AND r.review_id IS NOT NULL
    WHERE o.order_status = 'delivered' AND o.order_purchase_timestamp >= :start AND o.order_purchase_timestamp < :end
), classified AS (
    SELECT CASE WHEN datetime(received) IS NULL OR datetime(estimate) IS NULL OR datetime(received) < datetime(purchase)
                    THEN 'Timing unavailable'
                WHEN date(received) > date(estimate) THEN 'Late' ELSE 'On time or early' END AS timing,
           CASE WHEN review_score IS NULL THEN 'No valid review'
                WHEN datetime(received) IS NULL OR datetime(received) < datetime(purchase) THEN 'Receipt time unavailable'
                WHEN datetime(answered) < datetime(received) THEN 'Before receipt'
                ELSE 'At or after receipt' END AS review_phase,
           review_score
    FROM orders_with_reviews WHERE rank = 1
), timing_totals AS (
    SELECT timing, COUNT(*) AS orders FROM classified GROUP BY timing
), phase_totals AS (
    SELECT timing, review_phase, COUNT(*) AS phase_orders, COUNT(review_score) AS reviews,
           SUM(CASE WHEN review_score <= 2 THEN 1 ELSE 0 END) AS low_reviews
    FROM classified GROUP BY timing, review_phase
)
SELECT t.timing, p.review_phase, COALESCE(phase_orders, 0) AS phase_orders, COALESCE(reviews, 0) AS reviews,
       COALESCE(low_reviews, 0) AS low_reviews, orders,
       low_reviews * 1.0 / NULLIF(reviews, 0) AS low_share, COALESCE(reviews, 0) * 1.0 / orders AS review_coverage
FROM timings t JOIN timing_totals ON timing_totals.timing = t.timing CROSS JOIN phases p
LEFT JOIN phase_totals ON phase_totals.timing = t.timing AND phase_totals.review_phase = p.review_phase
ORDER BY t.timing, p.review_phase;

-- check: quality_profile
WITH geo AS (SELECT DISTINCT geolocation_zip_code_prefix AS zip FROM geolocation),
category_lines AS (
    SELECT p.product_id AS catalog_id, p.product_category_name AS code,
           t.product_category_name_english AS translation, CAST(ROUND(i.price*100) AS INTEGER) AS cents
    FROM orders o JOIN order_items i USING (order_id)
    LEFT JOIN products p USING (product_id)
    LEFT JOIN product_category_name_translation t USING (product_category_name)
    WHERE o.order_status = 'delivered' AND o.order_purchase_timestamp >= :start AND o.order_purchase_timestamp < :end
)
SELECT 'customer_prefix_missing' AS metric, COUNT(*) AS value FROM customers LEFT JOIN geo ON customer_zip_code_prefix = zip WHERE zip IS NULL
UNION ALL SELECT 'seller_prefix_missing', COUNT(*) FROM sellers LEFT JOIN geo ON seller_zip_code_prefix = zip WHERE zip IS NULL
UNION ALL SELECT 'geolocation_duplicate_rows', (SELECT COUNT(*) FROM geolocation) - COUNT(*) FROM (SELECT DISTINCT * FROM geolocation)
UNION ALL SELECT 'geolocation_cross_state_prefix', COUNT(*) FROM (
    SELECT geolocation_zip_code_prefix FROM geolocation GROUP BY 1 HAVING COUNT(DISTINCT geolocation_state) > 1
)
UNION ALL SELECT 'geolocation_outside_brazil_bounds', COUNT(*) FROM geolocation
    WHERE geolocation_lat NOT BETWEEN -35 AND 6 OR geolocation_lng NOT BETWEEN -75 AND -32
UNION ALL SELECT 'delivery_carrier_before_purchase', COUNT(*) FROM orders WHERE order_delivered_carrier_date < order_purchase_timestamp
UNION ALL SELECT 'receipt_before_carrier', COUNT(*) FROM orders WHERE order_delivered_customer_date < order_delivered_carrier_date
UNION ALL SELECT 'delivery_missing_receipt', COUNT(*) FROM orders WHERE order_status = 'delivered' AND order_delivered_customer_date IS NULL
UNION ALL SELECT 'payment_rows_missing_order', COUNT(*) FROM order_payments p LEFT JOIN orders o USING (order_id) WHERE o.order_id IS NULL
UNION ALL SELECT 'item_rows_missing_seller', COUNT(*) FROM order_items i LEFT JOIN sellers s USING (seller_id) WHERE s.seller_id IS NULL
UNION ALL SELECT 'orders_missing_customer', COUNT(*) FROM orders o LEFT JOIN customers c USING (customer_id) WHERE c.customer_id IS NULL
UNION ALL SELECT 'delivered_item_lines_without_catalog', COUNT(*) FROM category_lines WHERE catalog_id IS NULL
UNION ALL SELECT 'delivered_catalog_lines_missing_category', COUNT(*) FROM category_lines WHERE catalog_id IS NOT NULL AND code IS NULL
UNION ALL SELECT 'delivered_untranslated_lines', COUNT(*) FROM category_lines WHERE code IS NOT NULL AND translation IS NULL
UNION ALL SELECT 'delivered_uncategorized_cents', COALESCE(SUM(cents), 0) FROM category_lines WHERE code IS NULL;
