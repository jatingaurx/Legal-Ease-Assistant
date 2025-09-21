import os
import base64
import streamlit as st
import requests
import io
from PyPDF2 import PdfReader
from docx import Document
from dotenv import load_dotenv
import google.generativeai as genai
from google.api_core import exceptions
import spacy
import dateparser
from ics import Calendar, Event
from datetime import datetime, date
import fitz  # PyMuPDF
import re
import webbrowser
from pathlib import Path

# --- Page Configuration ---
st.set_page_config(
    page_title="AI Legal Assistant Suite",
    page_icon="⚖️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# --- Custom CSS for a Beautiful & Animated UI ---
st.markdown(f"""
<link href="https://fonts.googleapis.com/css2?family=Montserrat:wght@800&family=Poppins:wght@400;600;700&display=swap" rel="stylesheet">
<style>
    @import url('https://fonts.googleapis.com/css2?family=Poppins:wght@300;400;600;700&display=swap');
    
    /* Main App background */
    .stApp {{
        background-color: #e0e7ff;
        background-image: url("data:image/svg+xml,%3Csvg width='60' height='60' viewBox='0 0 60 60' xmlns='http://www.w3.org/2000/svg'%3E%3Cg fill='none' fill-rule='evenodd'%3E%3Cg fill='%23c7d2fe' fill-opacity='0.4'%3E%3Cpath d='M36 34v-4h-2v4h-4v2h4v4h2v-4h4v-2h-4zm0-30V0h-2v4h-4v2h4v4h2V6h4V4h-4zM6 34v-4H4v4H0v2h4v4h2v-4h4v-2H6zM6 4V0H4v4H0v2h4v4h2V6h4V4H6z'/%3E%3C/g%3E%3C/g%3E%3C/svg%3E");
        color: #111827;
        font-family: 'Poppins', sans-serif;
    }}
    
    /* Glassmorphism Effect for containers */
    .stButton, .stDownloadButton, .st-emotion-cache-1y4p8pa, .st-emotion-cache-16txtl3 {{
        background: rgba(255, 255, 255, 0.5);
        backdrop-filter: blur(10px);
        -webkit-backdrop-filter: blur(10px);
        border: 1px solid rgba(255, 255, 255, 0.2);
        border-radius: 16px;
        box-shadow: 0 4px 30px rgba(0, 0, 0, 0.1);
    }}

    /* Text Areas */
    .stTextArea {{
        background: rgba(255, 255, 255, 0.5);
        backdrop-filter: blur(10px);
        border: 1px solid rgba(255, 255, 255, 0.2);
        border-radius: 16px;
        box-shadow: 0 4px 30px rgba(0, 0, 0, 0.1);
    }}
    .stTextArea textarea {{
        background-color: #FFFFFF !important;
        color: #111827;
        font-family: 'Poppins', sans-serif;
    }}

    /* Main Buttons */
    .stButton>button {{
        background: linear-gradient(90deg, #3B82F6, #6366F1);
        color: #ffffff;
        border: none;
        padding: 12px 28px;
        transition: all 0.3s ease;
        font-weight: 700;
        font-family: 'Poppins', sans-serif;
        box-shadow: 0 4px 14px 0 rgba(0, 118, 255, 0.39);
        animation: pulse 2s infinite;
    }}
    .stButton>button:hover {{
        transform: scale(1.05);
        box-shadow: 0 6px 20px 0 rgba(0, 118, 255, 0.23);
    }}

    /* Chat Translate Button */
    div.stButton[id^="translate_"] > button {{
        background: #6D28D9;
        padding: 4px 10px;
        font-size: 12px;
        animation: none;
    }}
    
    /* Download Button */
    .stDownloadButton>button {{
        background-color: #6c757d;
        border: none;
        padding: 12px 28px;
        transition: all 0.3s ease;
        font-weight: 700;
        font-family: 'Poppins', sans-serif;
    }}

    /* Sidebar */
    .css-1d391kg {{
        border-right: none;
    }}

    /* Animated Title */
    h1 {{
        font-family: 'Montserrat', sans-serif;
        font-weight: 800;
        font-size: 3.5rem;
        text-align: center;
        background: linear-gradient(90deg, #4f46e5, #0ea5e9, #6366f1, #4f46e5);
        background-size: 200% auto;
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        animation: gradient-animation 5s ease infinite;
    }}
    
    /* Subheader */
    h3 {{
        color: #312e81;
        border-bottom: 2px solid #6366F1;
        padding-bottom: 5px;
        font-family: 'Poppins', sans-serif;
    }}

    /* FIX for Chatbot UI */
    .stExpander, .stChatInputContainer {{
        background: rgba(255, 255, 255, 0.5) !important;
        backdrop-filter: blur(10px) !important;
        -webkit-backdrop-filter: blur(10px) !important;
        border: 1px solid rgba(255, 255, 255, 0.2) !important;
        border-radius: 16px !important;
        box-shadow: 0 4px 30px rgba(0, 0, 0, 0.1) !important;
    }}
    .st-emotion-cache-1wnczto {{
        background-color: transparent !important;
    }}
    .st-emotion-cache-1wnczto p {{
        color: #111827 !important;
    }}
    
    /* Card & Container Styling */
    .stMetric {{
        background-color: rgba(255, 255, 255, 0.05);
        border: 1px solid rgba(255, 255, 255, 0.1);
        border-radius: 12px;
        padding: 1.5rem;
    }}

    /* Expander styling */
    .st-expander {{
        background-color: rgba(255, 255, 255, 0.05);
        border: 1px solid rgba(255, 255, 255, 0.1);
        border-radius: 12px;
    }}
    .st-expander summary {{
        font-size: 1.1rem;
        font-weight: 600;
        color: #cbd5e1;
    }}

    /* Sidebar Styling */
    [data-testid="stSidebar"] {{
        background-color: rgba(10, 15, 29, 0.8);
        backdrop-filter: blur(5px);
    }}
    
    /* KEYFRAME ANIMATIONS */
    @keyframes gradient-animation {{
        0% {{ background-position: 0% 50%; }}
        50% {{ background-position: 100% 50%; }}
        100% {{ background-position: 0% 50%; }}
    }}

    @keyframes pulse {{
        0% {{ box-shadow: 0 4px 14px 0 rgba(0, 118, 255, 0.39); }}
        50% {{ box-shadow: 0 6px 20px 0 rgba(0, 118, 255, 0.6); }}
        100% {{ box-shadow: 0 4px 14px 0 rgba(0, 118, 255, 0.39); }}
    }}
    
    .st-emotion-cache-1y4p8pa {{
        border: none;
    }}
    
    /* Tab styling */
    .stTabs [data-baseweb="tab-list"] {{
        gap: 8px;
    }}
    .stTabs [data-baseweb="tab"] {{
        background-color: rgba(255, 255, 255, 0.5);
        border-radius: 8px 8px 0 0;
        padding: 10px 16px;
        font-weight: 600;
    }}
    .stTabs [aria-selected="true"] {{
        background-color: rgba(99, 102, 241, 0.8);
        color: white;
    }}
</style>
""", unsafe_allow_html=True)

# --- Helper Functions ---
def extract_text_from_file(uploaded_file):
    try:
        if uploaded_file.type == "application/pdf":
            reader = PdfReader(io.BytesIO(uploaded_file.read()))
            return "".join(page.extract_text() or "" for page in reader.pages)
        elif "word" in uploaded_file.type:
            doc = Document(io.BytesIO(uploaded_file.read()))
            return "\n".join([p.text for p in doc.paragraphs])
        else:
            return uploaded_file.read().decode("utf-8")
    except Exception as e:
        return f"Error reading file: {e}"

def extract_text_from_pdf_bytes(pdf_bytes):
    text = ""
    try:
        with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
            for page in doc:
                text += page.get_text()
    except Exception as e:
        st.error(f"Error extracting text from PDF: {e}")
    return text

def build_single_ics(event):
    cal = Calendar()
    e = Event()
    e.name = event['title']
    e.begin = event['date']
    e.make_all_day()
    e.description = event.get('desc', '')
    cal.events.add(e)
    return str(cal)

@st.cache_resource
def load_nlp():
    try:
        return spacy.load("en_core_web_sm")
    except:
        st.error("spaCy model 'en_core_web_sm' not found. Please install it with: python -m spacy download en_core_web_sm")
        return None

# --- API Key and Model Setup ---
load_dotenv()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
BACKEND_URL = os.getenv("BACKEND_URL", "http://127.0.0.1:8000")

api_working = False
model = None

if not GEMINI_API_KEY:
    st.warning("GEMINI_API_KEY is not set in the .env file! Some features will use dummy data.")
else:
    try:
        genai.configure(api_key=GEMINI_API_KEY)
        model = genai.GenerativeModel('gemini-1.5-flash-latest')
        api_working = True
    except ImportError:
        st.error("The 'google.generativeai' library is not installed. Please run 'pip install google-generativeai'.")
    except Exception as e:
        st.error(f"API Error: Could not configure Gemini. {e}")
        st.info("Some features will use dummy data.")

# --- Session State Initialization ---
if 'original_text' not in st.session_state:
    st.session_state.original_text = ""
if 'processed_text' not in st.session_state:
    st.session_state.processed_text = ""
if "messages" not in st.session_state:
    st.session_state.messages = []
if 'current_file_name' not in st.session_state:
    st.session_state.current_file_name = None
if 'chat_mode' not in st.session_state:
    st.session_state.chat_mode = "Question & Answer"
if 'text_area' not in st.session_state:
    st.session_state.text_area = ""
if 'last_uploaded_filename' not in st.session_state:
    st.session_state.last_uploaded_filename = None
if 'analysis_result' not in st.session_state:
    st.session_state.analysis_result = None

# --- Core Functions with Error Handling ---
def handle_api_error(e):
    if isinstance(e, exceptions.ResourceExhausted):
        return "🚫 **Quota Exceeded** 🚫\n\nYou've reached the daily free limit for the API. Please try again tomorrow or upgrade to a paid plan on Google AI Studio."
    else:
        st.error(f"An unexpected API error occurred: {e}")
        return "An error occurred while communicating with the AI. Please try again."

def get_simplified(text_to_simplify):
    if not api_working or not model:
        return "This is a simplified dummy version of your text because the API is not working."
    try:
        prompt = f"Please simplify the following text while preserving its core meaning. Make it easy to understand for a general audience:\n\n---\n\n{text_to_simplify}"
        response = model.generate_content(prompt)
        return response.text
    except Exception as e:
        return handle_api_error(e)

def translate_text(text_to_translate, lang):
    if not api_working or not model:
        return f"This is a dummy translation to {lang} because the API is not working."
    try:
        prompt = f"Translate the following text accurately to {lang}:\n\n---\n\n{text_to_translate}"
        response = model.generate_content(prompt)
        return response.text
    except Exception as e:
        return handle_api_error(e)

def get_chatbot_response(query, context, mode):
    if not api_working or not model:
        return "The chatbot is currently unavailable as the API is not working."

    if mode == "Question & Answer":
        prompt = f"""You are an intelligent document assistant. Your task is to answer questions about the provided document text.

        Document Text:
        {context}

        User Question:
        {query}

        Please provide a helpful, accurate answer based on the document text. If the answer cannot be found in the document, politely state that."""
    else:
        prompt = f"""You are an expert advisor and legal analyst. Your task is to provide guidance and suggestions based on the provided document text.

        Document Text:
        {context}

        User Request:
        {query}

        Please provide professional guidance, suggestions, and recommendations based on the document content. Focus on practical advice and best practices."""
    try:
        response = model.generate_content(prompt)
        return response.text
    except Exception as e:
        return handle_api_error(e)

# --- Logo SVG (encoded directly) ---
logo_svg = """
<svg xmlns="http://www.w3.org/2000/svg" width="60" height="60" viewBox="0 0 24 24" fill="none" stroke="#00A9FF" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="feather feather-file-text">
    <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path>
    <polyline points="14 2 14 8 20 8"></polyline>
    <line x1="16" y1="13" x2="8" y2="13"></line>
    <line x1="16" y1="17" x2="8" y2="17"></line>
    <polyline points="10 9 9 9 8 9"></polyline>
</svg>
"""
logo_b64 = base64.b64encode(logo_svg.encode('utf-8')).decode('utf-8')

# --- Main App ---
st.title("AI Legal Assistant Suite")
st.markdown(f"<p style='text-align: center;'><img src='data:image/svg+xml;base64,{logo_b64}' width='60'></p>", unsafe_allow_html=True)
st.markdown("<p style='text-align: center; color: #4b5563; margin-top: -10px;'>Your comprehensive AI assistant for legal document analysis</p>", unsafe_allow_html=True)

# --- Sidebar for Options ---
with st.sidebar:
    st.sidebar.markdown(f"<img src='data:image/svg+xml;base64,{logo_b64}' style='display: block; margin-left: auto; margin-right: auto;' width='80'>", unsafe_allow_html=True)
    st.sidebar.markdown("<h1 style='text-align: center; font-size: 24px;'>Navigation</h1>", unsafe_allow_html=True)
    
    app_mode = st.sidebar.selectbox(
        "Select Application",
        ["Negotiation Copilot", "Clarity Legal Analyzer", "LexiChronos Date Extractor"],
        index=0
    )
    
    st.sidebar.markdown("---")
    
    # Backend status check
    st.sidebar.header("Backend Status")
    st.sidebar.info(f"URL: `{BACKEND_URL}`")
    if st.sidebar.button("Ping Backend"):
        try:
            r = requests.get(f"{BACKEND_URL}/", timeout=5)
            if r.status_code == 200:
                st.sidebar.success("✅ Backend is reachable.")
            else:
                st.sidebar.error(f"❌ Backend responded with error: {r.status_code}")
        except Exception:
            st.sidebar.error("❌ Backend is not reachable.")

# --- Application Modes ---
if app_mode == "Negotiation Copilot":
    st.header("Negotiation Copilot")
    
    with st.sidebar:
        st.subheader("Options")
        
        uploaded_file = st.file_uploader(
            "Upload your file",
            type=["pdf", "docx", "txt"],
            label_visibility="collapsed"
        )
        st.markdown("---")
        st.subheader("🌐 Translation")
        target_lang = st.selectbox(
            "Translate to",
            ["Hindi", "Malayalam", "Tamil", "Telugu", "Kannada", "Marathi", "Bengali", "Gujarati"],
            key="target_lang_select"
        )
        st.markdown("---")
        st.subheader("🤖 Chatbot Mode")
        st.session_state.chat_mode = st.radio(
            "Select Chat Mode",
            ["Question & Answer", "Guidance & Suggestions"],
            label_visibility="collapsed",
            key="chat_mode_radio"
        )

    # Main Logic for Negotiation Copilot
    if uploaded_file:
        if uploaded_file.name != st.session_state.current_file_name:
            with st.spinner('Reading new file...'):
                text_content = extract_text_from_file(uploaded_file)
                st.session_state.original_text = text_content
                # Reset states for the new file
                st.session_state.processed_text = ""
                st.session_state.messages = [] 
                st.session_state.current_file_name = uploaded_file.name
        
        if "Error reading" in st.session_state.original_text:
            st.error(st.session_state.original_text)
            st.session_state.original_text = ""

    if st.session_state.original_text:
        left, right = st.columns(2, gap="large")
        
        with left:
            st.subheader("Original Content")
            st.text_area("Original Text", value=st.session_state.original_text, height=500, key="original_text_area", label_visibility="collapsed")
        
        with right:
            st.subheader("Processed Content")
            
            button_col1, button_col2 = st.columns(2)
            with button_col1:
                if st.button("✨ Simplify", use_container_width=True):
                    with st.spinner("Simplifying text with AI..."):
                        st.session_state.processed_text = get_simplified(st.session_state.original_text)
            
            with button_col2:
                if st.button("🌐 Translate", use_container_width=True):
                    if st.session_state.processed_text:
                        text_to_translate = st.session_state.processed_text
                        with st.spinner(f"Translating to {target_lang} with AI..."):
                            st.session_state.processed_text = translate_text(text_to_translate, target_lang)
                    else:
                        st.toast("Please simplify the text first before translating.", icon="✨")
            
            st.text_area("Processed Text", value=st.session_state.processed_text, height=425, key="processed_text_area", label_visibility="collapsed")
            
            if st.session_state.processed_text and "Quota Exceeded" not in st.session_state.processed_text:
                st.download_button(
                    label="📥 Download Processed Text",
                    data=st.session_state.processed_text.encode('utf-8'),
                    file_name="processed_text.txt",
                    mime="text/plain",
                    use_container_width=True
                )
                
        st.markdown("---")

        # Chatbot Interface
        with st.expander("💬 Chat About This Document", expanded=True):
            # Display chat messages from history
            for i, message in enumerate(st.session_state.messages):
                with st.chat_message(message["role"]):
                    st.markdown(message["content"])
                    # Add a translate button for assistant messages
                    if message["role"] == "assistant" and "Quota Exceeded" not in message["content"]:
                        if st.button(f"Translate to {target_lang}", key=f"translate_{i}", help="Translate this response"):
                            with st.spinner("Translating..."):
                                translated_content = translate_text(message['content'], target_lang)
                                st.session_state.messages[i]['content'] = translated_content
                                st.rerun()

            # Accept user input
            if prompt := st.chat_input("Ask a question about your document..."):
                st.session_state.messages.append({"role": "user", "content": prompt})
                with st.chat_message("user"):
                    st.markdown(prompt)

                # Get and display assistant response
                with st.chat_message("assistant"):
                    with st.spinner("Thinking..."):
                        response = get_chatbot_response(prompt, st.session_state.original_text, st.session_state.chat_mode)
                        st.markdown(response)
                
                st.session_state.messages.append({"role": "assistant", "content": response})

    else:
        st.info("Please upload a file from the sidebar to get started.")

elif app_mode == "Clarity Legal Analyzer":
    st.header("Clarity ⚖️")
    st.markdown("### AI-Powered Legal Document Risk Analysis")

    tab1, tab2, tab3 = st.tabs(["📄 Analyze Document", "✅ Simplify Clause", "💬 Chat"])

    # Tab 1: Document Analysis
    with tab1:
        st.header("Analyze a Document for Risks")
        uploaded_file = st.file_uploader("Upload a TXT, PDF, or DOCX file", type=["txt", "pdf", "docx"])

        if uploaded_file:
            extracted_text = extract_text_from_file(uploaded_file)
            if extracted_text:
                st.text_area(
                    "Document Preview (first 1000 characters):",
                    value=(extracted_text[:1000] + "..." if len(extracted_text) > 1000 else extracted_text),
                    height=150,
                    disabled=True
                )
                if st.button("Analyze Document", use_container_width=True, type="primary"):
                    with st.spinner("Analyzing document with Gemini... This may take a moment."):
                        try:
                            resp = requests.post(f"{BACKEND_URL}/analyze/", json={"text": extracted_text}, timeout=180)
                            if resp.status_code == 200:
                                st.session_state.analysis_result = resp.json()
                            else:
                                st.error(f"Backend Error: {resp.status_code} - {resp.text}")
                                st.session_state.analysis_result = None
                        except requests.exceptions.RequestException as e:
                            st.error(f"Connection Error: Could not connect to the backend. Is it running? Details: {e}")
                            st.session_state.analysis_result = None

        if 'analysis_result' in st.session_state and st.session_state.analysis_result:
            result = st.session_state.analysis_result
            st.markdown("---")
            st.header("Risk Dashboard")

            avg_risk = result.get('overall_document_risk_score', 0.0)
            clauses = result.get('clauses', [])
            high_risk_count = sum(1 for c in clauses if c.get('risk_level') in ["High", "Critical"])

            col1, col2, col3 = st.columns(3)
            col1.metric("Overall Risk Score", f"{avg_risk:.1f} / 100")
            col2.metric("High-Risk Clauses", f"{high_risk_count}")
            col3.metric("Total Clauses Analyzed", f"{len(clauses)}")

            st.markdown("---")
            st.header("Clause-by-Clause Breakdown")
            for clause in clauses:
                color = {"Low": "green", "Medium": "orange", "High": "red", "Critical": "red"}.get(clause.get('risk_level'), "gray")
                st.markdown(f"**<p style='color:{color};'>{clause.get('category', 'General')} — Risk: {clause.get('risk_score', 'N/A')} ({clause.get('risk_level', 'Unknown')})</p>**", unsafe_allow_html=True)
                st.info(f"**Explanation:** {clause.get('explanation', 'N/A')}")
                if clause.get('suggested_revision'):
                    st.warning(f"**Suggested Revision:** {clause['suggested_revision']}")
                with st.expander("Show Original Clause Text"):
                    st.text(clause.get("clause_text", ""))

    # Tab 2: Simplify Clause
    with tab2:
        st.header("Simplify a Single Legal Clause")
        clause_text = st.text_area("Enter a clause to simplify:", height=150, key="simplify_input")
        if st.button("Simplify Clause", use_container_width=True):
            if clause_text.strip():
                with st.spinner("Simplifying with Gemini..."):
                    try:
                        resp = requests.post(f"{BACKEND_URL}/simplify/", json={"clause_text": clause_text}, timeout=30)
                        if resp.status_code == 200:
                            simplified = resp.json().get("simplified_text", "")
                            st.subheader("Simplified Version")
                            st.success(simplified)
                        else:
                            st.error(f"Backend Error: {resp.status_code} - {resp.text}")
                    except requests.exceptions.RequestException as e:
                        st.error(f"Connection Error: {e}")
            else:
                st.warning("Please enter some text to simplify.")

    # Tab 3: Chat
    with tab3:
        st.header("Chat with a Legal Assistant")
        message = st.text_input("Ask a general legal question:", placeholder="e.g., What does 'indemnify' mean?", key="chat_input")
        if st.button("Send", use_container_width=True):
            if message:
                with st.spinner("Thinking..."):
                    try:
                        resp = requests.post(f"{BACKEND_URL}/api/chat", json={"message": message}, timeout=20)
                        if resp.status_code == 200:
                            st.success(resp.json().get("response", "No response found."))
                        else:
                            st.error(f"Backend Error: {resp.status_code} - {resp.text}")
                    except requests.exceptions.RequestException as e:
                        st.error(f"Connection Error: {e}")
            else:
                st.warning("Please enter a question.")

elif app_mode == "LexiChronos Date Extractor":
    st.header("LexiChronos AI Assistant")
    st.markdown("Your intelligent partner for extracting key dates and deadlines from legal documents.")
    
    nlp = load_nlp()
    if nlp is None:
        st.error("Please install the required spaCy model to use this feature.")
        st.stop()
    
    # Sidebar content for LexiChronos
    with st.sidebar:
        st.markdown("""
            <div style="text-align: center;">
                <h3>📅 Direct Calendar Integration</h3>
            </div>
        """, unsafe_allow_html=True)
        if st.button("🔗 Connect to Google Calendar"):
            webbrowser.open_new_tab("http://127.0.0.1:8008/login")
        
        query_params = st.query_params
        if 'status' in query_params:
            if query_params['status'] == 'connected':
                st.success("✅ Successfully connected!")
            elif query_params['status'] == 'failed':
                st.error("❌ Connection failed.")

    # Main content for LexiChronos
    with st.container():
        st.markdown("<h4>Step 1: Provide Document Text</h4>", unsafe_allow_html=True)
        col1, col2 = st.columns([2, 1])
        with col1:
            text_area = st.text_area("Paste contract text here", height=250, value=st.session_state.text_area, key="text_input", label_visibility="collapsed")
        with col2:
            uploaded_file = st.file_uploader("Upload .txt or .pdf", type=['txt', 'pdf'], label_visibility="collapsed")
            if st.button("Load Sample"):
                st.session_state.text_area = """
    SETTLEMENT AND RELEASE AGREEMENT
    This Settlement and Release Agreement is made as of September 20, 2025 (the “Effective Date”), by Innovate Solutions LLC and NextGen Innovations Inc.
    The payment is due no later than November 1, 2025.
    """
                st.session_state.last_uploaded_filename = None
                st.rerun()

    if uploaded_file is not None and uploaded_file.name != st.session_state.last_uploaded_filename:
        file_bytes = uploaded_file.read()
        if uploaded_file.type == "application/pdf" or uploaded_file.name.lower().endswith(".pdf"):
            file_text = extract_text_from_pdf_bytes(file_bytes)
        else:
            try:
                file_text = file_bytes.decode('utf-8')
            except UnicodeDecodeError:
                file_text = file_bytes.decode('latin-1')
        st.session_state.text_area = file_text
        st.session_state.last_uploaded_filename = uploaded_file.name
        st.rerun()

    current_text = st.session_state.text_area
    if not current_text or not current_text.strip():
        st.info("Provide a document to begin analysis.")
        st.stop()

    with st.spinner("🤖 AI is analyzing your document..."):
        def extract_dates_and_relatives(text):
            events = []
            doc = nlp(text)
            seen_spans = set()
            for ent in doc.ents:
                if ent.label_ == "DATE":
                    clean_span = " ".join(ent.text.strip().split())
                    if clean_span.lower() in seen_spans: continue
                    seen_spans.add(clean_span.lower())
                    parsed = dateparser.parse(clean_span)
                    context = text[max(0, ent.start_char-70): ent.end_char+70].strip().replace("\n", " ")
                    if parsed:
                        events.append({"raw": clean_span, "type": "absolute", "parsed": parsed, "context": context})
                    else:
                        events.append({"raw": clean_span, "type": "unresolved", "parsed": None, "context": context})
            return events
        events = extract_dates_and_relatives(current_text)

    st.markdown("<h4>Step 2: Review & Add to Calendar</h4>", unsafe_allow_html=True)
    if events:
        st.success(f"✅ Found {len(events)} potential events.")
    else:
        st.warning("⚠️ No date-like phrases were detected.")
        st.stop()

    for i, e in enumerate(events):
        with st.expander(f"Event Found: **{e['raw']}**", expanded=(i < 3)):
            st.caption(f"Context: ...{e.get('context','')}...")
            title = st.text_input("Event Title", value=e['raw'], key=f"title_{i}")
            user_date = None
            if e['type'] == 'absolute' and e['parsed']:
                try:
                    parsed_dt = e['parsed']
                    parsed_date = parsed_dt.date() if isinstance(parsed_dt, datetime) else parsed_dt
                    user_date = st.date_input("Event Date", value=parsed_date, key=f"date_{i}")
                except Exception:
                    user_date = st.date_input("Event Date", value=None, key=f"date_{i}")
            else:
                st.info("This is a relative date. Please set the date manually.")
                user_date = st.date_input("Set a date:", value=None, key=f"date_{i}_{e['raw']}")
            
            if user_date:
                col1, col2 = st.columns(2)
                with col1:
                    st.download_button(
                        label="Download .ics File",
                        data=build_single_ics({"title": title, "date": user_date, "desc": e.get('context', '')}),
                        file_name=f"{title.replace(' ', '_')}.ics",
                        mime="text/calendar",
                        key=f"btn_{i}"
                    )
                with col2:
                    if st.button("Add to Google Calendar", key=f"google_{i}"):
                        with st.spinner("Adding to calendar..."):
                            payload = {
                                "title": title,
                                "date": user_date.strftime("%Y-%m-%d"),
                                "description": e.get('context', '')
                            }
                            try:
                                response = requests.post("http://127.0.0.1:8008/create-event", json=payload)
                                if response.status_code == 200 and "error" not in response.json():
                                    st.success("Event added!")
                                else:
                                    st.error(f"Failed: {response.json().get('error', 'Unknown error')}")
                            except requests.exceptions.ConnectionError:
                                st.error("Connection Error: Is the backend running?")