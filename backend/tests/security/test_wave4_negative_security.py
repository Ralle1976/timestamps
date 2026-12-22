"""TimeStamps Backend - Wave 4 Negative Security Tests (Slice 2D).

Active, non-skipped negative security test suite (zero Postgres required):
- SQL Injection (SQLi) in query params, UUID path params, and JSON bodies
- XSS sanitization & CSV/DATEV formula injection escaping
- IDOR (Cross-Tenant & Cross-User isolation)
- RBAC privilege escalation (mitarbeiter, kolonnenfuehrer, admin, pruefer_readonly)
- Path traversal & JWT token type abuse
"""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from fastapi import status
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.limiter import limiter as central_limiter
from app.core.security import (
    create_access_token,
    create_refresh_token,
    generate_password_reset_token,
)
from app.main import app
from app.repositories.antrag_repo import AntragRepo
from app.repositories.audit_repo import AuditRepo
from app.repositories.auftrag_repo import AuftragRepo
from app.repositories.korrektur_repo import KorrekturRepo
from app.repositories.zeiteintrag_repo import ZeiteintragRepo
from app.services.analytics_auswertung import MitarbeiterKennzahlen
from app.services.analytics_service import AnalyticsBericht, AnalyticsService
from app.services.arbeitsunfall_service import ArbeitsunfallService
from app.services.export_service import ExportService
from app.services.stundenzettel_service import StundenzettelService
from app.utils.download_headers import content_disposition
from tests.fixtures import jwt_helpers

TENANT_A = UUID("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1")
TENANT_B = UUID("bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbb2")
USER_A = UUID("11111111-1111-1111-1111-111111111111")
USER_B = UUID("22222222-2222-2222-2222-222222222222")
ADMIN_A = UUID("33333333-3333-3333-3333-333333333333")
KOL_A = UUID("44444444-4444-4444-4444-444444444444")
PRUEFER_A = UUID("55555555-5555-5555-5555-555555555555")

SQLI_PAYLOADS = [
    "'; DROP TABLE zeiteintrag;--",
    "1 UNION SELECT id, password_hash FROM mitarbeiter--",
    "' OR '1'='1",
]
XSS_PAYLOADS = [
    "<script>alert(1)</script>",
    "<img src=x onerror=alert(1)>",
    "javascript:alert(1)",
    "<svg/onload=alert(1)>",
]


async def _async_val(val):
    return val


def _make_headers(user_id: UUID, tenant_id: UUID, role: str = "mitarbeiter") -> dict:
    tok = jwt_helpers.encode(
        jwt_helpers.payload(user_id, tenant_id, email=f"{role}@example.com", role="authenticated"),
        settings.JWT_SECRET,
        settings.JWT_ALGORITHM,
    )
    return {"Authorization": f"Bearer {tok}"}


def _make_mitarbeiter(*, user_id: UUID, tenant_id: UUID, rolle: str, erfasst_eigene_zeit: bool = True):
    return SimpleNamespace(
        id=user_id, tenant_id=tenant_id, auth_user_id=user_id, email=f"{rolle}@example.com",
        vorname="Test", nachname=rolle, name=f"Test {rolle}", rolle=rolle, kolonne_id=None,
        kolonne_mitgliedschaften=[], is_active=True, token_version=0, password_hash=None,
        erfasst_eigene_zeit=erfasst_eigene_zeit, preferred_locale="de",
    )


