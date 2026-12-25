from __future__ import annotations

import io
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image, ImageDraw, ImageFont

from utils.forecasting import select_measure


BACKGROUND = "#0B1020"
SURFACE = "#111A2E"
GRID = "#263650"
TEXT = "#F8FAFC"
MUTED = "#A8B3C7"
PALETTE = ["#3B82F6", "#06B6D4", "#8B5CF6", "#10B981", "#F59E0B", "#EC4899"]


def _font(size: int, bold: bool = False) -> ImageFont.ImageFont:
    candidates = (
        [r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\arialbd.ttf"]
        if bold
        else [r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf"]
    )
    candidates.extend([
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ])
    for candidate in candidates:
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size=size)
    return ImageFont.load_default(size=size)


def _canvas(title: str, subtitle: str = "") -> tuple[Image.Image, ImageDraw.ImageDraw]:
    image = Image.new("RGB", (1600, 800), BACKGROUND)
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((36, 34, 1564, 766), radius=28, fill=SURFACE)
    draw.text((82, 66), title, fill=TEXT, font=_font(42, bold=True))
    if subtitle:
        draw.text((84, 126), subtitle[:140], fill=MUTED, font=_font(23))
    return image, draw


def _png_bytes(image: Image.Image) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    return buffer.getvalue()


def _short_number(value: float) -> str:
    absolute = abs(value)
    if absolute >= 1_000_000_000:
        return f"{value / 1_000_000_000:.1f}B"
    if absolute >= 1_000_000:
        return f"{value / 1_000_000:.1f}M"
    if absolute >= 10_000:
        return f"{value / 1_000:.1f}K"
    return f"{value:,.1f}"


def _value_measure(df: pd.DataFrame, analysis: dict) -> str | None:
    columns = analysis.get("columns", {})
    return select_measure(df, columns)


def _date_column(df: pd.DataFrame, analysis: dict) -> str | None:
    candidate = analysis.get("columns", {}).get("date")
    if candidate in df.columns:
        return candidate
    datetime_columns = df.select_dtypes(include=["datetime64"]).columns.tolist()
    return str(datetime_columns[0]) if datetime_columns else None


def create_trend_chart(df: pd.DataFrame, analysis: dict) -> bytes | None:
    date_column = _date_column(df, analysis)
    measure = _value_measure(df, analysis)
    if not date_column or not measure or df.empty:
        return None

    working = df[[date_column, measure]].copy()
    working[date_column] = pd.to_datetime(working[date_column], errors="coerce")
    working[measure] = pd.to_numeric(working[measure], errors="coerce")
    working = working.dropna().sort_values(date_column)
    if working.empty:
        return None
    working["Period"] = working[date_column].dt.to_period("M").astype(str)
    is_flow = measure == analysis.get("columns", {}).get("revenue") or measure in {
        analysis.get("columns", {}).get("expense"),
        analysis.get("columns", {}).get("profit"),
    }
    trend = working.groupby("Period", as_index=False)[measure].agg(
        "sum" if is_flow else "mean"
    ).tail(24)
    if len(trend) < 2:
        return None

    image, draw = _canvas(
        f"Observed trend · {measure}",
        f"Monthly {'total' if is_flow else 'average'} from uploaded records · {len(trend)} periods",
    )
    left, top, right, bottom = 150, 220, 1490, 650
    values = trend[measure].to_numpy(dtype=float)
    low, high = float(np.min(values)), float(np.max(values))
    spread = high - low
    if spread == 0:
        low -= max(abs(low) * 0.1, 1.0)
        high += max(abs(high) * 0.1, 1.0)
    else:
        low -= spread * 0.12
        high += spread * 0.12
    for tick in range(5):
        y = int(bottom - tick * (bottom - top) / 4)
        value = low + tick * (high - low) / 4
        draw.line((left, y, right, y), fill=GRID, width=2)
        draw.text((75, y - 15), _short_number(value), fill=MUTED, font=_font(20))

    points = []
    for index, value in enumerate(values):
        x = int(left + index * (right - left) / max(len(values) - 1, 1))
        y = int(bottom - (value - low) / (high - low) * (bottom - top))
        points.append((x, y))
    if len(points) > 1:
        draw.line(points, fill=PALETTE[0], width=7, joint="curve")
    for index, (x, y) in enumerate(points):
        radius = 8 if index in {0, len(points) - 1} else 5
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=PALETTE[1])

    label_indexes = sorted(set([0, len(trend) // 2, len(trend) - 1]))
    for index in label_indexes:
        x = int(left + index * (right - left) / max(len(trend) - 1, 1))
        label = str(trend["Period"].iloc[index])
        draw.text((x - 42, bottom + 22), label, fill=MUTED, font=_font(19))
    draw.text((right - 185, top - 8), f"Latest  {_short_number(values[-1])}", fill=PALETTE[1], font=_font(22, True))
    return _png_bytes(image)


def _category_values(
    df: pd.DataFrame, analysis: dict, measure: str | None
) -> tuple[str | None, pd.Series]:
    columns = analysis.get("columns", {})
    dimension = next(
        (
            columns.get(key)
            for key in ("category", "product", "region")
            if columns.get(key) in df.columns
        ),
        None,
    )
    if dimension is None:
        candidates = [
            column
            for column in df.select_dtypes(include=["object", "string", "category"]).columns
            if 1 < df[column].nunique(dropna=True) <= 30
        ]
        dimension = str(candidates[0]) if candidates else None
    if dimension is None:
        return None, pd.Series(dtype=float)

    if measure and not pd.api.types.is_numeric_dtype(df[dimension]):
        values = (
            df.groupby(dimension, dropna=True)[measure]
            .sum(min_count=1)
            .dropna()
            .sort_values(ascending=False)
            .head(10)
        )
    else:
        values = df[dimension].dropna().astype(str).value_counts().head(10)
    return str(dimension), values.astype(float)


def create_category_chart(df: pd.DataFrame, analysis: dict) -> bytes | None:
    measure = _value_measure(df, analysis)
    dimension, values = _category_values(df, analysis, measure)
    if dimension is None or values.empty:
        return None
    image, draw = _canvas(
        f"Top contributors · {dimension}",
        f"Top {len(values)} observed groups" + (f" · measure: {measure}" if measure else " · record count"),
    )
    left, right = 360, 1460
    top, row_height = 210, 48
    max_value = max(float(values.abs().max()), 1.0)
    for index, (label, value) in enumerate(values.items()):
        y = top + index * row_height
        draw.text((82, y + 3), str(label)[:32], fill=TEXT, font=_font(21))
        bar_width = int(abs(float(value)) / max_value * 820)
        draw.rounded_rectangle(
            (left, y, left + bar_width, y + 28),
            radius=12,
            fill=PALETTE[index % len(PALETTE)],
        )
        draw.text(
            (min(left + bar_width + 14, right - 100), y + 1),
            _short_number(float(value)),
            fill=MUTED,
            font=_font(20, bold=True),
        )
    return _png_bytes(image)


def create_distribution_chart(df: pd.DataFrame, analysis: dict) -> bytes | None:
    measure = _value_measure(df, analysis)
    if not measure or measure not in df.columns:
        return None
    values = pd.to_numeric(df[measure], errors="coerce").dropna().to_numpy(dtype=float)
    if len(values) < 2:
        return None
    counts, edges = np.histogram(
        values,
        bins=min(12, max(4, int(np.sqrt(len(values))))),
    )
    image, draw = _canvas(
        f"Distribution · {measure}",
        f"{len(values):,} actual observations · histogram",
    )
    left, top, right, bottom = 150, 220, 1490, 650
    max_count = max(int(counts.max()), 1)
    bar_width = (right - left) / len(counts)
    for tick in range(5):
        y = int(bottom - tick * (bottom - top) / 4)
        draw.line((left, y, right, y), fill=GRID, width=2)
    for index, count in enumerate(counts):
        x1 = int(left + index * bar_width + 4)
        x2 = int(left + (index + 1) * bar_width - 4)
        bar_height = int(count / max_count * (bottom - top))
        draw.rounded_rectangle(
            (x1, bottom - bar_height, x2, bottom),
            radius=8,
            fill=PALETTE[index % len(PALETTE)],
        )
    draw.text((left, bottom + 22), _short_number(float(edges[0])), fill=MUTED, font=_font(19))
    draw.text(
        (right - 120, bottom + 22),
        _short_number(float(edges[-1])),
        fill=MUTED,
        font=_font(19),
    )
    return _png_bytes(image)


def create_correlation_chart(df: pd.DataFrame) -> bytes | None:
    numeric = df.select_dtypes(include=[np.number])
    if numeric.shape[1] < 2:
        return None
    numeric = numeric.iloc[:, :10]
    correlation = numeric.corr().fillna(0)
    labels = [str(column)[:10] for column in numeric.columns]
    size = len(labels)
    image, draw = _canvas(
        "Correlation analysis",
        "Pearson correlation across numeric fields · association does not establish causation",
    )
    cell = max(44, min(150, 560 // size))
    left, top = (1600 - size * cell) // 2, 220
    for index, label in enumerate(labels):
        draw.text(
            (left + index * cell, top - 34),
            label,
            fill=MUTED,
            font=_font(15),
        )
        draw.text(
            (left - 190, top + index * cell + 10),
            label,
            fill=MUTED,
            font=_font(17),
        )
    for row in range(size):
        for column in range(size):
            value = float(correlation.iloc[row, column])
            if value < 0:
                ratio = min(1.0, abs(value))
                color = (
                    int(17 + ratio * (236 - 17)),
                    int(27 + ratio * (72 - 27)),
                    int(46 + ratio * (153 - 46)),
                )
            else:
                ratio = min(1.0, value)
                color = (
                    int(17 + ratio * (34 - 17)),
                    int(27 + ratio * (211 - 27)),
                    int(46 + ratio * (238 - 46)),
                )
            x1, y1 = left + column * cell, top + row * cell
            draw.rectangle((x1, y1, x1 + cell - 2, y1 + cell - 2), fill=color)
            if cell >= 48:
                draw.text((x1 + 6, y1 + 13), f"{value:.2f}", fill=TEXT, font=_font(16, True))
    draw.text((left, top + size * cell + 30), "−1.0  ←  negative       0  neutral       positive  →  +1.0", fill=MUTED, font=_font(18))
    return _png_bytes(image)


def create_bar_chart(
    title: str,
    labels: list[str],
    values: list[float],
    subtitle: str,
) -> bytes | None:
    if not labels or not values:
        return None
    image, draw = _canvas(title, subtitle)
    left, right = 360, 1460
    top, row_height = 220, min(55, 500 // len(labels))
    max_value = max(max(abs(float(value)) for value in values), 1.0)
    for index, (label, value) in enumerate(zip(labels, values, strict=False)):
        y = top + index * row_height
        draw.text((82, y + 3), str(label)[:34], fill=TEXT, font=_font(20))
        width = int(abs(float(value)) / max_value * 840)
        draw.rounded_rectangle(
            (left, y, left + width, y + 30),
            radius=12,
            fill=PALETTE[index % len(PALETTE)],
        )
        draw.text(
            (min(left + width + 14, right - 110), y + 2),
            _short_number(float(value)),
            fill=MUTED,
            font=_font(19, True),
        )
    return _png_bytes(image)


def create_forecast_chart(
    history: pd.Series,
    forecast: pd.DataFrame,
    title: str,
    subtitle: str,
) -> bytes | None:
    if history.empty or forecast.empty:
        return None

    observed = history.tail(12).astype(float)
    forecast_periods = pd.to_datetime(forecast["Period"], errors="coerce")
    forecast_values = pd.to_numeric(forecast["Forecast"], errors="coerce")
    lower = pd.to_numeric(forecast["Lower estimate"], errors="coerce")
    upper = pd.to_numeric(forecast["Upper estimate"], errors="coerce")
    valid_forecast = forecast_periods.notna() & forecast_values.notna()
    forecast_periods = forecast_periods[valid_forecast]
    forecast_values = forecast_values[valid_forecast]
    lower = lower[valid_forecast].fillna(forecast_values)
    upper = upper[valid_forecast].fillna(forecast_values)
    if forecast_values.empty:
        return None

    image, draw = _canvas(title, subtitle)
    left, top, right, bottom = 150, 220, 1490, 650
    all_values = np.concatenate([
        observed.to_numpy(dtype=float),
        lower.to_numpy(dtype=float),
        upper.to_numpy(dtype=float),
    ])
    low, high = float(np.nanmin(all_values)), float(np.nanmax(all_values))
    spread = high - low
    padding = spread * 0.12 if spread else max(abs(high) * 0.1, 1.0)
    low -= padding
    high += padding

    for tick in range(5):
        y = int(bottom - tick * (bottom - top) / 4)
        value = low + tick * (high - low) / 4
        draw.line((left, y, right, y), fill=GRID, width=2)
        draw.text((75, y - 15), _short_number(value), fill=MUTED, font=_font(20))

    total_points = len(observed) + len(forecast_values)
    x_positions = [
        int(left + index * (right - left) / max(total_points - 1, 1))
        for index in range(total_points)
    ]

    def y_position(value: float) -> int:
        return int(bottom - (value - low) / (high - low) * (bottom - top))

    observed_points = [
        (x_positions[index], y_position(float(value)))
        for index, value in enumerate(observed.to_numpy(dtype=float))
    ]
    forecast_offset = len(observed)
    forecast_points = [
        (x_positions[forecast_offset + index], y_position(float(value)))
        for index, value in enumerate(forecast_values.to_numpy(dtype=float))
    ]
    upper_points = [
        (x_positions[forecast_offset + index], y_position(float(value)))
        for index, value in enumerate(upper.to_numpy(dtype=float))
    ]
    lower_points = [
        (x_positions[forecast_offset + index], y_position(float(value)))
        for index, value in enumerate(lower.to_numpy(dtype=float))
    ]

    draw.polygon(upper_points + list(reversed(lower_points)), fill="#302B55")
    if len(observed_points) > 1:
        draw.line(observed_points, fill=PALETTE[0], width=7, joint="curve")
    if forecast_points:
        draw.line(
            [observed_points[-1], *forecast_points],
            fill=PALETTE[2],
            width=7,
            joint="curve",
        )
    for x, y in observed_points:
        draw.ellipse((x - 6, y - 6, x + 6, y + 6), fill=PALETTE[1])
    for x, y in forecast_points:
        draw.ellipse((x - 7, y - 7, x + 7, y + 7), fill=PALETTE[2])

    boundary_x = (observed_points[-1][0] + forecast_points[0][0]) // 2
    for y in range(top, bottom, 18):
        draw.line((boundary_x, y, boundary_x, min(y + 9, bottom)), fill=MUTED, width=2)

    date_labels = [
        pd.Timestamp(date).strftime("%b %y")
        for date in observed.index
    ] + [
        pd.Timestamp(date).strftime("%b %y")
        for date in forecast_periods
    ]
    label_step = max(1, len(date_labels) // 9)
    selected_indexes = set(range(0, len(date_labels), label_step))
    selected_indexes.update({0, len(date_labels) - 1, len(observed) - 1, len(observed)})
    for index in sorted(selected_indexes):
        x = x_positions[index]
        draw.text((x - 26, bottom + 22), date_labels[index], fill=MUTED, font=_font(17))

    legend_y = 178
    draw.line((1020, legend_y + 10, 1060, legend_y + 10), fill=PALETTE[0], width=6)
    draw.text((1070, legend_y - 2), "Observed", fill=TEXT, font=_font(18))
    draw.line((1230, legend_y + 10, 1270, legend_y + 10), fill=PALETTE[2], width=6)
    draw.text((1280, legend_y - 2), "Forecast", fill=TEXT, font=_font(18))
    draw.rounded_rectangle((82, 705, 105, 728), radius=5, fill="#302B55")
    draw.text((116, 703), "Estimated range (holdout-error based)", fill=MUTED, font=_font(18))
    return _png_bytes(image)


def create_report_charts(df: pd.DataFrame, analysis: dict) -> dict[str, bytes]:
    builders = {
        "Monthly trend": create_trend_chart,
        "Category performance": create_category_chart,
        "Numeric distribution": create_distribution_chart,
    }
    charts = {}
    for title, builder in builders.items():
        image = builder(df, analysis)
        if image is not None:
            charts[title] = image
    correlation = create_correlation_chart(df)
    if correlation is not None:
        charts["Correlation heatmap"] = correlation
    return charts
