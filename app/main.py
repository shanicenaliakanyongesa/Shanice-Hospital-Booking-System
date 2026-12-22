import logging
import uuid
import time

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.routes.appointments import router as appointments_router
from app.api.routes.availability import router as availability_router
from app.api.routes.patients import router as patients_router
from app.db.session import check_database_connection
from app.services.errors import ApiError
from app.schemas.appointment import ErrorResponse


API_DESCRIPTION = """
# Savannah Clinic Appointment Booking API

This API supports the **Savannah Clinic** appointment lifecycle for five clinic doctors:
booking, availability lookup, cancellation, rescheduling, and retrieval of upcoming
patient appointments.

The service uses **Python, FastAPI, Pydantic, SQLAlchemy 2.x, Psycopg 3, PostgreSQL,
and Alembic**. Generated 30-minute slots are calculated dynamically and are never
stored as permanent availability records.

The clinic operates in **Africa/Nairobi (UTC+03:00, year-round)**. Request dates describe
Nairobi calendar dates, and timezone-aware appointment timestamps must include an ISO 8601
offset. Database and API values are stored and returned as timezone-aware UTC timestamps.

Appointments are exactly 30 minutes and must begin at `:00` or `:30`, fit completely inside
a configured working period, be at least one hour ahead, and avoid active appointment conflicts.
PostgreSQL partial unique and GiST exclusion constraints provide final concurrency protection.

**Limitations:** authentication and authorization are outside the current scope. Public
demonstration data must be synthetic, and patient appointment retrieval requires access control
before use with real patient information.

## Error response format
```json
{"detail": "Human-readable message", "code": "stable_error_code"}
```
"""

OPENAPI_TAGS = [
    {"name": "Health", "description": "Application liveness and database readiness checks."},
    {"name": "Doctors and Availability", "description": "Doctor availability and clinic working-period slot lookup."},
    {"name": "Appointments", "description": "Booking, cancellation, and rescheduling operations."},
    {"name": "Patients", "description": "Synthetic patient appointment retrieval."},
]

logger = logging.getLogger("clinic_booking")
if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(handler)
logger.setLevel(logging.INFO)


def create_app() -> FastAPI:
    application = FastAPI(
        title="Savannah Clinic Appointment Booking API",
        version="1.0.0",
        description=API_DESCRIPTION,
        openapi_tags=OPENAPI_TAGS,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )
    application.include_router(appointments_router)
    application.include_router(availability_router)
    application.include_router(patients_router)

    @application.middleware("http")
    async def request_monitoring_middleware(request: Request, call_next):
        started = time.perf_counter()
        correlation_id = request.headers.get("x-correlation-id") or str(uuid.uuid4())
        response = await call_next(request)
        duration_ms = round((time.perf_counter() - started) * 1000, 2)
        logger.info(
            '{"event":"http_request","correlation_id":"%s","method":"%s","path":"%s","status":%d,"duration_ms":%.2f}',
            correlation_id,
            request.method,
            request.url.path,
            response.status_code,
            duration_ms,
        )
        response.headers["x-correlation-id"] = correlation_id
        return response

    @application.exception_handler(ApiError)
    async def api_error_handler(request: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail, "code": exc.code},
        )

    @application.exception_handler(RequestValidationError)
    async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        first_error = exc.errors()[0] if exc.errors() else {}
        message = first_error.get("msg", "Invalid request")
        return JSONResponse(
            status_code=422,
            content={"detail": str(message).replace("Value error, ", ""), "code": "request_validation_error"},
        )

    @application.get("/health", tags=["Health"], summary="Check application liveness")
    def health() -> dict[str, str]:
        """Verify that the API process is running."""
        return {"status": "ok"}

    @application.get(
        "/health/ready",
        tags=["Health"],
        summary="Check database readiness",
        responses={
            200: {"description": "The database connection is available."},
            503: {"description": "The database connection is unavailable.", "model": ErrorResponse},
        },
    )
    def readiness() -> dict[str, str]:
        """Check connectivity to PostgreSQL without exposing connection details."""
        if not check_database_connection():
            return JSONResponse(
                status_code=503,
                content={"detail": "Database is unavailable", "code": "database_unavailable"},
            )
        return {"status": "ready", "database": "connected"}

    return application


app = create_app()
