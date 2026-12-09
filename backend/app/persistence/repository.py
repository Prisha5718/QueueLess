from collections import defaultdict
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict, replace
from uuid import UUID

from psycopg import Connection

from ..engine.models import Branch, Counter, CounterStatus, Organization, QueueEvent, Service, ServiceSession, Status, Token
from ..engine.service import TERMINAL, QueueEngine
from ..engine.storage import MemoryStore
from .database import Database, StorageUnavailable
from .notifications import record_changes


class QueueRepository:
    """Run an engine operation against memory or an organization-scoped database transaction."""

    def __init__(self, prototype: QueueEngine, database: Database | None = None):
        self.prototype = prototype
        self.database = database
        self.organization_id = next(iter(prototype.store.organizations))

    @contextmanager
    def engine(self) -> Iterator[QueueEngine]:
        if self.database is None:
            yield self.prototype
            return
        with self.database.transaction() as conn:
            # All QueueLess writers for this organization take this lock before reading its state.
            row = conn.execute(
                """SELECT id, name, description, active FROM organizations
                   WHERE id = %s AND is_demo FOR UPDATE""", (self.organization_id,),
            ).fetchone()
            if row is None:
                raise StorageUnavailable("The database is missing the QueueLess demo seed.")
            with postgres_engine(conn, Organization(**row)) as engine:
                yield engine


@contextmanager
def postgres_engine(conn: Connection, organization: Organization, *, actor: UUID | None = None) -> Iterator[QueueEngine]:
    store = load_store(conn, organization)
    tokens, counters, sessions = store.tokens.copy(), store.counters.copy(), store.sessions.copy()
    event_ids = {event.id for event in store.events}
    now = conn.execute("SELECT clock_timestamp() AS now").fetchone()["now"]
    yield QueueEngine(store, clock=lambda: now)
    save_changes(conn, store, tokens, counters, sessions)
    record_changes(conn, store, tokens)
    for event in store.events:
        if event.id not in event_ids:
            conn.execute(
                """INSERT INTO queue_events (id, organization_id, kind, timestamp, service_id, counter_id, token_id, actor_user_id)
                   VALUES (%(id)s, %(organization_id)s, %(kind)s, %(timestamp)s,
                           %(service_id)s, %(counter_id)s, %(token_id)s, %(actor)s)""",
                {**asdict(event), "organization_id": organization.id, "actor": actor},
            )

