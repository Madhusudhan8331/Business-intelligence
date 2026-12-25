from __future__ import annotations

from datetime import timedelta

import numpy as np
import pandas as pd
import streamlit as st

from utils.dashboard_components import CHART_COLORS, parse_insight_sections, render_gauge
from utils.data_processing import analyze_dataframe
from utils.llm import generate_insights
from utils.ui_theme import (
    render_dashboard_styles,
    render_page_footer,
    render_page_header,
)


render_dashboard_styles()
df = st.session_state.clean_df
analysis = st.session_state.analysis

if df is None or analysis is None:
    render_page_header(
        "Business Intelligence | Business intelligence",
        "Your business, in focus.",
        "Upload a supported file to build a dashboard from your actual business data.",
    )
    st.info("Upload a supported file to build a dashboard from your actual data.")
    if st.button(
        "Upload business data",
        icon=":material/upload_file:",
        type="primary",
        key="dashboard_upload",
    ):
        st.switch_page("app_pages/analyze.py")
    render_page_footer()
    st.stop()

columns = analysis["columns"]
quality = analysis["quality"]
uploaded = st.session_state.get("uploaded_files", [])
uploaded_name = uploaded[0]["name"] if uploaded else "Current session dataset"
date_col = columns.get("date")
date_values = (
    pd.to_datetime(df[date_col], errors="coerce").dropna()
    if date_col in df.columns
    else pd.Series(dtype="datetime64[ns]")
)
has_dates = not date_values.empty
default_dates = (
    (date_values.min().date(), date_values.max().date())
    if has_dates
    else None
)

identified_dimensions = [
    (columns.get(label), title)
    for label, title in (
        ("category", "Category"),
        ("region", "Region"),
        ("product", "Product"),
    )
    if columns.get(label) in df.columns
]
if not identified_dimensions:
    identified_dimensions = [
        (column, str(column))
        for column in df.select_dtypes(include=["object", "string", "category"]).columns
        if df[column].nunique(dropna=True) <= 100
    ][:3]

numeric_columns = df.select_dtypes(include=[np.number]).columns.tolist()
preferred_measures = [
    column
    for column in (
        columns.get("revenue"),
        columns.get("expense"),
        columns.get("profit"),
    )
    if column in numeric_columns
]
measure_options = list(dict.fromkeys(preferred_measures + numeric_columns))

render_page_header(
    "Business Intelligence | Business intelligence",
    "Business performance.",
    f"{uploaded_name} · {len(df):,} records · {len(df.columns)} fields",
)
filter_col, refresh_col, export_col = st.columns([1.3, 1, 1], vertical_alignment="center")
with filter_col:
    with st.popover("Filters & chart options", icon=":material/tune:"):
        st.subheader("Filters", anchor=False)
        date_range = None
        if has_dates:
            if "dashboard_date_range" not in st.session_state:
                st.session_state.dashboard_date_range = default_dates
            date_range = st.date_input(
                "Date range",
                key="dashboard_date_range",
            )
        else:
            st.caption("No date field detected")

        filter_values: dict[str, str] = {}
        filter_keys: list[str] = []
        for index, (dimension, label) in enumerate(identified_dimensions[:3], start=1):
            key = f"dashboard_filter_{index}"
            options = ["All"] + sorted(df[dimension].dropna().astype(str).unique().tolist())
            if st.session_state.get(key) not in options:
                st.session_state[key] = "All"
            filter_values[dimension] = st.selectbox(
                label,
                options,
                key=key,
            )
            filter_keys.append(key)

        st.divider()
        if measure_options:
            default_measure = st.session_state.get("dashboard_measure")
            if default_measure not in measure_options:
                st.session_state.dashboard_measure = measure_options[0]
            measure = st.selectbox(
                "Primary measure",
                measure_options,
                key="dashboard_measure",
            )
        else:
            measure = None
            st.caption("No numeric measure detected")

        chart_style = st.segmented_control(
            "Trend style",
            ["Line", "Area", "Bar"],
            default="Area",
            key="dashboard_chart_style",
        )
        breakdown_style = st.segmented_control(
            "Breakdown style",
            ["Bars", "Donut", "Table"],
            default="Bars",
            key="dashboard_breakdown_style",
        )
        st.caption(
            "Charts and KPIs update from the current filters. Use chart toolbars to zoom or save images."
        )
        if st.button(
            "Reset filters",
            icon=":material/filter_alt_off:",
            type="tertiary",
            key="dashboard_reset",
        ):
            if has_dates:
                st.session_state.dashboard_date_range = default_dates
            for key in filter_keys:
                st.session_state[key] = "All"
            st.rerun()

with refresh_col:
    refresh_clicked = st.button(
        "Refresh",
        icon=":material/refresh:",
        help="Recalculate the analysis and AI findings from the current session dataset.",
        width="stretch",
        key="dashboard_refresh",
    )
with export_col:
    export_clicked = st.button(
        "Export dashboard",
        icon=":material/download:",
        help="Export the current filtered analysis in your preferred format.",
        width="stretch",
        key="dashboard_export",
    )

if refresh_clicked:
    with st.spinner("Refreshing analysis and business insights..."):
        analysis = analyze_dataframe(df)
        st.session_state.analysis = analysis
        st.session_state.insights = generate_insights(analysis)
    st.rerun()

filtered = df.copy()
if has_dates and date_range and len(date_range) == 2:
    filtered[date_col] = pd.to_datetime(filtered[date_col], errors="coerce")
    filtered = filtered[
        filtered[date_col].dt.date.between(date_range[0], date_range[1])
    ]
for dimension, selected_value in filter_values.items():
    if selected_value != "All":
        filtered = filtered[filtered[dimension].astype(str) == selected_value]

st.session_state.dashboard_current_export_df = filtered.copy()

