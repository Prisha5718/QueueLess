from collections import deque
from dataclasses import dataclass, replace
from enum import StrEnum
from threading import Lock
from uuid import UUID, uuid4


class Status(StrEnum):
    WAITING = "waiting"
    CANCELLED = "cancelled"


class QueueConflict(ValueError):
    pass


@dataclass(frozen=True)
class Token:
    id: UUID
    number: str
    status: Status
    position: int | None = None
    estimated_wait_minutes: int | None = None


class DemoQueue:
    """Temporary FIFO state for a single development process."""

    def __init__(self, counters: int = 2, service_minutes: int = 8):
        if counters < 0 or service_minutes < 1:
            raise ValueError("Invalid counter count or service duration.")
        self.counters = counters
        self.service_minutes = service_minutes
        self._waiting: deque[UUID] = deque()
        self._tokens: dict[UUID, Token] = {}
        self._owners: dict[UUID, UUID] = {}
        self._active: set[UUID] = set()
        self._lock = Lock()
        self._sequence = 0

    def waiting_count(self) -> int:
        with self._lock:
            return len(self._waiting)

    def _snapshot(self, token: Token) -> Token:
        if token.status is Status.CANCELLED:
            return token
        ahead = self._waiting.index(token.id)
        wait = ahead // self.counters * self.service_minutes if self.counters else None
        return replace(token, position=ahead + 1, estimated_wait_minutes=wait)

    def join(self, participant_id: UUID) -> Token:
        with self._lock:
            if participant_id in self._active:
                raise QueueConflict("This demo participant already has an active token.")
            self._sequence += 1
            token = Token(uuid4(), f"QLS-{self._sequence:03d}", Status.WAITING)
            self._tokens[token.id] = token
            self._owners[token.id] = participant_id
            self._active.add(participant_id)
            self._waiting.append(token.id)
            return self._snapshot(token)

    def get(self, token_id: UUID) -> Token:
        with self._lock:
            return self._snapshot(self._tokens[token_id])

    def cancel(self, token_id: UUID) -> Token:
        with self._lock:
            token = self._tokens[token_id]
            if token.status is not Status.WAITING:
                raise QueueConflict("Only waiting tokens can be cancelled.")
            self._waiting.remove(token_id)
            self._active.remove(self._owners.pop(token_id))
            cancelled = replace(token, status=Status.CANCELLED)
            self._tokens[token_id] = cancelled
            return cancelled
