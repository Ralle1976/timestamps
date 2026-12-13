"""A real starlette.Request for calling an endpoint directly (the slowapi
decorator checks the type)."""
from starlette.requests import Request


def make_request(method="GET", path="/api/v1/zeiterfassung/history"):
    scope = {
        "type": "http",
        "method": method,
        "path": path,
        "headers": [(b"user-agent", b"pytest")],
        "client": ("127.0.0.1", 12345),
        "query_string": b"",
        "server": ("testserver", 80),
        "scheme": "http",
    }
    return Request(scope)
