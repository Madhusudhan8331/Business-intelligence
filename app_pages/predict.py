import numpy as np
import pandas as pd
import streamlit as st

from utils.forecasting import (
    aggregation_description,
    aggregate_time_series,
    build_forecast,
    detect_date_columns,
    infer_frequency,
    select_measure,
)
from utils.ui_theme import render_page_footer, render_page_header


render_page_header(
    "Business Intelligence | Predictive analysis",
    "Forecast from your data.",
    "Explore deterministic, explainable estimates computed from observed time-series data—not sample or random values.",
)

df = st.session_state.clean_df
analysis = st.session_state.analysis
if df is None or analysis is None:
    st.warning("Upload a dataset before creating a forecast.")
    if st.button(
        "Upload data",
        icon=":material/upload_file:",
        type="primary",
        key="forecast_upload",
    ):
        st.switch_page("app_pages/analyze.py")
    render_page_footer()
    st.stop()

date_options = detect_date_columns(df)
numeric_options = df.select_dtypes(include=[np.number]).columns.tolist()
if not date_options:
    st.info(
        "No usable date or time column was detected. A forecast needs dated observations; "
        "no synthetic forecast has been created."
    )
    render_page_footer()
    st.stop()
if not numeric_options:
    st.info(
        "No numeric measure was detected. Add a numeric field to the dataset to enable forecasting."
    )
    render_page_footer()
    st.stop()

columns = analysis.get("columns", {})
default_date = columns.get("date")
if default_date not in date_options:
    default_date = date_options[0]
default_measure = select_measure(df, columns)
if st.session_state.get("forecast_date") not in date_options:
    st.session_state.forecast_date = default_date
measure_options = numeric_options
if default_measure is None:
    measure_options = ["Choose a measure"] + numeric_options
    if st.session_state.get("forecast_value") not in measure_options:
        st.session_state.forecast_value = "Choose a measure"
elif st.session_state.get("forecast_value") not in numeric_options:
    st.session_state.forecast_value = default_measure

date_col, value_col = st.columns(2)
with date_col:
    selected_date = st.selectbox(
        "Date or time field · detected automatically",
        date_options,
        key="forecast_date",
    )
with value_col:
    selected_value = st.selectbox(
        "Measure · detected automatically",
        measure_options,
        key="forecast_value",
    )

if not selected_date or selected_value == "Choose a measure":
    st.info(
        "No suitable measure could be identified automatically. Choose a meaningful numeric "
        "measure rather than an identifier to continue."
    )
    render_page_footer()
    st.stop()
    st.stop()

frequency, frequency_label, seasonal_period = infer_frequency(df[selected_date])
default_aggregation = (
    "Sum"
    if selected_value == columns.get("revenue")
    or selected_value == columns.get("expense")
    or selected_value == columns.get("profit")
    else "Mean"
)
aggregation_options = ["Mean", "Sum"]
if st.session_state.get("forecast_aggregation") not in aggregation_options:
    st.session_state.forecast_aggregation = default_aggregation

aggregation_col, horizon_col = st.columns([1, 2])
with aggregation_col:
    aggregation_label = st.selectbox(
        "Combine records in each period",
        aggregation_options,
        key="forecast_aggregation",
        help="Automatically defaults to totals for financial flows and averages for other measures.",
    )

aggregated, valid_row_count = aggregate_time_series(
    df,
    selected_date,
    selected_value,
    frequency,
    aggregation_label.lower(),
)
if len(aggregated) < 6:
    st.warning(
        f"Only {len(aggregated)} complete {frequency_label.lower()} periods are available. "
        "At least 6 periods are needed for an automatic forecast and a basic holdout check."
    )
    render_page_footer()
    st.stop()

horizon = {"Daily": 14, "Weekly": 8, "Monthly": 6, "Quarterly": 4, "Annual": 3}[
    frequency_label
]
with horizon_col:
    st.caption(
        f"Automatic cadence: **{frequency_label.lower()}** · "
        f"forecast horizon: **{horizon} periods** · "
        f"source rows used: **{valid_row_count:,}**"
    )

result = build_forecast(aggregated, frequency, horizon, seasonal_period)
forecast = result["forecast"]
validation = result["validation"]
combined = result["chart_data"]
score = result["metrics"]
model_name = result["model"]

st.subheader("Forecast overview", anchor=False)
metric_cols = st.columns(4)
metric_cols[0].metric("History", f"{len(aggregated):,} periods", border=True)
metric_cols[1].metric("Forecast", f"{horizon} {frequency_label.lower()} periods", border=True)
metric_cols[2].metric("Selected method", model_name, border=True)
metric_cols[3].metric(
    "Holdout MAE",
    f"{score['mae']:,.2f}",
    help="Mean absolute error on recent historical periods held out from model selection.",
    border=True,
)

