"""Compatibility adapter for the original salon demo."""
from dataclasses import dataclass
from uuid import UUID

from .engine.catalog import build_salon
from .engine.models import QueueConflict as QueueConflict
from .engine.models import Status, TokenView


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
    def __init__(self, counters: int = 2, service_minutes: int = 8):
        self.counters = counters
        self.service_minutes = service_minutes
        self.engine, self.service_id = build_salon(counters, service_minutes)

    def waiting_count(self) -> int:
        return self.engine.service(self.service_id).waiting

    def snapshot(self, token_id: UUID | None) -> tuple[int, Token | None]:
        summary, view = self.engine.queue_snapshot(self.service_id, token_id)
        return summary.waiting, legacy_token(view) if view else None

    def join(self, participant_id: UUID) -> Token:
        return legacy_token(self.engine.join(self.service_id, participant_id))

    def get(self, token_id: UUID) -> Token:
        return legacy_token(self.engine.token(token_id))

    def cancel(self, token_id: UUID) -> Token:
        return legacy_token(self.engine.cancel(token_id))
