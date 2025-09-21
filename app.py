# app.py
import streamlit as st
import requests
import io
from PyPDF2 import PdfReader

st.set_page_config(page_title="Clarity | AI Legal Analyzer", page_icon="⚖️", layout="wide")

# Use env or streamlit secrets for backend URL
BACKEND_URL = st.secrets.get("BACKEND_URL", "http://localhost:8000")

st.markdown("""
<style>
    .stApp { background-color: #0b0b0b; color: #f5f5f7; }
    h1, h2, h3 { color: #f5f5f7; }
    .stMetric { background-color: #111111; border-radius: 8px; padding: 1rem; border: 1px solid #222; }
</style>
""", unsafe_allow_html=True)

st.title("Clarity ⚖️")
st.markdown("### AI-Powered Legal Document Risk Analysis")

tab1, tab2, tab3 = st.tabs(["💬 Chat (Gemini)", "📄 Analyze Document (Gemini)", "✏️ Simplify Clause (Gemini)"])

with tab1:
    st.header("Chat with legal assistant")
    message = st.text_input("Ask a question:", placeholder="e.g., What does 'indemnify' mean?")
    if st.button("Send") and message:
        with st.spinner("Talking to Gemini..."):
            try:
                resp = requests.post(f"{BACKEND_URL}/api/chat", json={"message": message}, timeout=20)
                if resp.status_code == 200:
                    st.success(resp.json().get("response", "No response."))
                else:
                    st.error(f"Backend error: {resp.text}")
            except Exception as e:
                st.error(f"Connection error: {e}")

with tab2:
    st.header("Analyze Document for Risks")
    uploaded_file = st.file_uploader("Upload TXT / PDF / DOCX", type=["txt", "pdf", "docx"])
    extracted_text = ""
    if uploaded_file:
        try:
            if uploaded_file.type == "application/pdf":
                pdf_reader = PdfReader(io.BytesIO(uploaded_file.read()))
                extracted_text = "".join(page.extract_text() or "" for page in pdf_reader.pages)
            elif "word" in uploaded_file.type:
                from docx import Document
                doc = Document(io.BytesIO(uploaded_file.read()))
                extracted_text = "\n".join([p.text for p in doc.paragraphs])
            else:
                extracted_text = uploaded_file.read().decode("utf-8")
        except Exception as e:
            st.error(f"Error reading file: {e}")

        st.text_area("Preview (first 1000 chars):", value=(extracted_text[:1000] + "..." if len(extracted_text) > 1000 else extracted_text), height=160, disabled=True)

    if st.button("Analyze Risks") and extracted_text:
        with st.spinner("Analyzing document..."):
            try:
                resp = requests.post(f"{BACKEND_URL}/analyze/", json={"text": extracted_text}, timeout=180)
                if resp.status_code == 200:
                    result = resp.json()
                    avg = result.get("overall_document_risk_score", 0.0)
                    st.metric("Overall Risk Score", f"{avg:.2f} / 100")
                    st.metric("Clauses Analyzed", len(result.get("clauses", [])))
                    st.markdown("---")
                    for c in result.get("clauses", []):
                        with st.expander(f"{c['category']} — Risk: {c.get('risk_score', 'N/A')} ({c.get('risk_level', '')})"):
                            st.write("**Original**")
                            st.write(c.get("clause_text", ""))
                            st.write("**Explanation**")
                            st.write(c.get("explanation", ""))
                            if c.get("suggested_revision"):
                                st.write("**Suggested Revision**")
                                st.write(c["suggested_revision"])
                else:
                    st.error(f"Backend error: {resp.text}")
            except Exception as e:
                st.error(f"Connection failed: {e}")

with tab3:
    st.header("Simplify Clause")
    clause_text = st.text_area("Enter clause to simplify:", height=160)
    if st.button("Simplify") and clause_text.strip():
        with st.spinner("Simplifying..."):
            try:
                resp = requests.post(f"{BACKEND_URL}/simplify/", json={"clause_text": clause_text}, timeout=30)
                if resp.status_code == 200:
                    simplified = resp.json().get("simplified_text", "")
                    st.subheader("Simplified Text")
                    st.write(simplified)
                else:
                    st.error(f"Backend error: {resp.text}")
            except Exception as e:
                st.error(f"Connection failed: {e}")

# Sidebar
with st.sidebar:
    st.info(f"Backend: {BACKEND_URL}")
    st.write("Run backend with `uvicorn main:app --reload`")
    if st.button("Ping Backend"):
        try:
            r = requests.get(f"{BACKEND_URL}/")
            if r.status_code == 200:
                st.success("Backend reachable")
            else:
                st.error("Backend responded with error")
        except Exception as e:
            st.error(f"Not reachable: {e}")
