import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec

import app as app_module
import auth
import config
import db

URL = "https://proj.supabase.co"
SECRET = "test-secret-that-is-long-enough-for-hs256-0123456789"
USER_ID = "11111111-2222-3333-4444-555555555555"


@pytest.fixture(autouse=True)
def supabase_env(monkeypatch):
    monkeypatch.setattr(config, "SUPABASE_URL", URL)
    monkeypatch.setattr(config, "SUPABASE_JWT_SECRET", SECRET)


def claims(**kw):
    c = {
        "sub": USER_ID, "aud": "authenticated", "iss": f"{URL}/auth/v1", "role": "authenticated",
        "email": "Student@Gmail.com", "exp": int(time.time()) + 3600,
        "user_metadata": {"full_name": "Asha Rao", "avatar_url": "https://example.test/a.png"},
    }
    c.update(kw)
    return c


def hs(**kw):
    return jwt.encode(claims(**kw), SECRET, algorithm="HS256")


class FakeJWKS:
    def __init__(self, public_key):
        self.public_key = public_key

    def get_signing_key_from_jwt(self, token):
        return type("K", (), {"key": self.public_key})()


def test_hs256_valid():
    assert auth.verify_token(hs())["sub"] == USER_ID


@pytest.mark.parametrize("bad", [
    {"exp": int(time.time()) - 3600},
    {"aud": "anon"},
    {"iss": "https://evil.test/auth/v1"},
    {"role": "service_role"},
])
def test_hs256_rejects_bad_claims(bad):
    with pytest.raises(auth.AuthError):
        auth.verify_token(hs(**bad))


def test_hs256_rejects_wrong_secret():
    token = jwt.encode(claims(), "another-secret-that-is-long-enough-0123456789", algorithm="HS256")
    with pytest.raises(auth.AuthError):
        auth.verify_token(token)


def test_es256_via_jwks():
    key = ec.generate_private_key(ec.SECP256R1())
    token = jwt.encode(claims(), key, algorithm="ES256", headers={"kid": "k1"})
    assert auth.verify_token(token, jwks_client=FakeJWKS(key.public_key()))["sub"] == USER_ID

    other = ec.generate_private_key(ec.SECP256R1())
    with pytest.raises(auth.AuthError):
        auth.verify_token(token, jwks_client=FakeJWKS(other.public_key()))


def test_alg_none_and_garbage_rejected():
    unsigned = jwt.encode(claims(), None, algorithm="none")
    for t in (unsigned, "not-a-jwt"):
        with pytest.raises(auth.AuthError):
            auth.verify_token(t)


def test_hs256_without_secret_falls_back_to_supabase(monkeypatch):
    monkeypatch.setattr(config, "SUPABASE_JWT_SECRET", "")

    class Resp:
        def __init__(self, code):
            self.status_code = code

        def json(self):
            return {"id": USER_ID, "email": "a@b.co", "user_metadata": {}}

    monkeypatch.setattr(auth.requests, "get", lambda url, timeout, headers: Resp(200))
    assert auth.verify_token(hs())["sub"] == USER_ID
    monkeypatch.setattr(auth.requests, "get", lambda url, timeout, headers: Resp(401))
    with pytest.raises(auth.AuthError):
        auth.verify_token(hs())


@pytest.fixture
def client(tmp_path):
    return app_module.create_app(store=db.SqliteStore(str(tmp_path / "t.db"))).test_client()


def test_me_requires_auth(client):
    assert client.get("/api/me").status_code == 401
    assert client.get("/api/me", headers={"Authorization": "Bearer junk"}).status_code == 401


def test_me_creates_profile_once(client):
    h = {"Authorization": f"Bearer {hs()}"}
    p1 = client.get("/api/me", headers=h).json["profile"]
    assert p1["id"] == USER_ID and p1["email"] == "student@gmail.com"
    assert p1["full_name"] == "Asha Rao" and p1["is_private"] is False
    p2 = client.get("/api/me", headers={"Authorization": f"Bearer {hs(user_metadata={'full_name': 'Changed'})}"}).json["profile"]
    assert p2["full_name"] == "Asha Rao"  # existing profile is not overwritten
