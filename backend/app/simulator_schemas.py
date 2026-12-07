from datetime import datetime
from uuid import UUID
from typing import Literal

from pydantic import BaseModel, ConfigDict, UUID4

from .engine.models import Branch, Counter, CounterStatus, Organization, QueueEvent, ServiceSummary, Status, Token, TokenView


class JoinRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    participant_id: UUID4


class CallRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    service_id: UUID


class ActionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token_id: UUID4


class ServiceResponse(BaseModel):
    id: UUID
    branch_id: UUID
    name: str
    description: str
    default_minutes: int
    waiting: int
    available_counters: int
    operating_counters: int
    accepting: bool

    @classmethod
    def from_summary(cls, summary: ServiceSummary):
        service = summary.service
        return cls(
            id=service.id, branch_id=service.branch_id, name=service.name,
            description=service.description, default_minutes=service.minutes,
            waiting=summary.waiting, available_counters=summary.available_counters,
            operating_counters=summary.operating_counters, accepting=summary.accepting,
        )


class TokenResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    number: str
    organization_id: UUID
    branch_id: UUID
    service_id: UUID
    status: Status
    counter_id: UUID | None
    created_at: datetime
    called_at: datetime | None
    started_at: datetime | None
    completed_at: datetime | None
    cancelled_at: datetime | None
    no_show_at: datetime | None
    position: int | None = None
    estimated_wait_minutes: int | None = None

    @classmethod
    def from_view(cls, view: TokenView):
        return cls.model_validate(view.token).model_copy(update={
            "position": view.position, "estimated_wait_minutes": view.estimated_wait_minutes,
        })


class AssignedToken(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    number: str
    service_id: UUID
    status: Status


class CounterResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    branch_id: UUID
    name: str
    service_ids: tuple[UUID, ...]
    status: CounterStatus
    token: AssignedToken | None = None

    @classmethod
    def from_counter(cls, counter: Counter, token: Token | None = None):
        return cls.model_validate(counter).model_copy(update={
            "token": AssignedToken.model_validate(token) if token else None,
        })


class Statistics(BaseModel):
    tokens: dict[Status, int]
    available_counters: int


class Dashboard(BaseModel):
    storage: Literal["memory", "postgres"]
    organization: Organization
    branch: Branch
    services: list[ServiceResponse]
    counters: list[CounterResponse]
    statistics: Statistics
    events: list[QueueEvent]