def load_store(conn: Connection, organization: Organization) -> MemoryStore:
    scope = (organization.id,)
    branches = tuple(Branch(**row) for row in conn.execute(
        "SELECT id, organization_id, name, location, active FROM branches WHERE organization_id = %s ORDER BY name, id",
        scope,
    ))
    services = tuple(Service(**row) for row in conn.execute(
        """SELECT s.id, s.branch_id, s.name, s.prefix, s.minutes, s.description, s.active, s.accepting
           FROM services s JOIN branches b ON s.branch_id = b.id
           WHERE b.organization_id = %s ORDER BY s.display_order, s.id""", scope,
    ))
    assignments = defaultdict(list)
    for row in conn.execute(
        """SELECT x.counter_id, x.service_id FROM counter_services x
           JOIN branches b ON x.branch_id = b.id WHERE b.organization_id = %s ORDER BY x.service_id""", scope,
    ):
        assignments[row["counter_id"]].append(row["service_id"])
    counter_rows = list(conn.execute(
        """SELECT c.id, c.branch_id, c.name, c.status FROM counters c JOIN branches b ON c.branch_id = b.id
           WHERE b.organization_id = %s ORDER BY c.display_order, c.id""", scope,
    ))
    counters = tuple(
        Counter(row["id"], row["branch_id"], row["name"], tuple(assignments[row["id"]]))
        for row in counter_rows
    )
    store = MemoryStore((organization,), branches, services, counters)
    assigned: dict[UUID, Token] = {}
    for row in conn.execute(
        "SELECT * FROM tokens WHERE organization_id = %s ORDER BY service_id, ordinal", scope,
    ):
        row["status"] = Status(row["status"])
        token = Token(**row)
        store.tokens[token.id] = token
        store.sequence[token.service_id] = token.ordinal
        store.counts[token.status] += 1
        if token.status not in TERMINAL:
            store.active.add((token.service_id, token.participant_id))
        if token.status == Status.WAITING:
            store.waiting[token.service_id].append(token.id)
        if token.status in {Status.CALLED, Status.IN_SERVICE} and token.counter_id is not None:
            assigned[token.counter_id] = token
    for row in counter_rows:
        identifier = row["id"]
        token = assigned.get(identifier)
        status = CounterStatus(row["status"])
        if token:
            status = CounterStatus.RESERVED if token.status == Status.CALLED else CounterStatus.BUSY
        store.counters[identifier] = replace(
            store.counters[identifier], status=status, token_id=token.id if token else None,
        )

    for row in conn.execute(
        """SELECT s.token_id, s.service_id, s.counter_id, s.started_at, s.completed_at, s.duration_seconds
           FROM service_sessions s JOIN tokens t ON s.token_id = t.id
           WHERE t.organization_id = %s ORDER BY s.completed_at, t.ordinal""", scope,
    ):
        session = ServiceSession(**row)
        store.sessions[session.token_id] = session
        if session.duration_seconds:
            store.recent_durations[session.service_id].append(session.duration_seconds)
    events = conn.execute(
        """SELECT e.id, e.kind, e.timestamp, e.service_id, e.counter_id, e.token_id, t.number AS token_number
           FROM queue_events e LEFT JOIN tokens t ON e.token_id = t.id
           WHERE e.organization_id = %s ORDER BY e.ordinal DESC LIMIT 100""", scope,
    ).fetchall()
    store.events.extend(QueueEvent(**row) for row in reversed(events))
    return store


def save_changes(
    conn: Connection, store: MemoryStore,
    tokens: dict[UUID, Token], counters: dict[UUID, Counter], sessions: dict[UUID, ServiceSession],
) -> None:
    for identifier, token in store.tokens.items():
        previous = tokens.get(identifier)
        if token == previous:
            continue
        record = asdict(token)
        if previous is None:
            conn.execute(
                """INSERT INTO tokens (id, number, ordinal, participant_id, organization_id, branch_id, service_id,
                                       status, created_at)
                   VALUES (%(id)s, %(number)s, %(ordinal)s, %(participant_id)s, %(organization_id)s,
                           %(branch_id)s, %(service_id)s, %(status)s, %(created_at)s)""",
                record,
            )
        else:
            conn.execute(
                """UPDATE tokens SET status = %(status)s, counter_id = %(counter_id)s, called_at = %(called_at)s,
                       started_at = %(started_at)s, completed_at = %(completed_at)s, cancelled_at = %(cancelled_at)s,
                       no_show_at = %(no_show_at)s WHERE id = %(id)s""", record,
            )
    for identifier, counter in store.counters.items():
        state = idle_status(counter.status)
        if state != idle_status(counters[identifier].status):
            conn.execute("UPDATE counters SET status = %s WHERE id = %s", (state, identifier))
    for identifier, session in store.sessions.items():
        if session != sessions.get(identifier):
            conn.execute(
                """INSERT INTO service_sessions (token_id, service_id, counter_id, started_at, completed_at, duration_seconds)
                   VALUES (%(token_id)s, %(service_id)s, %(counter_id)s, %(started_at)s,
                           %(completed_at)s, %(duration_seconds)s)
                   ON CONFLICT (token_id) DO UPDATE SET completed_at = EXCLUDED.completed_at,
                       duration_seconds = EXCLUDED.duration_seconds""", asdict(session),
            )


def idle_status(status: CounterStatus) -> CounterStatus:
    if status in {CounterStatus.RESERVED, CounterStatus.BUSY}:
        return CounterStatus.AVAILABLE
    return status
