"""Rate limiting and account lockout (prototype: in memory, one process).
Behind a proxy you must configure the real client IP before relying on the IP limiter."""
import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

_hits: dict = defaultdict(deque)
_lock = threading.Lock()


def limit(bucket: str, max_calls: int, window_seconds: int):
    def dependency(request: Request):
        key = f"{bucket}:{request.client.host if request.client else 'unknown'}"
        now = time.time()
        with _lock:
            q = _hits[key]
            while q and q[0] < now - window_seconds:
                q.popleft()
            if len(q) >= max_calls:
                raise HTTPException(429, "Too many attempts. Please wait a moment and try again.")
            q.append(now)
    return dependency


class _Lockout:
    """Locks a USERNAME after repeated failures, whether or not the account exists, so
    attackers cannot learn which usernames are real. Trade-off: someone can deliberately
    lock a known username for a while (a denial of service), which is the lesser risk."""

    def __init__(self, max_fails: int = 5, lock_seconds: int = 900):
        self.max_fails, self.lock_seconds = max_fails, lock_seconds
        self._d: dict = {}

    def _purge(self, now: float) -> None:
        if len(self._d) > 10000:
            for k in [k for k, e in self._d.items() if e["until"] < now and now - e["first"] > self.lock_seconds]:
                del self._d[k]

    def is_locked(self, key: str) -> bool:
        with _lock:
            e = self._d.get(key)
            return bool(e and e["until"] > time.time())

    def record_failure(self, key: str) -> None:
        now = time.time()
        with _lock:
            self._purge(now)
            e = self._d.get(key)
            if not e or now - e["first"] > self.lock_seconds:
                e = {"fails": 0, "first": now, "until": 0}
            e["fails"] += 1
            if e["fails"] >= self.max_fails:
                e["until"] = now + self.lock_seconds
            self._d[key] = e

    def clear(self, key: str) -> None:
        with _lock:
            self._d.pop(key, None)


lockout = _Lockout()


def reset() -> None:
    with _lock:
        _hits.clear()
        lockout._d.clear()
