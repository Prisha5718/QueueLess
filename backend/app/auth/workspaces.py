from collections import Counter
from datetime import datetime
from itertools import islice
from typing import Annotated
from uuid import UUID, uuid4

from psycopg import Connection
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from ..engine.models import CounterStatus, MissingRecord, Organization, QueueConflict, Status
from ..engine.service import TERMINAL, QueueEngine
from ..simulator_schemas import AssignedToken, CounterResponse, ServiceResponse
from .access import Role

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)]
UPCOMING_LIMIT = 5


class CatalogInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Name


class BranchInput(CatalogInput):
    location: Description = ""
    active: bool = True


class ServiceInput(CatalogInput):
    branch_id: UUID
    prefix: Annotated[str, StringConstraints(pattern=r"^[A-Z][A-Z0-9]{0,7}$")]
    minutes: int = Field(ge=1, le=480)
    description: Description = ""
    accepting: bool = True


class CounterInput(CatalogInput):
    branch_id: UUID
    service_ids: list[UUID] = Field(max_length=100)


class WaitingToken(AssignedToken):
    created_at: datetime


class OperatorQueue(ServiceResponse):
    can_call: bool
    upcoming: list[WaitingToken]


class OperatorCounter(CounterResponse):
    branch_name: str
    queues: list[OperatorQueue]
    handled: dict[Status, int]


class OperatorWorkspace(BaseModel):
    counters: list[OperatorCounter]


class BranchRecord(BaseModel):
    id: UUID
    name: str
    location: str
    active: bool


class ServiceRecord(BaseModel):
    id: UUID
    branch_id: UUID
    name: str
    prefix: str
    minutes: int
    description: str
    active: bool
    accepting: bool
    waiting: int


class AssignmentRecord(BaseModel):
    user_id: UUID
    branch_id: UUID
    counter_id: UUID


class Member(BaseModel):
    user_id: UUID
    roles: list[Role]


def organization_members(conn: Connection, org: UUID) -> list[Member]:
    rows = conn.execute(
        """SELECT user_id, array_agg(role ORDER BY role) AS roles
           FROM organization_memberships WHERE organization_id = %s GROUP BY user_id ORDER BY user_id""", (org,),
    )
    return [Member(**row) for row in rows]


class AdminWorkspace(BaseModel):
    name: str
    branches: list[BranchRecord]
    services: list[ServiceRecord]
    counters: list[CounterResponse]
    members: list[Member]
    assignments: list[AssignmentRecord]
    tokens: dict[Status, int]
    operating_counters: int
    available_counters: int


def operator_workspace(engine: QueueEngine, assigned: list[UUID]) -> OperatorWorkspace:
    store = engine.store
    counters = []
    handled = Counter((token.counter_id, token.status) for token in store.tokens.values()
                      if token.status in {Status.COMPLETED, Status.NO_SHOW})
    for identifier in assigned:
        counter, current = engine.counter(identifier)
        queues = []
        for service_id in counter.service_ids:
            service = store.services[service_id]
            if not service.active:
                continue
            waiting_ids = store.waiting[service_id]
            upcoming = [WaitingToken.model_validate(store.tokens[item])
                        for item in islice(waiting_ids, UPCOMING_LIMIT)]
            queues.append(OperatorQueue(
                **ServiceResponse.from_summary(engine.service(service_id)).model_dump(),
                can_call=counter.status == CounterStatus.AVAILABLE and bool(upcoming),
                upcoming=upcoming,
            ))
        counters.append(OperatorCounter(
            **CounterResponse.from_counter(counter, current).model_dump(), queues=queues,
            branch_name=store.branches[counter.branch_id].name,
            handled={status: handled[identifier, status] for status in (Status.COMPLETED, Status.NO_SHOW)},
        ))
    return OperatorWorkspace(counters=counters)


def admin_workspace(conn: Connection, org: Organization, engine: QueueEngine) -> AdminWorkspace:
    store = engine.store
    assignments = conn.execute(
        """SELECT user_id, branch_id, counter_id FROM operator_assignments
           WHERE organization_id = %s ORDER BY user_id, counter_id""", (org.id,),
    )
    counters = [CounterResponse.model_validate(c) for c in store.counters.values()]
    operating = [c for c in counters if store.branches[c.branch_id].active
                 and c.status not in {CounterStatus.PAUSED, CounterStatus.CLOSED}]
    return AdminWorkspace(
        name=org.name, members=organization_members(conn, org.id),
        branches=[BranchRecord(id=b.id, name=b.name, location=b.location, active=b.active)
                  for b in store.branches.values()],
        services=[ServiceRecord(id=s.id, name=s.name, branch_id=s.branch_id, prefix=s.prefix,
                                minutes=s.minutes, description=s.description, accepting=s.accepting,
                                active=s.active, waiting=len(store.waiting[s.id]))
                  for s in store.services.values()],
        counters=counters, assignments=[AssignmentRecord(**row) for row in assignments],
        tokens={status: store.counts[status] for status in Status},
        operating_counters=len(operating),
        available_counters=sum(c.status == CounterStatus.AVAILABLE for c in operating),
    )


