"""Compatibility adapter for the original salon demo."""
from dataclasses import dataclass
from uuid import UUID

from .engine.catalog import build_salon
from .engine.models import QueueConflict as QueueConflict
from .engine.models import Status, TokenView
from .persistence.database import Database
from .persistence.repository import QueueRepository


@dataclass(frozen=True)
class Token:
    id: UUID
    number: str
    status: Status
    position: int | None = None
    estimated_wait_minutes: int | None = None


def legacy_token(view: TokenView) -> Token:
    return Token(view.token.id, view.token.number, view.token.status, view.position, view.estimated_wait_minutes)


class DemoQueue:
    def __init__(self, counters: int = 2, service_minutes: int = 8, database: Database | None = None):
        self.counters = counters
        self.service_minutes = service_minutes
        engine, self.service_id = build_salon(counters, service_minutes)
        self.repository = QueueRepository(engine, database)

    def waiting_count(self) -> int:
        with self.repository.engine() as engine:
            return engine.service(self.service_id).waiting

    def snapshot(self, token_id: UUID | None) -> tuple[int, Token | None]:
        with self.repository.engine() as engine:
            summary, view = engine.queue_snapshot(self.service_id, token_id)
            return summary.waiting, legacy_token(view) if view else None

    def join(self, participant_id: UUID) -> Token:
        with self.repository.engine() as engine:
            return legacy_token(engine.join(self.service_id, participant_id))

    def get(self, token_id: UUID) -> Token:
        with self.repository.engine() as engine:
            return legacy_token(engine.token(token_id))

    def cancel(self, token_id: UUID) -> Token:
        with self.repository.engine() as engine:
            return legacy_token(engine.cancel(token_id))
