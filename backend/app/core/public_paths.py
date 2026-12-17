"""Token-free routes - the single place that decides what the auth
middleware lets through without a JWT.

A route that must be reachable without a token has to be listed here AND
tagged PUBLIC_TAG on its router; tests/unit/test_public_paths.py fails when
the two drift apart. This bug class hit production twice: a public endpoint
was added (login on 2026-11-19, password reset on 2026-11-24) without
extending the middleware list, so the middleware answered 401 before the
router was ever reached.
"""

API = "/api/v1"
AUTH = API + "/auth"

PUBLIC_TAG = "public"

PUBLIC_PATHS = frozenset(
    {
        "/",
        "/health",
        "/ready",
        "/api/health",
        "/docs",
        "/redoc",
        "/openapi.json",
        API + "/docs",
        API + "/redoc",
        API + "/openapi.json",
        API + "/ping",
        # self-hosted auth: by definition no token exists yet
        AUTH + "/login",
        AUTH + "/admin/login",
        AUTH + "/refresh",
        AUTH + "/password-reset-request",
        AUTH + "/password-reset-confirm",
        AUTH + "/demo-status",
        AUTH + "/demo-sandbox",
        AUTH + "/demo-sandbox/reset",
        # MS 7 Pflicht-2FA: der mfa-Token (type="mfa") ist kein Access-Token;
        # Setup/Verify (Bearer mfa-Token) und verify-login/recovery-login
        # (mfa-Token im Body, kein Authorization-Header) authentifizieren
        # sich im Router selbst (_mitarbeiter_von_token).
        AUTH + "/mfa/setup",
        AUTH + "/mfa/verify",
        AUTH + "/mfa/verify-login",
        AUTH + "/mfa/recovery-login",
        AUTH + "/passkeys/register/options",
        AUTH + "/passkeys/register/verify",
        AUTH + "/passkeys/mfa/options",
        AUTH + "/passkeys/mfa/verify",
        AUTH + "/passkeys/login/options",
        AUTH + "/passkeys/login/verify",
        AUTH + "/demo-login",
        # Kiosk terminal (MS 13): the shared device has no user login. The
        # terminal routes carry their own short-lived kiosk token instead.
        API + "/kiosk/session",
        API + "/kiosk/status",
        API + "/kiosk/auftraege",
        API + "/kiosk/stempeln",
        API + "/kiosk/mitarbeiter/foto",
        # Frontend crash telemetry must also work before login or on expired sessions;
        # protected by strict Pydantic bounds, sanitization, and rate limiting.
        API + "/telemetry/client-errors",
        # Mobile-Wrapper / Client crash telemetry (may fire pre-login or offline flush)
        API + "/client-errors",
    }
)