if export_clicked:
    st.session_state.dashboard_export_df = filtered.copy()
    if filtered.empty:
        st.session_state.dashboard_export_analysis = analyze_dataframe(filtered)
        st.session_state.dashboard_export_insights = ""
    else:
        st.session_state.dashboard_export_analysis = analyze_dataframe(filtered)
        with st.spinner("Preparing insights for the filtered export..."):
            st.session_state.dashboard_export_insights = generate_insights(
                st.session_state.dashboard_export_analysis
            )
    st.switch_page("app_pages/export.py")

def total_for(frame: pd.DataFrame, column: str | None) -> float | None:
    if not column or column not in frame.columns:
        return None
    values = pd.to_numeric(frame[column], errors="coerce").dropna()
    return float(values.sum()) if not values.empty else None


def previous_period_frame() -> pd.DataFrame | None:
    if not has_dates or not date_range or len(date_range) != 2:
        return None
    duration = max((date_range[1] - date_range[0]).days + 1, 1)
    prior_start = date_range[0] - timedelta(days=duration)
    prior_end = date_range[0] - timedelta(days=1)
    previous = df.copy()
    previous[date_col] = pd.to_datetime(previous[date_col], errors="coerce")
    previous = previous[previous[date_col].dt.date.between(prior_start, prior_end)]
    for dimension, selected_value in filter_values.items():
        if selected_value != "All":
            previous = previous[previous[dimension].astype(str) == selected_value]
    return previous


def percent_change(current: float | None, previous: float | None) -> str | None:
    if current is None or previous is None or previous == 0:
        return None
    return f"{(current - previous) / abs(previous) * 100:+.1f}% vs previous period"


revenue_col = columns.get("revenue")
expense_col = columns.get("expense")
profit_col = columns.get("profit")
customer_col = columns.get("customer")
revenue_total = total_for(filtered, revenue_col)
expense_total = total_for(filtered, expense_col)
profit_total = total_for(filtered, profit_col)
if profit_total is None and revenue_total is not None and expense_total is not None:
    profit_total = revenue_total - expense_total
customer_count = (
    int(filtered[customer_col].nunique(dropna=True))
    if customer_col and customer_col in filtered.columns
    else None
)
previous = previous_period_frame()
current_measure_total = total_for(filtered, measure)
previous_measure_total = total_for(previous, measure) if previous is not None else None
growth = (
    (current_measure_total - previous_measure_total) / abs(previous_measure_total) * 100
    if current_measure_total is not None
    and previous_measure_total not in (None, 0)
    else None
)

kpi_specs = [
    ("Records", f"{len(filtered):,}", None, ":material/table_rows:"),
]
if revenue_total is not None:
    kpi_specs.append(
        ("Revenue", f"{revenue_total:,.2f}", percent_change(
            revenue_total, total_for(previous, revenue_col) if previous is not None else None
        ), ":material/paid:")
    )
if expense_total is not None:
    kpi_specs.append(
        ("Expenses", f"{expense_total:,.2f}", percent_change(
            expense_total, total_for(previous, expense_col) if previous is not None else None
        ), ":material/receipt_long:")
    )
if profit_total is not None:
    kpi_specs.append(("Profit / loss", f"{profit_total:,.2f}", None, ":material/account_balance_wallet:"))
if customer_count is not None:
    kpi_specs.append(("Unique customers", f"{customer_count:,}", None, ":material/groups:"))
if not kpi_specs:
    kpi_specs.append(
        (str(measure) if measure else "Numeric fields", f"{len(numeric_columns):,}", None, ":material/query_stats:")
    )

quality_cell_count = int(filtered.shape[0] * filtered.shape[1])
quality_score = (
    100 * (1 - int(filtered.isna().sum().sum()) / quality_cell_count)
    if quality_cell_count
    else 0.0
)

date_for_chart = date_col if date_col and date_col in filtered.columns else None
monthly = pd.DataFrame()
if date_for_chart and measure and not filtered.empty:
    trend_source = filtered[[date_for_chart, measure]].copy()
    trend_source[date_for_chart] = pd.to_datetime(trend_source[date_for_chart], errors="coerce")
    trend_source[measure] = pd.to_numeric(trend_source[measure], errors="coerce")
    trend_source = trend_source.dropna().sort_values(date_for_chart)
    if not trend_source.empty:
        trend_source["Period"] = trend_source[date_for_chart].dt.to_period("M").astype(str)
        monthly = trend_source.groupby("Period", as_index=False)[measure].sum()

financial_measures = [
    column
    for column in (revenue_col, expense_col, profit_col)
    if column and column in filtered.columns
]
derived_profit = revenue_col in filtered.columns and expense_col in filtered.columns and not profit_col
if derived_profit:
    calculated_profit_column = "Calculated profit"
    financial_measures.append(calculated_profit_column)
if not financial_measures and measure:
    financial_measures = [measure]
grouped_monthly = pd.DataFrame()
if date_for_chart and financial_measures and not filtered.empty:
    source_measures = [
        column for column in financial_measures if column in filtered.columns
    ]
    monthly_source = filtered[[date_for_chart, *source_measures]].copy()
    monthly_source[date_for_chart] = pd.to_datetime(monthly_source[date_for_chart], errors="coerce")
    for column in source_measures:
        monthly_source[column] = pd.to_numeric(monthly_source[column], errors="coerce")
    monthly_source = monthly_source.dropna(subset=[date_for_chart])
    if not monthly_source.empty:
        monthly_source["Period"] = monthly_source[date_for_chart].dt.to_period("M").astype(str)
        grouped_monthly = monthly_source.groupby("Period", as_index=False)[source_measures].sum()
        if derived_profit:
            grouped_monthly[calculated_profit_column] = (
                grouped_monthly[revenue_col] - grouped_monthly[expense_col]
            )

