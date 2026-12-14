"""TimeStamps Backend - Wave 4B Independent Red-Team Security & RBAC Audit Tests.

Covers department/crew RBAC hardening, IDOR & self-decision blocks, GoBD
immutability invariants, JWT/MFA/Passkey/Middleware auth hardening, and
CSV formula injection protection without requiring PostgreSQL.
"""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import UUID, uuid4

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from starlette.requests import Request as StarletteRequest

from app.core import abteilung_rbac
from app.core.abteilung_rbac import (
    assert_department_access,
    resolve_department_scope,
)
from app.core.auth import ADMIN_ROLES, AuthError, AuthService, TokenPayload
from app.core.config import settings
from app.core.limiter import limiter as central_limiter
from app.core.security import create_access_token, create_refresh_token, verify_token
from app.db.database import get_db
from app.main import app
from app.repositories.auftrag_repo import AuftragRepo
from app.repositories.kolonne_repo import KolonneRepo
from app.routers import auftraege as auftraege_router
from app.routers import auftraege_helfer as auftraege_helfer
from app.routers import kolonnen as kolonnen_router
from app.routers import monatsabschluesse as monatsabschluesse_router
from app.routers import urlaubskonten as urlaubskonten_router
from app.routers import kalender as kalender_router
from app.routers import stundenzettel as stundenzettel_router
from app.routers import zeitmodelle as zeitmodelle_router
from app.services import auth_service, mfa_service, passkey_service
from app.services.data_breach_service import DataBreachService
from app.services.gdpr_export import GDPRExportFacade
from app.services.stundenzettel_service import StundenzettelService
from app.services.analytics_auswertung import MitarbeiterKennzahlen
from app.services.analytics_service import AnalyticsService
from app.services.export_generators import sanitize_csv_value
from app.services.urlaubskonto_matrix_service import lade_abwesenheits_matrix
from tests.fixtures import jwt_helpers

TENANT_A = UUID("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1")
TENANT_B = UUID("bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbb2")
ADMIN_ID = UUID("10000000-0000-0000-0000-000000000001")
HR_CENTRAL_ID = UUID("10000000-0000-0000-0000-000000000002")
HR_TIEFBAU_ID = UUID("10000000-0000-0000-0000-000000000003")
DISP_TIEFBAU_ID = UUID("10000000-0000-0000-0000-000000000004")
PRUEFER_ID = UUID("10000000-0000-0000-0000-000000000005")
MA_TIEFBAU_ID = UUID("10000000-0000-0000-0000-000000000006")
MA_HOCHBAU_ID = UUID("10000000-0000-0000-0000-000000000007")
KOL_TIEFBAU_ID = UUID("20000000-0000-0000-0000-000000000001")
KOL_HOCHBAU_ID = UUID("20000000-0000-0000-0000-000000000002")


def _emp(
    uid: UUID, rolle: str, *, abteilung: str | None = None,
    kolonne_id: UUID | None = None, tenant_id: UUID = TENANT_A, is_active: bool = True,
) -> SimpleNamespace:
    return SimpleNamespace(
        id=uid, tenant_id=tenant_id, auth_user_id=uid,
        email=f"{rolle}.{str(uid)[-4:]}@example.com", vorname="Test", nachname=rolle,
        name=f"Test {rolle}", rolle=rolle, abteilung=abteilung, kolonne_id=kolonne_id,
        kolonne_mitgliedschaften=[], is_active=is_active, token_version=0,
        password_hash=None, erfasst_eigene_zeit=(rolle == "mitarbeiter"),
        preferred_locale="de", ist_festgehalt=False,
        personalnummer=f"PN-{str(uid)[-4:]}", employment_type="FULL_TIME",
    )


def _token_payload(ma: SimpleNamespace) -> TokenPayload:
    tp = TokenPayload({
        "sub": str(ma.id),
        "tenant_id": str(ma.tenant_id),
        "email": ma.email,
        "type": "access",
        "exp": int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp()),
    })
    tp.user_id = ma.id
    tp.tenant_id = ma.tenant_id
    tp.mitarbeiter = ma
    return tp


