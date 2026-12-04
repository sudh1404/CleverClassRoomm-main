from typing import Literal

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from app.models.user import User, UserRole
from app.api.access import current_user, role_value
from passlib.context import CryptContext

router = APIRouter()
# Prefer pbkdf2_sha256 to avoid bcrypt backend incompatibilities on some environments.
# Keep bcrypt for backward verification of already-registered users.
pwd_context = CryptContext(schemes=["pbkdf2_sha256", "bcrypt"], deprecated="auto")

class UserCreate(BaseModel):
    name: str
    email: str
    password: str
    # Account type chosen on the sign-up page. Admin accounts can't be created from the web.
    role: Literal["teacher", "student"] = "student"


class RoleChoice(BaseModel):
    role: Literal["teacher", "student"]


class ProfileUpdate(BaseModel):
    name: str


class PasswordChange(BaseModel):
    current_password: str
    new_password: str

class UserLogin(BaseModel):
    email: str
    password: str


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

@router.post("/register")
async def register(user_data: UserCreate):
    existing_user = await User.find_one(User.email == user_data.email)
    if existing_user:
        if not (existing_user.hashed_password or "").strip():
            existing_user.name = user_data.name
            existing_user.role = UserRole(user_data.role)
            existing_user.hashed_password = pwd_context.hash(user_data.password)
            await existing_user.save()
            return {"message": "Account recovered successfully", "id": str(existing_user.id)}
        raise HTTPException(status_code=400, detail="Email already registered")
    
    hashed_password = pwd_context.hash(user_data.password)
    user = User(
        email=user_data.email, 
        hashed_password=hashed_password, 
        name=user_data.name,
        role=UserRole(user_data.role)
    )
    await user.insert()
    return {"message": "User registered successfully", "id": str(user.id)}

@router.post("/login")
async def login(login_data: UserLogin):
    user = await User.find_one(User.email == login_data.email)
    if not user:
        raise HTTPException(status_code=400, detail="Incorrect email or password")

    if not await _verify_user_password(user, login_data.password):
        raise HTTPException(status_code=400, detail="Incorrect email or password")
    
    # In a real app, generate JWT here
    return {"message": "Login successful", "email": user.email, "role": role_value(user), "id": str(user.id), "name": user.name}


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



def _profile(user: User) -> dict:
    return {"id": str(user.id), "name": user.name, "email": user.email, "role": role_value(user)}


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
    if not await _verify_user_password(user, data.current_password):
        raise HTTPException(status_code=400, detail="Your current password is wrong.")
    if len(data.new_password) < 6:
        raise HTTPException(status_code=400, detail="Use at least 6 characters for the new password.")
    user.hashed_password = pwd_context.hash(data.new_password)
    await user.save()
    return {"message": "Password changed"}
