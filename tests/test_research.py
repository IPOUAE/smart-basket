from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import pandas as pd

from dashboard import basket_data as bd
from dashboard.associations import fisher_positive, holm, study_rules, wilson
from dashboard.customer_data import customer_research


class MetricsTests(TestCase):
    def test_fisher_and_holm_on_known_small_family(self):
        self.assertAlmostEqual(1 / 15, fisher_positive(2, 2, 2, 6))
        self.assertAlmostEqual(9 / 15, fisher_positive(1, 2, 2, 6))
        self.assertEqual([0.06, 0.03, 0.06], holm([0.04, 0.01, 0.03]))
        self.assertEqual((None, None), wilson(0, 0))

    def test_holdout_keeps_a_frozen_rule_with_no_joint_orders(self):
        selected = pd.DataFrame([dict(source="A", target="B", source_id="a", target_id="b",
                                      pair_count=12, source_orders=50, target_orders=75,
                                      confidence=12/50, lift=1.6)])
        presence = pd.DataFrame([("x", "a"), ("x", "a"), ("y", "b")], columns=["order_id", "item"])
        rule = study_rules(selected, presence, 500, 100, "Products")[0]
        self.assertEqual((1, 1, 0), (rule["holdout_source"], rule["holdout_target"], rule["holdout_shared"]))
        self.assertEqual(0.0, rule["holdout_confidence"])
        self.assertEqual(1.0, rule["p_value"])

    def test_customer_cohorts_respect_history_and_right_censoring(self):
        orders = pd.DataFrame([
            ("prior", "a0", "delivered", "2016-12-31"), ("a1", "a1", "delivered", "2017-01-02"),
            ("b1", "b1", "delivered", "2017-01-03"), ("b2", "b2", "delivered", "2017-01-15"),
            ("c1", "c1", "delivered", "2017-02-01"), ("b3", "b3", "delivered", "2017-02-03"),
            ("c2", "c2", "delivered", "2017-03-01"), ("d1", "d1", "canceled", "2017-02-01"),
        ], columns=["order_id", "customer_id", "order_status", "order_purchase_timestamp"])
        orders["order_purchase_timestamp"] = pd.to_datetime(orders["order_purchase_timestamp"])
        customers = orders[["customer_id"]].assign(customer_unique_id=orders["customer_id"].str[0])
        values = orders[["order_id"]].assign(value_cents=2000)
        result = customer_research(orders, values, customers, "2017-01-01", "2017-03-15")
        self.assertEqual((3, 1), (result.buyers, result.repeat_buyers))
        self.assertEqual([1, 1], result.monthly.new_buyers.tolist())
        self.assertEqual([1, 1], result.monthly.returning_buyers.tolist())
        self.assertEqual([2, 3], result.order_value.orders.tolist())
        grid = result.retention.set_index(["cohort_month", "offset"])
        self.assertEqual(1.0, grid.loc[(pd.Timestamp("2017-01-01"), 1), "retention"])
        self.assertFalse(grid.loc[(pd.Timestamp("2017-02-01"), 1), "observed"])
        self.assertTrue(pd.isna(grid.loc[(pd.Timestamp("2017-02-01"), 1), "retention"]))

    def test_growth_methods_use_different_denominators(self):
        monthly = pd.DataFrame({"orders": [100, 200, 100], "growth": [None, 1.0, -0.5]})
        self.assertEqual((0.25, 0.0), bd.monthly_growth_summary(monthly))

    def test_missing_prior_periods_and_zero_baselines(self):
        period = pd.DataFrame({"month": pd.to_datetime(["2017-01-01", "2017-01-01", "2018-01-01", "2018-03-01"])})
        result = bd.monthly_order_counts(period)
        self.assertEqual(20, len(result))
        self.assertTrue(pd.isna(result.loc["2017-01-01", "growth"]))
        self.assertEqual(-1, result.loc["2017-02-01", "growth"])
        self.assertTrue(pd.isna(result.loc["2018-03-01", "growth"]))
        self.assertTrue(pd.isna(result.loc["2018-03-01", "yoy"]))
        self.assertAlmostEqual(-.5, result.loc["2018-01-01", "yoy"])

    def test_pair_is_distinct_and_directional(self):
        items = pd.DataFrame(
            [("1", "a"), ("1", "a"), ("1", "b"), ("2", "a"), ("3", "b"), ("3", "c"), ("4", "b")],
            columns=["order_id", "product_id"],
        )
        pairs = bd.association_metrics(items, "product_id", 4).set_index(["item_a", "item_b"])
        pair = pairs.loc[("a", "b")]
        self.assertEqual(1, pair.pair_count)
        self.assertEqual(2, pair.orders_a)
        self.assertEqual(3, pair.orders_b)
        self.assertAlmostEqual(.25, pair.support)
        self.assertAlmostEqual(.5, pair.confidence_ab)
        self.assertAlmostEqual(1/3, pair.confidence_ba)
        self.assertAlmostEqual(2/3, pair.lift)
        self.assertEqual({("a", "b"), ("b", "c")}, set(pairs.index))
        self.assertEqual(0, len(bd.filter_pairs(pairs, 2, 0)))
        self.assertEqual(2, len(bd.filter_pairs(pairs, 1, 2/3)))
        self.assertTrue(bd.association_metrics(items.iloc[0:0], "product_id", 0).empty)

    def test_basket_bins_are_stable_and_measure_specific(self):
        baskets = pd.DataFrame({"units": [1, 2, 3, 4, 5, 7], "unique_products": [1, 1, 2, 3, 4, 5]})
        for column, expected in [("units", [1, 1, 1, 1, 2]), ("unique_products", [2, 1, 1, 1, 1])]:
            result = bd.basket_distribution(baskets, column)
            self.assertEqual(["1", "2", "3", "4", "5+"], result.size_label.tolist())
            self.assertEqual(expected, result.orders.tolist())
            self.assertAlmostEqual(1, result.share.sum())
        self.assertEqual(0, bd.basket_distribution(baskets.iloc[0:0], "units").share.sum())

    def test_pilot_screen_uses_base_rate_and_year_segments(self):
        data = bd.load_research_data()
        self.assertEqual(5, len(bd.cross_selling_candidates(data.product_pairs)))
        pilots = bd.recommendation_directions(bd.pilot_candidates(data.product_pairs), products=True)
        self.assertEqual(["Pair 2", "Pair 3", "Pair 5"], pilots.pair.tolist())
        self.assertTrue(pilots.confidence.ge(pilots.reverse_confidence).all())
        self.assertTrue(pilots.source_id.ne(pilots.target_id).all())
        self.assertTrue(pilots.shared_2017.ge(2).all() and pilots.shared_2018.ge(2).all())
        rare = pilots.copy()
        rare["orders_a"] = 49
        self.assertTrue(bd.pilot_candidates(rare).empty)


