"""Authentication: registration, login, logout, token handling, brute-force limit."""

import uuid


def test_register_creates_self_profile(client, user):
    patients = client.get("/api/patients", headers=user["headers"]).json()
    assert len(patients) == 1 and patients[0]["relationship_to_owner"] == "self"


def test_password_is_hashed_not_stored_plain(client, user):
    from backend.app.database.session import SessionLocal
    from backend.app.repositories.users import get_by_email

    with SessionLocal() as db:
        stored = get_by_email(db, user["email"]).password_hash
    assert stored != user["password"] and stored.startswith("$2b$")


def test_duplicate_email_rejected(client, user):
    r = client.post("/api/auth/register", json={"email": user["email"], "password": "An0ther-pass",
                                                "full_name": "X"})
    assert r.status_code == 409


def test_weak_password_rejected(client):
    r = client.post("/api/auth/register", json={"email": f"{uuid.uuid4().hex}@example.com",
                                                "password": "password", "full_name": "X"})
    assert r.status_code == 422
    # the submitted value must never be echoed back in error responses
    assert all("input" not in err for err in r.json()["detail"])


def test_invalid_email_rejected(client):
    r = client.post("/api/auth/register", json={"email": "not-an-email", "password": "Str0ng-pass!",
                                                "full_name": "X"})
    assert r.status_code == 422


def test_wrong_password(client, user):
    r = client.post("/api/auth/login", json={"email": user["email"], "password": "Wrong-pass1"})
    assert r.status_code == 401


def test_protected_route_requires_token(client):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/patients").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer not.a.token"}).status_code == 401


def test_logout_revokes_token(client, user):
    assert client.get("/api/auth/me", headers=user["headers"]).status_code == 200
    assert client.post("/api/auth/logout", headers=user["headers"]).status_code == 204
    assert client.get("/api/auth/me", headers=user["headers"]).status_code == 401


def test_token_signed_with_other_key_rejected(client, user):
    import jwt
    forged = jwt.encode({"sub": "1", "jti": "x", "exp": 9999999999}, "a-different-secret-key-0123456789abcdef",
                        algorithm="HS256")
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {forged}"}).status_code == 401


def test_login_rate_limited_after_repeated_failures(client):
    email = f"{uuid.uuid4().hex}@example.com"
    codes = [client.post("/api/auth/login", json={"email": email, "password": "Wrong-pass1"}).status_code
             for _ in range(6)]
    assert codes[:5] == [401] * 5
    assert codes[5] == 429
