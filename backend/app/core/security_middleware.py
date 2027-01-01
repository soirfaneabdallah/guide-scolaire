import time
from collections import defaultdict, deque
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse


class SecurityHeadersAndRateLimitMiddleware(BaseHTTPMiddleware):
    """Basic per-process throttling and defensive HTTP response headers."""
    def __init__(self, app):
        super().__init__(app)
        self.events = defaultdict(deque)
        self.limits = {
            "/api/v1/auth/login": (8, 300),
            "/api/v1/auth/register": (8, 3600),
            "/api/v1/auth/forgot-password": (3, 3600),
            "/api/v1/auth/reset-password": (8, 3600),
            "/api/v1/agent/execute": (5, 60),
            "/api/v1/chat/ask": (10, 60),
            "/api/v1/chat/detect-agent": (20, 60),
            "/api/v1/videos/generate": (5, 60),
            "/api/v1/videos/analyze-topic": (10, 60),
            "/api/v1/books/upload": (12, 3600),
            "/api/v1/auth/me/avatar": (8, 3600),
        }

    async def dispatch(self, request, call_next):
        now = time.monotonic()
        client_ip = request.client.host if request.client else "unknown"
        key = (client_ip, request.url.path, request.method)
        limit, window = self.limits.get(request.url.path, (120, 60))
        bucket = self.events[key]
        while bucket and now - bucket[0] > window:
            bucket.popleft()
        if len(bucket) >= limit:
            retry = max(1, int(window - (now - bucket[0])))
            return JSONResponse(status_code=429, content={"detail": "Trop de requêtes. Réessayez plus tard."}, headers={"Retry-After": str(retry)})
        bucket.append(now)
        if len(self.events) > 5000:
            for old_key, old_bucket in list(self.events.items()):
                if not old_bucket or now - old_bucket[-1] > 3600:
                    self.events.pop(old_key, None)
            while len(self.events) > 5000:
                self.events.pop(next(iter(self.events)))

        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        if request.url.path.startswith(("/api/v1/auth/", "/api/v1/chat/", "/api/v1/agent/")):
            response.headers["Cache-Control"] = "no-store"
            response.headers["Pragma"] = "no-cache"
        if request.url.scheme == "https":
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response