def _auth_header(ma: SimpleNamespace) -> dict:
    tok = jwt_helpers.encode(
        jwt_helpers.payload(ma.id, ma.tenant_id, email=ma.email, role="authenticated"),
        settings.JWT_SECRET,
        settings.JWT_ALGORITHM,
    )
    return {"Authorization": f"Bearer {tok}"}


class _EmptyExecuteDb:
    def __init__(self, scalar_results=None, all_results=None):
        self._scalar_results = list(scalar_results or [])
        self._all_results = list(all_results or [])
        self.commit = AsyncMock()
        self.rollback = AsyncMock()
        self.flush = AsyncMock()
        self.added = []

    def add(self, obj):
        self.added.append(obj)
        return obj

    async def execute(self, stmt):
        if self._all_results:
            rows = self._all_results.pop(0)
            return SimpleNamespace(
                scalars=lambda: SimpleNamespace(all=lambda: rows, first=lambda: rows[0] if rows else None),
                scalar_one_or_none=lambda: rows[0] if rows else None,
                all=lambda: rows,
            )
        val = self._scalar_results.pop(0) if self._scalar_results else None
        return SimpleNamespace(
            scalars=lambda: SimpleNamespace(all=lambda: [] if val is None else [val], first=lambda: val),
            scalar_one_or_none=lambda: val,
            all=lambda: [],
        )


def _fake_request(method: str = "GET", path: str = "/") -> StarletteRequest:
    return StarletteRequest({
        "type": "http", "method": method, "path": path,
        "headers": [], "query_string": b"", "client": ("127.0.0.1", 12345),
    })


def _mk_scalars_res(rows):
    return SimpleNamespace(
        scalars=lambda: SimpleNamespace(all=lambda: rows, first=lambda: rows[0] if rows else None),
        scalar_one_or_none=lambda: rows[0] if rows else None,
        all=lambda: rows,
    )


class _RoutingDb:
    """Fake AsyncSession matching table names in compiled SQL queries."""

    def __init__(self, handlers):
        self.handlers = handlers
        self.commit = AsyncMock()
        self.rollback = AsyncMock()
        self.flush = AsyncMock()
        self.added = []

    def add(self, obj):
        self.added.append(obj)
        return obj

    async def execute(self, stmt):
        sql = str(stmt)
        for key, fn in self.handlers:
            if key in sql:
                return fn(stmt)
        return _mk_scalars_res([])


# =============================================================================
# 1. DEPARTMENT RBAC INVARIANTS & SACHBEARBEITER_LOHN SCOPING
# =============================================================================


@pytest.mark.asyncio
async def test_sachbearbeiter_lohn_central_vs_operative_department_scope():
    assert ADMIN_ROLES == ("admin",)

    db = _EmptyExecuteDb()
    for dept in (None, "", "Verwaltung", "HR", "Personal", "Zentrale", "Geschäftsführung", "GF"):
        hr = _token_payload(_emp(HR_CENTRAL_ID, "sachbearbeiter_lohn", abteilung=dept))
        scope = await resolve_department_scope(db, hr)
        assert scope.is_tenant_wide is True, f"Central HR dept={dept!r} must stay tenant-wide"

    op_hr = _token_payload(_emp(HR_TIEFBAU_ID, "sachbearbeiter_lohn", abteilung="Tiefbau"))
    op_scope = await resolve_department_scope(db, op_hr)
    assert op_scope.is_tenant_wide is False
    assert op_scope.is_self_only is False
    assert op_scope.abteilung == "Tiefbau"

    # Cross-department access must raise HTTP 403
    with pytest.raises(Exception) as exc:
        assert_department_access(op_scope, target_abteilung="Hochbau", target_user_id=MA_HOCHBAU_ID)
    assert getattr(exc.value, "status_code", None) == 403

    # Own department allowed
    assert_department_access(op_scope, target_abteilung="tiefbau", target_user_id=MA_TIEFBAU_ID)

    # Admin & pruefer_readonly stay tenant-wide even with operative abteilung; pruefer write blocked
    admin_scope = await resolve_department_scope(
        db, _token_payload(_emp(ADMIN_ID, "admin", abteilung="Tiefbau"))
    )
    pruefer_scope = await resolve_department_scope(
        db, _token_payload(_emp(PRUEFER_ID, "pruefer_readonly", abteilung="Tiefbau"))
    )
    assert admin_scope.is_tenant_wide is True
    assert pruefer_scope.is_tenant_wide is True
    with pytest.raises(Exception) as p_exc:
        assert_department_access(pruefer_scope, target_abteilung="Tiefbau", for_write=True)
    assert getattr(p_exc.value, "status_code", None) == 403