main_left, main_center, main_right = st.columns(
    [1.0, 2.15, 1.15],
    gap="medium",
)
with main_left:
    with st.card(
        "Performance pulse",
        icon=":material/radar:",
        caption="Dataset-derived indices, not external targets",
        key="dashboard_performance_pulse",
        elevated=True,
    ):
        render_gauge(
            "Data quality",
            quality_score,
            f"{quality_score:.1f}% of visible cells are populated",
            "#10B981",
        )
        if not monthly.empty and measure:
            month_values = pd.to_numeric(monthly[measure], errors="coerce").dropna()
            peak = float(month_values.max()) if not month_values.empty else 0
            latest = float(month_values.iloc[-1]) if not month_values.empty else 0
            period_index = 100 * latest / peak if peak > 0 else 0.0
            render_gauge(
                "Period index",
                period_index,
                "Latest observed month as a share of the strongest observed month",
                "#3B82F6",
            )
        if growth is not None:
            growth_text = f"{growth:+.1f}%"
            st.metric("Period-over-period change", growth_text, help=f"Change in {measure} versus the preceding equal-length period.")
        if profit_total is not None and revenue_total not in (None, 0):
            margin = profit_total / abs(revenue_total) * 100
            st.metric("Profit margin", f"{margin:.1f}%")
        else:
            st.caption("Profit margin is shown only when revenue and profit can be calculated.")

with main_center:
    title = "Monthly financial comparison" if date_for_chart else "Business measure comparison"
    caption = (
        "Revenue, expenses, and profit from the selected date range."
        if len(financial_measures) > 1
        else f"Monthly total for {financial_measures[0]}."
        if financial_measures
        else "No numeric measure is available in this dataset."
    )
    with st.card(
        title,
        icon=":material/stacked_bar_chart:",
        caption=caption,
        key="dashboard_primary_comparison",
        elevated=True,
    ):
        if not filtered.empty and financial_measures:
            if not grouped_monthly.empty:
                plot_data = grouped_monthly
                category_axis = "Period"
            elif identified_dimensions:
                dimension = identified_dimensions[0][0]
                plot_source = filtered.copy()
                if derived_profit:
                    plot_source[calculated_profit_column] = (
                        pd.to_numeric(plot_source[revenue_col], errors="coerce")
                        - pd.to_numeric(plot_source[expense_col], errors="coerce")
                    )
                plot_data = (
                    plot_source.groupby(dimension, dropna=True)[financial_measures]
                    .sum()
                    .nlargest(12, financial_measures[0])
                    .reset_index()
                )
                category_axis = dimension
            else:
                plot_data = pd.DataFrame({
                    "Measure": financial_measures,
                    "Value": [total_for(filtered, column) or 0 for column in financial_measures],
                })
                category_axis = "Measure"

            series_type = {"Line": "line", "Area": "line", "Bar": "bar"}.get(chart_style, "bar")
            series_list = []
            for index, value_column in enumerate(
                financial_measures if category_axis != "Measure" else ["Value"]
            ):
                series_config = {
                    "name": value_column,
                    "type": series_type,
                    "encode": {"x": category_axis, "y": value_column},
                    "showSymbol": chart_style == "Line",
                    "lineStyle": {"width": 2.5},
                    "itemStyle": {"color": CHART_COLORS[index % len(CHART_COLORS)]},
                }
                if chart_style == "Area":
                    series_config["areaStyle"] = {
                        "color": CHART_COLORS[index % len(CHART_COLORS)],
                        "opacity": 0.12,
                    }
                    series_config["smooth"] = True
                if series_type == "bar" and len(financial_measures) > 1:
                    series_config["barGap"] = "15%"
                series_list.append(series_config)

            st.echarts_chart(
                {
                    "dataset": {"source": plot_data},
                    "legend": {
                        "top": 4,
                        "textStyle": {"color": "#A8B3C7"},
                    },
                    "tooltip": {
                        "trigger": "axis",
                        "valueFormatter": "compact",
                        "backgroundColor": "#111A30",
                        "borderColor": "#263650",
                        "textStyle": {"color": "#E2E8F0"},
                    },
                    "toolbox": {"feature": {"saveAsImage": {}, "dataView": {}}},
                    "xAxis": {
                        "type": "category",
                        "boundaryGap": series_type == "bar",
                        "axisLabel": {
                            "color": "#8492A6",
                            "hideOverlap": True,
                        },
                        "axisLine": {"lineStyle": {"color": "#35435C"}},
                    },
                    "yAxis": {
                        "type": "value",
                        "name": "Value",
                        "nameTextStyle": {"color": "#A8B3C7"},
                        "axisLabel": {"color": "#8492A6"},
                        "axisLine": {"lineStyle": {"color": "#35435C"}},
                        "splitLine": {
                            "lineStyle": {"color": "rgba(132,146,166,.14)"}
                        },
                    },
                    "dataZoom": [
                        {"type": "inside"},
                        {
                            "type": "slider",
                            "height": 14,
                            "borderColor": "transparent",
                            "backgroundColor": "#18243A",
                            "fillerColor": "rgba(59,130,246,.2)",
                            "handleStyle": {"color": "#06B6D4"},
                            "textStyle": {"color": "#8492A6"},
                        },
                    ],
                    "series": series_list,
                },
                alt=f"Business performance by {category_axis}",
                height=360,
            )
        elif filtered.empty:
            st.info("No records match the selected filters. Reset the filters to see the full dataset.")
        else:
            st.info("No numeric fields were detected, so a numeric comparison chart is not applicable.")

with main_right:
    with st.card(
        "Dataset snapshot",
        icon=":material/monitoring:",
        caption="Live totals after filtering",
        key="dashboard_dataset_snapshot",
        elevated=True,
    ):
        st.metric("Records in view", f"{len(filtered):,}")
        st.metric("Fields", f"{len(filtered.columns):,}")
        if customer_count is not None:
            st.metric("Unique customers", f"{customer_count:,}")
        if measure and current_measure_total is not None:
            st.metric(f"Selected total · {measure}", f"{current_measure_total:,.2f}")
        if date_for_chart and not monthly.empty:
            st.caption(f"Latest period: {monthly['Period'].iloc[-1]}")
        if not filtered.empty:
            st.caption(
                f"Numeric fields: {len(numeric_columns)} · "
                f"Categorical fields: {len(quality['categorical_columns'])}"
            )

