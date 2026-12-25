from __future__ import annotations

import re

import numpy as np
import pandas as pd


def _parse_dates(values: pd.Series) -> pd.Series:
    try:
        return pd.to_datetime(values, errors="coerce", format="mixed")
    except (TypeError, ValueError):
        return pd.to_datetime(values, errors="coerce")


def detect_date_columns(df: pd.DataFrame) -> list[str]:
    candidates: list[str] = []
    for column in df.columns:
        series = df[column]
        if pd.api.types.is_datetime64_any_dtype(series):
            parsed = series
        elif pd.api.types.is_object_dtype(series) or pd.api.types.is_string_dtype(series):
            parsed = _parse_dates(series)
        else:
            continue
        valid = parsed.dropna()
        if len(valid) >= 6 and valid.nunique() >= 4 and len(valid) / max(len(df), 1) >= 0.7:
            candidates.append(str(column))
    return candidates


def select_measure(df: pd.DataFrame, analysis_columns: dict) -> str | None:
    numeric = df.select_dtypes(include=[np.number]).columns.tolist()
    preferred = [
        analysis_columns.get(key)
        for key in ("revenue", "expense", "profit")
        if analysis_columns.get(key) in numeric
    ]
    if preferred:
        return preferred[0]

    business_terms = {
        "amount", "balance", "cost", "count", "expense", "income", "price",
        "profit", "quantity", "revenue", "salary", "sales", "score", "spend",
        "total", "units", "value", "visits", "wage",
    }
    identifiers = {"id", "code", "phone", "postal", "zip"}
    for column in numeric:
        words = set(re.findall(r"[a-z0-9]+", re.sub(r"([a-z])([A-Z])", r"\1 \2", str(column)).lower()))
        if words.intersection(business_terms) and not words.intersection(identifiers):
            return str(column)
    for column in numeric:
        words = set(re.findall(r"[a-z0-9]+", str(column).lower()))
        values = pd.to_numeric(df[column], errors="coerce").dropna()
        likely_sequential_identifier = (
            len(values) > 2
            and values.nunique() / len(values) > 0.95
            and values.is_monotonic_increasing
        )
        if (
            not words.intersection(identifiers)
            and not likely_sequential_identifier
            and values.nunique() > 1
        ):
            return str(column)
    return None


def infer_frequency(date_values: pd.Series) -> tuple[str, str, int | None]:
    dates = _parse_dates(date_values).dropna().drop_duplicates().sort_values()
    intervals = dates.diff().dropna().dt.total_seconds() / 86400
    median_days = float(intervals.median()) if not intervals.empty else 30.0
    if median_days >= 300:
        return "YE", "Annual", None
    if median_days >= 80:
        return "QE", "Quarterly", 4
    if median_days >= 20:
        return "ME", "Monthly", 12
    if median_days >= 5:
        return "W-SUN", "Weekly", 52
    return "D", "Daily", 7


def aggregation_description(method: str, frequency_label: str) -> str:
    if method == "sum":
        return (
            f"Values within each {frequency_label.lower()} period are summed. Periods with "
            "no source rows are treated as zero for the forecast series."
        )
    return (
        f"Values within each {frequency_label.lower()} period are averaged. Periods without "
        "observations are excluded from model fitting."
    )


def aggregate_time_series(
    df: pd.DataFrame,
    date_column: str,
    value_column: str,
    frequency: str,
    aggregation: str,
) -> tuple[pd.Series, int]:
    working = df[[date_column, value_column]].copy()
    working[date_column] = _parse_dates(working[date_column])
    working[value_column] = pd.to_numeric(working[value_column], errors="coerce")
    working = working.dropna(subset=[date_column, value_column])
    if working.empty:
        return pd.Series(dtype=float, name=value_column), 0

    grouped = working.set_index(date_column)[value_column].resample(frequency)
    if aggregation == "sum":
        series = grouped.sum(min_count=1).fillna(0.0)
    elif aggregation == "mean":
        series = grouped.mean().dropna()
    else:
        raise ValueError(f"Unsupported aggregation: {aggregation}")
    series.name = value_column
    return series.astype(float), len(working)


def _predict(
    method: str,
    training: np.ndarray,
    steps: int,
    seasonal_period: int | None,
) -> np.ndarray:
    if method == "Last value":
        return np.full(steps, training[-1], dtype=float)
    if method == "Recent average":
        return np.full(steps, float(np.mean(training[-min(3, len(training)):])), dtype=float)
    if method == "Linear trend":
        x_values = np.arange(len(training), dtype=float)
        slope, intercept = np.polyfit(x_values, training, 1)
        return intercept + slope * np.arange(len(training), len(training) + steps, dtype=float)
    if method == "Seasonal naive" and seasonal_period:
        repeats = int(np.ceil(steps / seasonal_period))
        return np.tile(training[-seasonal_period:], repeats)[:steps].astype(float)
    raise ValueError(f"Unsupported forecast method: {method}")