# =============================================================================
# 2. INBOX CROSS-DEPT IDOR, SELF-DECISION & ZEITEINTRAG OWNERSHIP
# =============================================================================


def test_inbox_operative_sachbearbeiter_cross_dept_and_self_decision_blocked(
    identity_mock, monkeypatch
):
    central_limiter.reset()
    hr_tiefbau = _emp(HR_TIEFBAU_ID, "sachbearbeiter_lohn", abteilung="Tiefbau")
    ma_tiefbau = _emp(MA_TIEFBAU_ID, "mitarbeiter", abteilung="Tiefbau")
    ma_hochbau = _emp(MA_HOCHBAU_ID, "mitarbeiter", abteilung="Hochbau")

    konf_id = uuid4()
    hochbau_konf = SimpleNamespace(
        id=konf_id, tenant_id=TENANT_A, user_id=MA_HOCHBAU_ID,
        work_date=date(2026, 12, 1), raw_gross_min=420, recorded_break_min=0,
        auto_break_min=30, raw_order_min=420, auftrag_id=None,
        state="AUTO_BREAK_UNREVIEWED", break_start_utc=None, break_end_utc=None,
        override_reason_code=None, resolution_reason=None,
        resolved_by=None, resolved_at_utc=None, reminder_sent_at_utc=None,
        created_at_utc=datetime.now(timezone.utc),
    )

    monkeypatch.setattr(
        abteilung_rbac,
        "load_scoped_user_ids",
        lambda db, scope: _async_val({MA_TIEFBAU_ID, HR_TIEFBAU_ID}),
    )

    # Remove unused _InboxDb stub and compact test setup
    async def _target_for_hochbau(db, scope, target_user_id, *, for_write=False, allow_self=True):
        if target_user_id == MA_HOCHBAU_ID:
            from fastapi import HTTPException
            raise HTTPException(status_code=403, detail="Cross-dept forbidden")
        return ma_tiefbau

    monkeypatch.setattr("app.routers.inbox.assert_target_user_access", _target_for_hochbau)
    monkeypatch.setattr("app.routers.inbox.load_scoped_user_ids", lambda db, scope: _async_val({MA_TIEFBAU_ID}))

    fake_db = _RoutingDb([
        ("FROM auto_pause_konflikt", lambda s: _mk_scalars_res([hochbau_konf])),
    ])
    app.dependency_overrides[get_db] = lambda: fake_db
    identity_mock.set(hr_tiefbau)
    headers = _auth_header(hr_tiefbau)

    try:
        client = TestClient(app)
        assert client.post(
            "/api/v1/inbox/auto-pause",
            headers=headers,
            json={"user_id": str(MA_HOCHBAU_ID), "work_date": "2026-12-01", "raw_gross_min": 420, "recorded_break_min": 0, "auto_break_min": 30, "raw_order_min": 420},
        ).status_code == 403

        now = datetime.now(timezone.utc)
        assert client.post(
            f"/api/v1/inbox/auto-pause/{konf_id}/resolve-break",
            headers=headers,
            json={"break_start_utc": (now - timedelta(hours=2)).isoformat(), "break_end_utc": (now - timedelta(hours=1, minutes=30)).isoformat(), "reason": "Pause nachgetragen"},
        ).status_code == 403

        self_konf = SimpleNamespace(**{**hochbau_konf.__dict__, "user_id": HR_TIEFBAU_ID})
        fake_db.handlers = [("FROM auto_pause_konflikt", lambda s: _mk_scalars_res([self_konf]))]
        r_self = client.post(
            f"/api/v1/inbox/auto-pause/{konf_id}/override",
            headers=headers,
            json={"override_reason_code": "NOTFALL", "reason": "Eigene Freigabe verboten"},
        )
        assert r_self.status_code == 403
        assert r_self.json()["detail"]["code"] == "TWO_ACCOUNT_RULE_NO_SELF_DECISION"

        identity_mock.set(ma_tiefbau)
        fake_db.handlers = []
        assert client.post(
            "/api/v1/inbox/nachbearbeitungen",
            headers=_auth_header(ma_tiefbau),
            json={"work_date": "2026-12-01", "zeiteintrag_id": str(uuid4()), "edit_kind": "MISSING_BREAK", "after_json": {"pause_min": 30}, "reason": "Fremden Stempel kapern"},
        ).status_code == 404

        storniert_entry = SimpleNamespace(id=uuid4(), tenant_id=TENANT_A, user_id=MA_TIEFBAU_ID, is_storniert=True)
        fake_db.handlers = [("zeiteintrag", lambda s: _mk_scalars_res([storniert_entry]))]
        assert client.post(
            "/api/v1/inbox/nachbearbeitungen",
            headers=_auth_header(ma_tiefbau),
            json={"work_date": "2026-12-01", "zeiteintrag_id": str(storniert_entry.id), "edit_kind": "MISSING_BREAK", "after_json": {"pause_min": 30}, "reason": "Stornierten Stempel nachbearbeiten"},
        ).status_code == 409
    finally:
        app.dependency_overrides.pop(get_db, None)