st.subheader("Key performance indicators", anchor=False)
with st.grid(min(5, len(kpi_specs)), min_column_width=160):
    for label, value, delta, icon in kpi_specs:
        st.metric(
            label,
            value,
            delta=delta,
            border=True,
            help=f"Calculated from {len(filtered):,} filtered records.",
        )

if st.session_state.get("insights"):
    st.subheader("AI business insights · full dataset", anchor=False)
    insight_sections = parse_insight_sections(st.session_state.insights)
    insight_titles = [
        "Executive summary",
        "Key findings",
        "Positive indicators",
        "Negative indicators",
        "Anomalies",
        "Opportunities",
        "Recommendations",
        "Potential risks",
    ]
    cards = [
        (title, body)
        for title in insight_titles
        for section_title, body in insight_sections.items()
        if section_title.lower() == title.lower()
    ]
    if cards:
        insight_grid = st.grid(4, min_column_width=205)
        for title, body in cards:
            with insight_grid.cell():
                with st.card(title, height="stretch"):
                    st.markdown(body)
    else:
        with st.container(border=True):
            st.markdown(st.session_state.insights)

st.subheader("Performance by dimension", anchor=False)
progress_col, breakdown_col = st.columns([1, 1.4])
with progress_col:
    with st.card(
        "Top and bottom contributors",
        icon=":material/leaderboard:",
        caption="Ranked within the filtered dataset",
        key="dashboard_contributors",
        elevated=True,
    ):
        if identified_dimensions and not filtered.empty:
            dimension = st.selectbox(
                "Compare dimension",
                [item[0] for item in identified_dimensions],
                key="dashboard_performance_dimension",
            )
            if measure:
                performance = (
                    filtered.groupby(dimension, dropna=True)[measure]
                    .sum()
                    .sort_values(ascending=False)
                )
            else:
                performance = filtered[dimension].value_counts()
            if not performance.empty:
                best = float(performance.max())
                for name, value in performance.head(5).items():
                    score = float(value / best) if best > 0 else 0
                    st.markdown(f"**{name}** · {value:,.2f}")
                    st.progress(max(0.0, min(1.0, score)), text=f"{score:.0%} of leading value")
                if len(performance) > 1:
                    lowest_name = performance.index[-1]
                    lowest_value = float(performance.iloc[-1])
                    st.caption(f"Lowest observed: {lowest_name} · {lowest_value:,.2f}")
            else:
                st.info("No dimension values are available in this filtered view.")
        else:
            st.info("No suitable categorical field is available for contributor ranking.")

with breakdown_col:
    with st.card(
        "Contribution breakdown",
        icon=":material/donut_small:",
        caption="Select a chart or sortable table",
        key="dashboard_contribution_breakdown",
        elevated=True,
    ):
        if identified_dimensions and not filtered.empty:
            breakdown_dimension = st.selectbox(
                "Break down by",
                [item[0] for item in identified_dimensions],
                key="dashboard_breakdown_dimension",
            )
            if measure:
                breakdown = (
                    filtered.groupby(breakdown_dimension, dropna=True)[measure]
                    .sum()
                    .sort_values(ascending=False)
                    .head(10)
                    .reset_index()
                )
                value_column = measure
            else:
                breakdown = (
                    filtered[breakdown_dimension]
                    .value_counts()
                    .head(10)
                    .rename_axis(breakdown_dimension)
                    .reset_index(name="Records")
                )
                value_column = "Records"

            if breakdown_style == "Table":
                st.dataframe(
                    breakdown,
                    hide_index=True,
                    alt=f"Contribution by {breakdown_dimension}",
                )
            elif breakdown_style == "Donut" and (breakdown[value_column] >= 0).all():
                st.echarts_chart(
                    {
                        "dataset": {"source": breakdown},
                        "tooltip": {"trigger": "item", "valueFormatter": "compact"},
                        "toolbox": {"feature": {"saveAsImage": {}}},
                        "legend": {"orient": "horizontal", "bottom": 0},
                        "series": [{
                            "type": "pie",
                            "radius": ["42%", "72%"],
                            "itemStyle": {"borderRadius": 5, "borderColor": "#10172A", "borderWidth": 2},
                            "label": {"formatter": "{b}: {d}%"},
                            "encode": {"itemName": breakdown_dimension, "value": value_column},
                        }],
                    },
                    alt=f"Contribution distribution by {breakdown_dimension}",
                    height=320,
                )
            else:
                st.echarts_chart(
                    {
                        "dataset": {"source": breakdown},
                        "tooltip": {"trigger": "axis", "valueFormatter": "compact"},
                        "toolbox": {"feature": {"saveAsImage": {}}},
                        "xAxis": {"type": "value"},
                        "yAxis": {"type": "category", "inverse": True},
                        "series": [{
                            "type": "bar",
                            "encode": {"x": value_column, "y": breakdown_dimension},
                            "label": {"show": True, "position": "right"},
                            "itemStyle": {"color": CHART_COLORS[2]},
                        }],
                    },
                    alt=f"Top contributors by {breakdown_dimension}",
                    height=320,
                )
            st.download_button(
                "Download breakdown CSV",
                breakdown.to_csv(index=False).encode("utf-8"),
                file_name="insightiq_breakdown.csv",
                mime="text/csv",
                icon=":material/download:",
            )
        else:
            st.info("No category, product, or region field is available.")

st.subheader("Additional analytics", anchor=False)
analytics_cards = st.grid(2, min_column_width=360)

