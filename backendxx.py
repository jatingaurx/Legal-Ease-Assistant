import os
import json
import asyncio
import logging
import re
import uvicorn
import spacy
import dateparser
from io import BytesIO
from datetime import datetime
from typing import List, Optional

from fastapi import FastAPI, HTTPException, Request, UploadFile, File, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session
from sqlalchemy import create_engine, Column, Integer, LargeBinary
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from cryptography.fernet import Fernet

import google.generativeai as genai
from PyPDF2 import PdfReader
from docx import Document
from ics import Calendar, Event

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("legal-analyzer")

# Database setup
SQLALCHEMY_DATABASE_URL = "sqlite:///./legal_analyzer.db"
engine = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# Database Models
class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    google_credentials_encrypted = Column(LargeBinary)

Base.metadata.create_all(bind=engine)

# Pydantic Models
class ClauseAnalysis(BaseModel):
    clause_text: str
    category: str
    analysis: str
    risk_score: float
    suggestion: str

class AnalysisResponse(BaseModel):
    overall_document_risk_score: float
    clauses: List[ClauseAnalysis]

class SimplifyRequest(BaseModel):
    clause_text: str

class SimplifyResponse(BaseModel):
    simplified_text: str
    explanation: str

class ChatRequest(BaseModel):
    message: str

class ChatResponse(BaseModel):
    response: str

class CalendarEvent(BaseModel):
    title: str
    date: str  # Expecting "YYYY-MM-DD" format
    description: str

# Load API key
api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    try:
        with open("config.json", "r") as f:
            cfg = json.load(f)
            api_key = cfg.get("GEMINI_API_KEY") or cfg.get("OPENAI_API_KEY")
    except FileNotFoundError:
        api_key = None

if not api_key:
    logger.error("GEMINI_API_KEY not provided. Set GEMINI_API_KEY env var or provide config.json.")
else:
    genai.configure(api_key=api_key)

# Configure Gemini model
MODEL_NAME = os.getenv("GEMINI_MODEL", "gemini-1.5-flash-latest")
model = genai.GenerativeModel(MODEL_NAME)
logger.info(f"Gemini client initialized with model: {MODEL_NAME}")

# Concurrency control
CONCURRENCY = int(os.getenv("GEMINI_CONCURRENCY", "6"))
sem = asyncio.Semaphore(CONCURRENCY)

# Security: Encryption Key for Database
KEY_FILE = "secret.key"
if not os.path.exists(KEY_FILE):
    key = Fernet.generate_key()
    with open(KEY_FILE, "wb") as key_file:
        key_file.write(key)

with open(KEY_FILE, "rb") as key_file:
    ENCRYPTION_KEY = key_file.read()

fernet = Fernet(ENCRYPTION_KEY)

# OAuth Configuration
CLIENT_SECRETS_FILE = "client_secret.json"
SCOPES = ['https://www.googleapis.com/auth/calendar.events']
REDIRECT_URI = "http://127.0.0.1:8000/oauth2callback"

# Load spaCy model
try:
    nlp = spacy.load("en_core_web_sm")
except OSError:
    logger.warning("spaCy model 'en_core_web_sm' not found. Please install it with: python -m spacy download en_core_web_sm")
    nlp = None