class SourceTests(TestCase):
    def test_date_boundaries_quality_and_price_cohort(self):
        with TemporaryDirectory() as temp:
            orders, items, products, translations, reviews = [Path(temp) / n for n in ("orders", "items", "products", "translations", "reviews")]
            orders.write_text(
                "order_id,order_purchase_timestamp,order_status,order_delivered_customer_date,order_estimated_delivery_date\n"
                "before,2016-12-31 23:59:59,delivered,,\n"
                "first,2017-01-01 00:00:00,delivered,2017-01-03 23:59:59,2017-01-03 00:00:00\n"
                "last,2018-08-31 23:59:59,delivered,2018-09-03 12:00:00,2018-09-02 00:00:00\n"
                "after,2018-09-01 00:00:00,delivered,,\n"
                "cancel,2018-08-31 12:00:00,canceled,,\n"
            )
            items.write_text("order_id,order_item_id,product_id,price\nfirst,1,a,1.11\nfirst,2,a,1.11\n"
                             "first,3,b,2.21\nlast,1,a,3.17\nafter,1,a,40\ncancel,1,a,50\n")
            products.write_text("product_id,product_category_name\na,toys\nb,\n")
            translations.write_text("product_category_name,product_category_name_english\ntoys,toys\n")
            reviews.write_text("order_id,review_id,review_score,review_answer_timestamp\n"
                               "last,o,5,2018-09-04 00:00:00\nlast,n,2,2018-09-05 00:00:00\n")
            with patch.multiple(bd, ORDERS=orders, ITEMS=items, PRODUCTS=products, TRANSLATIONS=translations, REVIEWS=reviews):
                data = bd.load_research_data()
                self.assertEqual(3, data.monthly.orders.sum())
                self.assertEqual(2, data.delivered_count)
                self.assertEqual(760, data.sales.value_cents.sum())
                self.assertEqual(4, data.baskets.units.sum())
                self.assertEqual(3, data.baskets.unique_products.sum())
                self.assertEqual(1, len(data.product_pairs))
                self.assertEqual("Uncategorized", data.product_pairs.iloc[0].category_b)
                self.assertTrue(data.category_pairs.empty)
                self.assertEqual({"first": "On time or early", "last": "Late"},
                                 data.experience.set_index("order_id").timing.to_dict())
                self.assertEqual(2, data.experience.set_index("order_id").loc["last", "review_score"])
                self.assertEqual(1, data.quality["delivered_review_rows_deduplicated"])
                with items.open("a") as duplicate:
                    duplicate.write("first,3,b,2.21\n")
                with self.assertRaisesRegex(ValueError, "Duplicate order lines"):
                    bd.load_research_data()
                items.unlink()
                with self.assertRaises(FileNotFoundError):
                    bd.load_research_data()

    def test_bad_schema_reports_source_and_column(self):
        with TemporaryDirectory() as temp:
            source = Path(temp) / "order_items_test.csv"
            source.write_text("order_id,wrong_price\na,50\n")
            with self.assertRaisesRegex(ValueError, r"order_items_test\.csv.*price"):
                bd.read_source(source, ["order_id", "price"])

    def test_review_phase_uses_latest_valid_response_and_receipt_boundary(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "reviews.csv"
            path.write_text(
                "order_id,review_id,review_score,review_answer_timestamp\n"
                "a,1,1,2018-01-03 11:00:00\na,2,4,2018-01-03 12:00:00\n"
                "b,3,2,2018-01-03 11:59:59\nd,4,5,2018-01-04 12:00:00\n"
            )
            delivered = pd.DataFrame({
                "order_id": list("abcd"),
                "order_purchase_timestamp": pd.to_datetime(["2018-01-01"] * 4),
                "order_delivered_customer_date": ["2018-01-03 12:00:00"] * 3 + [None],
                "order_estimated_delivery_date": ["2018-01-02"] * 4,
            })
            with patch.object(bd, "REVIEWS", path):
                data, _ = bd.load_experience(delivered)
            self.assertEqual([bd.REVIEW_PHASES[i] for i in (1, 0, 3, 2)], data.review_phase.tolist())
            late = bd.delivery_review_phases(data).query("timing == 'Late'").set_index("review_phase")
            self.assertEqual(3, late.at["Before receipt", "orders"])
            self.assertEqual(1, late.at["Before receipt", "low_reviews"])
            self.assertAlmostEqual(1 / 3, late.at["At or after receipt", "review_coverage"])
