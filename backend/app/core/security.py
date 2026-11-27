"""Supabase JWT verification (HS256 secret, or JWKS for asymmetric keys)."""

from dataclasses import dataclass
from functools import lru_cache
from typing import Any
from uuid import UUID

import jwt
from fastapi import Depends, Request

from app.core.config import Settings, get_settings
from app.core.errors import AppError


@dataclass(frozen=True)
class CurrentUser:
    id: UUID
    claims: dict[str, Any]


@lru_cache
def _jwks_client(url: str) -> jwt.PyJWKClient:
    return jwt.PyJWKClient(url, cache_keys=True)


def decode_token(token: str, settings: Settings) -> dict[str, Any]:
    options = {"require": ["exp", "sub"]}
    issuer = settings.supabase_jwt_issuer or None
    secret = settings.supabase_jwt_secret.get_secret_value()
    if secret:
        return jwt.decode(
            token,
            secret,
            algorithms=["HS256"],
            audience="authenticated",
            issuer=issuer,
            options=options,
        )
    jwks_url = settings.supabase_url.rstrip("/") + "/auth/v1/.well-known/jwks.json"
    key = _jwks_client(jwks_url).get_signing_key_from_jwt(token)
    return jwt.decode(
        token,
        key.key,
        algorithms=["ES256", "RS256"],
        audience="authenticated",
        issuer=issuer,
        options=options,
    )


async def get_current_user(
    request: Request, settings: Settings = Depends(get_settings)
) -> CurrentUser:
    header = request.headers.get("Authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token:
        # Also allow access token via query parameter (e.g. for HTML5 audio/video media streaming)
        token = request.query_params.get("token", "")
        if not token:
            raise AppError("E-AUTH-04", 401)
    try:
        claims = decode_token(token, settings)
        user_id = UUID(str(claims["sub"]))
    except (jwt.PyJWTError, ValueError, KeyError) as exc:
        raise AppError("E-AUTH-04", 401) from exc
    if claims.get("role") != "authenticated" or claims.get("is_anonymous") is True:
        raise AppError("E-AUTH-04", 401)  # anonymous Supabase sessions have no 18+ profile
    return CurrentUser(id=user_id, claims=claims)
