# Smart Basket methodology

## Population, time and monetary units

The purchase window is `[2017-01-01, 2018-09-01)`, using source timestamps without a timezone conversion. It covers 20 complete calendar months and 99,092 orders. The 329 orders in 2016 and the 20 in September–October 2018 are sparse edge observations. November 2017 has the highest observed order count. One complete year cannot establish recurring seasonality. Delivery and reviews can occur after the purchase window.

| Measure | Grain and denominator |
| --- | --- |
| Orders, status and shares | One row per order, all statuses. Status shares use all orders in the window. |
| MoM and YoY | Current monthly orders divided by the preceding calendar month or the same month one year earlier, minus 1. Missing or zero prior counts leave comparison undefined. |
| Arithmetic mean of MoM | Mean over defined monthly rates. Each monthly comparison has equal weight. |
| Equivalent geometric monthly growth | `(last / first) ** (1 / intervals) - 1` when the first count is positive. 800 to 6,512 over 19 intervals gives 11.67%, compared with an arithmetic 15.77%. |
| Delivered merchandise value | Sum of item prices in exact BRL cents for delivered orders. Freight is separate. Excludes payments, refunds and recognized accounting revenue. |
| Average order value | Merchandise value divided by delivered orders with item lines. |
| Category/product contribution | Sum of merchandise cents by stable category code or product ID over total merchandise value. Distinct order counts across groups overlap. |
| Basket size | Delivered orders with item lines. Item lines are recorded positions. Distinct products count each product ID once. Sizes at least five share the 5+ bin. |

A join from item lines to raw payments duplicates item values for orders with multiple payment records. No payment joins feed merchandise value. Missing category codes remain in the value denominator. Known untranslated codes keep a fallback based on the source code. The quality profile separates missing catalog IDs, missing codes and untranslated codes.

## Receipt phase and reviews

Late means actual receipt after the estimated **calendar date**. Timing requires a valid receipt and estimate and receipt at or after purchase. Elapsed time measures purchase to receipt. Reviews use the latest valid answer per delivered order, ranked by answer timestamp, review ID, then score for deterministic ties. Valid reviews have a timestamp, ID and integer score 1–5. A low score is 1 or 2.

At timestamp precision, an answer strictly before receipt is pre-receipt. An answer at the same timestamp or later is in the at-or-after phase. Orders with no valid answer and orders with no usable receipt remain identifiable. For each delivery group and phase, low-score share divides low scores by valid responses in that phase. Phase coverage divides those responses by all delivered orders in the delivery group.

| Phase | Late | On time or early |
| --- | --- | --- |
| Before receipt | 3,610 / 4,471 (80.74%) | 30 / 177 (16.95%) |
| At or after receipt | 371 / 1,907 (19.45%) | 8,217 / 89,005 (9.23%) |
| All responses | 3,981 / 6,378 (62.42%) | 8,247 / 89,182 (9.25%) |
| Post-receipt coverage of delivered orders | 1,907 / 6,531 (29.20%) | 89,005 / 89,672 (99.26%) |

The post-receipt comparison describes respondents who reached that phase in the data. Delivered status, who answers, seller mix, region and product mix may influence results. A delay-alert test should randomize eligible orders before delivery, use a fixed horizon and report administrative outcomes for all assigned orders. Score and review response by phase are secondary outcomes.

## Customers and retention

The customer population is delivered orders with item lines. Resolve `customer_id` to `customer_unique_id`. Earlier eligible orders in the source establish whether someone was already observed. A monthly new buyer first appears that month. A returning buyer first appeared in an earlier month. Within the displayed window, repeat purchase rate is buyers with two or more eligible purchases divided by all unique active buyers. Repeat orders include a subsequent purchase in the same month. The order-value table separates first observed orders from later purchases. It counts each purchase once after resolving the buyer key.

Cohorts are set by the first observed eligible purchase month. A cell counts unique buyers from that cohort active in offset month M0–Mx and divides by the original M0 cohort size. Observed cells without activity are zero. Right-censored cells and cohorts of size zero have no rate. Only complete calendar months appear. The dataset may miss earlier purchases before the start of recorded history. Follow-up differs by cohort, so the headline repeat purchase rate is a window measure.

## Market basket analysis and test design

For all descriptive pairs use one presence per delivered order and product or known category. Count canonical unordered pairs once per order. Let `N` be all delivered orders, `a` and `b` be distinct orders containing either side and `ab` be the joint order count.

- Support = `ab / N`
- Conditional share (Confidence) A → B = `ab / a`, reverse = `ab / b`
- Lift = `ab × N / (a × b)`

Category rules require known category codes, and support uses all delivered orders. Restricting the denominator to orders containing a known category changes example support from 43/96,211 to 43/94,881. The full-period table is descriptive. Its screen requires at least 10 joint orders, at least 50 orders per side and unrounded Lift above 1. A descriptive recurrence column indicates at least two joint orders in each calendar segment.

For out-of-time evaluation apply the screen to 2017 alone. Freeze candidate identities and direction from that subset. The higher conditional share determines direction, with canonical order breaking ties. Recount both marginals and joint orders in Jan–Aug 2018, retaining rules with zero joint orders or absent marginals. Report unadjusted 95% Wilson intervals for directional confidence in each period, using the number of orders with the source item as the binomial denominator. The change in confidence and each period's lift are point estimates. Lift divides directional confidence by the target's base rate in that period. It measures an association, with no monetary units. Use a one-sided Fisher test of positive association. Holm controls familywise error over the frozen product and category rules as one family, under the order-level test model. Count a rule as statistically replicated when its adjusted p is at most 0.05 and holdout lift exceeds 1.

The split avoids reselecting rules on later transactions. The extract was available during earlier exploration, including the design of heuristic cutoffs, so this is a retrospective validation and should be confirmed on fresh data. Repeated buyers and common sellers may violate order-level independence. Small counts leave substantial uncertainty. A commercial test also needs current eligible traffic, compatibility, inventory and margin. A possible randomized experiment shows one recommendation to eligible customers whose cart contains the source and lacks the target. Compare target attachment and merchandise value per eligible session, with checkout conversion, stockouts and cancellations as guardrails. Declare outcome windows, minimum detectable effect and sample size in advance.

## Data contracts and traceability

[src/contracts.py](../src/contracts.py) defines the nine inputs, fields, nullability, types, record keys and required foreign relationships. The SQLite importer validates exact cents, uses strict tables and retains five-digit ZIP prefixes. Review IDs recur across orders, so the review key combines order, review ID and answer timestamp. The raw ZIP dataset contains multiple geographic rows per prefix. The quality SQL profiles duplicate points, missing postal prefixes, cross-state prefixes, coordinates outside a broad Brazil rectangle and anomalies in logistics stages. These checks expose native source issues without dropping raw rows.

The validator compares source and SQLite content with a row-order-independent fingerprint that preserves duplicate counts. Money and integral fields are checked exactly after normalization, geographic REAL values to 12 decimal places to account for legacy parser differences. The database is opened read-only. All query parameters are supplied from the same reference study configuration.

Named queries live in [sql](../sql/). [src.export_results](../src/export_results.py) records parameters, query and output hashes and row counts for each published local CSV. The historical mapping lists all 47 archived files. Corrected historical queries count distinct order presence and build a complete monthly calendar. The four historical category outputs lacking exact source SQL are marked as reconstructed from verified filters and rounding. [Historical export mapping](historical_exports.json)
