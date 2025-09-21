import streamlit as st
import pandas as pd
import plotly.express as px
import io
import requests
from docx import Document
import PyPDF2

st.set_page_config(
    page_title="Clarity | AI Legal Analyzer",
    page_icon="⚖️",
    layout="wide"
)

st.markdown("""
<style>
    .stApp { background-color: #000000; color: #f5f5f7; }
    h1, h2, h3 { color: #f5f5f7; }
    .stMetric { background-color: #1d1d1f; border-radius: 12px; padding: 1rem; border: 1px solid #333; }
</style>
""", unsafe_allow_html=True)

BACKEND_URL = "http://127.0.0.1:8000/analyze/"

if 'analysis_result' not in st.session_state:
    st.session_state.analysis_result = None

def get_analysis_from_backend(text):
    try:
        response = requests.post(BACKEND_URL, json={"text": text}, timeout=180)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        st.error(f"Connection Error: Could not connect to the backend server. Is it running? Details: {e}")
        return None

st.title("Clarity ⚖️")
st.markdown("### AI-Powered Legal Document Risk Analysis")

uploaded_file = st.file_uploader(
    "Upload a document (.txt, .pdf, .docx) to begin analysis.",
    type=['txt', 'pdf', 'docx']
)

if uploaded_file:
    file_text = ""
    try:
        if uploaded_file.type == "application/pdf":
            reader = PyPDF2.PdfReader(uploaded_file)
            file_text = "".join(page.extract_text() for page in reader.pages)
        elif uploaded_file.type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
            doc = Document(uploaded_file)
            file_text = "\n".join([para.text for para in doc.paragraphs])
        else:
            file_text = uploaded_file.getvalue().decode("utf-8")
    except Exception as e:
        st.error(f"Error reading file: {e}")

    if st.button("Analyze Document", use_container_width=True, type="primary"):
        with st.spinner('Contacting analysis server... This may take a moment.'):
            st.session_state.analysis_result = get_analysis_from_backend(file_text)

if st.session_state.analysis_result:
    res = st.session_state.analysis_result
    
    st.markdown("---")
    st.header("Risk Dashboard")
    
    avg_risk = res['overall_document_risk_score']
    high_risk_count = sum(1 for c in res['clauses'] if c['risk_level'] in ["High", "Critical"])
    
    col1, col2, col3 = st.columns(3)
    col1.metric("Overall Risk Score", f"{avg_risk:.1f} / 100")
    col2.metric("High-Risk Clauses", f"{high_risk_count}")
    col3.metric("Total Clauses", f"{len(res['clauses'])}")
    
    st.markdown("---")
    st.header("Clause-by-Clause Analysis")

    for clause in res['clauses']:
        with st.container():
            st.subheader(f"{clause['category']} (Risk: {clause['risk_score']}/100 - {clause['risk_level']})")
            st.info(f"**AI Explanation:** {clause['explanation']}")
            if clause.get('suggested_revision'):
                st.warning(f"**Suggested Revision:** {clause['suggested_revision']}")
            with st.expander("Show Original Text"):
                st.text(clause['clause_text'])