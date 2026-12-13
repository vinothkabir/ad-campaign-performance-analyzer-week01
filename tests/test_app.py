import json
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import Mock, patch

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = (ROOT / "tests/fixtures/campaigns.csv").read_bytes()
HISTORY = (ROOT / "tests/fixtures/fitness_history.csv").read_bytes()


def figures(app):
    return [json.loads(chart.proto.spec) for chart in app.get("plotly_chart")]


def select_first_row(app):
    app.session_state[app.dataframe[1].key] = {
        "selection": {"rows": [0], "columns": [], "cells": []}
    }
    app.run()


class DashboardTests(unittest.TestCase):
    def dashboard(self, content=FIXTURE):
        uploaded = Mock()
        uploaded.getvalue.return_value = content
        uploader = patch("streamlit.file_uploader", return_value=uploaded)
        uploader.start()
        self.addCleanup(uploader.stop)
        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
        self.assertFalse(app.exception)
        return app

    def test_filters_reset_and_empty_state(self):
        app = self.dashboard()
        self.assertEqual(len(app.tabs), 4)
        self.assertEqual([m.label for m in app.metric], [
            "Total spend", "Total revenue", "Total clicks", "Total conversions",
            "CTR", "Conversion rate", "ROI",
        ])
        self.assertEqual(app.date_input[0].value, (date(2024, 1, 5), date(2024, 2, 2)))
        app.multiselect[0].select("X").run()
        self.assertEqual(app.metric[0].value, "$1,000.00")
        self.assertEqual(app.dataframe[1].value.name.tolist(), ["Sales · A2"])
        app.multiselect[1].select("18-25").run()
        self.assertIn("No campaigns", app.info[0].value)
        app.button[0].click().run()
        self.assertEqual(app.metric[0].value, "$1,520.00")

    def test_benchmark_uses_other_campaigns_with_same_goal(self):
        app = self.dashboard()
        self.assertIn("320.0% ROI", app.info[0].value)
        self.assertIn("40.9% combined", app.info[0].value)
        app.date_input[0].set_value((date(2024, 1, 5), date(2024, 1, 5))).run()
        self.assertEqual(app.metric[0].value, "$420.00")
        self.assertFalse(app.info)

    def test_search_sort_and_chart_controls(self):
        app = self.dashboard()
        app.text_input[0].set_value("alpha")
        app.selectbox[0].select("cpa")
        app.selectbox[1].select("Ascending")
        app.selectbox[3].select("ctr")
        app.selectbox[4].select("Weekly")
        app.segmented_control[1].select("revenue")
        app.toggle[0].set_value(True).run()
        self.assertFalse(app.exception)
        self.assertEqual(app.dataframe[1].value.name.tolist(), ["Sales · A1", "Sales · A4"])
        self.assertEqual(app.dataframe[0].value.platform.iloc[0], "Facebook")
        charts = figures(app)
        self.assertEqual(charts[0]["data"][1]["yaxis"], "y2")
        self.assertEqual(charts[2]["data"][0]["type"], "pie")
        self.assertIn("$1,764.00", charts[3]["data"][0]["text"])
        self.assertEqual(charts[4]["data"][0]["orientation"], "h")
        self.assertEqual(charts[5]["layout"]["barmode"], "group")
        self.assertEqual(len(charts[6]["data"]), 4)
        self.assertEqual(charts[6]["data"][0]["type"], "funnel")
        self.assertEqual(charts[7]["data"][0]["type"], "heatmap")
        self.assertEqual(len(charts[-1]["data"]), 4)
        self.assertEqual(charts[-1]["layout"]["yaxis"]["title"]["text"], "CTR")

    def test_campaign_history_and_name_search(self):
        app = self.dashboard(HISTORY)
        app.text_input[0].set_value("studio").run()
        self.assertEqual(app.dataframe[1].value.cta.tolist(), ["Book a class"])
        self.assertEqual(app.dataframe[1].value.roi.tolist(), [175])
        select_first_row(app)
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[7].value, "$400.00")
        self.assertEqual(app.dataframe[2].value.conversions.tolist(), [20, 120])
        self.assertEqual(len(figures(app)), 12)

    def test_single_record_has_no_fabricated_history(self):
        app = self.dashboard()
        select_first_row(app)
        self.assertFalse(app.exception)
        self.assertIn("one recorded date", app.info[-1].value)
        self.assertEqual(len(app.dataframe[2].value), 1)
        self.assertEqual(app.dataframe[1].value.cta.iloc[0], "—")

    def test_search_across_pages_and_export_all_matches(self):
        header, row, *_ = FIXTURE.splitlines()
        sample = [row.replace(b"A1,", f"B{i:02d},".encode()) for i in range(12)]
        capture = []
        def record_download(_, label, data, **options):
            capture.append(data.decode("utf-8-sig").splitlines())
        with patch("streamlit.delta_generator.DeltaGenerator.download_button", record_download):
            app = self.dashboard(b"\n".join([header, *sample]))
            app.number_input[0].set_value(2).run()
            self.assertEqual(len(app.dataframe[1].value), 2)
            self.assertEqual(len(capture[-1]), 13)
            app.text_input[0].set_value("B01").run()
            self.assertEqual(app.number_input[0].value, 1)
            self.assertEqual(len(capture[-1]), 2)
            self.assertIn("Sales · B01", capture[-1][1])
            app.text_input[0].set_value("no such name").run()
            self.assertIn("No campaigns match this search", app.info[-1].value)

    def test_invalid_rows_require_review_before_partial_results(self):
        app = self.dashboard(FIXTURE.replace(b"$420.00", b""))
        self.assertFalse(app.metric)
        self.assertIn("1 invalid", app.warning[0].value)
        app.checkbox[0].check().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[0].value, "$1,100.00")

    def test_zero_spend_zero_denominators(self):
        app = self.dashboard()
        app.multiselect[0].select("Pinterest").run()
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[-1].value, "—")
        self.assertTrue(any("no spend" in note.value for note in app.info))

    def test_empty_upload(self):
        app = self.dashboard(b"")
        self.assertIn("empty", app.error[0].value)
        self.assertFalse(app.metric)
