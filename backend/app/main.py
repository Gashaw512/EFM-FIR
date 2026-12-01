import logging
import ipaddress
import re
import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import audit, auth, coordination, dashboard, entities, health, incidents, indicators, intelligence, intelligence_demo, notifications, organization, reference, reports, system_health, users, victims
from app.core.config import get_settings, validate_demo_database_scope, validate_sensitive_data_keys
from app.services.field_crypto import SensitiveDataProtectionError
from app.services.notification_worker import run_notification_worker

settings = get_settings()
validate_sensitive_data_keys(settings)
validate_demo_database_scope(settings)
security_logger = logging.getLogger("efm.security")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    stop = asyncio.Event()
    worker = asyncio.create_task(run_notification_worker(stop), name="efm-notification-worker")
    try:
        yield
    finally:
        stop.set()
        try:
            # Worker handles one message at a time; allow the configured SMTP
            # timeout plus bounded DB work to finish before cancelling shutdown.
            await asyncio.wait_for(worker, timeout=65)
        except TimeoutError:
            worker.cancel()
            try:
                await worker
            except asyncio.CancelledError:
                pass

app = FastAPI(
    title="EFM-FIR API",
    description="Enterprise Fraud Incident Registry. Confidential - Internal Use Only.",
    version="0.1.0",
    lifespan=lifespan,
    docs_url="/docs" if settings.app_env != "production" else None,
    redoc_url=None,
)


@app.exception_handler(SensitiveDataProtectionError)
async def sensitive_data_protection_error(_request, exc: SensitiveDataProtectionError):
    # The exception message names only the unavailable control (for example,
    # the HMAC or encryption key) and never contains key material or request data.
    security_logger.error("Sensitive data protection unavailable: %s", exc)
    return JSONResponse(status_code=503, content={"detail": "Sensitive data protection is unavailable"})


@app.exception_handler(RequestValidationError)
async def safe_validation_error(_request: Request, exc: RequestValidationError):
    errors = [{"loc": error.get("loc", ()), "msg": error.get("msg", "Invalid input"), "type": error.get("type", "value_error")}
              for error in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": errors})

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
    expose_headers=["X-Report-Generated-At"],
)


@app.middleware("http")
async def local_demo_only(request: Request, call_next):
    """Constrain the explicitly enabled demo deployment to loopback clients."""
    if settings.efm_demo_mode:
        host = request.client.host if request.client else ""
        try:
            is_loopback = ipaddress.ip_address(host).is_loopback
        except ValueError:
            is_loopback = False
        if not is_loopback:
            return JSONResponse(status_code=403, content={"detail": "Local demonstration is available only on this computer"})
        if request.url.path.startswith("/api/"):
            allowed_roots = ("/api/health", "/api/auth", "/api/intelligence-demo")
            if not request.url.path.startswith(allowed_roots):
                return JSONResponse(status_code=403, content={"detail": "This application function is disabled in the synthetic demonstration"})
    return await call_next(request)


@app.middleware("http")
async def evidence_upload_content_length_limit(request: Request, call_next):
    """Reject plainly oversized multipart evidence requests before form parsing."""
    if request.method == "POST" and re.fullmatch(r"/api/incidents/[0-9a-fA-F-]{36}/evidence", request.url.path):
        raw_length = request.headers.get("content-length")
        if raw_length:
            try:
                content_length = int(raw_length)
            except ValueError:
                return JSONResponse(status_code=400, content={"detail": "Invalid request length"})
            # Multipart framing and headers add a small bounded overhead.
            maximum = settings.evidence_max_upload_bytes + 128 * 1024
            if content_length < 0 or content_length > maximum:
                return JSONResponse(status_code=413, content={"detail": "Evidence upload exceeds the configured size limit"})
    return await call_next(request)

for r in (health.router, auth.router, users.router, incidents.router, dashboard.router, reference.router, organization.router, coordination.router,
          reports.router, audit.router, entities.router, victims.router, indicators.router, system_health.router,
          intelligence.router, intelligence_demo.router, notifications.router):
    app.include_router(r, prefix="/api")
