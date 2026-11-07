from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import auth, dashboard, health, incidents, reference, users
from app.core.config import get_settings

settings = get_settings()

app = FastAPI(
    title="EFM-FIR API",
    description="Enterprise Fraud Incident Registry. Confidential - Internal Use Only.",
    version="0.1.0",
    docs_url="/docs" if settings.app_env != "production" else None,
    redoc_url=None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)

for r in (health.router, auth.router, users.router, incidents.router, dashboard.router, reference.router):
    app.include_router(r, prefix="/api")
