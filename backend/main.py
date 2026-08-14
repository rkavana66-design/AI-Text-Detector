"""
main.py

FastAPI application entrypoint. Routes are intentionally thin: request
validation lives in schemas.py, segmentation lives in analysis/segmenter.py,
and scoring lives in analysis/scorer.py. main.py just wires them together
and translates failures into clean HTTP responses.

Run locally with:
    uvicorn main:app --reload --port 8000
"""

import logging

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

# Wide-open CORS for local prototype use. Tighten this to specific
# origins before deploying anywhere beyond localhost.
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
        # Anything unexpected: log full detail server-side, return a
        # generic message to the client (never leak internals).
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