def save_branch(conn: Connection, engine: QueueEngine, org: UUID, data: BranchInput, identifier: UUID | None) -> UUID:
    store = engine.store
    if identifier is None:
        identifier = uuid4()
        conn.execute(
            "INSERT INTO branches (id, organization_id, name, location, active) VALUES (%s, %s, %s, %s, %s)",
            (identifier, org, data.name, data.location, data.active),
        )
    else:
        if identifier not in store.branches:
            raise MissingRecord("Branch not found.")
        if not data.active and any(t.branch_id == identifier and t.status not in TERMINAL
                                   for t in store.tokens.values()):
            raise QueueConflict("Finish or cancel active tokens before deactivating this branch.")
        conn.execute("UPDATE branches SET name = %s, location = %s, active = %s WHERE id = %s",
                     (data.name, data.location, data.active, identifier))
    return identifier


def save_service(conn: Connection, engine: QueueEngine, data: ServiceInput, identifier: UUID | None) -> UUID:
    store = engine.store
    if data.branch_id not in store.branches:
        raise MissingRecord("Branch not found.")
    if identifier is None:
        identifier = uuid4()
        conn.execute(
            """INSERT INTO services
               (id, branch_id, name, prefix, minutes, description, active, accepting, display_order)
               VALUES (%s, %s, %s, %s, %s, %s, true, %s, 0)""",
            (identifier, data.branch_id, data.name, data.prefix, data.minutes, data.description, data.accepting),
        )
    else:
        service = store.services.get(identifier)
        if not service:
            raise MissingRecord("Service not found.")
        if service.branch_id != data.branch_id:
            raise QueueConflict("A service cannot move to another branch.")
        if service.prefix != data.prefix and store.sequence[identifier]:
            raise QueueConflict("The token prefix cannot change after a token has been issued.")
        conn.execute(
            "UPDATE services SET name = %s, prefix = %s, minutes = %s, description = %s, accepting = %s WHERE id = %s",
            (data.name, data.prefix, data.minutes, data.description, data.accepting, identifier),
        )
    return identifier


def save_counter(conn: Connection, engine: QueueEngine, data: CounterInput, identifier: UUID | None) -> UUID:
    store = engine.store
    if data.branch_id not in store.branches:
        raise MissingRecord("Branch not found.")
    eligible = set(data.service_ids)
    if any(s not in store.services or store.services[s].branch_id != data.branch_id for s in eligible):
        raise MissingRecord("An eligible service was not found in this branch.")
    prior: set[UUID] = set()
    if identifier is None:
        identifier = uuid4()
        conn.execute(
            "INSERT INTO counters (id, branch_id, name, status, display_order) VALUES (%s, %s, %s, 'available', 0)",
            (identifier, data.branch_id, data.name),
        )
    else:
        counter = store.counters.get(identifier)
        if not counter:
            raise MissingRecord("Counter not found.")
        if counter.branch_id != data.branch_id:
            raise QueueConflict("A counter cannot move to another branch.")
        if counter.token_id and store.tokens[counter.token_id].service_id not in eligible:
            raise QueueConflict("Finish the assigned token before removing its service from this counter.")
        prior = set(counter.service_ids)
        removing = prior - eligible
        if any(t.counter_id == identifier and t.service_id in removing for t in store.tokens.values()):
            raise QueueConflict("This counter-service link is part of token history and must be kept.")
        for service_id in removing:
            if store.waiting[service_id] and not any(
                c.id != identifier and service_id in c.service_ids for c in store.counters.values()
            ):
                raise QueueConflict("Keep an eligible counter for every service with waiting tokens.")
        conn.execute("UPDATE counters SET name = %s WHERE id = %s", (data.name, identifier))
        for service_id in sorted(removing):
            conn.execute("DELETE FROM counter_services WHERE counter_id = %s AND service_id = %s",
                         (identifier, service_id))
    for service_id in sorted(eligible - prior):
        conn.execute(
            "INSERT INTO counter_services (counter_id, service_id, branch_id) VALUES (%s, %s, %s)",
            (identifier, service_id, data.branch_id),
        )
    return identifier
