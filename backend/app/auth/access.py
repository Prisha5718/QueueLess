from collections.abc import Iterator
from contextlib import contextmanager
from enum import StrEnum
from uuid import UUID

from fastapi import HTTPException
from psycopg import Connection

from ..engine.models import MissingRecord, Organization, QueueConflict
from ..persistence.database import Database, StorageUnavailable


class Role(StrEnum):
    CUSTOMER = "customer"
    OPERATOR = "operator"
    ADMIN = "organization_admin"


def denied() -> HTTPException:
    return HTTPException(403, "This action is outside your assigned permissions.")


def initialize_profile(conn: Connection, subject: UUID) -> None:
    conn.execute(
        "INSERT INTO user_profiles (id) VALUES (%s) ON CONFLICT (id) DO NOTHING", (subject,),
    )


@contextmanager
def organization_access(
    database: Database | None, organization_id: UUID, subject: UUID, allowed: set[Role], *, read_only: bool = False,
) -> Iterator[tuple[Connection, Organization, set[Role]]]:
    if database is None:
        raise StorageUnavailable("Protected queue operations require PostgreSQL.")
    with database.transaction() as conn:
        if read_only:
            conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        # Check membership before taking the shared queue lock, then recheck after acquiring it.
        scope = (organization_id, subject)
        if not conn.execute(
            "SELECT 1 FROM organization_memberships WHERE organization_id = %s AND user_id = %s LIMIT 1", scope,
        ).fetchone():
            raise MissingRecord("Organization not found.")
        organization = conn.execute(
            """SELECT id, name, description, active FROM organizations
               WHERE id = %s AND active AND NOT is_demo""" + ("" if read_only else " FOR UPDATE"), (organization_id,),
        ).fetchone()
        roles = {Role(row["role"]) for row in conn.execute(
            "SELECT role FROM organization_memberships WHERE organization_id = %s AND user_id = %s", scope,
        )}
        if not organization or not roles:
            raise MissingRecord("Organization not found.")
        if not roles.intersection(allowed):
            raise denied()
        yield conn, Organization(**organization), roles


def assigned_counters(conn: Connection, organization: UUID, subject: UUID) -> list[UUID]:
    rows = conn.execute(
        """SELECT a.counter_id FROM operator_assignments a JOIN branches b ON b.id = a.branch_id
           WHERE a.organization_id = %s AND a.user_id = %s AND b.active ORDER BY b.name, a.counter_id""",
        (organization, subject),
    )
    return [row["counter_id"] for row in rows]


def require_counter(conn: Connection, organization: UUID, subject: UUID, counter: UUID) -> None:
    if not conn.execute(
        """SELECT 1 FROM operator_assignments a JOIN branches b ON b.id = a.branch_id
           WHERE a.organization_id = %s AND a.user_id = %s AND a.counter_id = %s AND b.active""",
        (organization, subject, counter),
    ).fetchone():
        raise denied()


def require_profile(conn: Connection, subject: UUID) -> None:
    if not conn.execute("SELECT 1 FROM user_profiles WHERE id = %s", (subject,)).fetchone():
        raise MissingRecord("User profile not found.")


def protect_active_counter(conn: Connection, organization: UUID, user: UUID, counter: UUID | None = None) -> None:
    if conn.execute(
        """SELECT 1 FROM operator_assignments a
           JOIN tokens t ON t.organization_id = a.organization_id AND t.counter_id = a.counter_id
           WHERE a.organization_id = %(org)s AND a.user_id = %(user)s
             AND (%(counter)s::uuid IS NULL OR a.counter_id = %(counter)s)
             AND t.status IN ('called', 'in_service')
             AND NOT EXISTS (
                 SELECT 1 FROM operator_assignments other WHERE other.organization_id = a.organization_id
                     AND other.counter_id = a.counter_id AND other.user_id <> a.user_id
             ) LIMIT 1""", {"org": organization, "user": user, "counter": counter},
    ).fetchone():
        raise QueueConflict("Finish the active token or assign another operator before removing access.")


def change_membership(conn: Connection, organization: UUID, user: UUID, role: Role, enabled: bool) -> None:
    if enabled:
        require_profile(conn, user)
        conn.execute(
            """INSERT INTO organization_memberships (organization_id, user_id, role)
               VALUES (%s, %s, %s) ON CONFLICT DO NOTHING""", (organization, user, role),
        )
    else:
        if role == Role.OPERATOR:
            protect_active_counter(conn, organization, user)
        conn.execute(
            "DELETE FROM organization_memberships WHERE organization_id = %s AND user_id = %s AND role = %s",
            (organization, user, role),
        )


def change_assignment(
    conn: Connection, organization: UUID, user: UUID, branch: UUID, counter: UUID, enabled: bool,
) -> None:
    if not conn.execute(
        """SELECT 1 FROM counters c JOIN branches b ON b.id = c.branch_id
           WHERE c.id = %s AND b.id = %s AND b.organization_id = %s AND (b.active OR NOT %s)""", (counter, branch, organization, enabled),
    ).fetchone():
        raise MissingRecord("Counter not found in this branch.")
    if enabled:
        if not conn.execute(
            """SELECT 1 FROM organization_memberships
               WHERE organization_id = %s AND user_id = %s AND role = 'operator'""", (organization, user),
        ).fetchone():
            raise QueueConflict("The user needs an operator membership first.")
        conn.execute(
            """INSERT INTO operator_assignments (organization_id, branch_id, counter_id, user_id)
               VALUES (%s, %s, %s, %s) ON CONFLICT DO NOTHING""", (organization, branch, counter, user),
        )
    else:
        protect_active_counter(conn, organization, user, counter)
        conn.execute(
            """DELETE FROM operator_assignments
               WHERE organization_id = %s AND branch_id = %s AND counter_id = %s AND user_id = %s""",
            (organization, branch, counter, user),
        )


def provision_admin(database: Database, organization: UUID, user: UUID, name: str | None) -> None:
    with database.transaction() as conn:
        require_profile(conn, user)
        if name:
            conn.execute(
                """INSERT INTO organizations (id, name, description, active)
                   VALUES (%s, %s, '', true) ON CONFLICT (id) DO NOTHING""", (organization, name),
            )
        record = conn.execute(
            "SELECT name FROM organizations WHERE id = %s AND NOT is_demo AND active FOR UPDATE", (organization,),
        ).fetchone()
        if record is None:
            raise MissingRecord("Active private organization not found.")
        if name is not None and record["name"] != name:
            raise QueueConflict("The organization ID already belongs to a different name.")
        change_membership(conn, organization, user, Role.ADMIN, True)
