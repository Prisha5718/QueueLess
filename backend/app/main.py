import logging
from typing import Literal
from urllib.parse import urlsplit
from uuid import UUID, uuid4

from fastapi import FastAPI, Request
from psycopg.conninfo import conninfo_to_dict
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, SecretStr, UUID4, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from .auth.identity import SupabaseVerifier
from .auth.local import LocalIdentity, local_router
from .auth.routes import protected_router
from .engine.models import MissingRecord
from .prediction.model import PredictionService, load_model
from .persistence.database import Database, StorageUnavailable, is_loopback_dsn
from .queue import DemoQueue, QueueConflict, Status, Token
from .simulator_routes import simulator_router


HOSTED_ENVIRONMENTS = {"staging", "production"}
logger = logging.getLogger("queueless")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="QLS_", env_file=".env", hide_input_in_errors=True)
    environment: Literal["development", "test", "staging", "production"] = "development"
    frontend_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]
    supabase_url: str = ""
    auth_mode: Literal["disabled", "jwks", "legacy"] = "disabled"
    auth_publishable_key: SecretStr = SecretStr("")
    storage_mode: Literal["memory", "postgres"] = "memory"
    database_url: SecretStr = SecretStr("")
    database_root_cert: str = ""
    synthetic_model_organization: UUID | None = None
    local_business_code: SecretStr = SecretStr("")
    local_auth_key: SecretStr = SecretStr("")


    @model_validator(mode="after")
    def validate_hosted(self):
        local_key = self.local_auth_key.get_secret_value()
        if self.local_business_code.get_secret_value() and not local_key:
            raise ValueError("The local business credential requires isolated local authentication.")
        if local_key and (
            len(local_key.encode()) < 32 or self.environment != "development"
            or self.storage_mode != "postgres" or self.auth_mode != "disabled"
            or not is_loopback_dsn(self.database_url.get_secret_value())
            or conninfo_to_dict(self.database_url.get_secret_value()).get("dbname") != "queueless_local"
        ):
            raise ValueError("Local sign-in requires a dedicated loopback development database and a strong key.")
        if self.environment not in HOSTED_ENVIRONMENTS:
            return self
        if self.storage_mode != "postgres" or not self.database_url.get_secret_value():
            raise ValueError("Hosted QueueLess requires PostgreSQL configuration.")
        if self.auth_mode != "jwks" or not self.supabase_url:
            raise ValueError("Hosted QueueLess requires configured JWKS authentication.")
        if self.synthetic_model_organization is not None:
            raise ValueError("Synthetic prediction is available only in development and test.")
        if not self.frontend_origins or len(self.frontend_origins) > 8:
            raise ValueError("Configure one to eight exact HTTPS frontend origins.")
        for origin in self.frontend_origins:
            try:
                parsed = urlsplit(origin)
                normalized = f"https://{parsed.netloc}"
                valid = (parsed.scheme == "https" and parsed.hostname not in {None, "localhost", "127.0.0.1", "::1"}
                         and parsed.username is None and parsed.password is None
                         and origin == normalized and "*" not in origin and not any(c.isspace() for c in origin))
            except ValueError:
                valid = False
            if not valid:
                raise ValueError("Configure exact HTTPS frontend origins without paths, credentials or wildcards.")
        return self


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
    hosted = settings.environment in HOSTED_ENVIRONMENTS
    app = FastAPI(title="QueueLess", version="0.1.0", **(
        {"docs_url": None, "redoc_url": None, "openapi_url": None} if hosted else {}
    ))
    model_scope = settings.synthetic_model_organization
    predictions = PredictionService()
    if (model_scope and database and is_loopback_dsn(database.dsn)
            and settings.environment in {"development", "test"}):
        predictions = PredictionService(load_model(), model_scope)
    if database and settings.local_auth_key.get_secret_value():
        verifier = LocalIdentity(settings.local_auth_key.get_secret_value())
        app.include_router(local_router(database, verifier, settings.local_business_code.get_secret_value()))
    app.include_router(protected_router(database, verifier, predictions))

    @app.middleware("http")
    async def response_policy(request: Request, call_next):
        request_id = uuid4().hex
        request.state.request_id = request_id
        if isinstance(verifier, LocalIdentity) and (
            not request.client or request.client.host not in {"127.0.0.1", "::1"}
        ):
            return JSONResponse({"detail": "Local sign-in requires loopback."}, status_code=403,
                                headers={"Cache-Control": "no-store"})
        try:
            response = await call_next(request)
        except Exception:
            # Avoid logging request URLs, identifiers, headers or exception arguments.
            logger.error("request_failed request_id=%s", request_id)
            response = JSONResponse({"detail": "Unexpected server error."}, status_code=500,
                                    headers={"Cache-Control": "no-store"})
        response.headers.update({
            "X-Request-ID": request_id,
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
            "X-Frame-Options": "DENY",
        })
        path = request.scope["path"].removesuffix("/")
        if path in {"/api/v1/me", "/api/v1/organizations", "/api/v1/businesses"} or path.startswith(
            ("/api/v1/organizations/", "/api/v1/businesses/", "/api/v1/local/")
        ):
            response.headers["Cache-Control"] = "no-store"
        return response

    if settings.frontend_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.frontend_origins,
            allow_methods=["GET", "POST", "PUT"],
            allow_headers=["Content-Type", "Authorization"],
            expose_headers=["X-Request-ID"],
        )

    @app.get("/")
    def root() -> dict[str, str]:
        routes = {"name": app.title, "health": "/api/v1/health"}
        if not hosted:
            routes["docs"] = "/docs"
        return routes

    @app.get("/api/v1/live")
    def liveness() -> dict[str, str]:
        return {"status": "ok"}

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
        logger.warning("dependency_unavailable request_id=%s", request.state.request_id)
        body = {"detail": "A required service is unavailable." if hosted else str(error)}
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
