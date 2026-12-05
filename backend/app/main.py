from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from security import db as marta_db
from security.config import get_allowed_origins, get_settings
from security.routes import router as marta_router
from . import contact_store, db
from .api_router import l1, l2, public, staff, stats, ussd

@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
    marta_db.init_db()
    db.init_db()
    contact_store.validate_key()
    yield

app = FastAPI(title="Mishig API", lifespan=lifespan)
app.add_middleware(CORSMiddleware,
                   allow_origins=get_allowed_origins(),
                   allow_methods=["GET", "POST", "DELETE"],
                   allow_headers=["Authorization", "Content-Type"])

@app.middleware("http")
async def no_store(request: Request, call_next):
    r = await call_next(request)
    r.headers["Cache-Control"] = "no-store"   # nothing cached on shared/monitored phones
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["X-Frame-Options"] = "DENY"
    r.headers["Referrer-Policy"] = "no-referrer"
    return r

for r in (l1.router, l2.router, public.router, staff.router, stats.router, ussd.router):
    app.include_router(r)
app.include_router(marta_router)

@app.get("/health")
def health():
    return {"ok": True}