def _patch_write_repos(monkeypatch, now: datetime) -> UUID:
    """Stub write-path repos/services so validation & routers run cleanly without Postgres."""
    entry_id = uuid4()
    own_entry = SimpleNamespace(
        id=entry_id, tenant_id=TENANT_A, user_id=USER_A, typ="kommen",
        timestamp=now - timedelta(hours=2), timestamp_gerundet=now - timedelta(hours=2),
        notiz="alt", is_storniert=False,
    )
    monkeypatch.setattr(AuditRepo, "log", lambda self, **kw: _async_val(SimpleNamespace(id=uuid4())))
    monkeypatch.setattr(ZeiteintragRepo, "get", lambda self, **kw: _async_val(own_entry))
    # The employment guard (#116) reads the employee row; without Postgres there is none
    monkeypatch.setattr("app.routers.antraege.assert_antrag_im_beschaeftigungsfenster", lambda db, *args: _async_val(None))
    # The vacation-account guard (#114) rejects a request without an account for the year;
    # the payload assertions need the create path, so the account is stubbed.
    monkeypatch.setattr("app.services.urlaubskonto_service.konto_holen", lambda db, *args, **kw: _async_val(SimpleNamespace(jahr=date.today().year)))
    monkeypatch.setattr("app.services.urlaubskonto_service.konto_stand", lambda db, *args, **kw: _async_val({"verbleibend_tage": 30.0}))
    monkeypatch.setattr(AntragRepo, "create", lambda self, **kw: _async_val(SimpleNamespace(
        id=uuid4(), typ=kw["typ"], von_datum=kw["von_datum"], bis_datum=kw["bis_datum"],
        dauer_stunden=None, grund=kw["grund"], status=kw["status"], genehmigt_von=None,
        genehmigt_am=kw["genehmigt_am"], ablehnungsgrund=None, created_at=now,
    )))
    monkeypatch.setattr(KorrekturRepo, "create", lambda self, **kw: _async_val(SimpleNamespace(
        id=uuid4(), tenant_id=kw["tenant_id"], user_id=kw["user_id"], zeiteintrag_id=kw["zeiteintrag_id"],
        feld=kw["feld"], alt_wert=kw["alt_wert"], neu_wert=kw["neu_wert"], grund=kw["grund"],
        status="offen", created_at=now,
    )))
    monkeypatch.setattr("app.routers.korrekturen.baue_antwort", lambda db, *, antrag, **kw: _async_val({
        "id": antrag.id, "zeiteintrag_id": antrag.zeiteintrag_id, "user_id": antrag.user_id,
        "user_name": "Test", "feld": antrag.feld, "alt_wert": antrag.alt_wert, "neu_wert": antrag.neu_wert,
        "grund": antrag.grund, "status": antrag.status, "rueckfrage": None, "antwort": None,
        "entscheidung_notiz": None, "entschieden_von": None, "entschieden_von_name": None,
        "entschieden_am": None, "created_at": now, "updated_at": now,
    }))
    monkeypatch.setattr(AuftragRepo, "create", lambda self, **kw: _async_val(SimpleNamespace(
        id=uuid4(), name=kw["name"], nummer=kw["nummer"], beschreibung=kw["beschreibung"],
        kunde=kw["kunde"], adresse=kw["adresse"], start_datum=kw["start_datum"], ende_datum=kw["ende_datum"],
        status="aktiv", budget_stunden=None, is_active=True, created_at=now, kolonne_id=kw["kolonne_id"], typ="kunde",
    )))
    monkeypatch.setattr(ArbeitsunfallService, "anlegen", lambda self, *, tenant_id, user_id, data: _async_val(SimpleNamespace(
        id=uuid4(), unfall_nummer="AU-2026-001", mitarbeiter_id=data.mitarbeiter_id, betroffener_name="Max",
        auftrag_id=data.auftrag_id, ereignis_zeitpunkt=data.ereignis_zeitpunkt, ort=data.ort,
        unfallhergang=data.unfallhergang, verletzungsart=data.verletzungsart, koerperstelle=data.koerperstelle,
        toedlich=False, arbeitsunfaehig_tage=0, meldefrist_bis=date.today() + timedelta(days=3),
        erste_hilfe=None, erste_hilfe_durch=None, zeugen=[], status="erfasst",
        bg_gemeldet_am=None, bg_aktenzeichen=None, created_at=now, updated_at=now,
    )))
    return entry_id


@pytest.fixture
def actor_session(identity_mock):
    central_limiter.reset()
    client = TestClient(app)

    def _as(*, rolle: str = "mitarbeiter", tenant_id: UUID = TENANT_A, user_id: UUID = USER_A, erfasst_eigene_zeit: bool = True):
        ma = _make_mitarbeiter(user_id=user_id, tenant_id=tenant_id, rolle=rolle, erfasst_eigene_zeit=erfasst_eigene_zeit)
        identity_mock.set(ma)
        return client, _make_headers(user_id, tenant_id, rolle), ma

    yield _as
    central_limiter.reset()


