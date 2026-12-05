"""Per-process limiter for the public chat endpoint.

For multi-worker/production deployments, replace with Redis or gateway limiting.
No request bodies or message contents are retained.
"""
import os
import time
from collections import defaultdict, deque
from threading import Lock
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

class ChatRateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app):
        super().__init__(app)
        self.limit = max(1, int(os.getenv("CHAT_RATE_LIMIT", "20")))
        self.window = max(1, int(os.getenv("CHAT_RATE_WINDOW_SECONDS", "60")))
        self._events = defaultdict(deque)
        self._lock = Lock()

    async def dispatch(self, request, call_next):
        if request.method != "POST" or request.url.path != "/api/chat":
            return await call_next(request)
        client = request.client.host if request.client else "unknown"
        now = time.monotonic()
        with self._lock:
            events = self._events[client]
            while events and now - events[0] >= self.window:
                events.popleft()
            if len(events) >= self.limit:
                return JSONResponse(status_code=429,
                    content={"detail": "Too many chat requests. Please wait and try again."},
                    headers={"Retry-After": str(self.window)})
            events.append(now)
            if len(self._events) > 10000:
                cutoff = now - self.window
                stale = [key for key, queue in self._events.items()
                         if not queue or queue[-1] < cutoff]
                for key in stale[:5000]:
                    self._events.pop(key, None)
        return await call_next(request)