def _candidate_methods(training_size: int, seasonal_period: int | None) -> list[str]:
    methods = ["Last value", "Recent average", "Linear trend"]
    if seasonal_period and training_size >= seasonal_period:
        methods.append("Seasonal naive")
    return methods


def _describe_method(method: str, seasonal_period: int | None) -> str:
    descriptions = {
        "Last value": "Repeats the latest observed value in every future period.",
        "Recent average": "Repeats the mean of up to the latest three observed training periods.",
        "Linear trend": "Extends a least-squares straight-line trend fitted to the training history.",
        "Seasonal naive": (
            f"Repeats the latest {seasonal_period}-period seasonal cycle."
            if seasonal_period
            else "Repeats the latest observed seasonal cycle."
        ),
    }
    return descriptions[method]


def build_forecast(
    history: pd.Series,
    frequency: str,
    horizon: int,
    seasonal_period: int | None,
) -> dict:
    values = history.to_numpy(dtype=float)
    if len(values) < 6:
        raise ValueError("At least 6 observed periods are required to build a forecast.")
    if not np.isfinite(values).all():
        raise ValueError("Forecast history must contain finite numeric values.")

    validation_size = min(6, max(1, len(values) // 5))
    training = values[:-validation_size]
    actual = values[-validation_size:]
    candidate_results: list[tuple[float, int, str, np.ndarray]] = []
    for priority, method in enumerate(_candidate_methods(len(training), seasonal_period)):
        predicted = _predict(method, training, validation_size, seasonal_period)
        error = float(np.mean(np.abs(actual - predicted)))
        candidate_results.append((error, priority, method, predicted))
    mae, _, selected_method, validation_predictions = min(candidate_results)
    candidate_scores = pd.DataFrame([
        {
            "Method": method,
            "Holdout MAE": error,
            "Selected": method == selected_method,
        }
        for error, _, method, _ in sorted(candidate_results)
    ])

    forecast_values = _predict(selected_method, values, horizon, seasonal_period)
    all_nonnegative = bool(np.all(values >= 0))
    if all_nonnegative:
        forecast_values = np.maximum(forecast_values, 0)

    absolute_errors = np.abs(actual - validation_predictions)
    error_margin = float(np.quantile(absolute_errors, 0.8))
    horizon_growth = np.sqrt(np.arange(1, horizon + 1, dtype=float))
    lower = forecast_values - error_margin * horizon_growth
    upper = forecast_values + error_margin * horizon_growth
    if all_nonnegative:
        lower = np.maximum(lower, 0)

    history_index = pd.DatetimeIndex(history.index)
    future_dates = pd.date_range(
        start=history_index[-1],
        periods=horizon + 1,
        freq=frequency,
    )[1:]
    forecast = pd.DataFrame({
        "Period": future_dates,
        "Forecast": forecast_values,
        "Lower estimate": lower,
        "Upper estimate": upper,
    })

    validation_dates = history_index[-validation_size:]
    validation = pd.DataFrame({
        "Period": validation_dates,
        "Actual": actual,
        "Predicted": validation_predictions,
        "Absolute error": absolute_errors,
    })
    wape_denominator = float(np.sum(np.abs(actual)))
    wape = float(np.sum(absolute_errors) / wape_denominator * 100) if wape_denominator else None
    metrics = {"mae": mae, "wape": wape}

    chart_history = pd.DataFrame({
        "Period": history_index,
        "Observed": values,
        "Forecast": np.nan,
        "Lower estimate": np.nan,
        "Upper estimate": np.nan,
    })
    chart_forecast = pd.DataFrame({
        "Period": future_dates,
        "Observed": np.nan,
        "Forecast": forecast_values,
        "Lower estimate": lower,
        "Upper estimate": upper,
    })
    chart_data = pd.concat([chart_history, chart_forecast], ignore_index=True)

    latest = float(values[-1])
    start = float(values[0])
    if start == 0:
        trend_summary = (
            f"The series starts at {start:,.2f} and most recently measured {latest:,.2f}; "
            "a percentage change is unavailable because the first value is zero."
        )
    else:
        change = (latest - start) / abs(start) * 100
        direction = "increased" if change > 0 else "decreased" if change < 0 else "was unchanged"
        trend_summary = (
            f"Across the observed history, the measure {direction} by {abs(change):.1f}% "
            f"from {start:,.2f} to {latest:,.2f}."
        )

    return {
        "model": selected_method,
        "method_description": _describe_method(selected_method, seasonal_period),
        "frequency_description": f"Source dates were grouped into {frequency} periods.",
        "forecast": forecast,
        "validation": validation,
        "candidate_scores": candidate_scores,
        "chart_data": chart_data,
        "metrics": metrics,
        "trend_summary": trend_summary,
    }
