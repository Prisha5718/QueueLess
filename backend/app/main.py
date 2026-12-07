from typing import Literal
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, SecretStr, UUID4
from pydantic_settings import BaseSettings, SettingsConfigDict

from .auth.identity import SupabaseVerifier
from .auth.routes import protected_router
from .engine.models import MissingRecord
from .prediction.model import PredictionService, load_model
from .persistence.database import Database, StorageUnavailable
from .queue import DemoQueue, QueueConflict, Status, Token
from .simulator_routes import simulator_router


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="QLS_", env_file=".env", hide_input_in_errors=True)
    environment: Literal["development", "test", "production"] = "development"
    frontend_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]
    supabase_url: str = ""
    auth_mode: Literal["disabled", "jwks", "legacy"] = "disabled"
    auth_publishable_key: SecretStr = SecretStr("")
    storage_mode: Literal["memory", "postgres"] = "memory"
    database_url: SecretStr = SecretStr("")
    database_root_cert: str = ""
    synthetic_model_organization: UUID | None = None


class Health(BaseModel):
    name: str
    status: Literal["ok", "unavailable"] = "ok"
    version: str
    environment: str
    database: Literal["not_configured", "configured_not_connected", "connected", "unavailable"]
    storage: Literal["postgres"] | None = None


class QueueSummary(BaseModel):
    business: str
    waiting: int
    counters: int
    service_minutes: int


class JoinRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    participant_id: UUID4


class TokenResponse(BaseModel):
    id: UUID
    number: str
    status: Status
    position: int | None
    estimated_wait_minutes: int | None


class SalonSnapshot(BaseModel):
    waiting: int
    counters: int
    token: TokenResponse | None


def create_app(settings: Settings | None = None, *, database_schema: str = "queueless") -> FastAPI:
    settings = settings or Settings()
    database = (
        Database(settings.database_url.get_secret_value(), database_schema, settings.database_root_cert)
        if settings.storage_mode == "postgres" else None
    )
    verifier = (
        SupabaseVerifier(settings.supabase_url, settings.auth_mode, settings.auth_publishable_key.get_secret_value())
        if settings.auth_mode != "disabled" else None
    )
    app = FastAPI(title="QueueLess", version="0.1.0")
    model_scope = settings.synthetic_model_organization
    try:
        loopback = urlsplit(settings.database_url.get_secret_value()).hostname in {"localhost", "127.0.0.1", "::1"}
    except ValueError:
        loopback = False
    predictions = PredictionService()
    if model_scope and loopback and database and settings.environment in {"development", "test"}:
        predictions = PredictionService(load_model(), model_scope)
    app.include_router(protected_router(database, verifier, predictions))

    @app.middleware("http")
    async def private_cache_control(request: Request, call_next):
        response = await call_next(request)
        path = request.scope["path"].removesuffix("/")
        if path == "/api/v1/me" or path == "/api/v1/organizations" or path.startswith("/api/v1/organizations/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    if settings.environment == "development":
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.frontend_origins,
            allow_methods=["GET", "POST", "PUT"],
            allow_headers=["Content-Type", "Authorization"],
        )

    @app.get("/")
    def root() -> dict[str, str]:
        return {"name": app.title, "health": "/api/v1/health", "docs": "/docs"}

    @app.get("/api/v1/health", response_model_exclude_none=True)
    def health() -> Health:
        if database is not None:
            database.check()
            return Health(
                name=app.title, version=app.version, environment=settings.environment,
                database="connected", storage="postgres",
            )
        return Health(
            name=app.title, version=app.version, environment=settings.environment,
            database="configured_not_connected"
            if settings.supabase_url and settings.database_url.get_secret_value() else "not_configured",
        )

    @app.exception_handler(StorageUnavailable)
    async def storage_unavailable(request: Request, error: StorageUnavailable) -> JSONResponse:
        body = {"detail": str(error)}
        if request.url.path == "/api/v1/health":
            body.update(name=app.title, status="unavailable", version=app.version,
                        environment=settings.environment, database="unavailable", storage="postgres")
        return JSONResponse(body, status_code=503)

    @app.exception_handler(RequestValidationError)
    async def validation_error(_request: Request, _error: RequestValidationError) -> JSONResponse:
        return JSONResponse({"detail": "Invalid request. Check the API documentation."}, status_code=422)

    @app.exception_handler(QueueConflict)
    async def conflict(_request: Request, error: QueueConflict) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, status_code=409)

    @app.exception_handler(MissingRecord)
    async def missing_record(_request: Request, error: MissingRecord) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, status_code=404)

    if settings.environment in {"development", "test"}:
        queue = DemoQueue(database=database)
        app.state.demo_queue = queue
        app.include_router(simulator_router(database))

        @app.get("/api/v1/demo/queue")
        def summary() -> QueueSummary:
            return QueueSummary(
                business="Studio North (fictional)",
                waiting=queue.waiting_count(),
                counters=queue.counters,
                service_minutes=queue.service_minutes,
            )

        @app.get("/api/v1/demo/queue/snapshot")
        def salon_snapshot(token_id: UUID4 | None = None) -> SalonSnapshot:
            waiting, token = queue.snapshot(token_id)
            return SalonSnapshot(
                waiting=waiting, counters=queue.counters,
                token=TokenResponse.model_validate(token, from_attributes=True) if token else None,
            )

        @app.post("/api/v1/demo/queue/join", response_model=TokenResponse, status_code=201)
        def join(request: JoinRequest) -> Token:
            return queue.join(request.participant_id)

        @app.get("/api/v1/demo/tokens/{token_id}", response_model=TokenResponse)
        def token(token_id: UUID4) -> Token:
            return queue.get(token_id)

        @app.post("/api/v1/demo/tokens/{token_id}/cancel", response_model=TokenResponse)
        def cancel(token_id: UUID4) -> Token:
            return queue.cancel(token_id)

    return app


app = create_app()
