from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.routes.appointments import router as appointments_router
from app.api.routes.availability import router as availability_router
from app.api.routes.patients import router as patients_router
from app.db.session import check_database_connection
from app.services.errors import ApiError


def create_app() -> FastAPI:
    application = FastAPI(
        title="Savannah Clinic Appointment Booking System",
        version="0.1.0",
    )
    application.include_router(appointments_router)
    application.include_router(availability_router)
    application.include_router(patients_router)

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

    @application.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @application.get("/health/ready")
    def readiness() -> dict[str, str]:
        if not check_database_connection():
            return JSONResponse(
                status_code=503,
                content={"status": "unready", "database": "unavailable"},
            )
        return {"status": "ready", "database": "connected"}

    return application


app = create_app()
