from pathlib import Path
import unittest

import numpy as np
import pandas as pd
from streamlit.testing.v1 import AppTest

from utils.data_processing import analyze_dataframe
from utils.forecasting import (
    aggregate_time_series,
    build_forecast,
    detect_date_columns,
    infer_frequency,
    select_measure,
)


class ForecastingTests(unittest.TestCase):
    def setUp(self):
        self.source = pd.DataFrame({
            "OrderDate": pd.date_range("2024-01-31", periods=30, freq="ME"),
            "Revenue": [
                1000 + index * 35 + (index % 12) * 55
                for index in range(30)
            ],
            "Region": ["West", "East", "Central"] * 10,
        })

    def test_detects_actual_dates_measure_and_monthly_cadence(self):
        analysis = analyze_dataframe(self.source)

        self.assertIn("OrderDate", detect_date_columns(self.source))
        self.assertEqual(select_measure(self.source, analysis["columns"]), "Revenue")
        self.assertEqual(infer_frequency(self.source["OrderDate"])[:2], ("ME", "Monthly"))

    def test_does_not_choose_monotonic_identifiers_as_forecast_measure(self):
        source = pd.DataFrame({
            "EventDate": pd.date_range("2025-01-01", periods=8, freq="D"),
            "Customer ID": range(1001, 1009),
        })

        self.assertIsNone(select_measure(source, {}))

    def test_forecast_is_deterministic_and_reports_holdout_error(self):
        history, row_count = aggregate_time_series(
            self.source,
            "OrderDate",
            "Revenue",
            "ME",
            "sum",
        )

        first = build_forecast(history, "ME", 6, 12)
        second = build_forecast(history, "ME", 6, 12)

        self.assertEqual(row_count, len(self.source))
        self.assertEqual(first["model"], second["model"])
        pd.testing.assert_frame_equal(first["forecast"], second["forecast"])
        self.assertEqual(len(first["forecast"]), 6)
        self.assertEqual(len(first["validation"]), 6)
        self.assertTrue(np.isfinite(first["forecast"]["Forecast"]).all())
        self.assertTrue((first["forecast"]["Lower estimate"] <= first["forecast"]["Forecast"]).all())
        self.assertTrue((first["forecast"]["Forecast"] <= first["forecast"]["Upper estimate"]).all())
        self.assertGreaterEqual(first["metrics"]["mae"], 0)

    def test_forecast_page_renders_from_uploaded_dataset(self):
        page_path = Path(__file__).resolve().parents[1] / "app_pages" / "predict.py"
        app = AppTest.from_file(str(page_path))
        app.session_state["clean_df"] = self.source
        app.session_state["analysis"] = analyze_dataframe(self.source)

        app.run()

        self.assertFalse(app.exception)
        self.assertEqual(len(app.echarts_chart), 1)
        self.assertTrue(any("Holdout MAE" in metric.label for metric in app.metric))
        self.assertEqual(len(app.dataframe), 3)

    def test_forecast_page_refuses_to_forecast_an_identifier(self):
        source = pd.DataFrame({
            "EventDate": pd.date_range("2025-01-01", periods=8, freq="D"),
            "Customer ID": range(1001, 1009),
        })
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app_pages" / "predict.py"))
        app.session_state["clean_df"] = source
        app.session_state["analysis"] = analyze_dataframe(source)

        app.run()

        self.assertFalse(app.exception)
        self.assertTrue(any("meaningful numeric measure" in info.value for info in app.info))
        self.assertEqual(len(app.echarts_chart), 0)


if __name__ == "__main__":
    unittest.main()