# FastAPI App
app = FastAPI(
    title="Legal Analyzer API",
    description="A comprehensive API for legal document analysis and calendar integration"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Database Dependency
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# Utility Functions
def extract_text_from_file(uploaded_file: UploadFile) -> str:
    if uploaded_file is None:
        return ""
    
    name = uploaded_file.filename.lower()
    content = uploaded_file.file.read()
    
    if name.endswith(".pdf"):
        pdf_stream = BytesIO(content)
        reader = PdfReader(pdf_stream)
        return "\n\n".join([p.extract_text() for p in reader.pages if p.extract_text()])
    elif name.endswith(".docx"):
        doc_stream = BytesIO(content)
        doc = Document(doc_stream)
        return "\n\n".join([p.text for p in doc.paragraphs if p.text.strip()])
    else:
        try:
            return content.decode("utf-8")
        except:
            return str(content)

def segment_clauses(text: str) -> List[str]:
    # Improved segmentation: split by double newlines or numbered sections
    # Handle common legal formatting like "1. ", "Section X", etc.
    # For now, enhance with regex for better clause detection
    clauses = re.split(r'(?=\n\s*[A-Z]\.|\n\s*\d+\.|\n\s*Section\s+\w+)', text)
    clauses = [c.strip() for c in clauses if c.strip() and len(c.strip()) > 50]  # Filter short fragments
    if not clauses:
        clauses = [p.strip() for p in text.split('\n\n') if p.strip()]
    return clauses

def classify_clause(clause: str) -> str:
    # Enhanced classification with more keywords and patterns
    clause_lower = clause.lower()
    keywords = {
        "Termination": ['termination', 'cancel', 'end', 'expire', 'renewal'],
        "Payment": ['payment', 'fee', 'price', 'invoice', 'compensation', 'royalty'],
        "Liability": ['liability', 'indemnify', 'damage', 'warranty', 'guarantee'],
        "Confidentiality": ['confidential', 'secret', 'proprietary', 'nda', 'disclosure'],
        "Governing Law": ['governing law', 'jurisdiction', 'dispute', 'arbitration'],
        "Intellectual Property": ['ip', 'intellectual property', 'copyright', 'patent', 'trademark'],
        "Force Majeure": ['force majeure', 'act of god', 'unforeseeable'],
        "General": []  # Default
    }
    for category, words in keywords.items():
        if any(word in clause_lower for word in words):
            return category
    return "General"

async def get_llm_analysis(clause: str, category: str, model, semaphore) -> dict:
    async with semaphore:
        try:
            prompt = f"""
            Analyze this legal clause from the category '{category}' for risks in an AI-Powered Legal Document Risk Analysis tool.
            Focus on potential legal risks, ambiguities, unfair terms, compliance issues, and enforceability.
            
            Provide:
            1. A brief, structured analysis (2-4 sentences).
            2. A risk score between 0 (no risk) and 10 (high risk), as a number.
            3. A practical suggestion for mitigation or improvement.
            
            Clause: {clause}
            
            Respond strictly in valid JSON format: {{"analysis": "your analysis", "risk_score": 5.0, "suggestion": "your suggestion"}}
            Do not include markdown or extra text.
            """
            
            response = await asyncio.to_thread(
                model.generate_content,
                prompt
            )
            
            # More robust JSON parsing
            response_text = response.text.strip()
            # Extract JSON from potential code blocks or plain text
            json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
            if json_match:
                response_text = json_match.group(0)
            try:
                result = json.loads(response_text)
            except json.JSONDecodeError:
                # Fallback: try to parse with minor fixes or default
                logger.warning("Failed to parse LLM response as JSON, using fallback.")
                return {
                    "analysis": "Analysis could not be generated due to parsing error.",
                    "risk_score": 5.0,
                    "suggestion": "Review the clause for potential risks manually."
                }
            
            # Validate and sanitize
            analysis = result.get('analysis', 'No analysis provided.')
            suggestion = result.get('suggestion', 'No suggestion provided.')
            risk_score = float(result.get('risk_score', 5.0))
            risk_score = max(0.0, min(10.0, risk_score))
            
            return {
                "analysis": analysis,
                "risk_score": risk_score,
                "suggestion": suggestion
            }
        except Exception as e:
            logger.error(f"Error in LLM analysis: {e}")
            return {
                "analysis": f"Error analyzing clause: {str(e)}",
                "risk_score": 5.0,
                "suggestion": "Please review this clause manually."
            }

async def get_simplification(clause: str, model, semaphore) -> dict:
    async with semaphore:
        try:
            prompt = f"""
            Simplify this legal clause for non-lawyers while preserving meaning:
            {clause}
            
            Provide the simplified version and a brief explanation of key changes.
            
            Respond in valid JSON: {{"simplified_text": "simplified version", "explanation": "explanation of changes"}}
            """
            
            response = await asyncio.to_thread(
                model.generate_content,
                prompt
            )
            
            response_text = response.text.strip()
            json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
            if json_match:
                response_text = json_match.group(0)
            return json.loads(response_text)
        except Exception as e:
            logger.error(f"Error in simplification: {e}")
            return {
                "simplified_text": f"Error simplifying clause: {str(e)}",
                "explanation": "Please try again or review manually."
            }

async def get_chat_response(message: str, model, semaphore) -> str:
    async with semaphore:
        try:
            prompt = f"""
            You are a legal assistant for Clarity Legal Analyzer. Provide helpful, accurate information about legal matters, risks, and document analysis.
            
            User: {message}
            
            Respond clearly and professionally.
            """
            
            response = await asyncio.to_thread(
                model.generate_content,
                prompt
            )
            
            return response.text
        except Exception as e:
            logger.error(f"Error in chat response: {e}")
            return f"Sorry, I encountered an error: {str(e)}"

def extract_dates(text: str):
    """Extract date entities from text using spaCy + dateparser"""
    if nlp is None:
        return []
        
    doc = nlp(text)
    dates = []

    for ent in doc.ents:
        if ent.label_ == "DATE":
            parsed_date = dateparser.parse(ent.text)
            if parsed_date:
                dates.append((ent.text, parsed_date))

    return dates

def create_calendar(dates, filename="legal_deadlines.ics"):
    """Create an .ics calendar file with extracted dates"""
    calendar = Calendar()

    for original_text, date in dates:
        event = Event()
        event.name = f"Legal Deadline: {original_text}"
        event.begin = date
        event.description = f"Extracted deadline from legal text: {original_text}"
        # For all-day events, set end to next day
        event.end = date + timedelta(days=1)
        calendar.events.add(event)

    # Save the calendar file
    with open(filename, "w") as f:
        f.writelines(calendar)

    return filename

# API Routes
@app.get("/")
def root():
    return {"message": "Legal Analyzer API is running"}

@app.post("/analyze", response_model=AnalysisResponse)
async def analyze_document(file: UploadFile = File(...)):
    try:
        text = extract_text_from_file(file)
        if not text.strip():
            raise HTTPException(status_code=400, detail="No text extracted from the uploaded file.")
        
        clauses = segment_clauses(text)
        if not clauses:
            raise HTTPException(status_code=400, detail="No clauses could be segmented from the document.")
        
        # Fixed: Use clause for analysis and classification
        tasks = [get_llm_analysis(clause, classify_clause(clause), model, sem) for clause in clauses]
        llm_results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Handle any exceptions in results
        analysis_results = []
        valid_scores = []
        for clause, result in zip(clauses, llm_results):
            if isinstance(result, Exception):
                analysis_results.append(
                    ClauseAnalysis(
                        clause_text=clause,
                        category=classify_clause(clause),
                        analysis=f"Error: {str(result)}",
                        risk_score=5.0,
                        suggestion="Manual review recommended."
                    )
                )
            else:
                analysis_results.append(
                    ClauseAnalysis(
                        clause_text=clause,
                        category=result.get('category', classify_clause(clause)),  # Fallback
                        analysis=result.get('analysis', 'No analysis.'),
                        risk_score=result.get('risk_score', 5.0),
                        suggestion=result.get('suggestion', 'No suggestion.')
                    )
                )
                if isinstance(result.get('risk_score'), (int, float)) and 0 <= result.get('risk_score') <= 10:
                    valid_scores.append(result.get('risk_score'))

        overall_score = (sum(valid_scores) / len(valid_scores)) if valid_scores else 5.0

        return AnalysisResponse(
            overall_document_risk_score=round(overall_score, 2),
            clauses=analysis_results
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error in /analyze")
        raise HTTPException(status_code=500, detail=f"Internal server error: {e}")

@app.post("/simplify", response_model=SimplifyResponse)
async def simplify_clause(request: SimplifyRequest):
    try:
        result = await get_simplification(request.clause_text, model, sem)
        return SimplifyResponse(**result)
    except Exception as e:
        logger.exception("Error in /simplify")
        raise HTTPException(status_code=500, detail=f"Internal server error: {e}")

@app.post("/chat", response_model=ChatResponse)
async def chat_endpoint(req: ChatRequest):
    """
    Lightweight chat endpoint. Uses Gemini to respond to a user message.
    """
    try:
        resp_text = await get_chat_response(req.message, model, sem)
        return ChatResponse(response=resp_text)
    except Exception as e:
        logger.exception("Error in /chat")
        raise HTTPException(status_code=500, detail=f"Internal server error: {e}")

@app.post("/extract-dates")
async def extract_dates_from_text(file: UploadFile = File(...)):
    """
    Extract dates from legal text and create a calendar file.
    """
    try:
        text = extract_text_from_file(file)
        dates = extract_dates(text)
        
        if not dates:
            return {"message": "No dates found in the document"}
            
        filename = create_calendar(dates)
        return {
            "message": "Calendar file created successfully",
            "dates_found": len(dates),
            "calendar_file": filename
        }
    except Exception as e:
        logger.exception("Error in /extract-dates")
        raise HTTPException(status_code=500, detail=f"Internal server error: {e}")

@app.get("/login")
def login():
    """Starts the Google OAuth 2.0 flow by redirecting the user to Google."""
    try:
        from google_auth_oauthlib.flow import Flow
        
        flow = Flow.from_client_secrets_file(
            CLIENT_SECRETS_FILE, scopes=SCOPES, redirect_uri=REDIRECT_URI
        )
        authorization_url, state = flow.authorization_url(
            access_type='offline',
            include_granted_scopes='true'
        )
        # Redirect the user's browser to this Google URL
        return RedirectResponse(authorization_url)
    except Exception as e:
        logger.exception("Error in /login")
        raise HTTPException(status_code=500, detail=f"OAuth configuration error: {e}")

@app.get("/oauth2callback")
def oauth2callback(request: Request, db: Session = Depends(get_db)):
    """Handles the callback from Google after the user has authorized the app."""
    try:
        from google_auth_oauthlib.flow import Flow
        from google.oauth2.credentials import Credentials
        
        state = request.query_params.get('state')
        flow = Flow.from_client_secrets_file(
            CLIENT_SECRETS_FILE, scopes=SCOPES, state=state, redirect_uri=REDIRECT_URI
        )
        # This line exchanges the authorization code for a credentials object
        flow.fetch_token(authorization_response=str(request.url))

        credentials = flow.credentials
        creds_json = credentials.to_json()

        # Encrypt the credentials before storing them
        encrypted_creds = fernet.encrypt(creds_json.encode())

        # For this simple app, we'll always use a single user with ID=1
        user = db.query(User).filter(User.id == 1).first()
        if not user:
            user = User(id=1)
            db.add(user)

        user.google_credentials_encrypted = encrypted_creds
        db.commit()

        # Redirect the user back to the frontend with a success message
        return RedirectResponse("http://localhost:8501?status=connected")
    except Exception as e:
        logger.exception("Error in /oauth2callback")
        raise HTTPException(status_code=500, detail=f"OAuth callback error: {e}")

@app.post("/create-event")
def create_event(event_data: CalendarEvent, db: Session = Depends(get_db)):
    """Creates a calendar event using the stored credentials."""
    try:
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build
        
        # Retrieve the user's credentials from the database
        user = db.query(User).filter(User.id == 1).first()
        if not user or not user.google_credentials_encrypted:
            return {"error": "User not authenticated. Please connect your Google account first."}

        # Decrypt the credentials - Fixed: Use json.loads instead of eval
        decrypted_creds_json = fernet.decrypt(user.google_credentials_encrypted).decode()
        credentials_dict = json.loads(decrypted_creds_json)
        credentials = Credentials.from_authorized_user_info(credentials_dict)

        # Build the Google Calendar service
        service = build('calendar', 'v3', credentials=credentials)
        event = {
            'summary': event_data.title,
            'description': event_data.description,
            'start': {'date': event_data.date},
            'end': {'date': event_data.date},  # For all-day, end same day; adjust if needed
        }
        # Insert the event into the user's primary calendar
        created_event = service.events().insert(calendarId='primary', body=event).execute()
        return {"status": "Event created successfully!", "eventId": created_event.get('id')}
    except Exception as e:
        logger.exception("Error in /create-event")
        return {"error": f"Failed to create event: {str(e)}"}

if __name__ == "__main__":
    from datetime import timedelta  # Added for create_calendar
    uvicorn.run(app, host="127.0.0.1", port=8000)