with analytics_cards.cell():
    with st.card(
        "Selected measure trend",
        icon=":material/show_chart:",
        caption="Time-series view of the selected numeric field",
        key="dashboard_measure_trend",
        elevated=True,
    ):
        if not monthly.empty and measure:
            trend_series = {
                "name": measure,
                "type": "line" if chart_style != "Bar" else "bar",
                "smooth": chart_style == "Area",
                "showSymbol": chart_style == "Line",
                "encode": {"x": "Period", "y": measure},
                "itemStyle": {"color": CHART_COLORS[0]},
            }
            if chart_style == "Area":
                trend_series["areaStyle"] = {"opacity": 0.22}
            st.echarts_chart(
                {
                    "dataset": {"source": monthly},
                    "tooltip": {"trigger": "axis", "valueFormatter": "compact"},
                    "toolbox": {"feature": {"saveAsImage": {}}},
                    "xAxis": {"type": "category"},
                    "yAxis": {"type": "value"},
                    "dataZoom": [{"type": "inside"}, {"type": "slider"}],
                    "series": [trend_series],
                },
                alt=f"{measure} trend over time",
                height=300,
            )
        else:
            st.info("A date field and numeric measure are needed for a time trend.")

with analytics_cards.cell():
    with st.card(
        "Revenue, expenses, and profit",
        icon=":material/account_balance:",
        caption="Only calculated when corresponding fields exist",
        key="dashboard_financial_trends",
        elevated=True,
    ):
        if not grouped_monthly.empty and any(
            column in grouped_monthly.columns
            for column in (revenue_col, expense_col, profit_col)
            if column
        ):
            actual_financials = [
                column
                for column in (revenue_col, expense_col, profit_col)
                if column and column in grouped_monthly.columns
            ]
            if derived_profit:
                actual_financials.append(calculated_profit_column)
            st.echarts_chart(
                {
                    "dataset": {"source": grouped_monthly[["Period", *actual_financials]]},
                    "legend": {"top": 0},
                    "tooltip": {"trigger": "axis", "valueFormatter": "compact"},
                    "toolbox": {"feature": {"saveAsImage": {}}},
                    "xAxis": {"type": "category"},
                    "yAxis": {"type": "value"},
                    "dataZoom": [{"type": "inside"}, {"type": "slider"}],
                    "series": [
                        {
                            "name": column,
                            "type": "line",
                            "smooth": True,
                            "showSymbol": False,
                            "encode": {"x": "Period", "y": column},
                            "itemStyle": {"color": CHART_COLORS[index % len(CHART_COLORS)]},
                        }
                        for index, column in enumerate(actual_financials)
                    ],
                },
                alt="Monthly financial metrics available in the uploaded dataset",
                height=300,
            )
        else:
            st.info("Revenue, expense, or profit time trends are not available for this dataset.")

with analytics_cards.cell():
    with st.card(
        "Customer activity",
        icon=":material/groups:",
        caption="Aggregated order frequency; customer identifiers are not displayed",
        key="dashboard_customer_activity",
        elevated=True,
    ):
        if customer_col and customer_col in filtered.columns and not filtered.empty:
            customer_frequency = filtered[customer_col].dropna().value_counts()
            if not customer_frequency.empty:
                frequency_groups = pd.cut(
                    customer_frequency,
                    bins=[0, 1, 4, np.inf],
                    labels=["1 record", "2–4 records", "5+ records"],
                )
                segments = frequency_groups.value_counts().reindex(
                    ["1 record", "2–4 records", "5+ records"], fill_value=0
                ).rename_axis("Activity frequency").reset_index(name="Customers")
                st.echarts_chart(
                    {
                        "dataset": {"source": segments},
                        "tooltip": {"trigger": "item"},
                        "legend": {"bottom": 0},
                        "series": [{
                            "type": "pie",
                            "radius": ["40%", "70%"],
                            "encode": {"itemName": "Activity frequency", "value": "Customers"},
                        }],
                    },
                    alt="Customer records grouped by observed activity frequency",
                    height=300,
                )
            else:
                st.info("No customer identifiers are present in the filtered records.")
        else:
            st.info("No customer identifier was detected; customer segmentation is unavailable.")

with analytics_cards.cell():
    with st.card(
        "Correlation heatmap",
        icon=":material/grid_on:",
        caption="Numeric association; not evidence of causation",
        key="dashboard_correlation_heatmap",
        elevated=True,
    ):
        correlation_columns = filtered.select_dtypes(include=[np.number]).columns.tolist()
        if len(correlation_columns) >= 2:
            correlation = filtered[correlation_columns].corr().fillna(0).round(2)
            heatmap_data = [
                [column_index, row_index, float(correlation.iloc[row_index, column_index])]
                for row_index in range(len(correlation_columns))
                for column_index in range(len(correlation_columns))
            ]
            st.echarts_chart(
                {
                    "tooltip": {"position": "top"},
                    "grid": {"height": "65%", "top": "8%"},
                    "xAxis": {
                        "type": "category",
                        "data": correlation_columns,
                        "splitArea": {"show": True},
                        "axisLabel": {"rotate": 30},
                    },
                    "yAxis": {
                        "type": "category",
                        "data": correlation_columns,
                        "splitArea": {"show": True},
                    },
                    "visualMap": {
                        "min": -1,
                        "max": 1,
                        "calculable": True,
                        "orient": "horizontal",
                        "left": "center",
                        "bottom": "0%",
                        "inRange": {"color": ["#EC4899", "#10172A", "#06B6D4"]},
                    },
                    "series": [{
                        "type": "heatmap",
                        "data": heatmap_data,
                        "label": {"show": len(correlation_columns) <= 8},
                        "emphasis": {"itemStyle": {"shadowBlur": 8, "shadowColor": "rgba(0,0,0,0.35)"}},
                    }],
                },
                alt="Correlation heatmap across numeric fields",
                height=340,
            )
        else:
            st.info("At least two numeric fields are needed for correlation analysis.")

