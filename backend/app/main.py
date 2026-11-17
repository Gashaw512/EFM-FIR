from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import audit, auth, dashboard, entities, health, incidents, indicators, reference, reports, users, victims
from app.core.config import get_settings
from app.services.field_crypto import SensitiveDataProtectionError

settings = get_settings()

app = FastAPI(
    title="EFM-FIR API",
    description="Enterprise Fraud Incident Registry. Confidential - Internal Use Only.",
    version="0.1.0",
    docs_url="/docs" if settings.app_env != "production" else None,
    redoc_url=None,
)


@app.exception_handler(SensitiveDataProtectionError)
async def sensitive_data_protection_error(_request, _exc: SensitiveDataProtectionError):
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

for r in (health.router, auth.router, users.router, incidents.router, dashboard.router, reference.router,
          reports.router, audit.router, entities.router, victims.router, indicators.router):
    app.include_router(r, prefix="/api")
