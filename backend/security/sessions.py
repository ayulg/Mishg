"""In-memory sessions. Survivor sessions hold the case data key in RAM only, so it is
never written to disk and disappears on logout, expiry or server restart.
(Prototype: single process. For production use Redis or similar.)"""
import secrets
import threading
import time

_sessions: dict = {}
_lock = threading.Lock()


def create_session(data: dict, ttl_seconds: int = 1800) -> str:
    token = secrets.token_urlsafe(32)
    with _lock:
        _sessions[token] = {**data, "_exp": time.time() + ttl_seconds}
    return token


def get_session(token: str):
    with _lock:
        sess = _sessions.get(token)
        if sess is None:
            return None
        if sess["_exp"] < time.time():
            del _sessions[token]
            return None
        return sess


def update_session(token: str, **fields) -> None:
    with _lock:
        sess = _sessions.get(token)
        if sess is not None:
            sess.update(fields)


def destroy_session(token: str) -> None:
    with _lock:
        _sessions.pop(token, None)


def clear_all() -> None:
    with _lock:
        _sessions.clear()