# =============================================================================
# 3. ANALYTICS & URLAUBSKONTO MATRIX RBAC
# =============================================================================


@pytest.mark.asyncio
async def test_analytics_and_urlaubskonto_matrix_dept_isolation(monkeypatch):
    hr_tiefbau = _emp(HR_TIEFBAU_ID, "sachbearbeiter_lohn", abteilung="Tiefbau")
    disp_tiefbau = _emp(DISP_TIEFBAU_ID, "disponent", abteilung="Tiefbau")
    ma_tiefbau = _emp(MA_TIEFBAU_ID, "mitarbeiter", abteilung="Tiefbau")
    ma_hochbau = _emp(MA_HOCHBAU_ID, "mitarbeiter", abteilung="Hochbau")

    svc = AnalyticsService(_EmptyExecuteDb())
    assert await svc._darf_mitarbeiter_sehen(tenant_id=TENANT_A, current_user=_token_payload(hr_tiefbau), mitarbeiter=ma_tiefbau) is True
    assert await svc._darf_mitarbeiter_sehen(tenant_id=TENANT_A, current_user=_token_payload(hr_tiefbau), mitarbeiter=ma_hochbau) is False
    assert await svc._darf_mitarbeiter_sehen(tenant_id=TENANT_A, current_user=_token_payload(disp_tiefbau), mitarbeiter=ma_hochbau) is False

    svc_with_user = AnalyticsService(_EmptyExecuteDb(scalar_results=[ma_hochbau]))
    with pytest.raises(PermissionError):
        await svc_with_user.lade_mitarbeiter(tenant_id=TENANT_A, current_user=_token_payload(disp_tiefbau), user_id=MA_HOCHBAU_ID)

    fake_db = _RoutingDb([
        ("SELECT mitarbeiter.kolonne_id", lambda s: _mk_scalars_res([])),
        ("FROM kolonne_mitglied", lambda s: _mk_scalars_res([])),
        ("FROM kolonne", lambda s: _mk_scalars_res([])),
        ("FROM mitarbeiter", lambda s: _mk_scalars_res([ma_tiefbau])),
    ])
    with pytest.raises(PermissionError):
        await lade_abwesenheits_matrix(
            fake_db, tenant_id=TENANT_A, von=date(2026, 12, 1), bis=date(2026, 12, 14),
            kolonne_id=KOL_HOCHBAU_ID, current_user=_token_payload(hr_tiefbau),
        )

    async def _raise_perm(*args, **kwargs):
        raise PermissionError("Zugriff außerhalb der eigenen Abteilung nicht erlaubt")

    monkeypatch.setattr(urlaubskonten_router, "lade_abwesenheits_matrix", _raise_perm)
    with pytest.raises(Exception) as http_exc:
        await urlaubskonten_router.get_abwesenheits_matrix(
            request=_fake_request(), von=date(2026, 12, 1), bis=date(2026, 12, 14),
            kolonne_id=KOL_HOCHBAU_ID, current_user=_token_payload(hr_tiefbau), tenant_id=TENANT_A, db=fake_db,
        )
    assert getattr(http_exc.value, "status_code", None) == 403


