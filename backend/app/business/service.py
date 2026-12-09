import hashlib
import hmac
import secrets
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import HTTPException
from psycopg import Connection
from pydantic import BaseModel, ConfigDict, StringConstraints

from ..auth.access import Role, change_membership, denied, initialize_profile
from ..engine.models import MissingRecord, Organization, QueueConflict
from ..engine.service import QueueEngine
from ..persistence.repository import load_store
from ..persistence.database import Database

Category = Literal["Salon", "Clinic", "Bank", "Education", "Public service", "Other"]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]


class BusinessInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Title
    category: Category
    description: Description = ""


ActivationCode = Annotated[str, StringConstraints(strip_whitespace=True, min_length=40, max_length=150)]


class ActivationInput(BusinessInput):
    code: ActivationCode


class ActivationCheck(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: ActivationCode


class Publication(BaseModel):
    model_config = ConfigDict(extra="forbid")
    published: bool
    enrollment_open: bool


def issue_code(conn: Connection, hours: int, email: str | None, target: UUID | None = None) -> str:
    if not 1 <= hours <= 168 or (target and not email):
        raise ValueError("Activation requires a valid expiration and invitations require an email.")
    identifier, secret = uuid4(), secrets.token_urlsafe(32)
    conn.execute(
        """INSERT INTO business_activation_codes (id,digest,expires_at,intended_email,target_organization_id)
           VALUES (%s,%s,clock_timestamp() + %s * interval '1 hour',%s,%s)""",
        (identifier, hashlib.sha256(secret.encode()).digest(), hours, email.casefold() if email else None, target),
    )
    return f"{identifier}.{secret}"


def issue(database: Database, hours: int, email: str | None) -> str:
    with database.transaction() as conn:
        return issue_code(conn, hours, email)


def limit_attempts(database: Database, user: UUID) -> None:
    with database.transaction() as conn:
        initialize_profile(conn, user)
        attempts = conn.execute(
            """INSERT INTO activation_attempts VALUES (%s, clock_timestamp(), 1)
               ON CONFLICT (user_id) DO UPDATE SET
               attempts = CASE WHEN activation_attempts.window_start < clock_timestamp() - interval '1 minute'
                   THEN 1 ELSE least(6, activation_attempts.attempts + 1) END,
               window_start = CASE WHEN activation_attempts.window_start < clock_timestamp() - interval '1 minute'
                   THEN clock_timestamp() ELSE activation_attempts.window_start END
               RETURNING attempts""", (user,),
        ).fetchone()["attempts"]
    if attempts > 5:
        raise HTTPException(429, "Too many activation attempts. Try again in a minute.")

def checked_code(conn: Connection, code: str, user: UUID, email: str, *, lock: bool = False) -> dict:
    invalid = HTTPException(400, "This activation code could not be used.")
    try:
        raw_id, secret = code.split(".", 1)
        identifier = UUID(raw_id)
    except ValueError:
        raise invalid from None
    digest = hashlib.sha256(secret.encode()).digest()
    row = conn.execute(
        """SELECT *, expires_at > clock_timestamp() AS current FROM business_activation_codes
           WHERE id = %s""" + (" FOR UPDATE" if lock else ""), (identifier,),
    ).fetchone()
    if not hmac.compare_digest(bytes(row["digest"]) if row else bytes(32), digest) or row is None:
        raise invalid
    if row["revoked_at"] or (row["intended_email"] and row["intended_email"] != email.casefold()):
        raise invalid
    if row["redeemed_at"]:
        if row["redeemed_by"] != user:
            raise invalid
    elif not row["current"]:
        raise invalid
    return row


def check_activation(database: Database, user: UUID, email: str, code: str) -> None:
    limit_attempts(database, user)
    with database.transaction() as conn:
        checked_code(conn, code, user, email)


def create_business(conn: Connection, user: UUID, data: BusinessInput) -> UUID:
    organization = uuid4()
    conn.execute("INSERT INTO organizations (id,name,description,active) VALUES (%s,%s,%s,true)",
                 (organization, data.name, data.description))
    conn.execute("INSERT INTO business_profiles (organization_id,category,description) VALUES (%s,%s,%s)",
                 (organization, data.category, data.description))
    for role in (Role.ADMIN, Role.OPERATOR):
        change_membership(conn, organization, user, role, True)
    return organization


def redeem_locked(conn: Connection, row: dict, user: UUID, data: BusinessInput) -> UUID:
    if row["redeemed_at"]:
        return row["organization_id"]
    organization = row["target_organization_id"]
    if organization:
        target = conn.execute(
            """SELECT name FROM organizations WHERE id=%s AND active AND NOT is_demo FOR UPDATE""",
            (organization,),
        ).fetchone()
        if not target or target["name"].casefold() != data.name.casefold():
            raise HTTPException(400, "This activation code could not be used.")
        change_membership(conn, organization, user, Role.OPERATOR, True)
    else:
        organization = create_business(conn, user, data)
    conn.execute(
        """UPDATE business_activation_codes SET redeemed_at=clock_timestamp(), redeemed_by=%s, organization_id=%s
           WHERE id=%s""", (user, organization, row["id"]),
    )
    return organization


def redeem(database: Database, user: UUID, email: str, data: ActivationInput) -> UUID:
    limit_attempts(database, user)
    with database.transaction() as conn:
        row = checked_code(conn, data.code, user, email, lock=True)
        return redeem_locked(conn, row, user, data)


def publish(conn: Connection, organization: UUID, data: Publication) -> None:
    if data.enrollment_open and not data.published:
        raise QueueConflict("Publish the business before opening enrollment.")
    if data.published and not conn.execute(
        """SELECT 1 FROM branches b JOIN services s ON s.branch_id=b.id
           JOIN counter_services cs ON cs.service_id=s.id
           WHERE b.organization_id=%s AND b.active AND s.active AND s.accepting LIMIT 1""", (organization,),
    ).fetchone():
        raise QueueConflict("Configure an active branch, an accepting service, and an eligible counter before publishing.")
    if conn.execute(
        "UPDATE business_profiles SET published=%s,enrollment_open=%s WHERE organization_id=%s",
        (data.published, data.enrollment_open, organization),
    ).rowcount != 1:
        raise MissingRecord("Set up a business profile before publishing.")


def lock_enrollment(conn: Connection, organization: UUID, user: UUID) -> Organization:
    row = conn.execute(
        """SELECT id,name,description,active FROM organizations
           WHERE id=%s AND active AND NOT is_demo FOR UPDATE""", (organization,),
    ).fetchone()
    if row is None or not conn.execute(
        "SELECT 1 FROM business_profiles WHERE organization_id=%s AND published AND enrollment_open", (organization,),
    ).fetchone():
        raise MissingRecord("This business is not accepting public enrollment.")
    initialize_profile(conn, user)
    if not conn.execute(
        """SELECT 1 FROM organization_memberships
           WHERE organization_id=%s AND user_id=%s AND role='customer'""", (organization, user),
    ).fetchone():
        if conn.execute("SELECT 1 FROM public_enrollments WHERE organization_id=%s AND user_id=%s",
                        (organization, user)).fetchone():
            raise denied()
        change_membership(conn, organization, user, Role.CUSTOMER, True)
        conn.execute("INSERT INTO public_enrollments VALUES (%s,%s)", (organization, user))
    return Organization(**row)


def discover(conn: Connection, q: str = "", location: str = "", category: str = "",
             offset: int = 0, identifier: UUID | None = None, open_only: bool = False) -> dict:
    q, location, category = q.strip(), location.strip(), category.strip()
    projection = """SELECT o.id,o.name,p.category,p.description,p.enrollment_open
                    FROM business_profiles p JOIN organizations o ON o.id=p.organization_id
                    WHERE p.published AND o.active AND NOT o.is_demo"""
    if identifier is not None:
        business = conn.execute(projection + " AND o.id=%s", (identifier,)).fetchone()
        if not business:
            raise MissingRecord("Business not found.")
        business["branches"] = list(conn.execute(
            "SELECT id,name,location FROM branches WHERE organization_id=%s AND active ORDER BY name,id LIMIT 101",
            (identifier,),
        ))
        business["services"] = list(conn.execute(
            """SELECT s.id,s.branch_id,s.name,s.description,s.accepting,
                      (SELECT count(*) FROM counter_services cs JOIN counters c ON c.id=cs.counter_id
                       WHERE cs.service_id=s.id AND c.status='available') AS available_counters,
                      (SELECT count(*) FROM counter_services cs JOIN counters c ON c.id=cs.counter_id
                       WHERE cs.service_id=s.id AND c.status NOT IN ('closed','paused')) AS operating_counters,
                      (SELECT count(*) FROM tokens t WHERE t.organization_id=b.organization_id
                       AND t.service_id=s.id AND t.status='waiting') AS waiting
               FROM services s JOIN branches b ON b.id=s.branch_id
               WHERE b.organization_id=%s AND b.active AND s.active
               ORDER BY b.name,b.id,s.display_order,s.id LIMIT 301""", (identifier,),
        ))
        business["truncated"] = len(business["branches"]) > 100 or len(business["services"]) > 300
        business["branches"] = business["branches"][:100]
        business["services"] = business["services"][:300]
        # Avoid reconstructing an unbounded tenant history on an anonymous endpoint.
        bounded = not conn.execute(
            "SELECT 1 FROM tokens WHERE organization_id=%s OFFSET 5000 LIMIT 1", (identifier,),
        ).fetchone()
        engine = None
        if bounded and business["services"]:
            organization = Organization(identifier, business["name"], business["description"], True)
            instant = conn.execute("SELECT clock_timestamp() AS now").fetchone()["now"]
            engine = QueueEngine(load_store(conn, organization), clock=lambda: instant)
        for service in business["services"]:
            service["estimated_wait_minutes"] = engine.queue_estimate(service["id"]) if engine else None
        return business
    rows = list(conn.execute(
        projection + """ AND (%(category)s='' OR p.category=%(category)s)
                         AND (NOT %(open)s OR p.enrollment_open)
                         AND EXISTS (
                             SELECT 1 FROM branches b WHERE b.organization_id=o.id AND b.active
                             AND (%(location)s='' OR strpos(lower(b.location),lower(%(location)s))>0)
                             AND (%(q)s='' OR strpos(lower(o.name),lower(%(q)s))>0
                                  OR strpos(lower(b.name),lower(%(q)s))>0
                                  OR strpos(lower(b.location),lower(%(q)s))>0
                                  OR EXISTS (SELECT 1 FROM services s WHERE s.branch_id=b.id AND s.active
                                             AND strpos(lower(s.name),lower(%(q)s))>0))
                             AND (NOT %(open)s OR EXISTS (
                                 SELECT 1 FROM services s WHERE s.branch_id=b.id AND s.active AND s.accepting
                             )))
                         ORDER BY lower(o.name),o.id LIMIT 21 OFFSET %(offset)s""",
        {"category": category, "location": location, "q": q, "offset": offset, "open": open_only},
    ))
    if rows:
        branches = conn.execute(
            """SELECT DISTINCT ON (organization_id) organization_id, name, location
               FROM branches WHERE organization_id = ANY(%s) AND active
                 AND (%s='' OR strpos(lower(location),lower(%s))>0)
               ORDER BY organization_id, name, id""", ([row["id"] for row in rows[:20]], location, location),
        )
        by_org = {row["organization_id"]: {"name": row["name"], "location": row["location"]} for row in branches}
        for row in rows[:20]:
            row["branch"] = by_org.get(row["id"])
    return {"businesses": rows[:20], "more": len(rows) > 20 and offset < 2000}
