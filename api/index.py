"""
api/index.py

Vercel serverless entrypoint. This is the same FastAPI app described in
backend/main.py (kept there for local dev / non-Vercel deployment), just
placed where Vercel's Python runtime expects it: any file under /api that
exports a variable named `app` becomes a serverless function.

vercel.json rewrites every /api/* request to this function; FastAPI's own
routes below (/api/health, /api/analyze) then take over from there, so
the request path a browser sees is identical locally and on Vercel.
"""

import logging
import os
import sys

# Make sure this file's own directory (api/) is on the import path, so
# `analysis` and `schemas` resolve regardless of the working directory
# Vercel's Python runtime invokes this function from.
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from analysis.scorer import analyze
from analysis.segmenter import SegmentationError, segment_essay
from schemas import AnalyzeRequest, AnalyzeResponse, ErrorResponse

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ai_essay_detector")

app = FastAPI(
    title="AI Detector for College Admissions Essays",
    description=(
        "Heuristic essay-review API. Flags sentences and paragraphs with "
        "stylistic patterns associated with LLM-generated text, and reports "
        "WHY each span was flagged instead of a single opaque score."
    ),
    version="0.1.0",
)

# Same-origin on Vercel (frontend and API share a domain), so this is
# mostly a safety net for local development against a different port.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health_check():
    return {"status": "ok"}


@app.post("/api/analyze", response_model=AnalyzeResponse, responses={400: {"model": ErrorResponse}})
def analyze_essay(payload: AnalyzeRequest):
    try:
        paragraphs = segment_essay(payload.text)
        result = analyze(paragraphs)
        return result
    except SegmentationError as exc:
        logger.info("Segmentation failed: %s", exc)
        return JSONResponse(
            status_code=400,
            content={"error": "segmentation_failed", "detail": str(exc)},
        )
    except Exception:
        logger.exception("Unexpected error during analysis")
        return JSONResponse(
            status_code=500,
            content={
                "error": "internal_error",
                "detail": "Something went wrong while analyzing this essay. Please try again.",
            },
        )


@app.exception_handler(ValidationError)
def validation_exception_handler(request: Request, exc: ValidationError):
    return JSONResponse(
        status_code=400,
        content={"error": "validation_error", "detail": str(exc)},
    )
