from dataclasses import dataclass
from urllib.parse import urlsplit
from uuid import UUID

import httpx
import jwt
from fastapi import HTTPException
from jwt.exceptions import PyJWKClientConnectionError

from ..persistence.database import StorageUnavailable


def unauthenticated() -> HTTPException:
    return HTTPException(401, "A valid access token is required.", headers={"WWW-Authenticate": "Bearer"})


@dataclass(frozen=True)
class Identity:
    id: UUID
    expires_at: int | None = None
    email: str | None = None


def is_publishable(key: str) -> bool:
    if key.startswith("sb_publishable_"):
        return True
    try:
        return jwt.decode(key, options={"verify_signature": False}).get("role") == "anon"
    except jwt.InvalidTokenError:
        return False


class SupabaseVerifier:
    """Verify project-scoped access tokens, including the provider's legacy signing mode."""

    def __init__(self, project_url: str, mode: str, publishable_key: str = ""):
        url = urlsplit(project_url)
        if (
            url.scheme != "https" or not url.hostname or url.username is not None
            or url.password is not None or url.path not in {"", "/"} or url.query or url.fragment
        ):
            raise ValueError("QLS_SUPABASE_URL must be the project HTTPS origin.")
        if mode == "legacy" and not is_publishable(publishable_key):
            raise ValueError("Legacy Auth verification requires a publishable or anon API key.")
        self.issuer = project_url.rstrip("/") + "/auth/v1"
        self.mode = mode
        self.publishable_key = publishable_key
        self.keys = jwt.PyJWKClient(self.issuer + "/.well-known/jwks.json", lifespan=300, timeout=4)

    def verify(self, token: str) -> Identity:
        if len(token) > 8192:
            raise unauthenticated()
        try:
            algorithm = jwt.get_unverified_header(token).get("alg")
            options = {"require": ["sub", "iss", "aud", "exp", "iat"]}
            if self.mode == "jwks" and algorithm in ("ES256", "RS256"):
                key = self.keys.get_signing_key_from_jwt(token)
                if key.algorithm_name != algorithm:
                    raise unauthenticated()
                claims = jwt.decode(
                    token, key.key, algorithms=[algorithm], audience="authenticated",
                    issuer=self.issuer, options=options,
                )
            elif self.mode == "legacy" and algorithm == "HS256":
                claims = jwt.decode(token, audience="authenticated", issuer=self.issuer, options={
                    **options, "verify_signature": False, "verify_aud": True, "verify_iss": True,
                    "verify_exp": True, "verify_iat": True, "verify_nbf": True,
                })
                self._verify_at_provider(token, claims["sub"])
            else:
                raise unauthenticated()
            if claims.get("role") != "authenticated" or claims.get("is_anonymous") is True:
                raise unauthenticated()
            subject = UUID(claims["sub"])
            if not subject.int:
                raise unauthenticated()
            return Identity(subject, int(claims["exp"]))
        except PyJWKClientConnectionError:
            raise StorageUnavailable("Identity verification is temporarily unavailable.") from None
        except (jwt.PyJWTError, ValueError, TypeError, OverflowError, AttributeError):
            raise unauthenticated() from None

    def _verify_at_provider(self, token: str, subject: str) -> dict:
        try:
            response = httpx.get(self.issuer + "/user", headers={
                "Authorization": f"Bearer {token}", "apikey": self.publishable_key,
            }, timeout=4, follow_redirects=False)
        except httpx.RequestError:
            raise StorageUnavailable("Identity verification is temporarily unavailable.") from None
        if response.status_code in (400, 401, 403):
            raise unauthenticated()
        if response.status_code != 200:
            raise StorageUnavailable("Identity verification is temporarily unavailable.")
        try:
            account = response.json()
        except ValueError:
            raise StorageUnavailable("Identity verification is temporarily unavailable.") from None
        if not isinstance(account, dict) or account.get("id") != subject or not account.get("email_confirmed_at"):
            raise unauthenticated()
        return account

    def verified_email(self, token: str, subject: UUID) -> str:
        if not is_publishable(self.publishable_key):
            raise StorageUnavailable("Business activation requires a publishable Auth key.")
        email = self._verify_at_provider(token, str(subject)).get("email")
        if not isinstance(email, str) or not email:
            raise unauthenticated()
        return email