# =============================================================================
# 4. KOLONNEN, AUFTRAEGE & MONATSABSCHLUESSE ISOLATION
# =============================================================================


@pytest.mark.asyncio
async def test_kolonnen_auftraege_monatsabschluesse_cross_dept_blocked(monkeypatch):
    ma_tiefbau = _emp(MA_TIEFBAU_ID, "mitarbeiter", abteilung="Tiefbau", kolonne_id=KOL_TIEFBAU_ID)
    hr_tiefbau = _emp(HR_TIEFBAU_ID, "sachbearbeiter_lohn", abteilung="Tiefbau")

    kol_tief = SimpleNamespace(
        id=KOL_TIEFBAU_ID, tenant_id=TENANT_A, name="Tiefbau 1",
        beschreibung=None, kolonnenfuehrer_id=None, is_active=True,
        created_at=datetime.now(timezone.utc),
    )
    kol_hoch = SimpleNamespace(
        id=KOL_HOCHBAU_ID, tenant_id=TENANT_A, name="Hochbau 1",
        beschreibung=None, kolonnenfuehrer_id=None, is_active=True,
        created_at=datetime.now(timezone.utc),
    )
    monkeypatch.setattr(KolonneRepo, "list", lambda self, **kw: _async_val([kol_tief, kol_hoch]))
    monkeypatch.setattr(KolonneRepo, "get", lambda self, **kw: _async_val(kol_hoch))
    monkeypatch.setattr(kolonnen_router, "load_allowed_kolonne_ids", lambda db, scope, pk: _async_val({KOL_TIEFBAU_ID}))
    monkeypatch.setattr(kolonnen_router, "resolve_department_scope", lambda db, cu: _async_val(SimpleNamespace(is_tenant_wide=False)))

    rows = await kolonnen_router.list_kolonnen(
        request=_fake_request(),
        is_active=None,
        current_user=_token_payload(ma_tiefbau),
        tenant_id=TENANT_A,
        db=_EmptyExecuteDb(),
    )
    assert [r.id for r in rows] == [KOL_TIEFBAU_ID]

    with pytest.raises(Exception) as kol_exc:
        await kolonnen_router.get_kolonne(
            request=_fake_request(),
            kolonne_id=KOL_HOCHBAU_ID,
            current_user=_token_payload(ma_tiefbau),
            tenant_id=TENANT_A,
            db=_EmptyExecuteDb(),
        )
    assert getattr(kol_exc.value, "status_code", None) == 403

    # Auftrag assigned to foreign kolonne -> 403; unassigned auftrag visible
    auf_hoch = SimpleNamespace(
        id=uuid4(), tenant_id=TENANT_A, name="Hochbau Bau", nummer="H-1",
        beschreibung=None, kunde=None, adresse=None, start_datum=None, ende_datum=None,
        status="aktiv", budget_stunden=None, is_active=True,
        created_at=datetime.now(timezone.utc), kolonne_id=KOL_HOCHBAU_ID, typ="kunde",
    )
    monkeypatch.setattr(AuftragRepo, "get", lambda self, **kw: _async_val(auf_hoch))
    monkeypatch.setattr(auftraege_helfer, "load_allowed_kolonne_ids", lambda db, scope, pk: _async_val({KOL_TIEFBAU_ID}))
    monkeypatch.setattr(auftraege_helfer, "resolve_department_scope", lambda db, cu: _async_val(SimpleNamespace(is_tenant_wide=False)))

    with pytest.raises(Exception) as auf_exc:
        await auftraege_router.get_auftrag(
            request=_fake_request(),
            auftrag_id=auf_hoch.id,
            current_user=_token_payload(hr_tiefbau),
            tenant_id=TENANT_A,
            db=_EmptyExecuteDb(),
        )
    assert getattr(auf_exc.value, "status_code", None) == 403

    # Monatsabschluss Festgehalt patch: operative sachbearbeiter_lohn cannot alter Hochbau employee -> 403
    ma_hochbau = _emp(MA_HOCHBAU_ID, "mitarbeiter", abteilung="Hochbau")
    fake_db = _RoutingDb([("FROM mitarbeiter", lambda s: _mk_scalars_res([ma_hochbau]))])
    monkeypatch.setattr(
        monatsabschluesse_router,
        "resolve_department_scope",
        lambda db, cu: resolve_department_scope(_EmptyExecuteDb(), _token_payload(hr_tiefbau)),
    )
    with pytest.raises(Exception) as fg_exc:
        await monatsabschluesse_router.patch_festgehalt(
            request=_fake_request("PATCH"),
            user_id=MA_HOCHBAU_ID,
            data=SimpleNamespace(ist_festgehalt=True, grund="Unbefugt"),
            current_user=_token_payload(hr_tiefbau),
            tenant_id=TENANT_A,
            db=fake_db,
        )
    assert getattr(fg_exc.value, "status_code", None) == 403