@pytest.mark.parametrize("payload", SQLI_PAYLOADS)
def test_sqli_uuid_path_params_rejected_with_422(actor_session, payload: str):
    """UUID path params reject SQLi strings with 422 (never 500)."""
    client, headers, _ = actor_session(rolle="admin", erfasst_eigene_zeit=False)
    endpoints = [
        ("PATCH", f"/api/v1/zeiterfassung/entries/{payload}", {"params": {"notiz": "x"}}),
        ("DELETE", f"/api/v1/zeiterfassung/entries/{payload}", {"params": {"grund": "storno1"}}),
        ("GET", f"/api/v1/antraege/{payload}", {}),
        ("PATCH", f"/api/v1/antraege/{payload}/withdraw", {}),
        ("GET", f"/api/v1/korrekturen/{payload}", {}),
        ("POST", f"/api/v1/korrekturen/{payload}/zurueckziehen", {}),
        ("GET", f"/api/v1/auftraege/{payload}", {}),
        ("GET", f"/api/v1/kolonnen/{payload}", {}),
        ("GET", f"/api/v1/arbeitsunfaelle/{payload}", {}),
    ]
    for method, url, kwargs in endpoints:
        resp = client.request(method, url, headers=headers, **kwargs)
        assert resp.status_code in (404, 422), f"{method} {url} -> {resp.status_code}"
        assert resp.status_code < 500


@pytest.mark.parametrize("payload", SQLI_PAYLOADS)
def test_sqli_query_params_safe_or_rejected(actor_session, payload: str):
    """Query params reject invalid types/enums with 422 or parameterize safely (never 500)."""
    client, headers, _ = actor_session(rolle="admin", erfasst_eigene_zeit=False)
    for url, params in [
        ("/api/v1/zeiterfassung/history", {"limit": payload}),
        ("/api/v1/zeiterfassung/history", {"von_datum": payload}),
        ("/api/v1/zeiterfassung/history", {"typ": payload}),
        ("/api/v1/antraege", {"status_filter": payload}),
        ("/api/v1/korrekturen", {"status": payload}),
        ("/api/v1/korrekturen", {"limit": payload}),
        ("/api/v1/auftraege", {"status_filter": payload}),
        ("/api/v1/kolonnen", {"is_active": payload}),
        ("/api/v1/arbeitsunfaelle", {"status": payload}),
        ("/api/v1/arbeitsunfaelle", {"mitarbeiter_id": payload}),
        ("/api/v1/tarif-slices", {"entity_id": payload}),
    ]:
        resp = client.get(url, headers=headers, params=params)
        assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY, f"{url} {params} -> {resp.status_code}"

    resp = client.get("/api/v1/tarif-slices", headers=headers, params={"entity_type": payload})
    assert resp.status_code == status.HTTP_200_OK
    assert resp.json()["all"] == []


@pytest.mark.parametrize("payload", SQLI_PAYLOADS)
def test_sqli_json_bodies_across_routers(actor_session, write_path_mocks, monkeypatch, payload: str):
    """SQLi strings in JSON bodies are parameterized safely or rejected with 422 (never 500)."""
    now = datetime.now(timezone.utc)
    entry_id = _patch_write_repos(monkeypatch, now)
    client, headers, _ = actor_session(rolle="mitarbeiter", user_id=USER_A)

    assert client.post("/api/v1/zeiterfassung/clockin", headers=headers, json={"typ": "kommen", "notiz": payload}).status_code == 200
    assert client.post("/api/v1/antraege", headers=headers, json={
        "typ": "urlaub", "von_datum": (date.today() + timedelta(days=5)).isoformat(),
        "bis_datum": (date.today() + timedelta(days=6)).isoformat(), "grund": payload,
    }).status_code == 201
    assert client.post("/api/v1/korrekturen", headers=headers, json={
        "zeiteintrag_id": str(entry_id), "feld": "notiz", "neuer_wert": payload, "grund": f"Korrektur {payload}",
    }).status_code == 201

    client, admin_headers, _ = actor_session(rolle="admin", user_id=ADMIN_A, erfasst_eigene_zeit=False)
    assert client.post("/api/v1/auftraege", headers=admin_headers, json={"name": "Bau", "nummer": payload}).status_code == 422
    assert client.post("/api/v1/auftraege", headers=admin_headers, json={"name": payload, "nummer": "AUF-01", "beschreibung": payload, "kunde": payload}).status_code == 201
    assert client.post("/api/v1/kolonnen", headers=admin_headers, json={"name": payload, "beschreibung": payload}).status_code == 422
    assert client.post("/api/v1/arbeitsunfaelle", headers=admin_headers, json={
        "mitarbeiter_id": str(USER_A), "ereignis_zeitpunkt": (now - timedelta(hours=1)).isoformat(),
        "ort": f"Halle {payload}", "unfallhergang": f"Sturz {payload}", "verletzungsart": f"Prellung {payload}",
    }).status_code == 201
    assert client.post("/api/v1/tarif-slices", headers=admin_headers, json={
        "entity_type": "tarif_rate", "entity_id": str(uuid4()), "code": payload[:32], "label": payload,
        "hourly_rate_eur": "25.50", "valid_from": date.today().isoformat(), "reason": f"Tarif {payload}",
    }).status_code == 201


