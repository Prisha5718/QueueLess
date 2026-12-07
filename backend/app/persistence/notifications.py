from itertools import islice
from uuid import UUID, uuid4

from psycopg import Connection

from ..engine.models import Status, Token
from ..engine.storage import MemoryStore

APPROACHING_AHEAD = 2


def record_changes(conn: Connection, store: MemoryStore, previous: dict[UUID, Token]) -> None:
    changed = [token for token in store.tokens.values() if token != previous.get(token.id)]
    if not changed:
        return
    scope = changed[0].organization_id
    if conn.execute("SELECT is_demo FROM organizations WHERE id = %s", (scope,)).fetchone()["is_demo"]:
        return

    def emit(token: Token, kind: str) -> None:
        conn.execute(
            """INSERT INTO customer_notifications (id, organization_id, user_id, token_id, kind)
               VALUES (%s, %s, %s, %s, %s) ON CONFLICT (token_id, kind) DO NOTHING""",
            (uuid4(), token.organization_id, token.participant_id, token.id, kind),
        )

    for token in changed:
        if token.id not in previous:
            emit(token, "joined")
        elif token.status != Status.WAITING:
            emit(token, token.status.value)
    for service in {token.service_id for token in changed}:
        for identifier in islice(store.waiting[service], APPROACHING_AHEAD + 1):
            emit(store.tokens[identifier], "approaching")
