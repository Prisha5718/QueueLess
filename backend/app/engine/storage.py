from collections import deque
from threading import Lock
from typing import Protocol, TypeVar
from uuid import UUID

from .models import Branch, Counter, CounterStatus, Organization, QueueEvent, Service, ServiceSession, Status, Token


class CatalogRecord(Protocol):
    @property
    def id(self) -> UUID: ...


T = TypeVar("T", bound=CatalogRecord)


def index_by_id(records: tuple[T, ...]) -> dict[UUID, T]:
    indexed = {record.id: record for record in records}
    if len(indexed) != len(records):
        raise ValueError("Catalog IDs must be unique within each record type.")
    return indexed


class MemoryStore:
    """Owns the catalog and the transaction boundary for this process."""

    def __init__(
        self,
        organizations: tuple[Organization, ...],
        branches: tuple[Branch, ...],
        services: tuple[Service, ...],
        counters: tuple[Counter, ...],
    ):
        self.organizations = index_by_id(organizations)
        self.branches = index_by_id(branches)
        self.services = index_by_id(services)
        self.counters = index_by_id(counters)
        if any(branch.organization_id not in self.organizations for branch in branches):
            raise ValueError("Every branch needs an existing organization.")
        if any(service.branch_id not in self.branches for service in services):
            raise ValueError("Every service needs an existing branch.")
        for counter in counters:
            if counter.branch_id not in self.branches or any(
                service_id not in self.services or self.services[service_id].branch_id != counter.branch_id
                for service_id in counter.service_ids
            ):
                raise ValueError("A counter can only serve its own branch.")
            if counter.token_id is not None or counter.status in {CounterStatus.RESERVED, CounterStatus.BUSY}:
                raise ValueError("Initial counters must be unassigned.")
        self.counters_by_service: dict[UUID, set[UUID]] = {service.id: set() for service in services}
        for counter in counters:
            for service_id in counter.service_ids:
                self.counters_by_service[service_id].add(counter.id)
        self.lock = Lock()
        self.waiting: dict[UUID, deque[UUID]] = {service.id: deque() for service in services}
        self.tokens: dict[UUID, Token] = {}
        self.active: set[tuple[UUID, UUID]] = set()
        self.sequence: dict[UUID, int] = dict.fromkeys(self.services, 0)
        self.sessions: dict[UUID, ServiceSession] = {}
        self.recent_durations: dict[UUID, deque[float]] = {
            service.id: deque(maxlen=10) for service in services
        }
        self.events: deque[QueueEvent] = deque(maxlen=100)
        self.counts: dict[Status, int] = dict.fromkeys(Status, 0)
