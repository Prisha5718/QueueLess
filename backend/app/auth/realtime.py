import asyncio
import hashlib
from collections.abc import AsyncGenerator, Callable
from datetime import datetime
from time import time
from uuid import UUID

from anyio import CapacityLimiter, to_thread
from fastapi import HTTPException
from pydantic import BaseModel
from starlette.requests import ClientDisconnect
from starlette.responses import StreamingResponse
from starlette.types import Message, Receive, Scope, Send

from ..engine.models import MissingRecord, Organization
from ..engine.service import QueueEngine
from ..persistence.database import Database, StorageUnavailable
from ..persistence.repository import load_store
from ..prediction.model import PredictionService
from .access import Role, assigned_counters, denied, organization_access
from .customer import customer_dashboard
from .identity import Identity, unauthenticated
from .workspaces import admin_workspace, operator_workspace

INTERVAL_SECONDS = 3
STREAM_LIMIT = 32
SUBJECT_LIMIT = 4
INBOX_LIMIT = 30
SEND_TIMEOUT_SECONDS = 15


class Notification(BaseModel):
    id: UUID
    kind: str
    token_id: UUID
    number: str
    counter_name: str | None
    created_at: datetime
    read_at: datetime | None


class Inbox(BaseModel):
    notifications: list[Notification]
    unread: int


def inbox(database: Database | None, org: UUID, user: UUID) -> Inbox:
    with organization_access(database, org, user, {Role.CUSTOMER}) as (conn, _, _):
        rows = conn.execute(
            """SELECT n.id, n.kind, n.token_id, t.number, c.name AS counter_name, n.created_at, n.read_at
               FROM customer_notifications n JOIN tokens t ON t.id = n.token_id
               LEFT JOIN counters c ON c.id = t.counter_id AND n.kind = 'called'
               WHERE n.organization_id = %s AND n.user_id = %s
               ORDER BY n.created_at DESC, n.id DESC LIMIT %s""", (org, user, INBOX_LIMIT),
        )
        unread = conn.execute(
            """SELECT count(*) AS total FROM customer_notifications
               WHERE organization_id = %s AND user_id = %s AND read_at IS NULL""", (org, user),
        ).fetchone()["total"]
        return Inbox(notifications=[Notification(**row) for row in rows], unread=unread)


def mark_read(database: Database | None, org: UUID, user: UUID, identifier: UUID | None) -> None:
    with organization_access(database, org, user, {Role.CUSTOMER}) as (conn, _, _):
        args = {"org": org, "user": user, "id": identifier}
        if identifier is not None and not conn.execute(
            """SELECT 1 FROM customer_notifications
               WHERE organization_id = %(org)s AND user_id = %(user)s AND id = %(id)s""", args,
        ).fetchone():
            raise MissingRecord("Notification not found.")
        conn.execute(
            """UPDATE customer_notifications SET read_at = clock_timestamp()
               WHERE organization_id = %(org)s AND user_id = %(user)s AND read_at IS NULL
               AND (%(id)s::uuid IS NULL OR id = %(id)s)""", args,
        )


