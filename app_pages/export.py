import streamlit as st

from utils.exporting import (
    to_csv,
    to_excel,
    to_json,
    to_pdf,
    to_powerpoint,
    to_word,
)
from utils.ui_theme import render_page_footer, render_page_header


render_page_header(
    "Business Intelligence | Report studio",
    "Export your analysis.",
    "Choose a report format to package the current dataset analysis, calculated metrics, and available insights.",
)

df = st.session_state.clean_df
analysis = st.session_state.analysis
insights = st.session_state.insights
dashboard_export = st.session_state.get("dashboard_export_df") is not None
if dashboard_export:
    df = st.session_state.dashboard_export_df
    analysis = st.session_state.dashboard_export_analysis
    insights = st.session_state.dashboard_export_insights
if df is None or analysis is None:
    st.warning("Upload and analyze a dataset before exporting.")
    if st.button(
        "Upload data",
        icon=":material/upload_file:",
        type="primary",
        key="export_upload",
    ):
        st.switch_page("app_pages/analyze.py")
    render_page_footer()
    st.stop()

if dashboard_export:
    record_label = "record" if len(df) == 1 else "records"
    st.caption(f"Exporting the filtered dashboard view · {len(df):,} {record_label}")

uploaded_files = st.session_state.get("uploaded_files", [])
dataset_name = uploaded_files[0]["name"] if uploaded_files else "Current session dataset"

formats = [
    ("PDF", "Professional report", ":material/picture_as_pdf:", "pdf"),
    ("Excel", "Analysis and tables", ":material/table_view:", "xlsx"),
    ("CSV", "Structured cleaned data", ":material/csv:", "csv"),
    ("PowerPoint", "Presentation slides", ":material/slideshow:", "pptx"),
    ("Word", "Detailed document", ":material/article:", "docx"),
    ("JSON", "Structured output", ":material/data_object:", "json"),
]

if st.session_state.get("export_format") not in {item[3] for item in formats}:
    st.session_state.export_format = None

format_grid = st.grid(3, min_column_width=210)
for label, description, icon, extension in formats:
    is_selected = st.session_state.export_format == extension
    with format_grid.card(
        label,
        icon=icon,
        caption=description,
        height="stretch",
    ):
        if st.button(
            "Selected" if is_selected else f"Choose {label}",
            type="primary" if is_selected else "secondary",
            width="stretch",
            key=f"export_select_{extension}",
            disabled=is_selected,
        ):
            st.session_state.export_format = extension
            st.rerun()

selected = None
if st.session_state.export_format:
    selected = next(item for item in formats if item[3] == st.session_state.export_format)

if selected:
    label, description, icon, extension = selected
    st.success(f"{label} is selected · {description}")

    if st.button(
        "Download report",
        icon=":material/download:",
        type="primary",
        width="stretch",
        key="export_download",
    ):
        if extension == "csv":
            payload = to_csv(df)
            mime = "text/csv"
        elif extension == "xlsx":
            payload = to_excel(df, analysis)
            mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        elif extension == "pdf":
            payload = to_pdf(df, analysis, insights or "", dataset_name)
            mime = "application/pdf"
        elif extension == "docx":
            payload = to_word(df, analysis, insights or "", dataset_name)
            mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        elif extension == "pptx":
            payload = to_powerpoint(df, analysis, insights or "", dataset_name)
            mime = "application/vnd.openxmlformats-officedocument.presentationml.presentation"
        else:
            payload = to_json(df, analysis, insights or "")
            mime = "application/json"
        st.download_button(
            f"Save {label}",
            payload,
            file_name=f"insightiq_analysis.{extension}",
            mime=mime,
            icon=":material/save:",
            width="stretch",
            key=f"save_{extension}",
        )

render_page_footer()
