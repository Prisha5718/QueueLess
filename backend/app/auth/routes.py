from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from psycopg import Connection
from psycopg.types.json import Jsonb
from pydantic import BaseModel, ConfigDict, Field, UUID4

from ..business.service import (
    ActivationCheck, ActivationInput, BusinessInput, Publication, check_activation, discover, issue_code, lock_enrollment, publish,
    redeem,
)
from ..engine.models import CounterAction, MissingRecord, Organization, QueueConflict, ServiceAction
from ..persistence.database import Database, StorageUnavailable
from ..persistence.repository import postgres_engine
from ..prediction.features import SCHEMA_VERSION, capture
from ..prediction.model import PredictionService
from ..simulator_schemas import ActionRequest, AssignedToken, CallRequest, CounterResponse, ServiceResponse, TokenResponse
from .access import (
    Role, assigned_counters, change_assignment, change_membership, denied, initialize_profile, organization_access, require_counter,
)
from .analytics import Analytics, ReportingZone, analytics
from .customer import CustomerDashboard, customer_dashboard
from .identity import Identity, SupabaseVerifier, unauthenticated
from .local import LocalIdentity
from .realtime import Inbox, StreamHub, inbox, mark_read

from .workspaces import (
    AdminWorkspace, BranchInput, CounterInput, Member, OperatorWorkspace, ServiceInput,
    admin_workspace, operator_workspace, organization_members, save_branch, save_counter, save_service,
)

bearer = HTTPBearer(auto_error=False)


class Memberships(BaseModel):
    id: UUID
    name: str
    roles: list[Role]


class Profile(BaseModel):
    id: UUID
    memberships: list[Memberships]


class MembershipChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: Literal[Role.CUSTOMER, Role.OPERATOR]
    enabled: bool


class AssignmentChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    branch_id: UUID
    counter_id: UUID
    enabled: bool


class EmployeeInvitation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=5, max_length=254, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


class OperatorCall(CallRequest):
    expected_token_id: UUID4 | None = None


def issue_token(conn: Connection, org: Organization, user: UUID, service_id: UUID,
                predictions: PredictionService) -> TokenResponse:
    with postgres_engine(conn, org) as engine:
        features = capture(engine, service_id)
        view = engine.join(service_id, user)
        estimate, version = predictions.estimate(org.id, features)
    conn.execute(
        """INSERT INTO wait_observations
           (token_id,schema_version,features,baseline_seconds,predicted_seconds,model_version)
           VALUES (%s,%s,%s,%s,%s,%s)""",
        (view.token.id, SCHEMA_VERSION, Jsonb(features.record()), features.baseline_seconds, estimate, version),
    )
    return TokenResponse.from_view(view)