@pytest.mark.parametrize("xss", XSS_PAYLOADS)
def test_xss_sanitization_across_text_inputs(actor_session, write_path_mocks, monkeypatch, xss: str):
    """XSS tags are stripped or rejected with 422 across clockin, antraege, korrekturen, auftraege & kolonnen."""
    now = datetime.now(timezone.utc)
    entry_id = _patch_write_repos(monkeypatch, now)
    client, headers, _ = actor_session(rolle="mitarbeiter", user_id=USER_A)

    r_clock = client.post("/api/v1/zeiterfassung/clockin", headers=headers, json={"typ": "kommen", "notiz": xss})
    assert r_clock.status_code == 200
    assert "<" not in (r_clock.json()["notiz"] or "") and ">" not in (r_clock.json()["notiz"] or "")

    r_ant = client.post("/api/v1/antraege", headers=headers, json={
        "typ": "urlaub", "von_datum": (date.today() + timedelta(days=5)).isoformat(),
        "bis_datum": (date.today() + timedelta(days=6)).isoformat(), "grund": xss,
    })
    assert r_ant.status_code == 201
    assert "<" not in (r_ant.json()["grund"] or "")

    r_korr = client.post("/api/v1/korrekturen", headers=headers, json={
        "zeiteintrag_id": str(entry_id), "feld": "notiz", "neuer_wert": xss, "grund": f"Grund {xss}",
    })
    assert r_korr.status_code == 201
    assert "<" not in r_korr.json()["grund"] and "<" not in r_korr.json()["neu_wert"]["wert"]

    client, admin_headers, _ = actor_session(rolle="admin", user_id=ADMIN_A, erfasst_eigene_zeit=False)
    assert client.post("/api/v1/kolonnen", headers=admin_headers, json={"name": xss}).status_code == 422
    assert client.post("/api/v1/auftraege", headers=admin_headers, json={"name": "Bau", "nummer": xss}).status_code == 422
    r_auf = client.post("/api/v1/auftraege", headers=admin_headers, json={"name": f"Projekt {xss}", "nummer": "AUF-99", "kunde": xss})
    assert r_auf.status_code == 201
    assert "<" not in r_auf.json()["name"] and "<" not in (r_auf.json()["kunde"] or "")


def test_csv_and_datev_export_formula_injection_escaped(actor_session, monkeypatch):
    """CSV & DATEV exports prefix =, +, -, @, \\t, \\r strings with single quote while keeping numeric negatives."""
    def _mk(uid, name, pnr, saldo):
        return MitarbeiterKennzahlen(
            user_id=uid, name=name, personalnummer=pnr, kolonne_id=None,
            soll_stunden=Decimal("160.00"), ist_stunden=Decimal("157.50"), saldo_stunden=saldo,
            kumulativ_saldo_stunden=saldo, urlaub_stunden=Decimal("0.00"), krank_stunden=Decimal("0.00"),
            nacht_stunden=Decimal("0.00"), sonntag_stunden=Decimal("0.00"), feiertag_stunden=Decimal("0.00"),
            pausen_verstoesse=0, tages_verstoesse=0, ruhezeit_verstoesse=0, tage=20,
            compliance_status="gruen", warnungen=(),
        )

    kz = (_mk(USER_A, "@SUM(1+1)*cmd|' /C calc'!A0", "=CMD|' /C calc'!A0", Decimal("-2.50")),
          _mk(USER_B, "+1+1", "\t=HYPERLINK(\"http://evil\")", Decimal("0.00")))
    bericht = AnalyticsBericht(
        zeitraum_typ="monat", zeitraum_label="2026-12", von=date(2026, 12, 1), bis=date(2026, 12, 31),
        kennzahlen=kz, serie=(), summe=kz[0], hinweise=(), gesamt_mitarbeiter=2,
    )
    monkeypatch.setattr(AnalyticsService, "bericht", lambda self, **kw: _async_val(bericht))
    monkeypatch.setattr(AuditRepo, "log", lambda self, **kw: _async_val(SimpleNamespace(id=uuid4())))

    client, admin_headers, _ = actor_session(rolle="admin", user_id=ADMIN_A, erfasst_eigene_zeit=False)
    csv_resp = client.get("/api/v1/analytics/export/csv", headers=admin_headers)
    assert csv_resp.status_code == 200 and csv_resp.headers["X-Content-Type-Options"] == "nosniff"
    csv_text = csv_resp.content.decode("utf-8-sig")
    for expected in ("'=CMD|' /C calc'!A0", "'@SUM(1+1)*cmd|' /C calc'!A0", "'+1+1", "'\t=HYPERLINK", ";-2,50;"):
        assert expected in csv_text

    datev_resp = client.get("/api/v1/analytics/export/datev", headers=admin_headers)
    assert datev_resp.status_code == 200
    datev_text = datev_resp.content.decode("utf-8-sig")
    assert "'=CMD|' /C calc'!A0" in datev_text and "'\t=HYPERLINK" in datev_text