# =============================================================================
# 5. AUTH, JWT ALG=NONE, MFA, PASSKEY HOST SPOOFING, GOBD & CSV SANITIZATION
# =============================================================================


def test_jwt_alg_none_and_refresh_bool_token_version_rejected(monkeypatch):
    import base64, json

    def _b64(obj):
        return base64.urlsafe_b64encode(json.dumps(obj).encode()).rstrip(b"=").decode()

    now = int(datetime.now(timezone.utc).timestamp())
    forged_none = f"{_b64({'alg': 'none', 'typ': 'JWT'})}.{_b64({'sub': str(ADMIN_ID), 'tenant_id': str(TENANT_A), 'type': 'access', 'exp': now + 3600})}."
    assert verify_token(forged_none, expected_type="access") is None
    with pytest.raises(AuthError):
        AuthService().decode_token(forged_none)

    # Refresh token with bool token_version=True (True == 1 in Python!) must fail when DB token_version == 1
    ma = _emp(MA_TIEFBAU_ID, "mitarbeiter", abteilung="Tiefbau")
    ma.token_version = 1
    bad_refresh = create_refresh_token({"sub": str(ma.id), "tenant_id": str(TENANT_A), "token_version": True})
    monkeypatch.setattr(auth_service, "load_by_sub", lambda db, uid: _async_val(ma))
    app.dependency_overrides[get_db] = lambda: _EmptyExecuteDb()
    try:
        client = TestClient(app)
        resp = client.post("/api/v1/auth/refresh", json={"refresh_token": bad_refresh})
        assert resp.status_code == 401
        # Malformed Bearer header with extra segments rejected with 401
        r_bad_hdr = client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {create_access_token({'sub': str(ma.id), 'tenant_id': str(TENANT_A)})} extra"},
        )
        assert r_bad_hdr.status_code == 401
    finally:
        app.dependency_overrides.pop(get_db, None)


def test_mfa_inactive_account_and_passkey_spoofed_host_origin_rejected(monkeypatch):
    central_limiter.reset()
    inactive = _emp(MA_TIEFBAU_ID, "mitarbeiter", is_active=False)
    mfa_tok = create_access_token({"sub": str(inactive.id), "tenant_id": str(TENANT_A), "type": "mfa"})
    monkeypatch.setattr(auth_service, "load_by_sub", lambda db, uid: _async_val(inactive))
    monkeypatch.setattr(mfa_service, "setup_starten", lambda *a, **kw: _async_val(("SECRET", "otpauth://totp/x")))
    app.dependency_overrides[get_db] = lambda: _EmptyExecuteDb()
    try:
        client = TestClient(app)
        r_mfa = client.post(
            "/api/v1/auth/mfa/setup",
            headers={"Authorization": f"Bearer {mfa_tok}"},
        )
        assert r_mfa.status_code == 401

        monkeypatch.setattr(passkey_service, "authentifizierung_starten", lambda *a, **kw: _async_val(({}, "chal")))
        r_orig = client.post(
            "/api/v1/auth/passkeys/login/options",
            headers={"Origin": "https://evil.attacker.example"},
            json={},
        )
        assert r_orig.status_code == 400

        r_host = client.post(
            "/api/v1/auth/passkeys/login/options",
            headers={"Host": "evil.attacker.example"},
            json={},
        )
        assert r_host.status_code == 400
    finally:
        app.dependency_overrides.pop(get_db, None)


