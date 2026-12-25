from __future__ import annotations

import io
import json
import re
from pathlib import Path
from typing import Iterable

import pymupdf
import numpy as np
import pandas as pd
from docx import Document


MAX_FILE_SIZE = 25 * 1024 * 1024
SUPPORTED = {".xlsx", ".xls", ".csv", ".pdf", ".docx", ".doc", ".json", ".txt"}


def validate_upload(filename: str, size: int) -> str | None:
    suffix = Path(filename).suffix.lower()
    if suffix not in SUPPORTED:
        return f"Unsupported file type: {suffix or 'unknown'}"
    if size <= 0:
        return "The uploaded file is empty."
    if size > MAX_FILE_SIZE:
        return "File exceeds the 25 MB maximum upload size."
    return None


def read_file(uploaded_file) -> tuple[pd.DataFrame, str]:
    suffix = Path(uploaded_file.name).suffix.lower()
    name = uploaded_file.name
    content = uploaded_file.getvalue()

    if suffix == ".csv":
        parse_error = None
        for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
            try:
                df = pd.read_csv(io.BytesIO(content), encoding=encoding, sep=None, engine="python")
                break
            except (UnicodeDecodeError, pd.errors.ParserError) as exc:
                parse_error = exc
        else:
            raise ValueError("The CSV could not be parsed. Check its encoding and delimiter.") from parse_error
        return df, "CSV table"
    if suffix in {".xlsx", ".xls"}:
        df = pd.read_excel(io.BytesIO(content), sheet_name=0)
        return df, "Excel worksheet"
    if suffix == ".json":
        parsed = json.loads(content.decode("utf-8"))
        if isinstance(parsed, list):
            df = pd.json_normalize(parsed)
        elif isinstance(parsed, dict):
            if "data" in parsed and isinstance(parsed["data"], list):
                df = pd.json_normalize(parsed["data"])
            else:
                df = pd.DataFrame([parsed])
        else:
            raise ValueError("JSON must contain an object or array of records.")
        return df, "JSON records"
    if suffix == ".txt":
        text = content.decode("utf-8", errors="replace")
        df = pd.DataFrame({"Document Text": [line.strip() for line in text.splitlines() if line.strip()]})
        return df, "Text document"
    if suffix == ".docx":
        document = Document(io.BytesIO(content))
        rows = []
        for paragraph in document.paragraphs:
            if paragraph.text.strip():
                rows.append(paragraph.text.strip())
        for table in document.tables:
            for row in table.rows:
                rows.append(" | ".join(cell.text.strip() for cell in row.cells))
        df = pd.DataFrame({"Document Text": rows})
        return df, "Word document"
    if suffix == ".pdf":
        document = pymupdf.open(stream=content, filetype="pdf")
        rows = []
        for page in document:
            text = page.get_text("text").strip()
            if text:
                rows.extend(line.strip() for line in text.splitlines() if line.strip())
        document.close()
        if not rows:
            raise ValueError("No readable text could be extracted from the PDF.")
        df = pd.DataFrame({"Document Text": rows})
        return df, "PDF text"
    raise ValueError(f"Unsupported file format: {name}")


