"""Origin-secret middleware: only CloudFront (which adds X-Origin-Secret) may reach the API."""

import hmac
import os

from fastapi import status
from fastapi.responses import JSONResponse

SECRET_HEADER = b"x-origin-secret"
OPEN_PATH = "/health"


class OriginSecretMiddleware:
    """Pure ASGI middleware that rejects requests without the correct X-Origin-Secret.

    Skipped for lifespan events, OPTIONS (CORS preflight), /health and an empty ORIGIN_SECRET.
    The secret is read per request so it is never cached or logged.
    """

    def __init__(self, app):
        self.app = app

    @staticmethod
    def _is_allowed(scope) -> bool:
        secret = os.environ.get("ORIGIN_SECRET", "")
        if not secret:
            return True
        if scope["type"] == "http" and (scope["path"] == OPEN_PATH or scope["method"] == "OPTIONS"):
            return True
        provided = dict(scope["headers"]).get(SECRET_HEADER, b"")
        return hmac.compare_digest(provided, secret.encode())

    async def __call__(self, scope, receive, send):
        """Forward allowed requests; answer 403 otherwise."""
        if scope["type"] == "lifespan" or self._is_allowed(scope):
            await self.app(scope, receive, send)
        elif scope["type"] == "http":
            await JSONResponse({"detail": "Forbidden"}, status_code=status.HTTP_403_FORBIDDEN)(scope, receive, send)
        else:
            await send({"type": "websocket.close", "code": status.WS_1008_POLICY_VIOLATION})
