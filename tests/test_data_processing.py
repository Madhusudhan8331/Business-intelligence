import unittest

import pandas as pd

from utils.data_processing import analyze_dataframe, clean_dataframe


class CleanDataFrameTests(unittest.TestCase):
    def test_numeric_amounts_stay_numeric_and_currency_values_parse(self):
        source = pd.DataFrame({
            "OrderDate": ["2026-01-01", "2026-02-01", "2026-03-01"],
            "Revenue": ["$1,200.50", "($200.00)", "$900.00"],
            "Order ID": [10001, 10002, 10003],
        })

        cleaned, _ = clean_dataframe(source)

        self.assertTrue(pd.api.types.is_datetime64_any_dtype(cleaned["OrderDate"]))
        self.assertTrue(pd.api.types.is_numeric_dtype(cleaned["Revenue"]))
        self.assertTrue(pd.api.types.is_numeric_dtype(cleaned["Order ID"]))
        self.assertEqual(cleaned["Revenue"].tolist(), [1200.5, -200.0, 900.0])

    def test_analysis_uses_computed_revenue_and_expense_values(self):
        source = pd.DataFrame({
            "Sales Date": pd.to_datetime(["2026-01-01", "2026-02-01"]),
            "Sales": [100.0, 150.0],
            "Operating Cost": [60.0, 80.0],
            "Region": ["West", "East"],
        })

        analysis = analyze_dataframe(source)

        self.assertEqual(analysis["kpis"]["revenue"], 250.0)
        self.assertEqual(analysis["kpis"]["expenses"], 140.0)
        self.assertEqual(analysis["kpis"]["profit"], 110.0)
        self.assertEqual(analysis["breakdowns"]["region"][0]["name"], "East")
        self.assertEqual(len(analysis["trend"]), 2)

    def test_numeric_year_field_is_not_misread_as_nanoseconds(self):
        source = pd.DataFrame({
            "Year": [2018, 2019, 2020, 2021, 2022, 2023],
            "Revenue": [100, 110, 125, 140, 155, 175],
        })

        cleaned, _ = clean_dataframe(source)
        analysis = analyze_dataframe(cleaned)

        self.assertTrue(pd.api.types.is_datetime64_any_dtype(cleaned["Year"]))
        self.assertEqual(cleaned["Year"].dt.year.tolist(), source["Year"].tolist())
        self.assertEqual(analysis["columns"]["date"], "Year")


if __name__ == "__main__":
    unittest.main()
