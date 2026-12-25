import streamlit as st

from utils.data_processing import analyze_dataframe, clean_dataframe, read_file, validate_upload
from utils.llm import generate_insights
from utils.ui_theme import render_page_footer, render_page_header


render_page_header(
    "Secure data workspace",
    "Start a new analysis.",
    "Upload and preview a business file, then generate metrics and insights from its actual contents.",
)
st.info(
    "Privacy note: files and extracted data are held only in this temporary browser session.",
    icon=":material/security:",
)

uploaded = st.file_uploader(
    "Upload business documents",
    type=["xlsx", "xls", "csv", "pdf", "docx", "doc", "json", "txt"],
    accept_multiple_files=True,
    help="You can upload multiple files. Analyze each independently to avoid mixing unrelated tables.",
)

if uploaded:
    valid_files = []
    for item in uploaded:
        error = validate_upload(item.name, item.size)
        if error:
            st.error(error)
        else:
            valid_files.append(item)

    file_grid = st.grid(3, min_column_width=230)
    for item in valid_files:
        with file_grid.card(
            item.name,
            icon=":material/description:",
            caption=f"{item.size / 1024:.1f} KB",
            height="stretch",
        ):
            st.badge("Ready to analyze", icon=":material/check_circle:", color="green")

    file_names = [item.name for item in valid_files]
    selected_name = st.selectbox("Dataset to analyze", file_names, key="selected_upload")

    if st.button(
        "Analyze selected file",
        icon=":material/auto_awesome:",
        type="primary",
        key="analyze_run",
    ):
        try:
            item = next(upload for upload in valid_files if upload.name == selected_name)
            progress = st.progress(0, text="Extracting file content...")
            combined, description = read_file(item)
            progress.progress(0.35, text="Cleaning and analyzing data...")
            preview = combined.head(200).copy()
            clean_df, quality = clean_dataframe(combined)
            if clean_df.empty:
                raise ValueError("No usable data was found after cleaning.")

            analysis = analyze_dataframe(clean_df)
            analysis["quality"].update({
                "missing": quality["missing_before"],
                "missing_after": quality["missing_after"],
                "duplicates_removed": quality["duplicates_removed"],
            })
            progress.progress(0.7, text="Preparing business insights...")
            insights = generate_insights(analysis)

            st.session_state.preview_df = preview
            st.session_state.clean_df = clean_df
            st.session_state.analysis = analysis
            st.session_state.insights = insights
            st.session_state.uploaded_files = [{"name": item.name, "description": description}]
            for key in (
                "dashboard_export_df",
                "dashboard_export_analysis",
                "dashboard_export_insights",
                "dashboard_date_range",
                "dashboard_filter_1",
                "dashboard_filter_2",
                "dashboard_filter_3",
                "dashboard_measure",
                "dashboard_performance_dimension",
                "dashboard_breakdown_dimension",
                "forecast_date",
                "forecast_value",
                "forecast_aggregation",
            ):
                st.session_state.pop(key, None)
            progress.progress(1.0, text="Analysis complete")
            st.success("Analysis complete.")
            st.switch_page("app_pages/dashboard.py")
        except Exception as exc:
            st.error(f"Unable to analyze the uploaded file: {exc}")

if st.session_state.clean_df is not None:
    st.subheader("Current analysis")
    st.caption(f"{len(st.session_state.clean_df):,} cleaned records")
    st.dataframe(st.session_state.preview_df, hide_index=True, alt="Preview of the currently loaded dataset")

render_page_footer()