with analytics_cards.cell():
    with st.card(
        "Potential anomalies",
        icon=":material/warning:",
        caption="IQR screening highlights unusual values for review",
        key="dashboard_anomaly_screening",
        elevated=True,
    ):
        if measure and measure in filtered.columns:
            anomaly_values = pd.to_numeric(filtered[measure], errors="coerce")
            valid = anomaly_values.dropna()
            if len(valid) >= 4:
                first_quartile, third_quartile = valid.quantile([0.25, 0.75])
                spread = third_quartile - first_quartile
                lower_bound = first_quartile - 1.5 * spread
                upper_bound = third_quartile + 1.5 * spread
                anomaly_mask = (anomaly_values < lower_bound) | (anomaly_values > upper_bound)
                anomaly_count = int(anomaly_mask.sum())
                st.metric("Potential outlier records", f"{anomaly_count:,}")
                st.caption(
                    f"Screening bounds for {measure}: {lower_bound:,.2f} to {upper_bound:,.2f}. "
                    "This statistical flag is not proof of an error."
                )
                if anomaly_count:
                    anomaly_rows = filtered.loc[anomaly_mask].copy()
                    useful_columns = [
                        column for column in
                        [date_col, *[item[0] for item in identified_dimensions], measure]
                        if column and column in anomaly_rows.columns
                    ]
                    st.dataframe(
                        anomaly_rows[useful_columns].head(20),
                        hide_index=True,
                        alt="Rows outside the interquartile outlier bounds",
                    )
            else:
                st.info("At least four numeric observations are needed for outlier screening.")
        else:
            st.info("Select a numeric measure to screen for unusual values.")

with analytics_cards.cell():
    with st.card(
        "Descriptive statistics",
        icon=":material/query_stats:",
        caption="Computed from the filtered records",
        key="dashboard_descriptive_stats",
        elevated=True,
    ):
        if numeric_columns and not filtered.empty:
            stats = filtered[numeric_columns].describe().T.reset_index(names="Measure")
            st.dataframe(stats, hide_index=True, alt="Descriptive statistics for numeric measures")
        else:
            st.info("No numeric data is available in the current filtered view.")

st.subheader("Comparative analytics", anchor=False)
comparison_dimensions = [
    column
    for column in quality["categorical_columns"]
    if column in filtered.columns and filtered[column].nunique(dropna=True) > 1
]
comparison_grid = st.grid(2, min_column_width=360)

with comparison_grid.cell():
    with st.card(
        "Compare measures across categories",
        icon=":material/compare_arrows:",
        caption="Independent index per measure; each measure's largest absolute category is 100.",
        key="dashboard_compare_measures_card",
        elevated=True,
    ):
        if comparison_dimensions and len(numeric_columns) >= 2 and not filtered.empty:
            if st.session_state.get("dashboard_compare_measures") is None or any(
                item not in numeric_columns
                for item in st.session_state.dashboard_compare_measures
            ):
                st.session_state.dashboard_compare_measures = numeric_columns[:4]
            dimension = st.selectbox(
                "Category field",
                comparison_dimensions,
                key="dashboard_compare_dimension",
            )
            selected_measures = st.multiselect(
                "Numeric measures",
                numeric_columns,
                key="dashboard_compare_measures",
                max_selections=4,
            )
            if len(selected_measures) >= 2:
                grouped = (
                    filtered.groupby(dimension, dropna=True)[selected_measures]
                    .sum()
                    .replace([np.inf, -np.inf], np.nan)
                    .dropna(how="all")
                )
                scale = grouped.abs().max().replace(0, np.nan)
                comparable_measures = scale.dropna().index.tolist()
                if len(comparable_measures) >= 2 and not grouped.empty:
                    order = (
                        grouped[comparable_measures]
                        .abs()
                        .max(axis=1)
                        .sort_values(ascending=False)
                        .head(12)
                        .index
                    )
                    indexed = (
                        grouped.loc[order, comparable_measures]
                        .div(scale[comparable_measures], axis=1)
                        .mul(100)
                        .reset_index()
                    )
                    st.echarts_chart(
                        {
                            "dataset": {"source": indexed},
                            "legend": {"top": 0},
                            "tooltip": {"trigger": "axis", "valueFormatter": "compact"},
                            "toolbox": {"feature": {"saveAsImage": {}, "dataView": {}}},
                            "xAxis": {"type": "category"},
                            "yAxis": {
                                "type": "value",
                                "name": "Relative index",
                                "min": -100,
                                "max": 100,
                            },
                            "dataZoom": [{"type": "inside"}, {"type": "slider"}],
                            "series": [
                                {
                                    "name": column,
                                    "type": "bar",
                                    "encode": {"x": dimension, "y": column},
                                    "itemStyle": {
                                        "color": CHART_COLORS[index % len(CHART_COLORS)]
                                    },
                                }
                                for index, column in enumerate(comparable_measures)
                            ],
                        },
                        alt=f"Relative category performance for {', '.join(comparable_measures)}",
                        height=360,
                    )
                else:
                    st.info("The selected measures do not have comparable non-zero values.")
            else:
                st.info("Select at least two numeric measures to compare category performance.")
        elif filtered.empty:
            st.info("No records match the selected filters.")
        else:
            st.info("At least two numeric measures and one categorical field are needed.")