def test_idor_cross_tenant_blocked_with_404(actor_session, monkeypatch):
    """Tenant A cannot read or mutate Tenant B resources across export, bauakte, arbeitsunfaelle, korrekturen, antraege."""
    job_b, ant_b, korr_b, unf_b, auf_b = uuid4(), uuid4(), uuid4(), uuid4(), uuid4()
    exp_s = {(TENANT_B, job_b): SimpleNamespace(id=job_b, tenant_id=TENANT_B, datei_pfad=None)}
    ant_s = {(TENANT_B, ant_b): SimpleNamespace(id=ant_b, tenant_id=TENANT_B, user_id=USER_B)}
    kor_s = {(TENANT_B, korr_b): SimpleNamespace(id=korr_b, tenant_id=TENANT_B, user_id=USER_B)}
    monkeypatch.setattr(ExportService, "get_job", lambda self, tid, jid: _async_val(exp_s.get((tid, jid))))
    monkeypatch.setattr(AntragRepo, "get", lambda self, *, tenant_id, antrag_id, user_id=None: _async_val(ant_s.get((tenant_id, antrag_id))))
    monkeypatch.setattr(KorrekturRepo, "get", lambda self, *, tenant_id, antrag_id, user_id=None: _async_val(kor_s.get((tenant_id, antrag_id))))

    client, admin_headers, _ = actor_session(rolle="admin", tenant_id=TENANT_A, user_id=ADMIN_A, erfasst_eigene_zeit=False)
    for method, url, kw in [
        ("GET", f"/api/v1/export/jobs/{job_b}", {}),
        ("POST", f"/api/v1/export/jobs/{job_b}/process", {}),
        ("GET", f"/api/v1/export/jobs/{job_b}/download", {}),
        ("GET", f"/api/v1/auftraege/{auf_b}/bauakte", {}),
        ("POST", f"/api/v1/auftraege/{auf_b}/bauakte/eintraege", {"json": {"inhalt_text": "IDOR"}}),
        ("GET", f"/api/v1/arbeitsunfaelle/{unf_b}", {}),
        ("GET", f"/api/v1/korrekturen/{korr_b}", {}),
        ("POST", f"/api/v1/korrekturen/{korr_b}/zurueckziehen", {}),
        ("GET", f"/api/v1/antraege/{ant_b}", {}),
        ("PATCH", f"/api/v1/antraege/{ant_b}/withdraw", {}),
        ("PATCH", f"/api/v1/antraege/{ant_b}/approve", {"json": {"status": "genehmigt"}}),
    ]:
        resp = client.request(method, url, headers=admin_headers, **kw)
        assert resp.status_code == status.HTTP_404_NOT_FOUND, f"{method} {url} -> {resp.status_code}"


