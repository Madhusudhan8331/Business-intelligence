import streamlit as st

from utils.ui_theme import render_page_footer, render_page_header

render_page_header(
    "Business Intelligence | Intelligence for business",
    "Turn your business data into intelligent decisions.",
    "Upload business data to build dashboards, explainable insights, forecasts, and professional reports.",
)

cta_left, cta_right = st.columns(2)
with cta_left:
    if st.button(
        "Start analyzing",
        icon=":material/rocket_launch:",
        type="primary",
        width="stretch",
        key="home_start_analyzing",
    ):
        st.switch_page("app_pages/analyze.py")
with cta_right:
    if st.button(
        "Explore features",
        icon=":material/explore:",
        width="stretch",
        key="home_explore_features",
    ):
        st.switch_page("app_pages/dashboard.py")

st.space("medium")
st.subheader("Designed for faster decisions")

features = [
    ("AI-powered analysis", "Understand the results, not only the rows.", ":material/psychology:"),
    ("Automatic dashboards", "KPIs and charts selected from your actual data.", ":material/monitoring:"),
    ("Predictive analytics", "Forecast only when the data is suitable.", ":material/query_stats:"),
    ("Business recommendations", "Clear actions grounded in computed metrics.", ":material/tips_and_updates:"),
    ("Multiple file formats", "CSV, Excel, PDF, Word, JSON, and text.", ":material/file_present:"),
    ("Privacy first", "Temporary processing with no dataset retention.", ":material/security:"),
]

grid = st.grid(3, min_column_width=230)
for title, copy, icon in features:
    with grid.card(title, icon=icon, height="stretch"):
        st.write(copy)

st.space("medium")
st.subheader("How it works")
steps = [
    ("01", "Upload your data"),
    ("02", "AI analyzes it"),
    ("03", "Explore insights"),
    ("04", "Export your report"),
]
step_grid = st.grid(4, min_column_width=175)
for number, title in steps:
    with step_grid.cell():
        st.metric(number, title, border=True, height="stretch")

st.space("medium")
st.subheader("Privacy by design")
st.success(
    "Your business data belongs to you. We process uploaded files temporarily "
    "to generate insights and reports. We do not permanently store uploaded datasets."
)

render_page_footer()
