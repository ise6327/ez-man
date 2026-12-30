"""FastAPI app. `handler` is the AWS Lambda entry point (Mangum adapts API Gateway events)."""

import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from google.genai import errors
from mangum import Mangum

from app.api.ask import router as ask_router
from app.api.health import router as health_router

logging.basicConfig(level=logging.INFO)

app = FastAPI(title="EZ Man", version="0.1.0")
app.include_router(health_router)
app.include_router(ask_router)


@app.exception_handler(errors.APIError)
def gemini_unavailable(request: Request, exc: errors.APIError) -> JSONResponse:
    """Tell the user to try again, and keep Google's error details in our log only."""
    logging.getLogger("ezman").error("Gemini error %s: %s", exc.code, exc.message)
    return JSONResponse(
        status_code=503,
        content={"detail": "The AI service is busy or unavailable. Please try again shortly."},
    )


handler = Mangum(app)
