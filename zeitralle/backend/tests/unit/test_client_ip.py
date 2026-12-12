"""Client address behind the proxy (rate limits and audit log depend on it).

A forged X-Forwarded-For per request bypassed the login limit (5/min) in
production: nginx appends the real address to the right, uvicorn used the
left-most entry."""
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.testclient import TestClient
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from app.core.client_ip import ForwardedClientIpMiddleware, appended_address
from app.db.database import get_db
from app.main import app


def _address(request):
    return JSONResponse({"ip": request.client.host})


def _proxied_app():
    return TestClient(
        Starlette(
            routes=[Route("/ip", _address)],
            middleware=[Middleware(ForwardedClientIpMiddleware)],
        ),
        client=("192.0.2.1", 4321),
    )


def test_appended_address():
    headers = [(b"x-forwarded-for", b"1.1.1.1, 2.2.2.2, 203.0.113.9")]
    assert appended_address(headers) == "203.0.113.9"
    assert appended_address([(b"x-forwarded-for", b"1.1.1.1 ,203.0.113.9")]) == "203.0.113.9"


def test_no_appended_address():
    assert appended_address([(b"x-forwarded-for", b"203.0.113.9")]) is None
    assert appended_address([(b"x-forwarded-for", b"1.1.1.1, ")]) is None
    assert appended_address([(b"host", b"example.invalid")]) is None


def test_client_is_rewritten():
    client = _proxied_app()

    forged = client.get("/ip", headers={"X-Forwarded-For": "1.1.1.1, 203.0.113.9"}).json()
    replaced = client.get("/ip", headers={"X-Forwarded-For": "203.0.113.9"}).json()
    direct = client.get("/ip").json()

    assert forged == {"ip": "203.0.113.9"}
    assert replaced == {"ip": "192.0.2.1"}
    assert direct == {"ip": "192.0.2.1"}


def test_middleware_is_outermost():
    # registered last = first in the stack: everything that logs the address
    # has to run inside it
    assert app.user_middleware[0].cls is ForwardedClientIpMiddleware


def test_forged_header_stays_limited():
    # 20/minute for one client: a new forged left entry per request must not
    # open a new bucket as long as the proxy-appended entry is the same.
    # uvicorn is started with --forwarded-allow-ips "*" and takes the left-most
    # entry; the TestClient alone does not, so the production stack is rebuilt.
    client = TestClient(ProxyHeadersMiddleware(app, trusted_hosts="*"))
    # the garbage token is rejected before anything touches the session
    app.dependency_overrides[get_db] = lambda: iter([None])
    try:
        statuses = [
            client.post(
                "/api/v1/auth/refresh",
                json={"refresh_token": "garbage"},
                headers={"X-Forwarded-For": f"198.51.100.{n}, 203.0.113.250"},
            ).status_code
            for n in range(1, 23)
        ]
    finally:
        app.dependency_overrides.pop(get_db, None)

    assert statuses[:20] == [401] * 20
    assert statuses[20:] == [429, 429]