def clean_dataframe(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    working = df.copy()
    original_rows = len(working)
    original_columns = len(working.columns)
    normalized_columns = []
    seen_columns = {}
    for index, column in enumerate(working.columns, start=1):
        name = str(column).strip()
        if not name or name.lower() in {"nan", "none", "unnamed: 0"}:
            name = f"Column {index}"
        count = seen_columns.get(name, 0) + 1
        seen_columns[name] = count
        normalized_columns.append(name if count == 1 else f"{name}_{count}")
    working.columns = normalized_columns
    missing_before = int(working.isna().sum().sum())
    working = working.drop_duplicates()

    for column in working.columns:
        series = working[column].replace(r"^\s*$", np.nan, regex=True)
        series = series.replace(
            ["N/A", "n/a", "NA", "na", "null", "NULL", "None", "-", "--"],
            np.nan,
        )

        spaced_column = re.sub(r"([a-z])([A-Z])", r"\1 \2", column)
        column_words = set(re.findall(r"[a-z0-9]+", spaced_column.lower()))
        name_suggests_date = bool(column_words.intersection({"date", "time", "month", "year"}))
        non_numeric = not pd.api.types.is_numeric_dtype(series)
        date_shaped = False
        if non_numeric:
            text = series.dropna().astype(str).str.strip()
            date_shaped = bool(
                text.str.contains(
                    r"(?:\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4})|"
                    r"(?:\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b.*\d{2,4})",
                    case=False,
                    regex=True,
                ).mean() >= 0.8
            ) if not text.empty else False

        converted = pd.Series(pd.NaT, index=series.index, dtype="datetime64[ns]")
        if pd.api.types.is_numeric_dtype(series):
            numeric_dates = pd.to_numeric(series, errors="coerce")
            if "year" in column_words:
                year_mask = (
                    numeric_dates.between(1900, 2200)
                    & numeric_dates.mod(1).eq(0)
                )
                if year_mask.mean() >= 0.8:
                    year_text = numeric_dates.where(year_mask).astype("Int64").astype("string")
                    converted = pd.to_datetime(year_text, format="%Y", errors="coerce")
            elif name_suggests_date:
                date_mask = (
                    numeric_dates.between(10000101, 99991231)
                    & numeric_dates.mod(1).eq(0)
                )
                if date_mask.mean() >= 0.8:
                    date_text = numeric_dates.where(date_mask).astype("Int64").astype("string")
                    converted = pd.to_datetime(date_text, format="%Y%m%d", errors="coerce")
        elif name_suggests_date or date_shaped:
            converted = pd.to_datetime(series, errors="coerce", format="mixed")
        if converted.notna().mean() >= 0.8:
            working[column] = converted
            continue

        numeric_text = series.astype("string").str.strip()
        negative = numeric_text.str.match(r"^\(.*\)$", na=False)
        numeric_text = numeric_text.str.replace(r"[,$£€%\s]", "", regex=True)
        numeric_text = numeric_text.str.replace(r"^\((.*)\)$", r"\1", regex=True)
        numeric = pd.to_numeric(numeric_text, errors="coerce")
        numeric.loc[negative] = -numeric.loc[negative].abs()
        if numeric.notna().mean() >= 0.8:
            working[column] = numeric
            continue
        working[column] = series.astype("string").str.strip()

    working = working.dropna(how="all")
    working = working.dropna(axis=1, how="all")
    missing_after = int(working.isna().sum().sum())
    duplicates_removed = original_rows - len(working)

    numeric = working.select_dtypes(include=[np.number]).columns.tolist()
    categorical = working.select_dtypes(include=["object", "string", "category", "bool"]).columns.tolist()
    dates = working.select_dtypes(include=["datetime64"]).columns.tolist()

    quality = {
        "original_rows": original_rows,
        "rows": len(working),
        "original_columns": original_columns,
        "columns": len(working.columns),
        "missing_before": missing_before,
        "missing_after": missing_after,
        "duplicates_removed": duplicates_removed,
        "numeric_columns": numeric,
        "categorical_columns": categorical,
        "date_columns": dates,
    }
    return working, quality


def find_column(df: pd.DataFrame, tokens: Iterable[str]) -> str | None:
    for column in df.columns:
        spaced = re.sub(r"([a-z])([A-Z])", r"\1 \2", str(column))
        words = set(re.findall(r"[a-z0-9]+", spaced.lower()))
        if any(token.lower() in words for token in tokens):
            return str(column)
    return None


def analyze_dataframe(df: pd.DataFrame) -> dict:
    quality = {
        "rows": len(df),
        "columns": len(df.columns),
        "missing": int(df.isna().sum().sum()),
        "duplicates": int(df.duplicated().sum()),
        "numeric_columns": df.select_dtypes(include=[np.number]).columns.tolist(),
        "categorical_columns": df.select_dtypes(include=["object", "string", "category", "bool"]).columns.tolist(),
        "date_columns": df.select_dtypes(include=["datetime64"]).columns.tolist(),
    }
    numeric_df = df.select_dtypes(include=[np.number])
    revenue_col = find_column(numeric_df, ("revenue", "sales", "turnover", "income", "amount"))
    expense_col = find_column(numeric_df, ("expense", "cost", "spend"))
    profit_col = find_column(numeric_df, ("profit", "margin", "net"))
    date_col = find_column(df, ("date", "month", "year", "time"))
    product_col = find_column(df, ("product", "item", "sku"))
    region_col = find_column(df, ("region", "state", "country", "location"))
    category_col = find_column(df, ("category", "segment", "department"))
    customer_col = find_column(df, ("customer", "client", "account"))

    def total(column: str | None) -> float | None:
        if column and column in df.columns:
            values = pd.to_numeric(df[column], errors="coerce").dropna()
            return float(values.sum()) if not values.empty else None
        return None

    revenue = total(revenue_col)
    expenses = total(expense_col)
    profit = total(profit_col)
    if profit is None and revenue is not None and expenses is not None:
        profit = revenue - expenses

    summary_stats = {}
    for column in df.select_dtypes(include=[np.number]).columns:
        series = pd.to_numeric(df[column], errors="coerce").dropna()
        if not series.empty:
            summary_stats[str(column)] = {
                "mean": float(series.mean()),
                "median": float(series.median()),
                "min": float(series.min()),
                "max": float(series.max()),
                "std": float(series.std()) if len(series) > 1 else 0.0,
                "sum": float(series.sum()),
            }

    breakdowns = {}
    measure = revenue_col or (quality["numeric_columns"][0] if quality["numeric_columns"] else None)
    if measure:
        for label, dimension in (
            ("product", product_col),
            ("category", category_col),
            ("region", region_col),
        ):
            if dimension and dimension != measure:
                grouped = (
                    df.groupby(dimension, dropna=True)[measure]
                    .sum()
                    .sort_values(ascending=False)
                    .head(5)
                )
                breakdowns[label] = [
                    {"name": str(name), "value": float(value)}
                    for name, value in grouped.items()
                ]

    trend = []
    if date_col and measure:
        trend_df = df[[date_col, measure]].copy()
        trend_df[date_col] = pd.to_datetime(trend_df[date_col], errors="coerce")
        trend_df[measure] = pd.to_numeric(trend_df[measure], errors="coerce")
        trend_df = trend_df.dropna()
        if not trend_df.empty:
            trend_df["period"] = trend_df[date_col].dt.to_period("M").astype(str)
            grouped_trend = trend_df.groupby("period")[measure].sum().sort_index()
            trend = [
                {"period": str(period), "value": float(value)}
                for period, value in grouped_trend.tail(24).items()
            ]

    return {
        "quality": quality,
        "columns": {"revenue": revenue_col, "expense": expense_col, "profit": profit_col,
                    "date": date_col, "product": product_col, "region": region_col,
                    "category": category_col, "customer": customer_col},
        "kpis": {"revenue": revenue, "expenses": expenses, "profit": profit},
        "summary_stats": summary_stats,
        "breakdowns": breakdowns,
        "trend": trend,
        "correlations": df.select_dtypes(include=[np.number]).corr().fillna(0).round(3).to_dict(),
    }
