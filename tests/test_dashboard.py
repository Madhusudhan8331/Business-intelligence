import unittest
from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

from utils.data_processing import analyze_dataframe, clean_dataframe


class DashboardTests(unittest.TestCase):
    def run_dashboard(self, source: pd.DataFrame) -> AppTest:
        cleaned, _ = clean_dataframe(source)
        dashboard_path = Path(__file__).resolve().parents[1] / "app_pages" / "dashboard.py"
        app = AppTest.from_file(str(dashboard_path))
        app.session_state["clean_df"] = cleaned
        app.session_state["analysis"] = analyze_dataframe(cleaned)
        app.session_state["insights"] = "## Executive summary\nComputed from uploaded data."
        app.session_state["uploaded_files"] = [{"name": "uploaded.csv"}]
        app.run()
        return app

    def test_category_filter_updates_data_driven_dashboard(self):
        source = pd.DataFrame({
            "OrderDate": ["2026-01-01", "2026-02-01", "2026-03-01", "2026-04-01"],
            "Revenue": [100, 150, 200, 250],
            "Cost": [50, 70, 90, 110],
            "Product": ["A", "B", "A", "B"],
            "Category": ["Retail", "Online", "Retail", "Online"],
            "Region": ["West", "East", "West", "East"],
            "Customer ID": ["C1", "C2", "C3", "C1"],
        })
        app = self.run_dashboard(source)
        self.assertFalse(app.exception)
        self.assertGreaterEqual(len(app.echarts_chart), 4)

        next(select for select in app.selectbox if select.label == "Category").select("Retail").run()

        self.assertFalse(app.exception)
        records = next(metric.value for metric in app.metric if metric.label == "Records")
        self.assertEqual(str(records), "2")

    def test_non_financial_dataset_uses_available_fields(self):
        source = pd.DataFrame({
            "Employee": ["E1", "E2", "E3"],
            "Department": ["Sales", "Engineering", "Sales"],
            "Age": [31, 42, 27],
            "Salary": [72000, 98000, 68000],
        })
        app = self.run_dashboard(source)

        self.assertFalse(app.exception)
        self.assertGreaterEqual(len(app.echarts_chart), 2)
        self.assertTrue(any(metric.label == "Records" for metric in app.metric))
        self.assertFalse(any(metric.label == "Revenue" for metric in app.metric))

    def test_comparative_charts_adapt_to_numeric_category_and_date_fields(self):
        source = pd.DataFrame({
            "OrderDate": [
                "2026-01-01", "2026-01-15", "2026-02-01",
                "2026-02-15", "2026-03-01", "2026-03-15",
            ],
            "Revenue": [120, 150, 180, 210, 240, 270],
            "Cost": [70, 80, 90, 100, 110, 120],
            "Region": ["West", "East", "West", "East", "West", "East"],
            "Channel": ["Online", "Retail", "Retail", "Online", "Online", "Retail"],
        })
        app = self.run_dashboard(source)

        self.assertFalse(app.exception)
        self.assertGreaterEqual(len(app.echarts_chart), 10)
        self.assertTrue(any(item.label == "Rows" for item in app.selectbox))
        self.assertTrue(any(item.label == "X-axis measure" for item in app.selectbox))

        next(item for item in app.selectbox if item.label == "Rows").select("Region").run()

        self.assertFalse(app.exception)
        self.assertGreaterEqual(len(app.echarts_chart), 10)

    def test_comparison_matrix_handles_categories_without_shared_records(self):
        source = pd.DataFrame({
            "Region": ["West", "East", None, None],
            "Channel": [None, None, "Online", "Retail"],
            "Revenue": [120, 150, 180, 210],
            "Cost": [70, 80, 90, 100],
        })
        app = self.run_dashboard(source)

        self.assertFalse(app.exception)

    def test_export_page_uses_filtered_dashboard_data(self):
        source = pd.DataFrame({
            "Department": ["Sales", "Engineering", "Support"],
            "Salary": [72000, 98000, 68000],
        })
        cleaned, _ = clean_dataframe(source)
        filtered = cleaned[cleaned["Department"] == "Sales"]
        export_path = Path(__file__).resolve().parents[1] / "app_pages" / "export.py"
        app = AppTest.from_file(str(export_path))
        app.session_state["clean_df"] = cleaned
        app.session_state["analysis"] = analyze_dataframe(cleaned)
        app.session_state["insights"] = ""
        app.session_state["dashboard_export_df"] = filtered
        app.session_state["dashboard_export_analysis"] = analyze_dataframe(filtered)
        app.session_state["dashboard_export_insights"] = ""

        app.run()
        self.assertFalse(app.exception)
        self.assertTrue(any("1 record" in caption.value for caption in app.caption))

        next(button for button in app.button if button.label == "Choose CSV").click().run()
        next(button for button in app.button if button.label == "Download report").click().run()

        self.assertFalse(app.exception)
        self.assertTrue(
            any(button.label == "Save CSV" for button in app.get("download_button"))
        )


if __name__ == "__main__":
    unittest.main()
