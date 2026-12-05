"""Session tokens and Google sign-in, checked without a database or a real Google account."""
import asyncio
import re

import pytest
from beanie import PydanticObjectId
from fastapi import HTTPException

from app.api import access, auth
from app.models.user import UserRole


def run(coro):
    return asyncio.run(coro)


class FakeUser:
    """Stands in for the User document: an in-memory list instead of MongoDB."""

    db: list = []

    def __init__(self, email, hashed_password, name, role, google_sub=None, picture=None):
        self.id = PydanticObjectId()
        self.email, self.hashed_password, self.name, self.role = email, hashed_password, name, role
        self.google_sub, self.picture = google_sub, picture

    async def insert(self):
        FakeUser.db.append(self)

    async def save(self):
        pass

    @classmethod
    async def find_one(cls, query):
        for u in cls.db:
            if "google_sub" in query and u.google_sub == query["google_sub"]:
                return u
            if "email" in query and re.match(query["email"]["$regex"], u.email, re.I):
                return u
        return None


@pytest.fixture(autouse=True)
def fake_users(monkeypatch):
    FakeUser.db = []
    monkeypatch.setattr(auth, "User", FakeUser)
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "test-client.apps.googleusercontent.com")
    monkeypatch.setenv("MONGO_URL", "mongodb://test")


def google_says(monkeypatch, **claims):
    info = {"sub": "g-123", "email": "Asha@Example.com", "email_verified": True, "name": "Asha K", **claims}
    monkeypatch.setattr(auth, "_verify_google_credential", lambda credential, client_id: info)


def test_session_tokens_round_trip_and_reject_tampering():
    user = FakeUser("a@x.com", "", "A", UserRole.STUDENT)
    token = access.make_token(user)
    assert access.user_id_from_token(token) == str(user.id)
    assert access.user_id_from_token(token[:-2] + "xx") is None
    assert access.user_id_from_token("not-a-token") is None


def test_a_session_from_another_server_secret_is_rejected(monkeypatch):
    user = FakeUser("a@x.com", "", "A", UserRole.STUDENT)
    token = access.make_token(user)
    monkeypatch.setenv("JWT_SECRET", "a-different-secret")
    assert access.user_id_from_token(token) is None


def test_signing_up_returns_a_session():
    out = run(auth.register(auth.UserCreate(name="Sam", email=" Sam@X.com ", password="secret1", role="student")))
    assert out["token"] and out["role"] == "student"
    assert FakeUser.db[0].email == "sam@x.com"


def test_new_google_user_is_asked_for_a_role_first(monkeypatch):
    google_says(monkeypatch)
    out = run(auth.google_login(auth.GoogleLogin(credential="x")))
    assert out == {"needs_role": True, "email": "asha@example.com", "name": "Asha K"}
    assert FakeUser.db == []

    out = run(auth.google_login(auth.GoogleLogin(credential="x", role="teacher")))
    assert out["token"] and out["role"] == "teacher" and out["google"] is True
    assert FakeUser.db[0].hashed_password == ""


def test_google_links_to_an_existing_email_account(monkeypatch):
    run(auth.register(auth.UserCreate(name="Asha", email="asha@example.com", password="secret1", role="student")))
    google_says(monkeypatch)
    out = run(auth.google_login(auth.GoogleLogin(credential="x")))
    assert out["id"] == str(FakeUser.db[0].id) and out["role"] == "student"
    assert FakeUser.db[0].google_sub == "g-123"


def test_unverified_or_invalid_google_tokens_are_refused(monkeypatch):
    google_says(monkeypatch, email_verified=False)
    with pytest.raises(HTTPException) as e:
        run(auth.google_login(auth.GoogleLogin(credential="x", role="student")))
    assert e.value.status_code == 401

    def bad(credential, client_id):
        raise ValueError("wrong audience")

    monkeypatch.setattr(auth, "_verify_google_credential", bad)
    with pytest.raises(HTTPException) as e:
        run(auth.google_login(auth.GoogleLogin(credential="x", role="student")))
    assert e.value.status_code == 401


def test_google_accounts_cannot_be_taken_over_with_a_password(monkeypatch):
    google_says(monkeypatch)
    run(auth.google_login(auth.GoogleLogin(credential="x", role="student")))
    with pytest.raises(HTTPException) as e:
        run(auth.register(auth.UserCreate(name="Eve", email="asha@example.com", password="hacked1", role="teacher")))
    assert "Google" in e.value.detail
    with pytest.raises(HTTPException) as e:
        run(auth.login(auth.UserLogin(email="asha@example.com", password="anything")))
    assert "Google" in e.value.detail


def test_google_account_can_add_a_password_later(monkeypatch):
    google_says(monkeypatch)
    run(auth.google_login(auth.GoogleLogin(credential="x", role="student")))
    user = FakeUser.db[0]
    run(auth.change_password(auth.PasswordChange(new_password="newpass1"), user=user))
    out = run(auth.login(auth.UserLogin(email="ASHA@example.com", password="newpass1")))
    assert out["token"]


def test_google_button_is_hidden_when_not_configured(monkeypatch):
    monkeypatch.delenv("GOOGLE_CLIENT_ID")
    assert run(auth.auth_config()) == {"google_client_id": ""}
    with pytest.raises(HTTPException) as e:
        run(auth.google_login(auth.GoogleLogin(credential="x")))
    assert e.value.status_code == 503