def test_gobd_no_delete_routes_on_immutable_ledgers():
    immutable_prefixes = (
        "/api/v1/audit",
        "/api/v1/monatsabschluesse",
        "/api/v1/regieberichte",
        "/api/v1/aussendienst",
        "/api/v1/zeitbuchungen",
    )
    delete_paths = [
        r.path
        for r in app.routes
        if isinstance(r, APIRoute) and "DELETE" in r.methods
    ]
    for path in delete_paths:
        assert not path.startswith(immutable_prefixes), f"GoBD violation: DELETE route exposed at {path}"


@pytest.mark.parametrize(
    "payload",
    ["=CMD|' /C calc'!A0", "+SUM(1+1)", "-2+3", "@SUM(1+1)", "\t=1+1", "\r\n=1+1"],
)
def test_csv_formula_injection_neutralized(payload: str):
    escaped = sanitize_csv_value(payload)
    assert escaped.startswith("'"), f"Formula payload {payload!r} was not neutralized: {escaped!r}"


# =============================================================================
# 6. KALENDER, DATA_BREACH, GDPR, ZEITMODELLE & STUNDENZETTEL HARDENING
# =============================================================================


@pytest.mark.asyncio
async def test_kalender_mitarbeiter_and_matrix_department_scoped(monkeypatch):
    disp_tiefbau = _emp(DISP_TIEFBAU_ID, "disponent", abteilung="Tiefbau")
    captured_sql: list[str] = []

    class _CaptureDb(_EmptyExecuteDb):
        async def execute(self, stmt):
            captured_sql.append(str(stmt))
            return _mk_scalars_res([(MA_TIEFBAU_ID, "Max Tiefbau", KOL_TIEFBAU_ID)])

    monkeypatch.setattr(kalender_router, "load_scoped_user_ids", lambda db, s: _async_val({MA_TIEFBAU_ID}))
    monkeypatch.setattr(kalender_router, "load_allowed_kolonne_ids", lambda db, s, pk: _async_val({KOL_TIEFBAU_ID}))
    rows = await kalender_router.mitarbeiter_liste(
        request=_fake_request(), current_user=_token_payload(disp_tiefbau), tenant_id=TENANT_A, db=_CaptureDb()
    )
    assert len(rows) == 1 and any("mitarbeiter.id IN" in s for s in captured_sql)

    with pytest.raises(Exception) as km_exc:
        await kalender_router.team_matrix(
            request=_fake_request(), von_datum=date(2026, 12, 1), bis_datum=date(2026, 12, 7),
            kolonne_id=KOL_HOCHBAU_ID, current_user=_token_payload(disp_tiefbau), tenant_id=TENANT_A, db=_CaptureDb(),
        )
    assert getattr(km_exc.value, "status_code", None) == 403


def test_data_breach_restricted_and_no_error_leak(identity_mock, monkeypatch):
    central_limiter.reset()
    client = TestClient(app)
    for rolle, uid in [("mitarbeiter", MA_TIEFBAU_ID), ("kolonnenführer", KOL_TIEFBAU_ID), ("disponent", DISP_TIEFBAU_ID)]:
        emp = _emp(uid, rolle, abteilung="Tiefbau")
        identity_mock.set(emp)
        hdrs = _auth_header(emp)
        for url in ("/api/v1/data-breach/list", f"/api/v1/data-breach/{uuid4()}", f"/api/v1/data-breach/{uuid4()}/timeline"):
            assert client.get(url, headers=hdrs).status_code == 403

    admin = _emp(ADMIN_ID, "admin")
    identity_mock.set(admin)
    monkeypatch.setattr(DataBreachService, "report_breach", AsyncMock(side_effect=RuntimeError("SECRET_DB_TRACE")))
    app.dependency_overrides[get_db] = lambda: _EmptyExecuteDb()
    try:
        r_err = client.post(
            "/api/v1/data-breach/report", headers=_auth_header(admin),
            json={"description": "Test Vorfall mindestens zehn Zeichen", "affected_data": ["email"], "detected_by": "audit"},
        )
        assert r_err.status_code == 400 and "SECRET_DB_TRACE" not in r_err.text
    finally:
        app.dependency_overrides.pop(get_db, None)


