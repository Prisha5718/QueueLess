from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, UUID4

from ..engine.models import MissingRecord, ServiceAction
from ..persistence.database import Database, StorageUnavailable
from ..persistence.repository import postgres_engine
from ..simulator_schemas import ActionRequest, AssignedToken, CallRequest, CounterResponse, ServiceResponse, TokenResponse
from .access import (
    Role, change_assignment, change_membership, denied, initialize_profile, organization_access, require_counter,
)
from .customer import CustomerDashboard, customer_dashboard
from .identity import Identity, SupabaseVerifier, unauthenticated

bearer = HTTPBearer(auto_error=False)


class Memberships(BaseModel):
    id: UUID
    name: str
    roles: list[Role]


class Member(BaseModel):
    user_id: UUID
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


def protected_router(database: Database | None, verifier: SupabaseVerifier | None) -> APIRouter:
    def private_response(response: Response) -> None:
        response.headers["Cache-Control"] = "no-store"

    router = APIRouter(prefix="/api/v1", tags=["Authenticated QueueLess"], dependencies=[Depends(private_response)])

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

    @router.get("/organizations/{organization_id}/customer")
    def customer(organization_id: UUID, user: User) -> CustomerDashboard:
        with organization_access(database, organization_id, user.id, {Role.CUSTOMER}) as (conn, org, _):
            with postgres_engine(conn, org) as engine:
                return customer_dashboard(engine, org, user.id)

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
            with postgres_engine(conn, org) as engine:
                return TokenResponse.from_view(engine.join(service_id, user.id))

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
            assigned = conn.execute(
                """SELECT a.counter_id FROM operator_assignments a JOIN branches b ON b.id = a.branch_id
                   WHERE a.organization_id = %s AND a.user_id = %s AND b.active ORDER BY a.counter_id""",
                (organization_id, user.id),
            ).fetchall()
            with postgres_engine(conn, org) as engine:
                return [CounterResponse.from_counter(*engine.counter(row["counter_id"])) for row in assigned]

    @router.post("/organizations/{organization_id}/counters/{counter_id}/call-next")
    def call(organization_id: UUID, counter_id: UUID, request: CallRequest, user: User) -> AssignedToken | None:
        with organization_access(database, organization_id, user.id, {Role.OPERATOR}) as (conn, org, _):
            require_counter(conn, organization_id, user.id, counter_id)
            with postgres_engine(conn, org) as engine:
                counter, _ = engine.counter(counter_id)
                if request.service_id not in counter.service_ids:
                    raise denied()
                called = engine.call_next(counter_id, request.service_id)
                return AssignedToken.model_validate(called.token) if called else None

    @router.post("/organizations/{organization_id}/counters/{counter_id}/service/{action}")
    def serve(
        organization_id: UUID, counter_id: UUID, action: Literal["start", "complete"],
        request: ActionRequest, user: User,
    ) -> AssignedToken:
        with organization_access(database, organization_id, user.id, {Role.OPERATOR}) as (conn, org, _):
            require_counter(conn, organization_id, user.id, counter_id)
            with postgres_engine(conn, org) as engine:
                counter, _ = engine.counter(counter_id)
                if counter.token_id != request.token_id:
                    raise MissingRecord("Assigned token not found.")
                view = engine.serve(counter_id, request.token_id, ServiceAction(action))
                return AssignedToken.model_validate(view.token)

    @router.get("/organizations/{organization_id}/members")
    def members(organization_id: UUID, user: User) -> list[Member]:
        with organization_access(database, organization_id, user.id, {Role.ADMIN}) as (conn, _, _):
            rows = conn.execute(
                """SELECT user_id, array_agg(role ORDER BY role) AS roles
                   FROM organization_memberships WHERE organization_id = %s GROUP BY user_id ORDER BY user_id""",
                (organization_id,),
            ).fetchall()
            return [Member(**row) for row in rows]

    @router.put("/organizations/{organization_id}/members/{user_id}", status_code=204)
    def membership(organization_id: UUID, user_id: UUID, request: MembershipChange, user: User) -> Response:
        with organization_access(database, organization_id, user.id, {Role.ADMIN}) as (conn, _, _):
            if user_id == user.id:
                raise denied()
            change_membership(conn, organization_id, user_id, Role(request.role), request.enabled)
        return Response(status_code=204)

    @router.put("/organizations/{organization_id}/operators/{user_id}/assignments", status_code=204)
    def assignment(organization_id: UUID, user_id: UUID, request: AssignmentChange, user: User) -> Response:
        with organization_access(database, organization_id, user.id, {Role.ADMIN}) as (conn, _, _):
            if user_id == user.id:
                raise denied()
            change_assignment(conn, organization_id, user_id, request.branch_id, request.counter_id, request.enabled)
        return Response(status_code=204)

    return router