with comparison_grid.cell():
    with st.card(
        "Category-by-category matrix",
        icon=":material/grid_on:",
        caption="Compare an aggregated measure or record count across two categorical fields.",
        key="dashboard_compare_matrix",
        elevated=True,
    ):
        if len(comparison_dimensions) >= 2 and not filtered.empty:
            if st.session_state.get("dashboard_matrix_rows") not in comparison_dimensions:
                st.session_state.dashboard_matrix_rows = comparison_dimensions[0]
            matrix_rows = st.selectbox(
                "Rows",
                comparison_dimensions,
                key="dashboard_matrix_rows",
            )
            matrix_columns = [
                column for column in comparison_dimensions if column != matrix_rows
            ]
            if st.session_state.get("dashboard_matrix_columns") not in matrix_columns:
                st.session_state.dashboard_matrix_columns = matrix_columns[0]
            matrix_dimension = st.selectbox(
                "Columns",
                matrix_columns,
                key="dashboard_matrix_columns",
            )
            matrix_measures = ["Record count"] + numeric_columns
            if st.session_state.get("dashboard_matrix_measure") not in matrix_measures:
                st.session_state.dashboard_matrix_measure = (
                    measure if measure in numeric_columns else "Record count"
                )
            matrix_measure = st.selectbox(
                "Aggregate",
                matrix_measures,
                key="dashboard_matrix_measure",
            )
            if matrix_measure == "Record count":
                matrix_source = (
                    filtered.groupby([matrix_rows, matrix_dimension], dropna=True)
                    .size()
                    .rename("Records")
                    .reset_index()
                )
                value_column = "Records"
            else:
                matrix_source = (
                    filtered.groupby([matrix_rows, matrix_dimension], dropna=True)[
                        matrix_measure
                    ]
                    .sum(min_count=1)
                    .reset_index()
                    .dropna(subset=[matrix_measure])
                )
                value_column = matrix_measure
            if matrix_source.empty:
                st.info("No complete values are available for this category pair.")
            else:
                matrix = matrix_source.pivot(
                    index=matrix_rows,
                    columns=matrix_dimension,
                    values=value_column,
                ).fillna(0)
                row_order = matrix.abs().sum(axis=1).nlargest(12).index
                column_order = matrix.abs().sum(axis=0).nlargest(12).index
                matrix = matrix.loc[row_order, column_order]
                matrix_values = matrix.to_numpy(dtype=float)
                minimum = float(np.nanmin(matrix_values))
                maximum = float(np.nanmax(matrix_values))
                if minimum == maximum:
                    minimum -= 1
                    maximum += 1
                heatmap_data = [
                    [column_index, row_index, float(matrix_values[row_index, column_index])]
                    for row_index in range(len(matrix.index))
                    for column_index in range(len(matrix.columns))
                ]
                st.echarts_chart(
                    {
                        "tooltip": {"position": "top", "valueFormatter": "compact"},
                        "grid": {"height": "64%", "top": "8%"},
                        "xAxis": {
                            "type": "category",
                            "data": [str(value) for value in matrix.columns],
                            "splitArea": {"show": True},
                            "axisLabel": {"rotate": 30},
                        },
                        "yAxis": {
                            "type": "category",
                            "data": [str(value) for value in matrix.index],
                            "splitArea": {"show": True},
                        },
                        "visualMap": {
                            "min": minimum,
                            "max": maximum,
                            "calculable": True,
                            "orient": "horizontal",
                            "left": "center",
                            "bottom": "0%",
                            "inRange": {"color": ["#EC4899", "#10172A", "#06B6D4"]},
                        },
                        "series": [
                            {
                                "type": "heatmap",
                                "data": heatmap_data,
                                "label": {
                                    "show": len(matrix.index) <= 7
                                    and len(matrix.columns) <= 7
                                },
                            }
                        ],
                    },
                    alt=(
                        f"{value_column} comparison between {matrix_rows} and "
                        f"{matrix_dimension}"
                    ),
                    height=360,
                )
        elif filtered.empty:
            st.info("No records match the selected filters.")
        else:
            st.info("At least two categorical fields are needed for a category matrix.")

with comparison_grid.cell():
    with st.card(
        "Numeric relationship",
        icon=":material/scatter_plot:",
        caption="Compare two numeric fields at record level; displayed points are deterministic.",
        key="dashboard_compare_scatter",
        elevated=True,
    ):
        if len(numeric_columns) >= 2 and not filtered.empty:
            if st.session_state.get("dashboard_scatter_x") not in numeric_columns:
                st.session_state.dashboard_scatter_x = numeric_columns[0]
            scatter_x = st.selectbox(
                "X-axis measure",
                numeric_columns,
                key="dashboard_scatter_x",
            )
            scatter_y_options = [
                column for column in numeric_columns if column != scatter_x
            ]
            if st.session_state.get("dashboard_scatter_y") not in scatter_y_options:
                st.session_state.dashboard_scatter_y = scatter_y_options[0]
            scatter_y = st.selectbox(
                "Y-axis measure",
                scatter_y_options,
                key="dashboard_scatter_y",
            )
            scatter_data = (
                filtered[[scatter_x, scatter_y]]
                .apply(pd.to_numeric, errors="coerce")
                .replace([np.inf, -np.inf], np.nan)
                .dropna()
            )
            total_points = len(scatter_data)
            if total_points > 5000:
                positions = np.linspace(0, total_points - 1, 5000, dtype=int)
                scatter_data = scatter_data.iloc[positions]
                st.caption(
                    f"Showing 5,000 evenly spaced points from {total_points:,} valid records."
                )
            if len(scatter_data) >= 2:
                st.echarts_chart(
                    {
                        "dataset": {"source": scatter_data},
                        "tooltip": {"trigger": "item"},
                        "toolbox": {"feature": {"saveAsImage": {}}},
                        "xAxis": {"type": "value", "name": scatter_x},
                        "yAxis": {"type": "value", "name": scatter_y},
                        "dataZoom": [{"type": "inside"}, {"type": "slider"}],
                        "series": [
                            {
                                "name": "Records",
                                "type": "scatter",
                                "encode": {"x": scatter_x, "y": scatter_y},
                                "symbolSize": 8,
                                "itemStyle": {
                                    "color": CHART_COLORS[0],
                                    "opacity": 0.62,
                                },
                            }
                        ],
                    },
                    alt=f"Relationship between {scatter_x} and {scatter_y}",
                    height=360,
                )
            else:
                st.info("At least two records with both selected measures are needed.")
        elif filtered.empty:
            st.info("No records match the selected filters.")
        else:
            st.info("At least two numeric measures are needed for a relationship chart.")