def test_gdpr_and_stundenzettel_headers_and_no_500_leak(identity_mock, monkeypatch):
    central_limiter.reset()
    client = TestClient(app)
    ma = _emp(MA_TIEFBAU_ID, "mitarbeiter", abteilung="Tiefbau")
    identity_mock.set(ma)
    hdrs = _auth_header(ma)
    app.dependency_overrides[get_db] = lambda: _EmptyExecuteDb()
    try:
        monkeypatch.setattr(GDPRExportFacade, "export_user_data", AsyncMock(return_value=(b"ok", 'bad"\r\nX-Evil: 1.csv', "text/csv")))
        r_ok = client.get("/api/v1/gdpr/export-my-data", headers=hdrs)
        assert r_ok.status_code == 200 and "\r" not in r_ok.headers["content-disposition"] and "filename*=UTF-8''" in r_ok.headers["content-disposition"]

        monkeypatch.setattr(GDPRExportFacade, "export_user_data", AsyncMock(side_effect=RuntimeError("RAW_SQL_LEAK")))
        r_fail = client.get("/api/v1/gdpr/export-my-data", headers=hdrs)
        assert r_fail.status_code == 500 and "RAW_SQL_LEAK" not in r_fail.text

        admin = _emp(ADMIN_ID, "admin")
        identity_mock.set(admin)
        monkeypatch.setattr(
            StundenzettelService, "kundennachweis",
            AsyncMock(return_value=SimpleNamespace(auftrag_nummer='A-1"\r\nX-Injected: 1', auftrag_name="Bau", periode_von=date(2026, 12, 1), periode_bis=date(2026, 12, 7), zeilen=[])),
        )
        monkeypatch.setattr(stundenzettel_router, "erzeuge_kundennachweis_pdf", lambda *a, **kw: b"%PDF-1.4")
        r_pdf = client.get(f"/api/v1/stundenzettel/kundennachweis?auftrag_id={uuid4()}&von=2026-12-01&bis=2026-12-07", headers=_auth_header(admin))
        assert r_pdf.status_code == 200 and "\r" not in r_pdf.headers["content-disposition"] and "filename*=UTF-8''" in r_pdf.headers["content-disposition"]
    finally:
        app.dependency_overrides.pop(get_db, None)


@pytest.mark.asyncio
async def test_zeitmodelle_soft_delete_and_prognose_rbac(monkeypatch):
    admin = _emp(ADMIN_ID, "admin")
    modell = SimpleNamespace(id=uuid4(), tenant_id=TENANT_A, name="40h", typ="woche", konfiguration={}, is_active=True)

    class _SoftDeleteDb(_EmptyExecuteDb):
        delete_called = False
        async def delete(self, obj):
            self.delete_called = True

    db = _SoftDeleteDb()
    monkeypatch.setattr(zeitmodelle_router, "_modell_scoped", lambda d, tid, mid: _async_val(modell))
    monkeypatch.setattr(zeitmodelle_router, "record_change_history", AsyncMock())
    await zeitmodelle_router.zeitmodell_loeschen(modell.id, db=db, tenant=_token_payload(admin))
    assert modell.is_active is False and db.delete_called is False

    ma_tiefbau = _emp(MA_TIEFBAU_ID, "mitarbeiter", abteilung="Tiefbau")
    ma_hochbau = _emp(MA_HOCHBAU_ID, "mitarbeiter", abteilung="Hochbau")
    prog_db = _RoutingDb([("FROM mitarbeiter", lambda s: _mk_scalars_res([ma_hochbau]))])
    with pytest.raises(Exception) as p_exc:
        await zeitmodelle_router.soll_prognose(
            mitarbeiter_id=MA_HOCHBAU_ID, von=date(2026, 12, 1), bis=date(2026, 12, 7),
            db=prog_db, current_user=_token_payload(ma_tiefbau),
        )
    assert getattr(p_exc.value, "status_code", None) == 403


async def _async_val(val):
    return val
