from collections.abc import Callable, Mapping
from dataclasses import replace
from datetime import UTC, datetime
from heapq import heapify, heapreplace
from math import ceil
from typing import TypeVar
from uuid import UUID, uuid4

from .models import (
    Counter, CounterAction, CounterStatus, MissingRecord, QueueConflict, QueueEvent, Service,
    ServiceAction, ServiceSession, ServiceSummary, Status, Token, TokenView,
)
from .storage import MemoryStore

TOKEN_TRANSITIONS = {
    Status.WAITING: {Status.CALLED, Status.CANCELLED},
    Status.CALLED: {Status.IN_SERVICE, Status.NO_SHOW, Status.CANCELLED},
    Status.IN_SERVICE: {Status.COMPLETED},
}
COUNTER_TRANSITIONS = {
    CounterAction.PAUSE: ({CounterStatus.AVAILABLE}, CounterStatus.PAUSED),
    CounterAction.RESUME: ({CounterStatus.PAUSED}, CounterStatus.AVAILABLE),
    CounterAction.CLOSE: ({CounterStatus.AVAILABLE, CounterStatus.PAUSED}, CounterStatus.CLOSED),
    CounterAction.REOPEN: ({CounterStatus.CLOSED}, CounterStatus.AVAILABLE),
}
SERVICE_ACTIONS = {
    ServiceAction.START: Status.IN_SERVICE,
    ServiceAction.COMPLETE: Status.COMPLETED,
    ServiceAction.NO_SHOW: Status.NO_SHOW,
}
TIMESTAMPS = {
    Status.CALLED: "called_at",
    Status.IN_SERVICE: "started_at",
    Status.COMPLETED: "completed_at",
    Status.CANCELLED: "cancelled_at",
    Status.NO_SHOW: "no_show_at",
}
TERMINAL = {Status.COMPLETED, Status.CANCELLED, Status.NO_SHOW}

CounterView = tuple[Counter, Token | None]
DashboardSnapshot = tuple[list[ServiceSummary], list[CounterView], dict[Status, int], list[QueueEvent]]


T = TypeVar("T")


def require(records: Mapping[UUID, T], identifier: UUID, name: str) -> T:
    try:
        return records[identifier]
    except KeyError:
        raise MissingRecord(f"{name} not found.") from None


