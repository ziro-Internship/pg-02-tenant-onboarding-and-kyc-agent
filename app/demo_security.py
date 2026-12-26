"""Small, process-local access controls for the synthetic public demo."""

import base64
import binascii
import hashlib
import hmac
import os
import secrets
import time
from collections import deque
from threading import Lock

from fastapi.responses import JSONResponse


COOKIE = "pg02_demo_session"
_requests = {}
_lock = Lock()
WINDOW_SECONDS = 60
MAX_REQUESTS = 120
MAX_CLIENTS = 10000


def enabled():
    return os.getenv("RENDER", "").lower() == "true" or os.getenv(
        "PG02_DEMO_AUTH_REQUIRED", "false"
    ).lower() == "true"


def credentials():
    user = os.getenv("PG02_DEMO_USER", "")
    password = os.getenv("PG02_DEMO_PASSWORD", "")
    key = os.getenv("PG02_DEMO_SESSION_SECRET", "")
    if not user or ":" in user or len(password) < 16 or len(key) < 32:
        return None
    return user, password, key


def validate_configuration():
    if enabled() and credentials() is None:
        raise RuntimeError("Demo authentication configuration is missing or too short")


def _allowed(client):
    now = time.monotonic()
    with _lock:
        for key in list(_requests):
            if not _requests[key] or _requests[key][-1] <= now - WINDOW_SECONDS:
                del _requests[key]
        if client not in _requests and len(_requests) >= MAX_CLIENTS:
            return False
        history = _requests.setdefault(client, deque())
        while history and history[0] <= now - WINDOW_SECONDS:
            history.popleft()
        if len(history) >= MAX_REQUESTS:
            return False
        history.append(now)
        return True


def _session(cookie, key):
    if cookie and len(cookie) == 129 and cookie[64] == ".":
        token, signature = cookie.split(".", 1)
        expected = hmac.new(key.encode(), token.encode(), hashlib.sha256).hexdigest()
        if len(token) == 64 and token.isascii() and hmac.compare_digest(signature, expected):
            return token, None
    token = secrets.token_hex(32)
    signature = hmac.new(key.encode(), token.encode(), hashlib.sha256).hexdigest()
    return token, f"{token}.{signature}"


def thread_id(session, thread):
    return hashlib.sha256(f"{session}:{thread}".encode()).hexdigest()


async def protect(request, call_next):
    if not enabled() or (request.url.path == "/health" and request.method == "GET"):
        return await call_next(request)
    config = credentials()
    if config is None:
        return JSONResponse({"detail": "Demo is not configured"}, status_code=503)
    peer = request.client.host if request.client else "unknown"
    if not _allowed(peer):
        return JSONResponse({"detail": "Rate limit exceeded"}, status_code=429,
                            headers={"Retry-After": "60"})
    try:
        scheme, value = request.headers.get("authorization", "").split(" ", 1)
        decoded = base64.b64decode(value, validate=True).decode("utf-8")
        user, password = decoded.split(":", 1)
        valid = (scheme.lower() == "basic" and
                 hmac.compare_digest(user.encode(), config[0].encode()) and
                 hmac.compare_digest(password.encode(), config[1].encode()))
    except (ValueError, UnicodeError, binascii.Error):
        valid = False
    if not valid:
        return JSONResponse({"detail": "Authentication required"}, status_code=401,
                            headers={"WWW-Authenticate": 'Basic realm="PG02 demo"'})
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        origin = request.headers.get("origin")
        if origin and origin != f"https://{request.url.netloc}":
            return JSONResponse({"detail": "Invalid origin"}, status_code=403)
    session, new_cookie = _session(request.cookies.get(COOKIE), config[2])
    request.state.demo_session = session
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    if new_cookie:
        response.set_cookie(COOKIE, new_cookie, secure=True, httponly=True,
                            samesite="strict", path="/")
    return response
