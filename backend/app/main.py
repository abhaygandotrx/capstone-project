import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from starlette.responses import Response

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.logging import configure_logging, request_id_ctx
from app.core.middleware import RequestContextMiddleware
from app.db.session import SessionLocal
from app.monitoring.metrics import PrometheusMiddleware
from app.schemas.platform import HealthOut
from app.services import integrations
from app.services.bootstrap import run_bootstrap

settings = get_settings()
configure_logging(settings.log_level)
logger = logging.getLogger("autoops")


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings.validate_for_runtime()
    with SessionLocal() as db:
        run_bootstrap(db)
    logger.info("AutoOps backend started", extra={"environment": settings.environment})
    yield


app = FastAPI(
    title="AutoOps AI API",
    version=settings.version,
    description="AI-powered self-healing DevOps automation platform.",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

# Order matters: the last added middleware runs first.
app.add_middleware(PrometheusMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
    expose_headers=["X-Request-ID"],
)
app.add_middleware(RequestContextMiddleware)


@app.exception_handler(RequestValidationError)
async def validation_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    # Return field-level errors without echoing submitted values (may contain passwords).
    errors = [{"field": ".".join(str(p) for p in e["loc"] if p != "body"), "message": e["msg"]} for e in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": "Validation failed", "errors": errors})


@app.exception_handler(Exception)
async def unhandled_handler(_: Request, exc: Exception) -> JSONResponse:
    logger.error("unhandled exception", exc_info=exc)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Internal server error", "request_id": request_id_ctx.get()},
    )


app.include_router(api_router)


@app.get("/health", response_model=HealthOut, tags=["System"])
def health() -> HealthOut:
    """Liveness: the process is up. Includes dependency checks for visibility."""
    results = {r.name: r.state for r in integrations.check_all() if r.name in ("postgresql", "redis")}
    ok = all(v == "connected" for v in results.values())
    return HealthOut(
        status="ok" if ok else "degraded", version=settings.version, environment=settings.environment, checks=results
    )


@app.get("/ready", tags=["System"])
def ready() -> JSONResponse:
    """Readiness: only ready when the database is reachable."""
    db_state = next(r for r in integrations.check_all(force=True) if r.name == "postgresql").state
    code = 200 if db_state == "connected" else 503
    return JSONResponse(status_code=code, content={"ready": code == 200, "database": db_state})


@app.get("/metrics", include_in_schema=False)
def metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
