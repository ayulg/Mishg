from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from .config import get_allowed_origins, get_settings
from .db import init_db
from .routes import router


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()  # fails fast if keys are missing or invalid
    Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
    init_db()
    yield


app = FastAPI(title="Mishig secure core (prototype)", lifespan=lifespan)

# Explicit origins only (never "*"). We use bearer tokens, not cookies.
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_allowed_origins(),
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    # Nothing sensitive should linger in the browser cache or history.
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


app.include_router(router)


@app.get("/health")
def health():
    return {"status": "ok", "demo_data": "synthetic only"}
