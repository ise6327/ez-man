"""FastAPI app. `handler` is the AWS Lambda entry point (Mangum adapts API Gateway events)."""

import logging

from fastapi import FastAPI
from mangum import Mangum

from app.api.ask import router as ask_router
from app.api.health import router as health_router

logging.basicConfig(level=logging.INFO)

app = FastAPI(title="EZ Man", version="0.1.0")
app.include_router(health_router)
app.include_router(ask_router)

handler = Mangum(app)
