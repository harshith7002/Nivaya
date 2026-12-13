"""Verify Supabase Auth access tokens (JWTs) sent by the frontend as `Authorization: Bearer <token>`.

Supabase projects sign user tokens either with asymmetric signing keys (RS256/ES256, public keys
at /auth/v1/.well-known/jwks.json) or, for older projects, the legacy HS256 JWT secret.
  * RS256/ES256  -> verified locally against the project's JWKS (cached).
  * HS256        -> verified locally with SUPABASE_JWT_SECRET if set,
                    otherwise checked by asking Supabase Auth (/auth/v1/user).
"""
import functools
import logging

import jwt
import requests
from flask import g, jsonify, request

import config

log = logging.getLogger("nivaya.auth")
ASYMMETRIC = {"RS256", "ES256", "EdDSA"}
_jwks_client = None


class AuthError(Exception):
    pass


def _jwks():
    global _jwks_client
    if _jwks_client is None:
        _jwks_client = jwt.PyJWKClient(f"{config.SUPABASE_URL}/auth/v1/.well-known/jwks.json",
                                       cache_keys=True, lifespan=3600, timeout=10)
    return _jwks_client


def _decode(token, key, alg):
    return jwt.decode(
        token, key, algorithms=[alg], audience="authenticated",
        issuer=f"{config.SUPABASE_URL}/auth/v1", leeway=30,
        options={"require": ["exp", "sub"]},
    )


def _verify_remote(token, http=requests):
    try:
        resp = http.get(f"{config.SUPABASE_URL}/auth/v1/user", timeout=10,
                        headers={"apikey": config.SUPABASE_SERVICE_KEY, "Authorization": f"Bearer {token}"})
    except requests.RequestException as exc:
        raise AuthError("Auth service unreachable") from exc
    if resp.status_code != 200:
        raise AuthError("Invalid or expired session")
    u = resp.json()
    return {"sub": u["id"], "email": u.get("email"), "user_metadata": u.get("user_metadata") or {}}


def verify_token(token, jwks_client=None):
    """Return the token's claims ({sub, email, user_metadata, ...}) or raise AuthError."""
    if not config.SUPABASE_URL:
        raise AuthError("Sign-in is not configured on this server")
    try:
        alg = jwt.get_unverified_header(token).get("alg")
    except jwt.PyJWTError as exc:
        raise AuthError("Malformed token") from exc

    try:
        if alg in ASYMMETRIC:
            key = (jwks_client or _jwks()).get_signing_key_from_jwt(token).key
            claims = _decode(token, key, alg)
        elif alg == "HS256" and config.SUPABASE_JWT_SECRET:
            claims = _decode(token, config.SUPABASE_JWT_SECRET, "HS256")
        elif alg == "HS256":
            return _verify_remote(token)
        else:
            raise AuthError("Unsupported token algorithm")
    except jwt.ExpiredSignatureError as exc:
        raise AuthError("Session expired, sign in again") from exc
    except (jwt.PyJWTError, jwt.PyJWKClientError) as exc:
        raise AuthError("Invalid session") from exc

    if claims.get("role") not in (None, "authenticated"):
        raise AuthError("Not a user session")
    return claims


def bearer_token():
    header = request.headers.get("Authorization", "")
    if header.startswith("Bearer ") and len(header) > 7:
        return header[7:].strip()
    return None


def optional_user():
    """Verified claims if a valid bearer token was sent, else None (never raises)."""
    token = bearer_token()
    if not token:
        return None
    try:
        return verify_token(token)
    except AuthError:
        return None


def require_auth(fn):
    """Flask decorator: puts verified claims in g.user, or returns 401."""

    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        token = bearer_token()
        if not token:
            return jsonify({"error": "Sign in required."}), 401
        try:
            g.user = verify_token(token)
        except AuthError as exc:
            return jsonify({"error": str(exc)}), 401
        return fn(*args, **kwargs)

    return wrapper