class QueueEngine:
    def __init__(self, store: MemoryStore, clock: Callable[[], datetime] | None = None):
        self.store = store
        self.clock = clock or (lambda: datetime.now(UTC))

    def _enabled(self, service: Service) -> bool:
        branch = self.store.branches[service.branch_id]
        return service.active and branch.active and self.store.organizations[branch.organization_id].active

    def _counters(self, service_id: UUID) -> list[Counter]:
        return [self.store.counters[c] for c in self.store.counters_by_service[service_id]]

    def _duration(self, service_id: UUID) -> float:
        samples = self.store.recent_durations[service_id]
        return sum(samples) / len(samples) if len(samples) >= 3 else self.store.services[service_id].minutes * 60

    def typical_service_seconds(self, service_id: UUID) -> float:
        with self.store.lock:
            return self._duration(service_id)

    def _remaining(self, counter: Counter, now: datetime) -> float:
        if counter.token_id is None:
            return 0
        token = self.store.tokens[counter.token_id]
        duration = self._duration(token.service_id)
        if token.started_at is None:
            return duration
        return max(0, duration - (now - token.started_at).total_seconds())

    def _view(self, token: Token, now: datetime) -> TokenView:
        if token.status != Status.WAITING:
            return TokenView(token, None, None)
        ahead = self.store.waiting[token.service_id].index(token.id)
        service = self.store.services[token.service_id]
        return TokenView(token, ahead + 1, self._estimated_wait(service, ahead, now))

    def _estimated_wait(self, service: Service, ahead: int, now: datetime) -> int | None:
        times = [
            self._remaining(counter, now) for counter in self._counters(service.id)
            if counter.status not in {CounterStatus.PAUSED, CounterStatus.CLOSED}
        ] if self._enabled(service) else []
        if not times:
            return None
        heapify(times)
        duration = self._duration(service.id)
        for _ in range(ahead):
            heapreplace(times, times[0] + duration)
        return ceil(times[0] / 60)

    def queue_estimate(self, service_id: UUID) -> int | None:
        """Estimate the wait for a new arrival at the tail of this service queue."""
        with self.store.lock:
            service = require(self.store.services, service_id, "Service")
            if not service.accepting:
                return None
            return self._estimated_wait(service, len(self.store.waiting[service_id]), self.clock())

    def _event(self, kind: str, now: datetime, token: Token | None = None, counter: Counter | None = None) -> None:
        self.store.events.append(QueueEvent(
            uuid4(), kind, now,
            service_id=token.service_id if token else None,
            counter_id=counter.id if counter else None,
            token_id=token.id if token else None,
            token_number=token.number if token else None,
        ))

    def _transition(self, token: Token, status: Status, now: datetime, counter: Counter | None = None) -> Token:
        if status not in TOKEN_TRANSITIONS.get(token.status, set()):
            raise QueueConflict(f"Cannot move a {token.status.value} token to {status.value}.")
        updated = replace(token, status=status, **{TIMESTAMPS[status]: now})
        if counter is not None:
            updated = replace(updated, counter_id=counter.id)
            counter_status = {
                Status.CALLED: CounterStatus.RESERVED,
                Status.IN_SERVICE: CounterStatus.BUSY,
            }.get(status, CounterStatus.AVAILABLE)
            self.store.counters[counter.id] = replace(
                counter, status=counter_status, token_id=None if status in TERMINAL else token.id,
            )
        if status == Status.IN_SERVICE and counter is not None:
            self.store.sessions[token.id] = ServiceSession(token.id, token.service_id, counter.id, now)
        elif status == Status.COMPLETED:
            session = self.store.sessions[token.id]
            duration = max(0, (now - session.started_at).total_seconds())
            self.store.sessions[token.id] = replace(session, completed_at=now, duration_seconds=duration)
            if duration > 0:
                self.store.recent_durations[token.service_id].append(duration)
        if status in TERMINAL:
            self.store.active.remove((token.service_id, token.participant_id))
        self.store.tokens[token.id] = updated
        self.store.counts[token.status] -= 1
        self.store.counts[status] += 1
        self._event(status.value, now, updated, counter)
        return updated

    def join(self, service_id: UUID, participant_id: UUID) -> TokenView:
        with self.store.lock:
            service = require(self.store.services, service_id, "Service")
            if not self._enabled(service) or not service.accepting:
                raise QueueConflict("This service is not accepting customers.")
            key = (service_id, participant_id)
            if key in self.store.active:
                raise QueueConflict("This participant already has an active token for the service.")
            now = self.clock()
            self.store.sequence[service_id] += 1
            branch = self.store.branches[service.branch_id]
            token = Token(
                uuid4(), f"{service.prefix}-{self.store.sequence[service_id]:03d}", participant_id,
                branch.organization_id, branch.id, service_id, Status.WAITING, now, self.store.sequence[service_id],
            )
            self.store.tokens[token.id] = token
            self.store.waiting[service_id].append(token.id)
            self.store.active.add(key)
            self.store.counts[Status.WAITING] += 1
            self._event("joined", now, token)
            return self._view(token, now)

    def token(self, token_id: UUID) -> TokenView:
        with self.store.lock:
            return self._view(require(self.store.tokens, token_id, "Token"), self.clock())

    def cancel(self, token_id: UUID) -> TokenView:
        with self.store.lock:
            token = require(self.store.tokens, token_id, "Token")
            counter = self.store.counters[token.counter_id] if token.status == Status.CALLED else None
            now = self.clock()
            updated = self._transition(token, Status.CANCELLED, now, counter)
            if token.status == Status.WAITING:
                self.store.waiting[token.service_id].remove(token.id)
            return TokenView(updated, None, None)

    def call_next(self, counter_id: UUID, service_id: UUID) -> TokenView | None:
        with self.store.lock:
            counter = require(self.store.counters, counter_id, "Counter")
            service = require(self.store.services, service_id, "Service")
            if service_id not in counter.service_ids or not self._enabled(service):
                raise QueueConflict("This counter cannot call that service.")
            if counter.status != CounterStatus.AVAILABLE:
                raise QueueConflict("This counter is not available.")
            waiting = self.store.waiting[service_id]
            if not waiting:
                return None
            now = self.clock()
            token = self.store.tokens[waiting[0]]
            updated = self._transition(token, Status.CALLED, now, counter)
            waiting.popleft()
            return TokenView(updated, None, None)

    def serve(self, counter_id: UUID, token_id: UUID, action: ServiceAction) -> TokenView:
        with self.store.lock:
            counter = require(self.store.counters, counter_id, "Counter")
            token = require(self.store.tokens, token_id, "Token")
            if counter.token_id != token.id:
                raise QueueConflict("This token is no longer assigned to the counter.")
            updated = self._transition(token, SERVICE_ACTIONS[action], self.clock(), counter)
            return TokenView(updated, None, None)

    def change_counter(self, counter_id: UUID, action: CounterAction) -> Counter:
        with self.store.lock:
            counter = require(self.store.counters, counter_id, "Counter")
            allowed, status = COUNTER_TRANSITIONS[action]
            if counter.status not in allowed:
                raise QueueConflict(f"Cannot {action.value} a {counter.status.value} counter.")
            updated = replace(counter, status=status)
            self.store.counters[counter_id] = updated
            self._event(f"counter_{action.value}", self.clock(), counter=updated)
            return updated

    def _summary(self, service: Service) -> ServiceSummary:
        counters = self._counters(service.id)
        return ServiceSummary(
            service, len(self.store.waiting[service.id]),
            sum(c.status == CounterStatus.AVAILABLE for c in counters),
            sum(c.status not in {CounterStatus.PAUSED, CounterStatus.CLOSED} for c in counters),
            self._enabled(service) and service.accepting,
        )

    def service(self, service_id: UUID) -> ServiceSummary:
        with self.store.lock:
            return self._summary(require(self.store.services, service_id, "Service"))

    def queue_snapshot(self, service_id: UUID, token_id: UUID | None) -> tuple[ServiceSummary, TokenView | None]:
        with self.store.lock:
            service = require(self.store.services, service_id, "Service")
            token = self.store.tokens.get(token_id) if token_id else None
            view = self._view(token, self.clock()) if token and token.service_id == service_id else None
            return self._summary(service), view

    def _counter_view(self, counter: Counter) -> CounterView:
        return counter, self.store.tokens.get(counter.token_id) if counter.token_id else None

    def counter(self, counter_id: UUID) -> CounterView:
        with self.store.lock:
            return self._counter_view(require(self.store.counters, counter_id, "Counter"))

    def dashboard(self) -> DashboardSnapshot:
        with self.store.lock:
            return (
                [self._summary(service) for service in self.store.services.values()],
                [self._counter_view(counter) for counter in self.store.counters.values()],
                self.store.counts.copy(),
                list(reversed(self.store.events)),
            )
