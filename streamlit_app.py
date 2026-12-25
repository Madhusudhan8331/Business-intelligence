import streamlit as st

from utils.ui_theme import render_global_ambience


st.set_page_config(
    page_title="Business Intelligence",
    page_icon=":material/insights:",
    layout="wide",
)

for key, default in {
    "uploaded_files": [],
    "preview_df": None,
    "clean_df": None,
    "analysis": None,
    "insights": None,
    "chat_history": [],
    "active_page": "Home",
}.items():
    if key not in st.session_state:
        st.session_state[key] = default

render_global_ambience()

pages = [
    st.Page(
        "app_pages/home.py",
        title="Home",
        icon=":material/home:",
        help="Discover Business Intelligence and start a new data analysis.",
    ),
    st.Page(
        "app_pages/analyze.py",
        title="Analyze",
        icon=":material/upload_file:",
        help="Upload, preview, clean, and analyze business files.",
    ),
    st.Page(
        "app_pages/dashboard.py",
        title="Dashboard",
        icon=":material/dashboard:",
        help="Explore calculated KPIs, charts, filters, and data quality.",
    ),
    st.Page(
        "app_pages/insights.py",
        title="Insights",
        icon=":material/lightbulb:",
        help="Read AI-generated executive findings and recommendations.",
    ),
    st.Page(
        "app_pages/chat.py",
        title="AI Chat",
        icon=":material/chat:",
        help="Ask follow-up questions against the analyzed dataset.",
    ),
    st.Page(
        "app_pages/predict.py",
        title="Forecast",
        icon=":material/trending_up:",
        help="Generate an explainable forecast when the data is suitable.",
    ),
    st.Page(
        "app_pages/export.py",
        title="Export",
        icon=":material/download:",
        help="Download verified analysis results in PDF, Excel, CSV, PPT, Word, or JSON.",
    ),
]

page = st.navigation(pages, position="top")
page.run()