def test_idor_cross_user_blocked_within_same_tenant(actor_session, monkeypatch):
    """mitarbeiter A cannot view/withdraw/approve mitarbeiter B's requests or access DATEV/unassigned bauakte."""
    ant_b = SimpleNamespace(id=uuid4(), tenant_id=TENANT_A, user_id=USER_B, typ="urlaub", status="offen")
    kor_b = SimpleNamespace(id=uuid4(), tenant_id=TENANT_A, user_id=USER_B, status="offen")
    unf_b = SimpleNamespace(
        id=uuid4(), tenant_id=TENANT_A, mitarbeiter_id=USER_B, unfall_nummer="AU-1", betroffener_name="B",
        auftrag_id=None, ereignis_zeitpunkt=datetime.now(timezone.utc), ort="X", unfallhergang="Hergang Text",
        verletzungsart="Schnitt", koerperstelle=None, toedlich=False, arbeitsunfaehig_tage=1,
        meldefrist_bis=date.today(), erste_hilfe=None, erste_hilfe_durch=None, zeugen=[], status="erfasst",
        bg_gemeldet_am=None, bg_aktenzeichen=None, created_at=datetime.now(timezone.utc), updated_at=datetime.now(timezone.utc),
    )
    bog_b = SimpleNamespace(id=uuid4(), tenant_id=TENANT_A, user_id=USER_B)
    entry_b_id = uuid4()

    monkeypatch.setattr(AntragRepo, "get", lambda self, *, tenant_id, antrag_id, user_id=None: _async_val(
        ant_b if tenant_id == TENANT_A and antrag_id == ant_b.id and user_id in (None, USER_B) else None
    ))
    monkeypatch.setattr(KorrekturRepo, "get", lambda self, *, tenant_id, antrag_id, user_id=None: _async_val(
        kor_b if tenant_id == TENANT_A and antrag_id == kor_b.id and user_id in (None, USER_B) else None
    ))
    monkeypatch.setattr(ZeiteintragRepo, "get", lambda self, *, tenant_id, entry_id, user_id=None: _async_val(None))
    monkeypatch.setattr(ArbeitsunfallService, "laden", lambda self, tid, uid: _async_val(unf_b))
    monkeypatch.setattr(StundenzettelService, "bogen_oder_404", lambda self, tid, bid: _async_val(bog_b))

    client, headers_a, _ = actor_session(rolle="mitarbeiter", tenant_id=TENANT_A, user_id=USER_A)
    assert client.get(f"/api/v1/antraege/{ant_b.id}", headers=headers_a).status_code == 404
    assert client.patch(f"/api/v1/antraege/{ant_b.id}/withdraw", headers=headers_a).status_code == 403
    assert client.patch(f"/api/v1/antraege/{ant_b.id}/approve", headers=headers_a, json={"status": "genehmigt"}).status_code == 403
    assert client.get(f"/api/v1/korrekturen/{kor_b.id}", headers=headers_a).status_code == 404
    assert client.post(f"/api/v1/korrekturen/{kor_b.id}/zurueckziehen", headers=headers_a).status_code == 404
    assert client.post(f"/api/v1/korrekturen/{kor_b.id}/antwort", headers=headers_a, json={"antwort": "Fremd"}).status_code == 404
    assert client.post("/api/v1/korrekturen", headers=headers_a, json={
        "zeiteintrag_id": str(entry_b_id), "feld": "notiz", "neuer_wert": "x", "grund": "Fremde ID",
    }).status_code == 404
    assert client.get(f"/api/v1/arbeitsunfaelle/{unf_b.id}", headers=headers_a).status_code == 403
    assert client.get(f"/api/v1/stundenzettel/{bog_b.id}", headers=headers_a).status_code == 403
    assert client.get("/api/v1/analytics/export/datev", headers=headers_a).status_code == 403