def observe(
    database: Database, org: UUID, user: UUID, role: Role, previous: tuple | None,
    predictions: PredictionService = PredictionService(),
) -> tuple[tuple, str]:
    with database.transaction() as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        row = conn.execute(
            """SELECT o.id, o.name, o.description, o.active, COALESCE(r.revision, 0) AS revision,
                      array_agg(m.role) AS roles
               FROM organizations o JOIN organization_memberships m ON m.organization_id = o.id
               LEFT JOIN workspace_revisions r ON r.organization_id = o.id
               WHERE o.id = %s AND m.user_id = %s AND o.active AND NOT o.is_demo
               GROUP BY o.id, r.revision""", (org, user),
        ).fetchone()
        if not row:
            raise MissingRecord("Organization not found.")
        if role not in row.pop("roles"):
            raise denied()
        revision = row.pop("revision")
        # Read-state changes are relevant only to this inbox.
        unread = 0
        if role == Role.CUSTOMER:
            unread = conn.execute(
                """SELECT count(*) AS total FROM customer_notifications
                   WHERE organization_id = %s AND user_id = %s AND read_at IS NULL""", (org, user),
            ).fetchone()["total"]
        stamp = (revision, unread)
        if previous and stamp == previous[:2]:
            return stamp, previous[2]

        organization = Organization(**row)
        engine = QueueEngine(load_store(conn, organization))
        if role == Role.ADMIN:
            snapshot = admin_workspace(conn, organization, engine)
        elif role == Role.OPERATOR:
            snapshot = operator_workspace(engine, assigned_counters(conn, org, user))
        else:
            snapshot = customer_dashboard(engine, organization, user, predictions)
        digest = hashlib.sha256(snapshot.model_dump_json().encode()).hexdigest()
        return stamp, digest


class WorkspaceStream(StreamingResponse):
    def __init__(self, events: AsyncGenerator[str, None], release: Callable[[], None]):
        super().__init__(events, media_type="text/event-stream", headers={
            "Cache-Control": "no-store", "X-Accel-Buffering": "no",
        })
        self.events = events
        self.release = release

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        async def bounded_send(message: Message) -> None:
            await asyncio.wait_for(send(message), timeout=SEND_TIMEOUT_SECONDS)

        try:
            await super().__call__(scope, receive, bounded_send)
        except (ClientDisconnect, TimeoutError):
            # A disconnected or stalled client cannot keep an admission slot.
            pass
        finally:
            self.release()
            await self.events.aclose()


class StreamHub:
    """Bounded short reads of committed state. No persistent database session per stream."""

    def __init__(self, predictions: PredictionService = PredictionService()):
        self.predictions = predictions
        self.slots: dict[object, UUID] = {}
        self.reads = CapacityLimiter(4)

    async def open(self, database: Database | None, org: UUID, identity: Identity, role: Role) -> StreamingResponse:
        if database is None:
            raise StorageUnavailable("Live updates require PostgreSQL.")
        if identity.expires_at is None or identity.expires_at <= time():
            raise unauthenticated()
        if len(self.slots) >= STREAM_LIMIT or list(self.slots.values()).count(identity.id) >= SUBJECT_LIMIT:
            raise HTTPException(429, "Live connection limit reached.")
        slot = object()
        self.slots[slot] = identity.id

        def release() -> None:
            self.slots.pop(slot, None)

        try:
            stamp, digest = await to_thread.run_sync(
                observe, database, org, identity.id, role, None, self.predictions, limiter=self.reads,
            )
            if identity.expires_at <= time():
                raise unauthenticated()
        except BaseException:
            release()
            raise

        async def events():
            last_stamp, last_digest = stamp, digest
            try:
                yield "event: ready\ndata: {}\n\n"
                while True:
                    await asyncio.sleep(min(INTERVAL_SECONDS, max(0, identity.expires_at - time())))
                    if identity.expires_at <= time():
                        yield "event: expired\ndata: {}\n\n"
                        return
                    try:
                        next_stamp, next_digest = await to_thread.run_sync(
                            observe, database, org, identity.id, role, (*last_stamp, last_digest),
                            self.predictions, limiter=self.reads,
                        )
                    except (HTTPException, MissingRecord):
                        yield "event: revoked\ndata: {}\n\n"
                        return
                    except StorageUnavailable:
                        return
                    if identity.expires_at <= time():
                        yield "event: expired\ndata: {}\n\n"
                        return
                    if next_digest != last_digest or next_stamp[1] != last_stamp[1]:
                        yield "event: changed\ndata: {}\n\n"
                    else:
                        yield ": heartbeat\n\n"
                    last_stamp, last_digest = next_stamp, next_digest
            finally:
                release()

        return WorkspaceStream(events(), release)
