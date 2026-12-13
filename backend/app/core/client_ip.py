"""Client address behind the reverse proxy.

nginx appends the address it sees to whatever X-Forwarded-For the client
sent ("chosen-by-client, real"), and uvicorn runs with
--forwarded-allow-ips "*" (the proxy's own address differs per host), so
uvicorn takes the left-most entry and request.client.host is chosen by the
client. With that every rate limit (login 5/min) could be bypassed with a
new forged header per request and the audit log recorded forged addresses -
verified against production.

The entry nginx added is the right-most one - the only entry nobody in front
of the proxy can forge. This ASGI middleware rewrites scope["client"] to it
before any other middleware, the limiter or an endpoint reads the address.
"""
from typing import Optional


def appended_address(headers) -> Optional[str]:
    """The address the proxy appended, or None when the header carries a
    single entry (proxy replaced it) or is missing (direct access)."""
    for name, value in headers:
        if name == b"x-forwarded-for":
            entries = [entry.strip() for entry in value.decode("latin-1").split(",")]
            if len(entries) > 1 and entries[-1]:
                return entries[-1]
    return None


class ForwardedClientIpMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] in ("http", "websocket"):
            address = appended_address(scope.get("headers") or [])
            if address:
                scope["client"] = (address, (scope.get("client") or (None, 0))[1])
        await self.app(scope, receive, send)
