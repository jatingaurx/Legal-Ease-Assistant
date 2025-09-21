# main.py
import os
import json
import asyncio
import logging

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

import google.generativeai as genai

from analyzer.schemas import (
    DocumentRequest, AnalysisResponse, ClauseAnalysis,
    SimplifyRequest, SimplifyResponse, ChatRequest, ChatResponse
)
from analyzer.analysis import (
    segment_clauses, classify_clause, get_llm_analysis, get_simplification, get_chat_response
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("legal-analyzer")

app = FastAPI(
    title="Gemini-Powered Legal Analyzer API",
    description="A professional API for analyzing legal text for risks using a single Gemini key."
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # adjust for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Load API key (prefer env var)
api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    # backward-compatible fallback (local only)
    try:
        with open("config.json", "r") as f:
            cfg = json.load(f)
            api_key = cfg.get("GEMINI_API_KEY") or cfg.get("OPENAI_API_KEY")
    except FileNotFoundError:
        api_key = None

if not api_key:
    logger.error("GEMINI_API_KEY not provided. Set GEMINI_API_KEY env var or provide config.json.")
    raise RuntimeError("GEMINI_API_KEY not provided. Set GEMINI_API_KEY env var or provide config.json.")

# Configure Gemini SDK
genai.configure(api_key=api_key)
MODEL_NAME = os.getenv("GEMINI_MODEL", "gemini-1.5-flash-latest")
model = genai.GenerativeModel(MODEL_NAME)
logger.info(f"✅ Gemini client initialized with model: {MODEL_NAME}")

# Concurrency control
CONCURRENCY = int(os.getenv("GEMINI_CONCURRENCY", "6"))
sem = asyncio.Semaphore(CONCURRENCY)

@app.get("/")
def root():
    return {"message": "Legal Analyzer running"}

@app.post("/analyze/", response_model=AnalysisResponse)
async def analyze_document(request: DocumentRequest):
    try:
        clauses_text = segment_clauses(request.text)
        tasks = [get_llm_analysis(text, classify_clause(text), model, sem) for text in clauses_text]
        llm_results = await asyncio.gather(*tasks)
        analysis_results = [
            ClauseAnalysis(clause_text=text, category=classify_clause(text), **result)
            for text, result in zip(clauses_text, llm_results)
        ]

        valid_scores = [res.risk_score for res in analysis_results if res.risk_score is not None and res.risk_score >= 0]
        overall_score = (sum(valid_scores) / len(valid_scores)) if valid_scores else 0.0

        return AnalysisResponse(
            overall_document_risk_score=round(overall_score, 2),
            clauses=analysis_results
        )
    except Exception as e:
        logger.exception("Error in /analyze/")
        raise HTTPException(status_code=500, detail=f"Internal server error: {e}")

@app.post("/simplify/", response_model=SimplifyResponse)
async def simplify_clause(request: SimplifyRequest):
    try:
        result = await get_simplification(request.clause_text, model, sem)
        return SimplifyResponse(**result)
    except Exception as e:
        logger.exception("Error in /simplify/")
        raise HTTPException(status_code=500, detail=f"Internal server error: {e}")

@app.post("/api/chat", response_model=ChatResponse)
async def chat_endpoint(req: ChatRequest):
    """
    Lightweight chat endpoint (optional). Uses Gemini to respond to a user message.
    """
    try:
        resp_text = await get_chat_response(req.message, model, sem)
        return ChatResponse(response=resp_text)
    except Exception as e:
        logger.exception("Error in /api/chat")
        raise HTTPException(status_code=500, detail=f"Internal server error: {e}")
