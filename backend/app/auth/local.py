import hashlib
import hmac
import secrets
from time import time
from uuid import UUID, uuid4

import jwt
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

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


def local_router(database: Database, identity: LocalIdentity) -> APIRouter:
    router = APIRouter(prefix="/api/v1/local")

    @router.post("/register", status_code=201)
    def register(data: Registration) -> dict:
        email = data.email.casefold()
        identifier, salt = uuid4(), secrets.token_bytes(16)
        digest = password_hash(data.password, salt)
        # Keep uniqueness handling inside SQL so the storage adapter does not mask it.
        with database.transaction() as conn:
            initialize_profile(conn, identifier)
            result = conn.execute(
                """INSERT INTO local_accounts (id,email,salt,password_hash,full_name)
                   VALUES (%s,%s,%s,%s,%s) ON CONFLICT (email) DO NOTHING RETURNING id""",
                (identifier, email, salt, digest, data.full_name.strip()),
            ).fetchone()
            if not result:
                raise HTTPException(409, "Could not create this account.")
        return identity.session(identifier, email, data.full_name.strip())

    @router.post("/login")
    def login(data: Credentials) -> dict:
        with database.transaction() as conn:
            row = conn.execute("SELECT * FROM local_accounts WHERE email=%s", (data.email.casefold(),)).fetchone()
        digest = password_hash(data.password, bytes(row["salt"]) if row else bytes(16))
        if not hmac.compare_digest(digest, bytes(row["password_hash"]) if row else bytes(64)) or not row:
            raise unauthenticated()
        return identity.session(row["id"], row["email"], row["full_name"])

    return router
