"""Accounts: sign up and sign in with email and password or with Google, plus the profile.

Every successful sign-in returns a session token (see app.api.access) that the web app sends with
each request.
"""
import asyncio
import os
import re
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from passlib.context import CryptContext
from pydantic import BaseModel

from app.api.access import current_user, make_token, role_value
from app.models.user import User, UserRole

router = APIRouter()
# Prefer pbkdf2_sha256 to avoid bcrypt backend incompatibilities on some environments.
# Keep bcrypt for backward verification of already-registered users.
pwd_context = CryptContext(schemes=["pbkdf2_sha256", "bcrypt"], deprecated="auto")

Role = Literal["teacher", "student"]


class UserCreate(BaseModel):
    name: str
    email: str
    password: str
    # Account type chosen on the sign-up page. Admin accounts can't be created from the web.
    role: Role = "student"


class UserLogin(BaseModel):
    email: str
    password: str


class GoogleLogin(BaseModel):
    credential: str  # the ID token Google's sign-in button gives the browser
    role: Optional[Role] = None  # needed only the first time, to create the account


class RoleChoice(BaseModel):
    role: Role


class ProfileUpdate(BaseModel):
    name: str


class PasswordChange(BaseModel):
    current_password: str = ""  # not needed when a Google account sets its first password
    new_password: str


def google_client_id() -> str:
    return os.getenv("GOOGLE_CLIENT_ID", "").strip()


def _clean_email(email: str) -> str:
    return (email or "").strip().lower()


async def _find_by_email(email: str) -> Optional[User]:
    """Emails are matched without regard to case (older accounts may have capitals)."""
    email = _clean_email(email)
    if not email:
        return None
    return await User.find_one({"email": {"$regex": f"^{re.escape(email)}$", "$options": "i"}})


def _profile(user: User) -> dict:
    return {
        "id": str(user.id),
        "name": user.name,
        "email": user.email,
        "role": role_value(user),
        "picture": getattr(user, "picture", None),
        "google": bool(getattr(user, "google_sub", None)),
        "has_password": bool((user.hashed_password or "").strip()),
    }


def _session(user: User, message: str = "Signed in") -> dict:
    return {"message": message, "token": make_token(user), **_profile(user)}


async def _verify_user_password(user: User, provided_password: str) -> bool:
    stored = user.hashed_password or ""
    if not stored:
        return False

    # Normal path for properly hashed passwords.
    try:
        if pwd_context.verify(provided_password, stored):
            return True
    except Exception:
        pass

    # Legacy fallback: some historical demo users were stored as plain text.
    if stored == provided_password:
        user.hashed_password = pwd_context.hash(provided_password)
        await user.save()
        return True

    return False


@router.get("/config")
async def auth_config():
    """Tells the web app whether to show the Google button (and with which client id)."""
    return {"google_client_id": google_client_id()}


@router.post("/register")
async def register(user_data: UserCreate):
    email = _clean_email(user_data.email)
    name = " ".join(user_data.name.split())
    if not email or "@" not in email:
        raise HTTPException(status_code=400, detail="Enter a valid email address.")
    if not name:
        raise HTTPException(status_code=400, detail="Enter your name.")
    if len(user_data.password) < 6:
        raise HTTPException(status_code=400, detail="Use at least 6 characters for your password.")

    existing = await _find_by_email(email)
    if existing:
        if getattr(existing, "google_sub", None):
            raise HTTPException(status_code=400, detail="This email already has an account. Use \"Continue with Google\" to sign in.")
        raise HTTPException(status_code=400, detail="This email already has an account. Sign in instead.")

    user = User(email=email, hashed_password=pwd_context.hash(user_data.password), name=name, role=UserRole(user_data.role))
    await user.insert()
    return _session(user, "Account created")


@router.post("/login")
async def login(login_data: UserLogin):
    user = await _find_by_email(login_data.email)
    if not user:
        raise HTTPException(status_code=400, detail="Incorrect email or password")
    if not (user.hashed_password or "").strip() and getattr(user, "google_sub", None):
        raise HTTPException(status_code=400, detail="This account signs in with Google. Use \"Continue with Google\".")
    if not await _verify_user_password(user, login_data.password):
        raise HTTPException(status_code=400, detail="Incorrect email or password")
    return _session(user)


def _verify_google_credential(credential: str, client_id: str) -> dict:
    """Check the Google ID token's signature, expiry and audience. Raises ValueError if invalid."""
    from google.auth.transport import requests as google_requests
    from google.oauth2 import id_token

    return id_token.verify_oauth2_token(credential, google_requests.Request(), client_id)


@router.post("/google")
async def google_login(data: GoogleLogin):
    """Sign in or sign up with Google. A new account needs a role (teacher or student): if none
    was sent, the reply says so and the web app asks, then sends the same credential again."""
    client_id = google_client_id()
    if not client_id:
        raise HTTPException(status_code=503, detail="Google sign-in isn't set up on this server yet.")
    try:
        info = await asyncio.to_thread(_verify_google_credential, data.credential, client_id)
    except Exception:
        raise HTTPException(status_code=401, detail="Google sign-in didn't work. Please try again.")
    if not info.get("email") or not info.get("email_verified", False):
        raise HTTPException(status_code=401, detail="Your Google account's email isn't verified.")

    sub = str(info["sub"])
    email = _clean_email(info["email"])
    user = await User.find_one({"google_sub": sub}) or await _find_by_email(email)
    if user:
        changed = False
        if not getattr(user, "google_sub", None):
            user.google_sub = sub  # an email account with the same address: link it to Google
            changed = True
        if info.get("picture") and getattr(user, "picture", None) != info["picture"]:
            user.picture = info["picture"]
            changed = True
        if changed:
            await user.save()
        return _session(user)

    if not data.role:
        return {"needs_role": True, "email": email, "name": info.get("name") or ""}

    user = User(
        email=email,
        hashed_password="",
        name=(info.get("name") or email.split("@")[0]).strip(),
        role=UserRole(data.role),
        google_sub=sub,
        picture=info.get("picture"),
    )
    await user.insert()
    return _session(user, "Account created")


@router.post("/role")
async def choose_role(choice: RoleChoice, user: User = Depends(current_user)):
    """Accounts made before teacher/student accounts existed pick their type once."""
    if role_value(user) in ("teacher", "student", "admin"):
        if role_value(user) == choice.role:
            return {"role": choice.role}
        raise HTTPException(status_code=400, detail="Your account type is already set.")
    user.role = UserRole(choice.role)
    await user.save()
    return {"role": choice.role}


@router.get("/me")
async def get_me(user: User = Depends(current_user)):
    return _profile(user)


@router.patch("/me")
async def update_me(data: ProfileUpdate, user: User = Depends(current_user)):
    name = " ".join(data.name.split())
    if not name:
        raise HTTPException(status_code=400, detail="Your name can't be empty.")
    if len(name) > 80:
        raise HTTPException(status_code=400, detail="That name is too long.")
    user.name = name
    await user.save()
    return _profile(user)


@router.post("/password")
async def change_password(data: PasswordChange, user: User = Depends(current_user)):
    has_password = bool((user.hashed_password or "").strip())
    if has_password and not await _verify_user_password(user, data.current_password):
        raise HTTPException(status_code=400, detail="Your current password is wrong.")
    if len(data.new_password) < 6:
        raise HTTPException(status_code=400, detail="Use at least 6 characters for the new password.")
    user.hashed_password = pwd_context.hash(data.new_password)
    await user.save()
    return {"message": "Password changed" if has_password else "Password set. You can now also sign in with your email."}