with comparison_grid.cell():
    with st.card(
        "Measure spread by category",
        icon=":material/monitoring:",
        caption="Compare medians, quartiles, and ranges for a numeric measure across groups.",
        key="dashboard_compare_spread",
        elevated=True,
    ):
        if comparison_dimensions and numeric_columns and not filtered.empty:
            if st.session_state.get("dashboard_spread_dimension") not in comparison_dimensions:
                st.session_state.dashboard_spread_dimension = comparison_dimensions[0]
            spread_dimension = st.selectbox(
                "Group field",
                comparison_dimensions,
                key="dashboard_spread_dimension",
            )
            if st.session_state.get("dashboard_spread_measure") not in numeric_columns:
                st.session_state.dashboard_spread_measure = (
                    measure if measure in numeric_columns else numeric_columns[0]
                )
            spread_measure = st.selectbox(
                "Measure distribution",
                numeric_columns,
                key="dashboard_spread_measure",
            )
            spread_source = filtered[[spread_dimension, spread_measure]].copy()
            spread_source[spread_measure] = pd.to_numeric(
                spread_source[spread_measure], errors="coerce"
            )
            spread_source = spread_source.replace(
                [np.inf, -np.inf], np.nan
            ).dropna()
            group_sizes = (
                spread_source.groupby(spread_dimension)[spread_measure]
                .size()
                .sort_values(ascending=False)
                .head(10)
            )
            box_data = []
            group_labels = []
            for group_name in group_sizes.index:
                values = spread_source.loc[
                    spread_source[spread_dimension] == group_name,
                    spread_measure,
                ]
                if values.empty:
                    continue
                quartiles = values.quantile([0.25, 0.5, 0.75])
                group_labels.append(str(group_name))
                box_data.append(
                    [
                        float(values.min()),
                        float(quartiles.loc[0.25]),
                        float(quartiles.loc[0.5]),
                        float(quartiles.loc[0.75]),
                        float(values.max()),
                    ]
                )
            if box_data:
                st.echarts_chart(
                    {
                        "tooltip": {"trigger": "item"},
                        "toolbox": {"feature": {"saveAsImage": {}}},
                        "xAxis": {
                            "type": "category",
                            "data": group_labels,
                            "name": spread_dimension,
                        },
                        "yAxis": {"type": "value", "name": spread_measure},
                        "dataZoom": [{"type": "inside"}, {"type": "slider"}],
                        "series": [
                            {
                                "name": spread_measure,
                                "type": "boxplot",
                                "data": box_data,
                                "itemStyle": {"color": "#263650"},
                            }
                        ],
                    },
                    alt=f"{spread_measure} distribution across {spread_dimension}",
                    height=360,
                )
            else:
                st.info("No numeric values are available for the selected groups.")
        elif filtered.empty:
            st.info("No records match the selected filters.")
        else:
            st.info("A numeric measure and a categorical field are needed for group spread.")

with comparison_grid.cell():
    with st.card(
        "Indexed trends across measures",
        icon=":material/timeline:",
        caption="Each selected series starts at 100 so trends with different units can be compared.",
        key="dashboard_compare_trends",
        elevated=True,
    ):
        if has_dates and len(numeric_columns) >= 2 and not filtered.empty:
            if st.session_state.get("dashboard_indexed_measures") is None or any(
                item not in numeric_columns
                for item in st.session_state.dashboard_indexed_measures
            ):
                st.session_state.dashboard_indexed_measures = numeric_columns[:4]
            trend_measures = st.multiselect(
                "Measures to trend",
                numeric_columns,
                key="dashboard_indexed_measures",
                max_selections=4,
            )
            if len(trend_measures) >= 2:
                indexed_source = filtered[[date_for_chart, *trend_measures]].copy()
                indexed_source[date_for_chart] = pd.to_datetime(
                    indexed_source[date_for_chart], errors="coerce"
                )
                for column in trend_measures:
                    indexed_source[column] = pd.to_numeric(
                        indexed_source[column], errors="coerce"
                    )
                indexed_source = indexed_source.dropna(subset=[date_for_chart])
                indexed_source["Period"] = (
                    indexed_source[date_for_chart].dt.to_period("M").astype(str)
                )
                indexed_monthly = indexed_source.groupby(
                    "Period", as_index=False
                )[trend_measures].sum()
                index_data = indexed_monthly[["Period"]].copy()
                index_series = []
                skipped_measures = []
                for index, column in enumerate(trend_measures):
                    baseline = (
                        float(indexed_monthly[column].iloc[0])
                        if not indexed_monthly.empty
                        else 0.0
                    )
                    if not np.isfinite(baseline) or baseline == 0:
                        skipped_measures.append(column)
                        continue
                    indexed_column = f"{column} · index"
                    index_data[indexed_column] = (
                        indexed_monthly[column] / baseline * 100
                    )
                    index_series.append(
                        {
                            "name": column,
                            "type": "line",
                            "smooth": True,
                            "showSymbol": False,
                            "encode": {"x": "Period", "y": indexed_column},
                            "itemStyle": {
                                "color": CHART_COLORS[index % len(CHART_COLORS)]
                            },
                        }
                    )
                if index_series:
                    st.echarts_chart(
                        {
                            "dataset": {"source": index_data},
                            "legend": {"top": 0},
                            "tooltip": {"trigger": "axis", "valueFormatter": "compact"},
                            "toolbox": {"feature": {"saveAsImage": {}}},
                            "xAxis": {"type": "category"},
                            "yAxis": {"type": "value", "name": "Index · first period = 100"},
                            "dataZoom": [{"type": "inside"}, {"type": "slider"}],
                            "series": index_series,
                        },
                        alt=f"Indexed monthly trends for {', '.join(trend_measures)}",
                        height=360,
                    )
                else:
                    st.info("Selected measures have a zero or unavailable first-period baseline.")
                if skipped_measures:
                    st.caption(
                        "Skipped zero-baseline measures: " + ", ".join(skipped_measures)
                    )
            else:
                st.info("Select at least two numeric measures to compare trends.")
        elif filtered.empty:
            st.info("No records match the selected filters.")
        else:
            st.info("A date field and at least two numeric measures are needed for indexed trends.")

with st.expander("Explore filtered records", expanded=False):
    st.dataframe(
        filtered,
        hide_index=True,
        height=420,
        alt="Filtered uploaded records with sortable columns",
    )

render_page_footer()