def test_rbac_mitarbeiter_blocked_from_admin_and_backoffice_routes(actor_session):
    """mitarbeiter gets 403 on settings, lohn-export, integrations, tarif-slices, monatsabschluesse & audit."""
    client, headers, _ = actor_session(rolle="mitarbeiter", user_id=USER_A)
    cases = [
        ("GET", "/api/v1/settings/mail", {}),
        ("PUT", "/api/v1/settings/mail", {"json": {"smtp_host": "mail.example.com", "smtp_port": 587, "smtp_user": "u", "smtp_from": "noreply@example.com", "smtp_security": "starttls"}}),
        ("GET", "/api/v1/lohn-export/profile", {}),
        ("POST", "/api/v1/lohn-export/laeufe", {"json": {"profil": "DATEV_LODAS"}}),
        ("POST", "/api/v1/integrations/orders/sync", {"json": {"extern_quelle": "erp", "auftraege": [{"extern_id": "1", "name": "Order 1"}]}}),
        ("GET", "/api/v1/tarif-slices", {}),
        ("POST", "/api/v1/tarif-slices", {"json": {"entity_type": "tarif_rate", "entity_id": str(uuid4()), "code": "T1", "label": "T", "hourly_rate_eur": "22.50", "valid_from": date.today().isoformat(), "reason": "RBAC test"}}),
        ("GET", "/api/v1/monatsabschluesse/uebersicht", {"params": {"jahr": 2026, "monat": 12}}),
        ("POST", f"/api/v1/monatsabschluesse/{USER_A}/2026/12/festschreibung", {}),
        ("GET", "/api/v1/audit/chain", {}),
        ("GET", "/api/v1/audit/verify-integrity", {}),
    ]
    for method, url, kw in cases:
        assert client.request(method, url, headers=headers, **kw).status_code == 403, f"{method} {url}"


def test_rbac_kolonnenfuehrer_blocked_from_tenant_admin_routes(actor_session):
    """kolonnenfuehrer gets 403 on require_tenant_admin endpoints."""
    client, headers, _ = actor_session(rolle="kolonnenführer", user_id=KOL_A)
    cases = [
        ("GET", "/api/v1/settings/mail", {}),
        ("PUT", "/api/v1/settings/mindestlohn", {"json": {"mindestlohn_eur": "14.50"}}),
        ("POST", "/api/v1/saetze/qualifikationen", {"json": {"name": "Meister"}}),
        ("POST", "/api/v1/saetze/mitarbeiter-stundensaetze", {"json": {"mitarbeiter_id": str(USER_A), "gueltig_von": date.today().isoformat(), "grund": "Test", "lohnsatz_eur": "25.00"}}),
        ("POST", "/api/v1/zeitmodelle", {"json": {"name": "40h", "typ": "woche", "konfiguration": {"soll_stunden_woche": 40}}}),
        ("POST", "/api/v1/tarif-slices", {"json": {"entity_type": "tarif_rate", "entity_id": str(uuid4()), "code": "T2", "label": "T", "hourly_rate_eur": "24.00", "valid_from": date.today().isoformat(), "reason": "Kolonnenfuehrer test"}}),
    ]
    for method, url, kw in cases:
        assert client.request(method, url, headers=headers, **kw).status_code == 403, f"{method} {url}"


@pytest.mark.parametrize("rolle,uid", [("admin", ADMIN_A), ("pruefer_readonly", PRUEFER_A)])
def test_rbac_admin_and_pruefer_readonly_blocked_from_self_stamping(actor_session, rolle: str, uid: UUID):
    """admin & pruefer_readonly are barred from self-stamping (403 even if erfasst_eigene_zeit=True)."""
    client, headers, _ = actor_session(rolle=rolle, user_id=uid, erfasst_eigene_zeit=True)
    assert client.post("/api/v1/zeiterfassung/clockin", headers=headers, json={"typ": "kommen", "notiz": "Forbidden"}).status_code == 403


def test_rbac_pruefer_readonly_blocked_from_all_writes(actor_session):
    """pruefer_readonly cannot execute any mutating HTTP request across protected routers."""
    client, headers, _ = actor_session(rolle="pruefer_readonly", user_id=PRUEFER_A, erfasst_eigene_zeit=False)
    writes = [
        ("POST", "/api/v1/zeiterfassung/clockin", {"json": {"typ": "kommen"}}),
        ("PATCH", f"/api/v1/zeiterfassung/entries/{uuid4()}", {"params": {"notiz": "edit"}}),
        ("DELETE", f"/api/v1/zeiterfassung/entries/{uuid4()}", {"params": {"grund": "storno"}}),
        ("POST", "/api/v1/antraege", {"json": {"typ": "urlaub", "von_datum": date.today().isoformat(), "bis_datum": date.today().isoformat()}}),
        ("POST", "/api/v1/korrekturen", {"json": {"zeiteintrag_id": str(uuid4()), "feld": "notiz", "neuer_wert": "x", "grund": "testgrund"}}),
        ("PUT", "/api/v1/settings/mindestlohn", {"json": {"mindestlohn_eur": "15.00"}}),
        ("POST", "/api/v1/auftraege", {"json": {"name": "Test"}}),
        ("POST", "/api/v1/tarif-slices", {"json": {"entity_type": "tarif_rate", "entity_id": str(uuid4()), "code": "T3", "label": "T", "hourly_rate_eur": "25.00", "valid_from": date.today().isoformat(), "reason": "Readonly write"}}),
        ("POST", "/api/v1/monatsabschluesse/retro-deltas", {"json": {"user_id": str(USER_A), "ursprung_jahr": 2026, "ursprung_monat": 11, "ziel_jahr": 2026, "ziel_monat": 12, "datum": "2026-11-15", "lohnart": "1001", "stunden_delta": 1.0, "grund": "Readonly retro"}}),
        ("POST", "/api/v1/audit/manual-check", {}),
    ]
    for method, url, kw in writes:
        assert client.request(method, url, headers=headers, **kw).status_code == 403, f"{method} {url}"