def protected_router(
    database: Database | None, verifier: SupabaseVerifier | LocalIdentity | None, predictions: PredictionService = PredictionService(),
) -> APIRouter:
    router = APIRouter(prefix="/api/v1", tags=["Authenticated QueueLess"])
    streams = StreamHub(predictions)

    def current_user(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]) -> Identity:
        if credentials is None:
            raise unauthenticated()
        if verifier is None:
            raise StorageUnavailable("Authentication is not configured.")
        return verifier.verify(credentials.credentials)

    User = Annotated[Identity, Depends(current_user)]

    @router.get("/me")
    def me(user: User) -> Profile:
        if database is None:
            raise StorageUnavailable("Profiles require PostgreSQL.")
        with database.transaction() as conn:
            initialize_profile(conn, user.id)
            memberships = conn.execute(
                """SELECT o.id, o.name, array_agg(m.role ORDER BY m.role) AS roles
                   FROM organization_memberships m JOIN organizations o ON o.id = m.organization_id
                   WHERE m.user_id = %s AND o.active AND NOT o.is_demo GROUP BY o.id ORDER BY o.name, o.id""",
                (user.id,),
            )
            return Profile(id=user.id, memberships=[Memberships(**row) for row in memberships])

    def product_database() -> Database:
        if database is None:
            raise StorageUnavailable("Business discovery requires PostgreSQL.")
        return database

    @router.get("/businesses")
    def businesses(q: Annotated[str, Query(max_length=100)] = "",
                   location: Annotated[str, Query(max_length=100)] = "",
                   category: Annotated[str, Query(max_length=40)] = "",
                   offset: Annotated[int, Query(ge=0, le=2000)] = 0, open_only: bool = False) -> dict:
        with product_database().transaction() as conn:
            conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            return discover(conn, q, location, category, offset, open_only=open_only)

    @router.get("/businesses/{organization_id}")
    def business(organization_id: UUID) -> dict:
        with product_database().transaction() as conn:
            conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            return discover(conn, identifier=organization_id)

    def verified_email(user: Identity, credentials: HTTPAuthorizationCredentials | None) -> str:
        if isinstance(verifier, SupabaseVerifier) and credentials:
            return verifier.verified_email(credentials.credentials, user.id)
        if not user.email:
            raise unauthenticated()
        return user.email

    @router.post("/businesses/activation/check", status_code=204)
    def validate_activation(data: ActivationCheck, user: User,
                            credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]) -> Response:
        check_activation(product_database(), user.id, verified_email(user, credentials), data.code)
        return Response(status_code=204)

    @router.post("/businesses/activation", status_code=201)
    def activate(data: ActivationInput, user: User,
                 credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]) -> UUID:
        return redeem(product_database(), user.id, verified_email(user, credentials), data)

    @router.post("/businesses/{organization_id}/services/{service_id}/enroll", status_code=201)
    def enroll(organization_id: UUID, service_id: UUID, user: User) -> TokenResponse:
        with product_database().transaction() as conn:
            org = lock_enrollment(conn, organization_id, user.id)
            return issue_token(conn, org, user.id, service_id, predictions)

    @router.post("/organizations/{organization_id}/employee-invitations", status_code=201)
    def employee_invitation(organization_id: UUID, data: EmployeeInvitation, user: User) -> dict[str, str]:
        with organization_access(database, organization_id, user.id, {Role.ADMIN}) as (conn, org, _):
            return {"code": issue_code(conn, 24, data.email, org.id)}

    @router.get("/organizations/{organization_id}/publication")
    def publication(organization_id: UUID, user: User) -> dict:
        with organization_access(database, organization_id, user.id, {Role.ADMIN}, read_only=True) as (conn, org, _):
            row = conn.execute(
                """SELECT category, description, published, enrollment_open,
                   EXISTS (SELECT 1 FROM business_activation_codes
                           WHERE organization_id=%s AND redeemed_by=%s AND target_organization_id IS NULL) AS can_assign_self
                   FROM business_profiles WHERE organization_id=%s""", (org.id, user.id, org.id),
            ).fetchone()
            if not row:
                raise MissingRecord("Set up a business profile before publishing.")
            return {"name": org.name, **row}

    @router.put("/organizations/{organization_id}/publication", status_code=204)
    def change_publication(organization_id: UUID, data: Publication, user: User) -> Response:
        with organization_access(database, organization_id, user.id, {Role.ADMIN}) as (conn, org, _):
            publish(conn, org.id, data)
        return Response(status_code=204)

    @router.put("/organizations/{organization_id}/business-profile", status_code=204)
    def business_profile(organization_id: UUID, data: BusinessInput, user: User) -> Response:
        with organization_access(database, organization_id, user.id, {Role.ADMIN}) as (conn, org, _):
            if not conn.execute(
                "UPDATE business_profiles SET category=%s,description=%s WHERE organization_id=%s",
                (data.category, data.description, org.id),
            ).rowcount:
                raise MissingRecord("Business profile not found.")
            conn.execute("UPDATE organizations SET name=%s,description=%s WHERE id=%s",
                         (data.name, data.description, org.id))
        return Response(status_code=204)

    @router.put("/organizations/{organization_id}/owner-assignment", status_code=204)
    def owner_assignment(organization_id: UUID, data: AssignmentChange, user: User) -> Response:
        with organization_access(database, organization_id, user.id, {Role.ADMIN}) as (conn, org, roles):
            if Role.OPERATOR not in roles or not conn.execute(
                "SELECT 1 FROM business_activation_codes WHERE organization_id=%s AND redeemed_by=%s AND target_organization_id IS NULL",
                (org.id, user.id),
            ).fetchone():
                raise denied()
            change_assignment(conn, org.id, user.id, data.branch_id, data.counter_id, data.enabled)
        return Response(status_code=204)

    @router.get("/organizations/{organization_id}/events/{role}", response_class=StreamingResponse)
    async def events(organization_id: UUID, role: Role, user: User) -> StreamingResponse:
        return await streams.open(database, organization_id, user, role)

    @router.get("/organizations/{organization_id}/notifications")
    def notifications(organization_id: UUID, user: User) -> Inbox:
        return inbox(database, organization_id, user.id)

    @router.put("/organizations/{organization_id}/notifications/read-all", status_code=204)
    def read_all(organization_id: UUID, user: User) -> Response:
        mark_read(database, organization_id, user.id, None)
        return Response(status_code=204)

    @router.put("/organizations/{organization_id}/notifications/{identifier}/read", status_code=204)
    def read_notification(organization_id: UUID, identifier: UUID, user: User) -> Response:
        mark_read(database, organization_id, user.id, identifier)
        return Response(status_code=204)

    @router.get("/organizations/{organization_id}/customer")
    def customer(organization_id: UUID, user: User) -> CustomerDashboard:
        with organization_access(database, organization_id, user.id, {Role.CUSTOMER}) as (conn, org, _):
            with postgres_engine(conn, org) as engine:
                observed = conn.execute(
                    """SELECT o.token_id, o.baseline_seconds, o.predicted_seconds FROM wait_observations o
                       JOIN tokens t ON t.id=o.token_id WHERE t.organization_id=%s AND t.participant_id=%s""",
                    (org.id, user.id),
                )
                return customer_dashboard(engine, org, user.id, predictions,
                                          {row["token_id"]: row for row in observed})

    @router.get("/organizations/{organization_id}/services")
    def services(organization_id: UUID, user: User) -> list[ServiceResponse]:
        with organization_access(database, organization_id, user.id, {Role.CUSTOMER, Role.OPERATOR}) as scope:
            conn, org, roles = scope
            with postgres_engine(conn, org) as engine:
                candidates = engine.dashboard()[0]
                if Role.CUSTOMER not in roles:
                    branches = {row["branch_id"] for row in conn.execute(
                        """SELECT DISTINCT a.branch_id FROM operator_assignments a JOIN branches b ON b.id = a.branch_id
                           WHERE a.organization_id = %s AND a.user_id = %s AND b.active""",
                        (organization_id, user.id),
                    )}
                    candidates = [item for item in candidates if item.service.branch_id in branches]
                return [ServiceResponse.from_summary(item) for item in candidates]

    @router.post("/organizations/{organization_id}/services/{service_id}/join", status_code=201)
    def join(organization_id: UUID, service_id: UUID, user: User) -> TokenResponse:
        with organization_access(database, organization_id, user.id, {Role.CUSTOMER}) as (conn, org, _):
            if conn.execute(
                """SELECT 1 FROM public_enrollments e JOIN business_profiles p ON p.organization_id=e.organization_id
                   WHERE e.organization_id=%s AND e.user_id=%s AND NOT p.enrollment_open""", (org.id, user.id),
            ).fetchone():
                raise QueueConflict("This business has paused public enrollment.")
            return issue_token(conn, org, user.id, service_id, predictions)

    def customer_token(organization_id: UUID, token_id: UUID, user: Identity, cancel: bool) -> TokenResponse:
        with organization_access(database, organization_id, user.id, {Role.CUSTOMER}) as (conn, org, _):
            with postgres_engine(conn, org) as engine:
                token = engine.store.tokens.get(token_id)
                if token is None or token.participant_id != user.id:
                    raise MissingRecord("Token not found.")
                return TokenResponse.from_view(engine.cancel(token_id) if cancel else engine.token(token_id))

    @router.get("/organizations/{organization_id}/tokens/{token_id}")
    def token(organization_id: UUID, token_id: UUID4, user: User) -> TokenResponse:
        return customer_token(organization_id, token_id, user, False)

    @router.post("/organizations/{organization_id}/tokens/{token_id}/cancel")
    def cancel(organization_id: UUID, token_id: UUID4, user: User) -> TokenResponse:
        return customer_token(organization_id, token_id, user, True)

    @router.get("/organizations/{organization_id}/counters")
    def counters(organization_id: UUID, user: User) -> list[CounterResponse]:
        with organization_access(database, organization_id, user.id, {Role.OPERATOR}) as (conn, org, _):
            assigned = assigned_counters(conn, organization_id, user.id)
            with postgres_engine(conn, org) as engine:
                return [CounterResponse.from_counter(*engine.counter(identifier)) for identifier in assigned]

    @router.post("/organizations/{organization_id}/counters/{counter_id}/call-next")
    def call(organization_id: UUID, counter_id: UUID, request: OperatorCall, user: User) -> AssignedToken | None:
        with organization_access(database, organization_id, user.id, {Role.OPERATOR}) as (conn, org, _):
            require_counter(conn, organization_id, user.id, counter_id)
            with postgres_engine(conn, org, actor=user.id) as engine:
                counter, _ = engine.counter(counter_id)
                if request.service_id not in counter.service_ids:
                    raise denied()
                waiting = engine.store.waiting[request.service_id]
                if request.expected_token_id is not None and (not waiting or waiting[0] != request.expected_token_id):
                    raise QueueConflict("The next token changed. Refresh before calling again.")
                called = engine.call_next(counter_id, request.service_id)
                return AssignedToken.model_validate(called.token) if called else None

    @router.post("/organizations/{organization_id}/counters/{counter_id}/service/{action}")
    def serve(
        organization_id: UUID, counter_id: UUID, action: ServiceAction,
        request: ActionRequest, user: User,
    ) -> AssignedToken:
        with organization_access(database, organization_id, user.id, {Role.OPERATOR}) as (conn, org, _):
            require_counter(conn, organization_id, user.id, counter_id)
            with postgres_engine(conn, org, actor=user.id) as engine:
                counter, _ = engine.counter(counter_id)
                if counter.token_id != request.token_id:
                    raise MissingRecord("Assigned token not found.")
                view = engine.serve(counter_id, request.token_id, action)
                return AssignedToken.model_validate(view.token)

    @router.get("/organizations/{organization_id}/operator")
    def operator(organization_id: UUID, user: User) -> OperatorWorkspace:
        with organization_access(database, organization_id, user.id, {Role.OPERATOR}) as (conn, org, _):
            assigned = assigned_counters(conn, organization_id, user.id)
            with postgres_engine(conn, org) as engine:
                return operator_workspace(engine, assigned)

    @router.post("/organizations/{organization_id}/counters/{counter_id}/availability/{action}")
    def availability(organization_id: UUID, counter_id: UUID, action: CounterAction, user: User) -> CounterResponse:
        with organization_access(database, organization_id, user.id, {Role.OPERATOR}) as (conn, org, _):
            require_counter(conn, organization_id, user.id, counter_id)
            with postgres_engine(conn, org, actor=user.id) as engine:
                return CounterResponse.from_counter(engine.change_counter(counter_id, action))

    @router.get("/organizations/{organization_id}/analytics")
    def organization_analytics(
        organization_id: UUID, user: User, timezone: ReportingZone = "UTC",
        days: Literal["1", "7", "30", "90"] = "7", start: date | None = None, end: date | None = None,
        branch: UUID | None = None, service: UUID | None = None, counter: UUID | None = None,
    ) -> Analytics:
        with organization_access(database, organization_id, user.id, {Role.ADMIN}, read_only=True) as (conn, org, _):
            metadata = None
            if predictions.model and predictions.demo_organization == org.id:
                details = predictions.model.metadata
                metadata = {key: details[key] for key in ("version", "algorithm", "source", "trained_at", "counts", "test")}
            return analytics(conn, org.id, timezone, int(days), start, end, branch, service, counter, metadata)

    @router.get("/organizations/{organization_id}/admin")
    def admin(organization_id: UUID, user: User) -> AdminWorkspace:
        with organization_access(database, organization_id, user.id, {Role.ADMIN}) as (conn, org, _):
            with postgres_engine(conn, org) as engine:
                return admin_workspace(conn, org, engine)

    @router.post("/organizations/{organization_id}/admin/branches", status_code=201)
    def create_branch(organization_id: UUID, request: BranchInput, user: User) -> UUID:
        return write_branch(organization_id, request, user, None)

    @router.put("/organizations/{organization_id}/admin/branches/{identifier}")
    def update_branch(organization_id: UUID, identifier: UUID, request: BranchInput, user: User) -> UUID:
        return write_branch(organization_id, request, user, identifier)

    def write_branch(organization_id: UUID, request: BranchInput, user: Identity, identifier: UUID | None) -> UUID:
        with organization_access(database, organization_id, user.id, {Role.ADMIN}) as (conn, org, _):
            with postgres_engine(conn, org) as engine:
                return save_branch(conn, engine, org.id, request, identifier)

    @router.post("/organizations/{organization_id}/admin/services", status_code=201)
    def create_service(organization_id: UUID, request: ServiceInput, user: User) -> UUID:
        return write_service(organization_id, request, user, None)

    @router.put("/organizations/{organization_id}/admin/services/{identifier}")
    def update_service(organization_id: UUID, identifier: UUID, request: ServiceInput, user: User) -> UUID:
        return write_service(organization_id, request, user, identifier)

    def write_service(organization_id: UUID, request: ServiceInput, user: Identity, identifier: UUID | None) -> UUID:
        with organization_access(database, organization_id, user.id, {Role.ADMIN}) as (conn, org, _):
            with postgres_engine(conn, org) as engine:
                return save_service(conn, engine, request, identifier)

    @router.post("/organizations/{organization_id}/admin/counters", status_code=201)
    def create_counter(organization_id: UUID, request: CounterInput, user: User) -> UUID:
        return write_counter(organization_id, request, user, None)

    @router.put("/organizations/{organization_id}/admin/counters/{identifier}")
    def update_counter(organization_id: UUID, identifier: UUID, request: CounterInput, user: User) -> UUID:
        return write_counter(organization_id, request, user, identifier)

    def write_counter(organization_id: UUID, request: CounterInput, user: Identity, identifier: UUID | None) -> UUID:
        with organization_access(database, organization_id, user.id, {Role.ADMIN}) as (conn, org, _):
            with postgres_engine(conn, org) as engine:
                return save_counter(conn, engine, request, identifier)

    @router.get("/organizations/{organization_id}/members")
    def members(organization_id: UUID, user: User) -> list[Member]:
        with organization_access(database, organization_id, user.id, {Role.ADMIN}) as (conn, _, _):
            return organization_members(conn, organization_id)

    @router.put("/organizations/{organization_id}/members/{user_id}", status_code=204)
    def membership(organization_id: UUID, user_id: UUID, request: MembershipChange, user: User) -> Response:
        with organization_access(database, organization_id, user.id, {Role.ADMIN}) as (conn, _, _):
            if user_id == user.id:
                raise denied()
            change_membership(conn, organization_id, user_id, Role(request.role), request.enabled)
            if request.role == Role.CUSTOMER and request.enabled:
                conn.execute("DELETE FROM public_enrollments WHERE organization_id=%s AND user_id=%s",
                             (organization_id, user_id))
        return Response(status_code=204)

    @router.put("/organizations/{organization_id}/operators/{user_id}/assignments", status_code=204)
    def assignment(organization_id: UUID, user_id: UUID, request: AssignmentChange, user: User) -> Response:
        with organization_access(database, organization_id, user.id, {Role.ADMIN}) as (conn, _, _):
            if user_id == user.id:
                raise denied()
            change_assignment(conn, organization_id, user_id, request.branch_id, request.counter_id, request.enabled)
        return Response(status_code=204)

    return router
