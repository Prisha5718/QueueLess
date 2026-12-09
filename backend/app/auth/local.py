import hashlib
import hmac
import secrets
from datetime import datetime, timezone
from time import time
from uuid import UUID, uuid4

import jwt
from fastapi import APIRouter, HTTPException
from psycopg import Connection
from pydantic import BaseModel, ConfigDict, Field

from ..business.service import BusinessInput, Title, checked_code, redeem_locked

from ..persistence.database import Database
from .access import initialize_profile
from .identity import Identity, unauthenticated

ISSUER = "queueless-local"


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=5, max_length=254, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
    password: str = Field(min_length=10, max_length=128)


class Registration(Credentials):
    full_name: str = Field(default="", max_length=100)


class EmployeeRegistration(Credentials):
    full_name: Title
    business_name: Title
    code: str = Field(min_length=1, max_length=150)


def password_hash(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)


class LocalIdentity:
    def __init__(self, key: str):
        self.key = key

    def verify(self, raw: str) -> Identity:
        if len(raw) > 8192:
            raise unauthenticated()
        try:
            claims = jwt.decode(raw, self.key, algorithms=["HS256"], audience="authenticated", issuer=ISSUER,
                                options={"require": ["sub", "exp", "email"]})
            return Identity(UUID(claims["sub"]), claims["exp"], claims["email"])
        except (jwt.PyJWTError, ValueError, TypeError):
            raise unauthenticated() from None

    def session(self, identifier: UUID, email: str, full_name: str = "") -> dict:
        expires = int(time()) + 3600
        return {"access_token": jwt.encode({
            "sub": str(identifier), "email": email, "aud": "authenticated", "iss": ISSUER, "exp": expires,
        }, self.key, algorithm="HS256"), "user": {"email": email, "user_metadata": {"full_name": full_name}}}


def local_router(database: Database, identity: LocalIdentity, registration_code: str = "") -> APIRouter:
    router = APIRouter(prefix="/api/v1/local")

    def create_account(conn: Connection, identifier: UUID, email: str, full_name: str,
                       salt: bytes, digest: bytes) -> None:
        initialize_profile(conn, identifier)
        if not conn.execute(
            """INSERT INTO local_accounts (id,email,salt,password_hash,full_name)
               VALUES (%s,%s,%s,%s,%s) ON CONFLICT (email) DO NOTHING RETURNING id""",
            (identifier, email, salt, digest, full_name),
        ).fetchone():
            raise HTTPException(409, "Could not create this account.")

    @router.post("/register", status_code=201)
    def register(data: Registration) -> dict:
        identifier, salt = uuid4(), secrets.token_bytes(16)
        email, name = data.email.casefold(), data.full_name.strip()
        digest = password_hash(data.password, salt)
        with database.transaction() as conn:
            create_account(conn, identifier, email, name, salt, digest)
        return identity.session(identifier, email, name)

    @router.post("/business/register", status_code=201)
    def register_employee(data: EmployeeRegistration) -> dict:
        identifier, email = uuid4(), data.email.casefold()
        with database.transaction() as conn:
            attempts = conn.execute(
                """INSERT INTO local_registration_limit VALUES (true,clock_timestamp(),1)
                   ON CONFLICT (singleton) DO UPDATE SET
                   attempts=CASE WHEN local_registration_limit.started_at < clock_timestamp()-interval '1 minute'
                       THEN 1 ELSE least(21,local_registration_limit.attempts+1) END,
                   started_at=CASE WHEN local_registration_limit.started_at < clock_timestamp()-interval '1 minute'
                       THEN clock_timestamp() ELSE local_registration_limit.started_at END
                   RETURNING attempts""",
            ).fetchone()["attempts"]
        if attempts > 20:
            raise HTTPException(429, "Too many registration attempts. Try again in a minute.")
        shared = registration_code and hmac.compare_digest(data.code.encode(), registration_code.encode())
        with database.transaction() as conn:
            if shared:
                conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", ("local-business:" + data.business_name.casefold(),))
                if conn.execute("SELECT 1 FROM organizations WHERE lower(name)=lower(%s) AND NOT is_demo",
                                (data.business_name,)).fetchone():
                    raise HTTPException(409, "To join an existing business, request an employee invitation from its owner.")
                row = conn.execute(
                    """INSERT INTO business_activation_codes (id,digest,expires_at,intended_email)
                       VALUES (%s,%s,%s,%s) RETURNING *""",
                    (uuid4(), secrets.token_bytes(32), datetime.now(timezone.utc), email),
                ).fetchone()
            else:
                row = checked_code(conn, data.code, identifier, email, lock=True)
            salt = secrets.token_bytes(16)
            create_account(conn, identifier, email, data.full_name, salt, password_hash(data.password, salt))
            redeem_locked(conn, row, identifier, BusinessInput(name=data.business_name, category="Other"))
        return identity.session(identifier, email, data.full_name)

    @router.post("/login")
    def login(data: Credentials) -> dict:
        with database.transaction() as conn:
            row = conn.execute("SELECT * FROM local_accounts WHERE email=%s", (data.email.casefold(),)).fetchone()
        digest = password_hash(data.password, bytes(row["salt"]) if row else bytes(16))
        if not hmac.compare_digest(digest, bytes(row["password_hash"]) if row else bytes(64)) or not row:
            raise unauthenticated()
        return identity.session(row["id"], row["email"], row["full_name"])

    return router