def test_path_traversal_blocked_in_export_bauakte_and_headers(actor_session, monkeypatch):
    """../../etc/passwd cannot escape EXPORT_DIR, bauakte_root, preset routing, or Content-Disposition."""
    job_id, auftrag_id, dok_id = uuid4(), uuid4(), uuid4()
    monkeypatch.setattr(ExportService, "get_job", lambda self, tid, jid: _async_val(SimpleNamespace(id=job_id, tenant_id=TENANT_A, datei_pfad="../../etc/passwd")))
    client, admin_headers, _ = actor_session(rolle="admin", tenant_id=TENANT_A, user_id=ADMIN_A, erfasst_eigene_zeit=False)

    assert client.get(f"/api/v1/export/jobs/{job_id}/download", headers=admin_headers).status_code == 403
    assert client.post("/api/v1/settings/aussendienst/preset/..%2F..%2Fetc%2Fpasswd", headers=admin_headers).status_code == 404
    assert client.post("/api/v1/settings/aussendienst/preset/../../etc/passwd", headers=admin_headers).status_code == 404

    monkeypatch.setattr("app.routers.bauakte.pruefe_auftragszugriff", lambda db, *, tenant_id, auftrag_id, current_user: _async_val((SimpleNamespace(id=auftrag_id), True)))
    monkeypatch.setattr("app.routers.bauakte._load_dok", lambda db, tid, aid, did: _async_val(SimpleNamespace(
        id=dok_id, enthaelt_schwaerzung=False, preview_storage_key=None,
        raw_storage_key="../../etc/passwd", mime_type="application/pdf", datei_name="doc.pdf",
    )))
    assert client.get(f"/api/v1/auftraege/{auftrag_id}/bauakte/dokumente/{dok_id}/file", headers=admin_headers).status_code == 403

    disp = content_disposition("../../etc/passwd\r\nX-Injected: 1")
    assert "/" not in disp and "\\" not in disp and "\r" not in disp and "\n" not in disp


def test_token_type_abuse_refresh_and_reset_rejected_on_protected_routes(actor_session):
    """Refresh, password_reset, and mfa tokens cannot authenticate protected API endpoints."""
    client, _, _ = actor_session(rolle="mitarbeiter", user_id=USER_A)
    refresh_tok = create_refresh_token({"sub": str(USER_A), "tenant_id": str(TENANT_A)})
    reset_tok = generate_password_reset_token("user@example.com", user_id=str(USER_A))
    mfa_tok = create_access_token({"sub": str(USER_A), "tenant_id": str(TENANT_A), "type": "mfa"})
    access_tok = create_access_token({"sub": str(USER_A), "tenant_id": str(TENANT_A)})

    for bad_tok in (refresh_tok, reset_tok, mfa_tok):
        bad_headers = {"Authorization": f"Bearer {bad_tok}"}
        for method, url in [("GET", "/api/v1/auth/me"), ("POST", "/api/v1/zeiterfassung/clockin"),
                            ("GET", "/api/v1/export/jobs"), ("GET", "/api/v1/settings/mail")]:
            kw = {"json": {"typ": "kommen"}} if method == "POST" else {}
            assert client.request(method, url, headers=bad_headers, **kw).status_code == 401, f"{method} {url}"

    assert client.post("/api/v1/auth/refresh", json={"refresh_token": access_tok}).status_code == 401
    assert client.post("/api/v1/auth/password-reset-confirm", json={"token": access_tok, "new_password": "NewSecurePassword123!"}).status_code == 400
