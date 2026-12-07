from dataclasses import asdict, dataclass
from uuid import UUID

from ..engine.service import QueueEngine

SCHEMA_VERSION = 1


@dataclass(frozen=True)
class Features:
    ahead: int
    operating: int
    available: int
    configured_minutes: int
    typical_minutes: float
    baseline_seconds: int | None

    def vector(self) -> tuple[float, ...]:
        return (
            self.ahead, self.operating, self.available, self.configured_minutes,
            self.typical_minutes, (self.baseline_seconds or 0) / 60,
        )

    def record(self) -> dict:
        return asdict(self)


def capture(engine: QueueEngine, service: UUID) -> Features:
    summary = engine.service(service)
    baseline = engine.queue_estimate(service)
    return Features(
        summary.waiting, summary.operating_counters, summary.available_counters, summary.service.minutes,
        engine.typical_service_seconds(service) / 60, None if baseline is None else baseline * 60,
    )
