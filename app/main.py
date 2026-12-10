"""FastAPI app. `handler` is the AWS Lambda entry point (Mangum adapts API Gateway events)."""

from fastapi import FastAPI
from mangum import Mangum

from app.api.health import router as health_router

app = FastAPI(title="EZ Man", version="0.1.0")
app.include_router(health_router)

handler = Mangum(app)
