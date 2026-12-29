"""Email/password accounts with revocable browser sessions."""
import asyncio
import hashlib
import re
import secrets
import time

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.models import User, UserSession

COOKIE = "pmd_session"
TTL = 7 * 86400
ROUNDS = 600_000


def protect(request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    # Cross-origin scripts must pass the configured CORS preflight.
    if request.method == "POST" and request.headers.get("X-PMD-Auth") != "1":
        raise HTTPException(403, "Invalid account request.")


router = APIRouter(prefix="/api/auth", tags=["accounts"], dependencies=[Depends(protect)])


class Credentials(BaseModel):
    email: str
    password: str


class Signup(Credentials):
    name: str


def validate(data: Credentials):
    email = data.email.strip().lower()
    if len(email) > 254 or not re.fullmatch(r"[^\s@]+@[^\s@.]+(?:\.[^\s@.]+)+", email):
        raise HTTPException(422, "Enter a valid email address.")
    if not 1 <= len(data.password) <= 256:
        raise HTTPException(422, "Enter a password of up to 256 characters.")
    return email


async def derive(password, salt, rounds):
    key = await asyncio.to_thread(hashlib.pbkdf2_hmac, "sha256", password.encode(), bytes.fromhex(salt), rounds)
    return key.hex()


def current_digest(request):
    return hashlib.sha256(request.cookies.get(COOKIE, "").encode()).hexdigest()


def profile(user):
    return {"id": user.id, "name": user.name, "email": user.email}


async def issue(user, request, response, db):
    token = secrets.token_urlsafe(32)
    now = int(time.time())
    await db.execute(delete(UserSession).where(
        (UserSession.digest == current_digest(request)) | (UserSession.expires <= now)
    ))
    db.add(UserSession(digest=hashlib.sha256(token.encode()).hexdigest(), user_id=user.id, expires=now + TTL))
    await db.commit()
    secure = request.url.scheme == "https" or request.url.hostname not in {"localhost", "127.0.0.1", "::1"}
    response.set_cookie(COOKIE, token, max_age=TTL, httponly=True, secure=secure, samesite="lax")
    return profile(user)


@router.post("/signup", status_code=201)
async def signup(data: Signup, request: Request, response: Response, db: AsyncSession = Depends(get_session)):
    email = validate(data)
    name = data.name.strip()
    if not 1 <= len(name) <= 100:
        raise HTTPException(422, "Enter a name of up to 100 characters.")
    pw = data.password
    if len(pw) < 8 or not re.search("[A-Z]", pw) or not re.search(r"[^a-zA-Z0-9\s]", pw):
        raise HTTPException(422, "Use at least 8 characters, an uppercase letter and a special character.")
    salt = secrets.token_hex(16)
    key = await derive(pw, salt, ROUNDS)
    user = User(name=name, email=email, password_hash="$".join(["pbkdf2_sha256", str(ROUNDS), salt, key]))
    db.add(user)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(409, "This email is already registered. Try logging in.") from None
    return await issue(user, request, response, db)


@router.post("/login")
async def login(data: Credentials, request: Request, response: Response, db: AsyncSession = Depends(get_session)):
    email = validate(data)
    user = await db.scalar(select(User).where(User.email == email))
    # Do the same expensive work for unknown addresses.
    rounds, salt, expected = str(ROUNDS), "00" * 16, "00" * 32
    if user:
        _, rounds, salt, expected = user.password_hash.split("$")
    actual = await derive(data.password, salt, int(rounds))
    if not secrets.compare_digest(actual, expected) or not user:
        raise HTTPException(401, "Incorrect email or password.")
    return await issue(user, request, response, db)


async def current_user(request: Request, db: AsyncSession = Depends(get_session)):
    if COOKIE not in request.cookies:
        return None
    return await db.scalar(select(User).join(UserSession).where(
        UserSession.digest == current_digest(request), UserSession.expires > int(time.time())
    ))


@router.get("/me")
async def me(user=Depends(current_user)):
    return profile(user) if user else None


@router.post("/logout")
async def logout(request: Request, response: Response, db: AsyncSession = Depends(get_session)):
    await db.execute(delete(UserSession).where(UserSession.digest == current_digest(request)))
    await db.commit()
    response.delete_cookie(COOKIE, httponly=True)
    return {"ok": True}
