import numpy as np
import pandas as pd
import streamlit as st

from utils.ui_theme import render_page_footer, render_page_header

render_page_header(
    "Business Intelligence | Intelligence report",
    "Business insights.",
    "Explore findings and recommendations grounded in the uploaded dataset and its computed statistics.",
)

insights = st.session_state.insights
analysis = st.session_state.analysis
if not insights or not analysis:
    st.warning("Run an analysis before viewing insights.")
    if st.button(
        "Upload data",
        icon=":material/upload_file:",
        type="primary",
        key="insights_upload",
    ):
        st.switch_page("app_pages/analyze.py")
    render_page_footer()
    st.stop()

quality = analysis["quality"]
df = st.session_state.clean_df
columns = analysis["columns"]

metric_cols = st.columns(4)
kpis = analysis["kpis"]
metric_cols[0].metric(
    "Revenue",
    "Not available" if kpis["revenue"] is None else f"{kpis['revenue']:,.2f}",
    border=True,
)
metric_cols[1].metric(
    "Expenses",
    "Not available" if kpis["expenses"] is None else f"{kpis['expenses']:,.2f}",
    border=True,
)
metric_cols[2].metric(
    "Estimated profit",
    "Not available" if kpis["profit"] is None else f"{kpis['profit']:,.2f}",
    border=True,
)
metric_cols[3].metric("Records analyzed", f"{quality['rows']:,}", border=True)

chart_cols = st.columns(2)

with chart_cols[0]:
    distribution_col = columns["category"] or columns["region"] or columns["product"]
    numeric_col = columns["revenue"] or (quality["numeric_columns"][0] if quality["numeric_columns"] else None)
    with st.card("Performance distribution", icon=":material/pie_chart:", caption="Share by the strongest available dimension"):
        if distribution_col and numeric_col:
            grouped = df.groupby(distribution_col, dropna=True)[numeric_col].sum().nlargest(8).reset_index()
            st.echarts_chart(
                {
                    "tooltip": {"trigger": "item", "valueFormatter": "compact"},
                    "legend": {"orient": "horizontal", "bottom": 0},
                    "dataset": {"source": grouped},
                    "series": [{
                        "name": distribution_col,
                        "type": "pie",
                        "radius": ["38%", "70%"],
                        "avoidLabelOverlap": True,
                        "itemStyle": {"borderRadius": 8, "borderColor": "#080D1B", "borderWidth": 3},
                        "label": {"formatter": "{b}: {d}%"},
                        "encode": {"itemName": distribution_col, "value": numeric_col},
                    }],
                },
                alt=f"Share of {numeric_col} across {distribution_col}",
                height=360,
            )
        elif distribution_col:
            grouped = df[distribution_col].value_counts().head(8).rename_axis(distribution_col).reset_index(name="Count")
            st.echarts_chart(
                {
                    "tooltip": {"trigger": "item"},
                    "legend": {"orient": "horizontal", "bottom": 0},
                    "dataset": {"source": grouped},
                    "series": [{
                        "type": "pie",
                        "radius": ["38%", "70%"],
                        "encode": {"itemName": distribution_col, "value": "Count"},
                    }],
                },
                alt=f"Record distribution across {distribution_col}",
                height=360,
            )
        else:
            st.info("No category, region, or product column was detected.")

with chart_cols[1]:
    with st.card("Trend overview", icon=":material/show_chart:", caption="Time-based pattern from actual dataset values"):
        date_col = columns["date"]
        if date_col and numeric_col:
            trend = df[[date_col, numeric_col]].copy()
            trend[date_col] = pd.to_datetime(trend[date_col], errors="coerce")
            trend[numeric_col] = pd.to_numeric(trend[numeric_col], errors="coerce")
            trend = trend.dropna().sort_values(date_col)
            if len(trend) >= 2:
                trend["Period"] = trend[date_col].dt.to_period("M").astype(str)
                trend = trend.groupby("Period", as_index=False)[numeric_col].sum()
                st.echarts_chart(
                    {
                        "tooltip": {"trigger": "axis", "valueFormatter": "compact"},
                        "legend": {"top": 0},
                        "dataset": {"source": trend},
                        "xAxis": {"type": "category", "boundaryGap": False},
                        "yAxis": {"type": "value"},
                        "dataZoom": [{"type": "inside"}, {"type": "slider"}],
                        "series": [{
                            "name": numeric_col,
                            "type": "line",
                            "smooth": True,
                            "showSymbol": False,
                            "areaStyle": {"opacity": 0.16},
                            "encode": {"x": "Period", "y": numeric_col},
                        }],
                    },
                    alt=f"{numeric_col} trend over time",
                    height=360,
                )
            else:
                st.info("More valid dated observations are needed for a trend.")
        else:
            st.info("A date and numeric column are needed for a trend.")

st.subheader("Executive analysis")
with st.container(border=True):
    st.markdown(insights)

st.subheader("Data basis")
with st.container(horizontal=True):
    st.metric("Records", f"{analysis['quality']['rows']:,}", border=True)
    st.metric("Columns", f"{analysis['quality']['columns']:,}", border=True)
    st.metric(
        "Missing values",
        f"{analysis['quality'].get('missing_after', analysis['quality'].get('missing', 0)):,}",
        border=True,
    )

render_page_footer()