with st.card(
    "Observed history and forecast",
    icon=":material/show_chart:",
    caption=f"{selected_value} · {frequency_label.lower()} periods · dashed lines indicate estimated range",
):
    st.echarts_chart(
        {
            "dataset": {"source": combined},
            "tooltip": {"trigger": "axis", "valueFormatter": "compact"},
            "legend": {"top": 0},
            "xAxis": {"type": "time"},
            "yAxis": {"type": "value", "name": selected_value},
            "dataZoom": [{"type": "inside"}, {"type": "slider"}],
            "series": [
                {
                    "name": "Observed",
                    "type": "line",
                    "showSymbol": True,
                    "encode": {"x": "Period", "y": "Observed"},
                    "itemStyle": {"color": "#06B6D4"},
                },
                {
                    "name": "Forecast",
                    "type": "line",
                    "showSymbol": True,
                    "lineStyle": {"width": 3},
                    "encode": {"x": "Period", "y": "Forecast"},
                    "itemStyle": {"color": "#8B5CF6"},
                },
                {
                    "name": "Lower estimate",
                    "type": "line",
                    "showSymbol": False,
                    "lineStyle": {"type": "dashed", "opacity": 0.65},
                    "encode": {"x": "Period", "y": "Lower estimate"},
                    "itemStyle": {"color": "#F59E0B"},
                },
                {
                    "name": "Upper estimate",
                    "type": "line",
                    "showSymbol": False,
                    "lineStyle": {"type": "dashed", "opacity": 0.65},
                    "encode": {"x": "Period", "y": "Upper estimate"},
                    "itemStyle": {"color": "#F59E0B"},
                },
            ],
        },
        alt=f"Historical {selected_value} values and deterministic forecast with estimated error range",
        height=420,
    )

left, right = st.columns([1, 1])
with left:
    with st.card("How this forecast was chosen", icon=":material/model_training:"):
        st.markdown(f"**Selected method:** {model_name}")
        st.write(result["method_description"])
        st.markdown(f"**Cadence:** {frequency_label}")
        st.write(result["frequency_description"])
        st.markdown(f"**Period aggregation:** {aggregation_label.lower()}")
        st.write(aggregation_description(aggregation_label.lower(), frequency_label))
        st.markdown("**Automatic selection:**")
        st.write(
            f"Candidate methods were scored on the latest {len(validation)} historical "
            f"periods withheld from fitting. The method with the lowest mean absolute "
            f"error ({score['mae']:,.2f}) was selected."
        )
        st.dataframe(
            result["candidate_scores"],
            hide_index=True,
            column_config={
                "Holdout MAE": st.column_config.NumberColumn(format="compact"),
                "Selected": st.column_config.CheckboxColumn(),
            },
            alt="Candidate forecast methods ranked by held-out historical mean absolute error",
        )

with right:
    with st.card("Forecast quality and interpretation", icon=":material/assessment:"):
        st.metric(
            "Holdout WAPE",
            f"{score['wape']:.1f}%" if score["wape"] is not None else "Unavailable",
            help="Total absolute holdout error divided by total absolute actual values.",
        )
        st.metric(
            "Holdout MAE",
            f"{score['mae']:,.2f}",
            help="Average absolute difference between predicted and actual holdout values.",
        )
        st.write(result["trend_summary"])
        st.caption(
            "The estimated range is based on recent holdout errors. It is an indicative "
            "error range, not a guaranteed confidence interval. Unmodeled events can "
            "make actual results differ."
        )

st.subheader("Forecast values", anchor=False)
st.dataframe(
    forecast,
    hide_index=True,
    column_config={
        "Period": st.column_config.DateColumn("Forecast period"),
        "Forecast": st.column_config.NumberColumn("Forecast", format="compact"),
        "Lower estimate": st.column_config.NumberColumn("Lower estimate", format="compact"),
        "Upper estimate": st.column_config.NumberColumn("Upper estimate", format="compact"),
    },
    alt=f"Forecast values and estimated error range for {selected_value}",
)

with st.expander("Historical holdout check", expanded=False):
    st.caption(
        "These recent historical periods were excluded from fitting and used to compare "
        "the candidate methods before choosing the forecast method."
    )
    st.dataframe(
        validation,
        hide_index=True,
        column_config={
            "Period": st.column_config.DateColumn("Period"),
            "Actual": st.column_config.NumberColumn("Actual", format="compact"),
            "Predicted": st.column_config.NumberColumn("Predicted", format="compact"),
            "Absolute error": st.column_config.NumberColumn("Absolute error", format="compact"),
        },
        alt="Actual historical values compared with predictions from the held-out periods",
    )

with st.expander("Model definitions and assumptions", expanded=False):
    st.markdown(
        """
        - **Last value:** repeats the latest observed period.
        - **Recent average:** repeats the average of up to the latest three training periods.
        - **Linear trend:** extrapolates a least-squares line fitted to the training history.
        - **Seasonal naive:** repeats the latest complete seasonal cycle when enough history exists.

        All candidate methods are deterministic. No random sampling or generated example data
        is used. Historical gaps, one-off events, and changes in business operations can reduce
        accuracy; treat projections as planning estimates rather than guarantees.
        """
    )

render_page_footer()
