import streamlit as st

from utils.llm import chat_answer
from utils.ui_theme import render_page_footer, render_page_header


render_page_header(
    "Business Intelligence | AI assistant",
    "Ask your data.",
    "Ask follow-up questions about the analyzed dataset and get answers grounded in its calculated statistics.",
)

df = st.session_state.clean_df
analysis = st.session_state.analysis
if df is None or analysis is None:
    st.warning("Upload and analyze a dataset before starting the chat.")
    if st.button(
        "Upload data",
        icon=":material/upload_file:",
        type="primary",
        key="chat_upload",
    ):
        st.switch_page("app_pages/analyze.py")
    render_page_footer()
    st.stop()

for message in st.session_state.chat_history:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

question = st.chat_input("Ask about revenue, trends, products, regions, or recommendations")
if question:
    st.session_state.chat_history.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)
    with st.chat_message("assistant"):
        with st.spinner("Analyzing the dataset..."):
            answer = chat_answer(question, df, analysis)
        st.markdown(answer)
    st.session_state.chat_history.append({"role": "assistant", "content": answer})

render_page_footer()
