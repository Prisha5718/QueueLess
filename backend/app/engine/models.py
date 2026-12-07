from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID


class Status(StrEnum):
    WAITING = "waiting"
    CALLED = "called"
    IN_SERVICE = "in_service"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    NO_SHOW = "no_show"


class CounterStatus(StrEnum):
    AVAILABLE = "available"
    RESERVED = "reserved"
    BUSY = "busy"
    PAUSED = "paused"
    CLOSED = "closed"


class CounterAction(StrEnum):
    PAUSE = "pause"
    RESUME = "resume"
    CLOSE = "close"
    REOPEN = "reopen"


class ServiceAction(StrEnum):
    START = "start"
    COMPLETE = "complete"
    NO_SHOW = "no-show"


class QueueConflict(ValueError):
    pass


class MissingRecord(LookupError):
    pass


@dataclass(frozen=True)
class Organization:
    id: UUID
    name: str
    description: str = ""
    active: bool = True


@dataclass(frozen=True)
class Branch:
    id: UUID
    organization_id: UUID
    name: str
    location: str = ""
    active: bool = True


@dataclass(frozen=True)
class Service:
    id: UUID
    branch_id: UUID
    name: str
    prefix: str
    minutes: int
    description: str = ""
    active: bool = True
    accepting: bool = True

    def __post_init__(self):
        if self.minutes < 1 or not self.prefix:
            raise ValueError("A service requires a positive duration and a token prefix.")


@dataclass(frozen=True)
class Counter:
    id: UUID
    branch_id: UUID
    name: str
    service_ids: tuple[UUID, ...]
    status: CounterStatus = CounterStatus.AVAILABLE
    token_id: UUID | None = None


@dataclass(frozen=True)
class Token:
    id: UUID
    number: str
    participant_id: UUID
    organization_id: UUID
    branch_id: UUID
    service_id: UUID
    status: Status
    created_at: datetime
    ordinal: int
    counter_id: UUID | None = None
    called_at: datetime | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    cancelled_at: datetime | None = None
    no_show_at: datetime | None = None


@dataclass(frozen=True)
class TokenView:
    token: Token
    position: int | None
    estimated_wait_minutes: int | None


@dataclass(frozen=True)
class QueueEvent:
    id: UUID
    kind: str
    timestamp: datetime
    service_id: UUID | None = None
    counter_id: UUID | None = None
    token_id: UUID | None = None
    token_number: str | None = None


@dataclass(frozen=True)
class ServiceSession:
    token_id: UUID
    service_id: UUID
    counter_id: UUID
    started_at: datetime
    completed_at: datetime | None = None
    duration_seconds: float | None = None


@dataclass(frozen=True)
class ServiceSummary:
    service: Service
    waiting: int
    available_counters: int
    operating_counters: int
    accepting: bool
