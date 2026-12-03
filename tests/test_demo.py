"""Regression contracts for the public snapshot and the aggregate-only app."""

import json
from pathlib import Path
import unittest

from streamlit.testing.v1 import AppTest

from src.build_demo import MIN_CELL, public_count


DEMO = Path(__file__).resolve().parents[1] / "demo"


class DemoTests(unittest.TestCase):
    def setUp(self):
        self.snapshot = json.loads((DEMO / "data.json").read_text(encoding="utf-8"))

    def test_published_schema_and_disclosure_rules(self):
        self.assertEqual(set(self.snapshot), {"period", "monthly", "customers", "cohorts", "baskets", "reviews"})
        self.assertEqual(set(self.snapshot["period"]), {"from", "through"})
        self.assertEqual(set(self.snapshot["customers"]), {"unique_buyers", "repeat_buyers"})
        schemas = {
            "monthly": {"month", "orders", "merchandise_cents"},
            "cohorts": {"month", "offset", "size", "observed", "buyers"},
            "baskets": {"size", "orders"},
            "reviews": {"timing", "phase", "orders", "reviews", "low_scores"},
        }
        for group, fields in schemas.items():
            for row in self.snapshot[group]:
                self.assertEqual(set(row), fields)
        for row in self.snapshot["cohorts"]:
            self.assertGreaterEqual(row["size"], MIN_CELL)
            if row["buyers"] is not None:
                self.assertTrue(row["observed"])
                self.assertLessEqual(MIN_CELL, row["buyers"])
                self.assertLessEqual(row["buyers"], row["size"])
        for row in self.snapshot["reviews"]:
            self.assertGreaterEqual(row["low_scores"], MIN_CELL)
            self.assertGreaterEqual(row["reviews"] - row["low_scores"], MIN_CELL)
            self.assertLessEqual(row["reviews"], row["orders"])
        self.assertIsNone(public_count(0))
        self.assertIsNone(public_count(9))
        self.assertEqual(public_count(10), 10)

    def test_portfolio_totals_reconcile(self):
        self.assertEqual(len(self.snapshot["monthly"]), 20)
        self.assertEqual(sum(row["orders"] for row in self.snapshot["monthly"]), 99_092)
        self.assertEqual(sum(row["merchandise_cents"] for row in self.snapshot["monthly"]), 1_318_102_713)
        self.assertEqual(self.snapshot["customers"], {"unique_buyers": 93_104, "repeat_buyers": 2_789})
        self.assertEqual(sum(row["orders"] for row in self.snapshot["baskets"]), 96_211)
        self.assertEqual(sum(row["orders"] for row in self.snapshot["baskets"] if row["size"] != "1"), 3_188)
        after = {row["timing"]: (row["low_scores"], row["reviews"], row["orders"])
                 for row in self.snapshot["reviews"] if row["phase"] == "At or after receipt"}
        self.assertEqual(after, {"Late": (371, 1907, 6531), "On time or early": (8217, 89005, 89672)})

    def test_views_and_filters(self):
        app = AppTest.from_file(str(DEMO / "app.py")).run()
        self.assertFalse(app.exception)
        self.assertIn("7,544", "\n".join(x.value for x in app.markdown))
        app.radio[0].set_value("Merchandise value (BRL)").run()
        self.assertFalse(app.exception)
        for selection in ("Buyer cohorts", "Basket composition", "Delivery reviews"):
            with self.subTest(view=selection):
                app.selectbox[0].set_value(selection).run()
                self.assertFalse(app.exception)
        self.assertIn("19.45%", "\n".join(x.value for x in app.markdown))
        app.radio[0].set_value("Before receipt").run()
        self.assertFalse(app.exception)
        self.assertIn("4,471", "\n".join(x.value for x in app.markdown))
        app.selectbox[0].set_value("Buyer cohorts").run()
        app.selectbox[1].set_value("2018-08").run()
        self.assertFalse(app.exception)
        self.assertIn("Unobserved", app.table[0].value["Retention"].to_list())
