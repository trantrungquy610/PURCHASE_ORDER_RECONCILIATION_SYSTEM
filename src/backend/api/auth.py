"""Single-worker sessions for the loopback demo."""

import os
import secrets
from collections import deque
from threading import Lock
from time import monotonic
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.security import APIKeyCookie
from pydantic import BaseModel, SecretStr

auth = APIRouter(prefix="/api/session")
COOKIE = "spox_session"
session_cookie = APIKeyCookie(name=COOKIE, auto_error=False)
USER = "admin"
TTL = 8 * 3600
_sessions: dict[str, float] = {}
_failures: deque[float] = deque()
_lock = Lock()


class Credentials(BaseModel):
    username: str
    password: SecretStr


def require_user(
    request: Request, token: Annotated[str | None, Depends(session_cookie)] = None
):
    token = token or request.cookies.get(COOKIE, "")
    with _lock:
        if _sessions.get(token, 0) <= monotonic():
            _sessions.pop(token, None)
            raise HTTPException(401, "Vui lòng đăng nhập.")
    request.state.actor = USER
    return USER


@auth.post("")
def login(body: Credentials, request: Request, response: Response):
    expected = os.environ.get("APP_PASSWORD")
    if not expected:
        raise HTTPException(503, "Chưa cấu hình tài khoản.")
    with _lock:
        now = monotonic()
        while _failures and _failures[0] <= now - 60:
            _failures.popleft()
        if len(_failures) >= 8:
            raise HTTPException(429, "Thử lại sau một phút.")
        if (
            not secrets.compare_digest(
                body.password.get_secret_value().encode(), expected.encode()
            )
            or body.username != USER
        ):
            _failures.append(now)
            raise HTTPException(401, "Tên đăng nhập hoặc mật khẩu chưa đúng.")
        _failures.clear()
        for key in [k for k, v in _sessions.items() if v <= now]:
            del _sessions[key]
        _sessions.pop(request.cookies.get(COOKIE, ""), None)
        token = secrets.token_urlsafe(32)
        _sessions[token] = now + TTL
    response.set_cookie(
        COOKIE, token, httponly=True, samesite="strict", max_age=TTL, path="/api"
    )
    return {"username": USER}


@auth.get("")
def session(user: Annotated[str, Depends(require_user)]):
    return {"username": user}


@auth.delete("", status_code=204)
def logout(request: Request, response: Response):
    with _lock:
        _sessions.pop(request.cookies.get(COOKIE, ""), None)
    response.delete_cookie(COOKIE, path="/api")
