"""Body-size-limit and security-headers middleware (backend.md §3-§4)."""

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.core.config import settings


class BodySizeLimitMiddleware(BaseHTTPMiddleware):
    """Rejects oversized request bodies early with 413, before they reach any route handler.

    Reads `settings.max_request_body_bytes` on every request (not once at app startup) so it stays
    live-configurable and tests can monkeypatch it per-case, the same way other settings-driven checks
    in this codebase (e.g. the login-throttle thresholds) do.
    """

    async def dispatch(self, request: Request, call_next):
        max_bytes = settings.max_request_body_bytes
        content_length = request.headers.get("content-length")
        if content_length is not None:
            try:
                too_big = int(content_length) > max_bytes
            except ValueError:
                too_big = False
            if too_big:
                return self._too_large(max_bytes)
        else:
            # No Content-Length (e.g. chunked transfer): stream-read with a cap, then reinject the body
            # so downstream parsing still works.
            body = b""
            async for chunk in request.stream():
                body += chunk
                if len(body) > max_bytes:
                    return self._too_large(max_bytes)

            async def receive():
                return {"type": "http.request", "body": body, "more_body": False}

            request._receive = receive
        return await call_next(request)

    @staticmethod
    def _too_large(max_bytes: int) -> JSONResponse:
        return JSONResponse({"detail": f"Request body too large (max {max_bytes} bytes)."}, status_code=413)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Adds baseline security response headers to every response (backend.md §4).

    Permissions-Policy here applies only to this API's own JSON responses -- it does not gate the SPA's
    camera/microphone access, which is controlled by the frontend's own (Vercel-served) document headers,
    out of this backend's scope.
    """

    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        if settings.is_production:
            response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains"
        return response
