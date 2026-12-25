"""Opaque sessions for the browser and evaluator. Store only token digests."""

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import uuid4

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from backend.database import carts, database, sessions, users
from backend.schemas import Credentials, Profile, Signup

router = APIRouter(prefix="/api")
hasher = PasswordHasher()
COOKIE = "twiggy_session"
LIFETIME = timedelta(hours=24)


def digest(token: str):
    return hashlib.sha256(token.encode()).hexdigest()


def issue(conn, user_id: str):
    token = secrets.token_urlsafe(32)
    conn.execute(
        sessions.insert().values(
            user_id=user_id,
            digest=digest(token),
            expires_at=datetime.now(UTC) + LIFETIME,
        )
    )
    return token


def register(profile: Profile, credentials: Credentials | None = None):
    uid = str(uuid4())
    password_hash = hasher.hash(credentials.password) if credentials else None
    with database().begin() as conn:
        result = conn.scalar(
            insert(users)
            .values(
                id=uid,
                email=credentials.email.lower() if credentials else None,
                password_hash=password_hash,
                profile=profile.model_dump(),
            )
            .on_conflict_do_nothing()
            .returning(users.c.id)
        )
        if not result:
            raise HTTPException(409, "Account already exists")
        conn.execute(carts.insert().values(user_id=uid, items=[]))
        return issue(conn, uid)


def lookup(token: str):
    if not token or len(token) > 128:
        return None
    with database().connect() as conn:
        return (
            conn.execute(
                select(users.c.id, users.c.profile, users.c.revision)
                .join(sessions, users.c.id == sessions.c.user_id)
                .where(
                    sessions.c.digest == digest(token),
                    sessions.c.expires_at > func.now(),
                )
            )
            .mappings()
            .first()
        )


def bearer(request: Request):
    scheme, _, value = request.headers.get("authorization", "").partition(" ")
    return value if scheme.lower() == "bearer" else ""


def current(request: Request):
    token = (
        bearer(request)
        if "authorization" in request.headers
        else request.cookies.get(COOKIE, "")
    )
    user = lookup(token)
    if user is None:
        raise HTTPException(401, "Sign in required")
    return user


def browser_session(request, response, token):
    response.set_cookie(
        COOKIE,
        token,
        httponly=True,
        samesite="strict",
        secure=request.url.hostname not in ("localhost", "127.0.0.1", "testserver"),
        max_age=int(LIFETIME.total_seconds()),
    )
    return {"authenticated": True}


@router.post("/eval/token")
def evaluator(profile: Profile):
    return {"token": register(profile)}


@router.post("/signup", status_code=201)
def signup(data: Signup, request: Request, response: Response):
    return browser_session(request, response, register(data.profile, data))


@router.post("/login")
def login(data: Credentials, request: Request, response: Response):
    with database().connect() as conn:
        row = conn.execute(
            select(users.c.id, users.c.password_hash).where(
                users.c.email == data.email.lower()
            )
        ).first()
    try:
        if not row or not hasher.verify(row.password_hash, data.password):
            raise HTTPException(401, "Invalid email or password")
    except VerifyMismatchError:
        raise HTTPException(401, "Invalid email or password") from None
    with database().begin() as conn:
        return browser_session(request, response, issue(conn, row.id))


@router.post("/logout")
def logout(request: Request, response: Response):
    with database().begin() as conn:
        conn.execute(
            sessions.delete().where(
                sessions.c.digest == digest(request.cookies.get(COOKIE, ""))
            )
        )
    response.delete_cookie(COOKIE)
    return {"authenticated": False}


CurrentUser = Annotated[dict, Depends(current)]


@router.get("/profile")
def profile(user: CurrentUser):
    return user["profile"]


@router.put("/profile")
def replace_profile(
    data: Profile, user: CurrentUser, expected_revision: int | None = None
):
    from backend import commerce

    with commerce.locked(user["id"]) as (conn, current_user, cart, state):
        if (
            expected_revision is not None
            and current_user["revision"] != expected_revision
        ):
            raise HTTPException(
                409,
                "Profile changed. Reopen your profile to review the latest settings.",
            )
        commerce.invalidate(state)
        for key in (
            "choices",
            "references",
            "excluded",
            "last_query",
            "approved_budget",
            "budget_revision",
        ):
            state.pop(key, None)
        if not cart["items"]:
            state.pop("limits", None)
        conn.execute(
            users.update()
            .where(users.c.id == user["id"])
            .values(profile=data.model_dump(), revision=users.c.revision + 1)
        )
    return data


@router.get("/cart")
def cart(user: CurrentUser):
    with database().connect() as conn:
        return dict(
            conn.execute(
                select(carts.c.revision, carts.c["items"]).where(
                    carts.c.user_id == user["id"]
                )
            )
            .mappings()
            .one()
        )
