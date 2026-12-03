from pathlib import Path
from string import Formatter
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
import ast
import importlib
import json

import pandas as pd
from streamlit.testing.v1 import AppTest


APP = Path(__file__).resolve().parents[1] / "dashboard" / "app.py"


class DashboardTests(TestCase):
    def setUp(self):
        self.app = AppTest.from_file(APP, default_timeout=25).run()

    def assert_clean(self):
        self.assertFalse(self.app.exception)
        self.assertFalse(self.app.error)
        self.assertFalse(self.app.warning)

    def section(self, name):
        self.app.session_state["active_section"] = name
        self.app.run()
        self.assert_clean()

    def basket_grid(self):
        return next(node.proto.body for node in self.app.get("html") if 'class="basket-grid"' in node.proto.body)

    def test_every_finding_opens_its_evidence(self):
        self.assert_clean()
        self.assertEqual(["99,092", "97.09%", "0.59%", "1.14 items"], [m.value for m in self.app.metric])
        for topic in ["Order demand", "Sales concentration", "Basket composition", "Cross-selling", "Delivery & reviews"]:
            self.app.button(key=f"overview-{topic}").click().run()
            self.assert_clean()
            self.assertEqual(topic, self.app.selectbox(key="_evidence_topic").value)
            self.assertTrue(self.app.dataframe)
            self.section("Overview")
        self.section("Recommendations")
        self.app.button(key="pilot-evidence").click().run()
        self.assert_clean()
        self.assertEqual("Cross-selling", self.app.selectbox(key="_evidence_topic").value)
        evidence = [d.value for d in self.app.dataframe if "Pilot screen" in d.value]
        self.assertEqual([1, 5], [len(frame) for frame in evidence])
        self.assertEqual(43, evidence[0]["Shared orders"].iloc[0])
        self.assertAlmostEqual(1.138854, evidence[0]["Lift"].iloc[0], places=6)

    def test_sales_metric_and_category_filter(self):
        self.section("Sales & Categories")
        self.assertIn("13,181,027.13", self.app.metric[0].value)
        self.app.radio(key="_sales_measure").set_value("Delivered orders with items").run()
        self.assertIn("Delivered orders with items", self.app.get("vega_lite_chart")[0].proto.spec)
        self.app.selectbox(key="_sales_category").set_value("Health Beauty").run()
        self.assertTrue(self.app.dataframe[1].value.Category.eq("Health Beauty").all())
        self.section("Overview")
        self.section("Sales & Categories")
        self.assertEqual("Health Beauty", self.app.selectbox(key="_sales_category").value)

    def test_customer_cohorts_and_holdout_render(self):
        self.section("Customer Cohorts")
        self.assertEqual(["93,104", "2,789", "3.00%"], [metric.value for metric in self.app.metric])
        self.app.button_group(key="lang").set_value("ru").run()
        self.assert_clean()
        self.assertEqual("Когорты покупателей", self.app.session_state["active_section"])
        self.section("Данные и методика")
        self.app.selectbox(key="_evidence_topic_ru").set_value("Cross-selling").run()
        self.assert_clean()
        holdout = next(d.value for d in self.app.dataframe if "Holm p" in d.value)
        self.assertEqual([4, 10], holdout["Shared orders"].tolist())
        self.assertEqual([True, False], holdout["Replicated"].tolist())

    def test_association_level_scope_threshold_and_basket_independence(self):
        self.section("Basket Analysis")
        at = self.app
        self.assertEqual(202, len(at.dataframe[0].value))
        first_rows = json.loads(at.get("vega_lite_chart")[0].proto.spec)["layer"][0]["encoding"]["y"]["sort"]
        self.assertEqual(10, len(first_rows))
        distinct = self.basket_grid()
        at.number_input(key="_min_lift").set_value(200.0).run()
        self.assert_clean()
        self.assertTrue(at.dataframe[0].value.lift.ge(200).all())
        self.assertFalse(at.dataframe[0].value["pair"].eq("Pair 1").any())
        filtered_chart = json.loads(at.get("vega_lite_chart")[0].proto.spec)["layer"][0]["encoding"]["y"]["sort"]
        self.assertNotEqual(first_rows, filtered_chart)
        self.assertEqual(distinct, self.basket_grid())
        self.assertIn("Lift removed", " ".join(c.value for c in at.caption))
        at.number_input(key="_min_pair_count").set_value(100).run()
        self.assertIn("No pairs meet", at.info[0].value)
        self.assertEqual(distinct, self.basket_grid())
        at.button[0].click().run()
        self.assert_clean()
        self.assertEqual([2, 0.0], [w.value for w in at.number_input])
        at.radio(key="_pair_scope").set_value("Cross-sell candidates").run()
        self.assertEqual(5, len(at.dataframe[0].value))
        at.checkbox(key="_show_ids").check().run()
        self.assertTrue(at.dataframe[0].value["item_a"].str.len().eq(32).all())
        at.radio(key="_pair_level").set_value("Categories").run()
        self.assertEqual(1, len(at.dataframe[0].value))
        at.number_input(key="_min_lift").set_value(1.2).run()
        self.assertIn("No pairs meet", at.info[0].value)
        at.button_group(key="_basket_size").set_value("Item lines").run()
        self.assertIn("<td>86,606</td>", self.basket_grid())
        self.section("Overview")
        self.section("Basket Analysis")
        self.assertEqual("Item lines", at.button_group(key="_basket_size").value)
        self.assertEqual("Categories", at.radio(key="_pair_level").value)

    def test_all_observations_and_missing_file(self):
        self.section("Basket Analysis")
        self.app.number_input(key="_min_pair_count").set_value(1).run()
        self.assert_clean()
        self.assertEqual(4000, len(self.app.dataframe[0].value))
        module = importlib.import_module("basket_data")
        with patch.object(module, "SOURCE_FILES", (APP.parent / "unavailable-test-source.csv",)):
            app = AppTest.from_file(APP, default_timeout=25).run()
            self.assertFalse(app.exception)
            self.assertIn("could not be loaded", app.error[0].value)

    def test_basket_display_contract_for_both_modes(self):
        self.section("Basket Analysis")
        grid = self.basket_grid()
        self.assertIn("0 to 100 percent scale", grid)
        self.assertEqual(5, grid.count('scope="row"'))
        for label, count in zip(["1", "2", "3", "4", "5+"], ["93,023", "2,801", "298", "68", "21"]):
            self.assertIn(f'>{label}</th><td>{count}</td>', grid)
        self.assertIn(">96.69%</span>", grid)
        self.app.button_group(key="_basket_size").set_value("Item lines").run()
        self.assert_clean()
        grid = self.basket_grid()
        for label, count in zip(["1", "2", "3", "4", "5+"], ["86,606", "7,372", "1,301", "493", "439"]):
            self.assertIn(f'>{label}</th><td>{count}</td>', grid)
        self.assertIn(">90.02%</span>", grid)

    def test_russian_sections_and_round_trip_with_active_filters(self):
        at = self.app
        self.assertEqual("en", at.button_group(key="lang").value)
        self.section("Sales & Categories")
        at.radio(key="_sales_measure").set_value("Delivered orders with items").run()
        at.selectbox(key="_sales_category").set_value("Health Beauty").run()
        at.button_group(key="lang").set_value("ru").run()
        self.assert_clean()
        self.assertEqual("Продажи и категории", at.session_state["active_section"])
        self.assertEqual("Delivered orders with items", at.radio(key="_sales_measure").value)
        self.assertEqual("Health Beauty", at.selectbox(key="_sales_category_ru").value)
        self.assertTrue(at.dataframe[1].value.Category.eq("Красота и здоровье").all())
        self.assertIn("Доставленные заказы с позициями", json.loads(at.get("vega_lite_chart")[0].proto.spec)["encoding"]["y"]["title"])

        self.section("Анализ корзин")
        at.radio(key="_pair_scope").set_value("Cross-sell candidates").run()
        at.number_input(key="_min_lift").set_value(100.0).run()
        at.checkbox(key="_show_ids").check().run()
        at.button_group(key="_basket_size").set_value("Item lines").run()
        number_columns = ["pair_count", "support", "confidence_ab", "confidence_ba", "lift", "item_a", "item_b"]
        ru_pairs = at.dataframe[0].value[number_columns]
        self.assertIn("86\u202f606", self.basket_grid())
        at.button_group(key="lang").set_value("en").run()
        self.assert_clean()
        self.assertEqual("Basket Analysis", at.session_state["active_section"])
        self.assertEqual("Cross-sell candidates", at.radio(key="_pair_scope").value)
        self.assertEqual(100.0, at.number_input(key="_min_lift").value)
        self.assertEqual("Item lines", at.button_group(key="_basket_size").value)
        self.assertTrue(at.checkbox(key="_show_ids").value)
        pd.testing.assert_frame_equal(ru_pairs, at.dataframe[0].value[number_columns])

        at.button_group(key="lang").set_value("ru").run()
        self.section("Обзор")
        self.assertEqual(["99\u202f092", "97,09\u00a0%", "0,59\u00a0%", "1,14 поз."], [m.value for m in at.metric])
        self.section("Рекомендации")
        self.assertTrue(any("Предлагаемый тест и KPI" in entry.value for entry in at.markdown))
        at.button(key="pilot-evidence").click().run()
        self.assert_clean()
        self.assertEqual("Данные и методика", at.session_state["active_section"])
        self.assertEqual("Cross-selling", at.selectbox(key="_evidence_topic_ru").value)
        for topic in importlib.import_module("research_views").TOPICS:
            at.selectbox(key="_evidence_topic_ru").set_value(topic).run()
            self.assert_clean()
            self.assertTrue(at.dataframe)

    def test_data_load_error_is_russian_when_opened_with_russian_url(self):
        source_module = importlib.import_module("basket_data")
        with patch.object(source_module, "SOURCE_FILES", (APP.parent / "unavailable-test-source.csv",)):
            at = AppTest.from_file(APP, default_timeout=25)
            at.query_params["lang"] = "RU"
            at.run()
            self.assertFalse(at.exception)
            self.assertIn("Не удалось загрузить данные", at.error[0].value)

    def test_review_finding_compares_observed_shares(self):
        view = importlib.import_module("research_views")
        review_phase = importlib.import_module("basket_data").REVIEW_PHASES[1]
        cases = (
            ([1, 2], [1, 5, 5], "Low scores were more common at or after receipt for late orders"),
            ([1, 5, 5], [1, 2], "Low scores were more common at or after receipt for orders on time or early"),
            ([1, 5], [1, 2, 4, 5], "Low-score shares were equal at or after receipt"),
            ([None], [1], None),
            ([1], [None], None),
            ([], [1], None),
            ([1], [], None),
            ([], [], None),
        )
        for late, on_time, expected in cases:
            with self.subTest(late=late, on_time=on_time):
                rows = [
                    (timing, review_phase, score, score in (1, 2))
                    for timing, scores in (("Late", late), ("On time or early", on_time))
                    for score in scores
                ]
                experience = pd.DataFrame(rows, columns=["timing", "review_phase", "review_score", "low_review"])
                experience["order_id"] = range(len(experience))
                data = SimpleNamespace(
                    monthly=pd.DataFrame({"month": [pd.Timestamp("2017-01-01")], "orders": [len(rows)]}),
                    categories=pd.DataFrame(), baskets=pd.DataFrame(),
                    temporal_rules=pd.DataFrame(), experience=experience,
                )
                findings = [finding for finding in view.make_findings(data) if finding.topic == "Delivery & reviews"]
                self.assertEqual([expected] if expected else [], [finding.title for finding in findings])

    def test_delivery_chart_geometry_and_values_in_both_languages(self):
        at = self.app
        self.section("Evidence & Methodology")
        at.selectbox(key="_evidence_topic").set_value("Delivery & reviews").run()
        english = at.dataframe[0].value.set_index("Timing")
        for locale, labels in (("en", ["Late", "On time or early"]), ("ru", ["С опозданием", "В срок или раньше"])):
            at.button_group(key="lang").set_value(locale).run()
            self.assert_clean()
            self.assertEqual("Delivery & reviews", at.selectbox(key="_evidence_topic_ru" if locale == "ru" else "_evidence_topic").value)
            chart = json.loads(at.get("vega_lite_chart")[0].proto.spec)
            self.assertEqual(labels, chart["encoding"]["y"]["sort"])
            self.assertEqual([0, 1], chart["encoding"]["x"]["scale"]["domain"])
            self.assertGreaterEqual(chart["height"], 150)
            display = at.dataframe[0].value.set_index("Timing")
            self.assertAlmostEqual(3981 / 6378, display.at[labels[0], "Low-score share"])
            self.assertAlmostEqual(8247 / 89182, display.at[labels[1], "Low-score share"])
            pd.testing.assert_frame_equal(english.reset_index(drop=True), display.reset_index(drop=True))

    def test_translation_catalog_covers_literal_messages_and_actual_categories(self):
        i18n = importlib.import_module("i18n")
        data = importlib.import_module("basket_data").load_research_data()
        for filename in (APP, APP.with_name("research_views.py")):
            for node in ast.walk(ast.parse(filename.read_text(encoding="utf-8"))):
                if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "tr":
                    message = node.args[0]
                    if isinstance(message, ast.Constant):
                        self.assertTrue(message.value in i18n.RU, message.value)
        formatter = Formatter()
        for source, translation in i18n.RU.items():
            fields = lambda text: {field for _, field, _, _ in formatter.parse(text) if field is not None}
            self.assertEqual(fields(source), fields(translation), source)
        categories = set(data.categories["category"])
        for frame in (data.product_pairs, data.category_pairs):
            categories.update(frame["category_a"])
            categories.update(frame["category_b"])
        self.assertFalse(categories - i18n.CATEGORY_RU.keys())
