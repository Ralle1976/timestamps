"""Unit-Tests Wave 8A Compliance-Hotfixes, GoBD-Verfahrensdoku & DSGVO Sandbox-Delete."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.core.auth import TokenPayload, get_current_tenant_id, get_current_user, require_audit_leser
from app.core.config import settings
import jwt
from app.db.database import get_db
from app.main import app
from app.models.jugendschutz import VerstossTyp
from app.services.aussendienst_service import AussendienstService
from app.services.demo_sandbox_service import SANDBOX_COOKIE_NAME, sign_sandbox_cookie
from app.services.feiertagskalender import bundesweite_feiertage_de
from app.services.gobd_verfahrensdoku_service import (
    erstelle_verfahrensdokumentation,
    rendere_markdown,
)
from app.services.jarbschg_compliance import JArbSchGCompliance
from app.services.jarbschg_regeln import check_sunday_holiday, is_holiday
from app.services.jarbschg_service import JArbSchGService
from app.services.milog_service import (
    MiLoGService,
    gesetzlicher_mindestlohn_de,
    pruefe_mindestlohn_aktualitaet,
)
from app.services.vma import berechne_dreimonatsfrist


def _res(scalar_val=None, scalars_all=None, mappings_first=None, rows=None):
    return SimpleNamespace(
        scalar_one_or_none=lambda: scalar_val,
        scalars=lambda: SimpleNamespace(
            all=lambda: list(scalars_all or []),
            first=lambda: (scalars_all[0] if scalars_all else None),
        ),
        mappings=lambda: SimpleNamespace(first=lambda: mappings_first),
        all=lambda: list(rows or []),
    )


class _SeqDb:
    def __init__(self, responses):
        self._responses = list(responses)
        self.committed = False

    async def execute(self, stmt, params=None):
        if self._responses:
            return self._responses.pop(0)
        return _res()

    async def commit(self):
        self.committed = True

    async def rollback(self):
        pass


# 1. JArbSchG Feiertags-Anbindung ----------------------------------------------

def test_jarbschg_regeln_holiday_and_sunday():
    ostermontag = date(2026, 4, 6)
    werktag = date(2026, 4, 7)
    sonntag = date(2026, 4, 5)
    de_feiertage = bundesweite_feiertage_de(2026)

    assert date(2026, 12, 24) not in de_feiertage  # halber Tag zaehlt nicht als gesetzl. Vollfeiertag
    assert is_holiday(ostermontag, de_feiertage) is True
    assert is_holiday(werktag, de_feiertage) is False
    assert check_sunday_holiday(ostermontag, de_feiertage) is True
    assert check_sunday_holiday(sonntag, de_feiertage) is True
    assert check_sunday_holiday(werktag, de_feiertage) is False


@pytest.mark.asyncio
async def test_jarbschg_compliance_erkennt_mandanten_feiertag():
    tenant_id = uuid4()
    emp_id = uuid4()
    allerheiligen = date(2026, 11, 1)  # kein bundesweiter Feiertag -> aus Tenant-Kalender
    feste_woche = date(2026, 5, 1)  # Freitag Tag der Arbeit

    db = _SeqDb([_res(scalars_all=[feste_woche, allerheiligen])])
    compliance = JArbSchGCompliance(db)
    feiertage = await compliance.lade_feiertage(tenant_id, 2026)
    assert allerheiligen in feiertage
    assert feste_woche in feiertage

    service = JArbSchGService(AsyncMock())
    service.compliance = SimpleNamespace(
        get_profil=AsyncMock(return_value=SimpleNamespace(ist_jarbchg_relevant=True, vollzeitschulpflicht=False)),
        get_restriktion=AsyncMock(return_value=None),
        tagesstunden=AsyncMock(return_value=0.0),
        wochenstunden=AsyncMock(return_value=0.0),
        lade_feiertage=AsyncMock(return_value={feste_woche}),
    )
    res = await service.validate_work_time(
        emp_id, feste_woche, time(8, 0), time(16, 0), geplante_pause=60, tenant_id=tenant_id
    )
    assert res.is_valid is False
    assert VerstossTyp.FEIERTAGSARBEIT.value in res.violations


# 2. VMA 3-Monats-Frist (§ 9 Abs. 4a Satz 6 EStG) -------------------------------

def test_vma_dreimonatsfrist_ablauf_und_28_tage_unterbrechung():
    # Kontinuierlicher Einsatz (Abstaende < 28 Tage) ab 2026-01-10 -> Fristende 2026-04-10
    tage = [
        date(2026, 1, 10),
        date(2026, 1, 28),
        date(2026, 2, 15),
        date(2026, 3, 2),
        date(2026, 3, 20),
    ]
    ok = berechne_dreimonatsfrist(tage, date(2026, 3, 20))
    assert ok["aktiv"] is True
    assert ok["beginn_datum"] == "2026-01-10"
    assert ok["frist_ende"] == "2026-04-10"
    assert ok["ueberschritten"] is False
    assert ok["warnstufe"] == "ok"

    bald = berechne_dreimonatsfrist(tage, date(2026, 4, 2))
    assert bald["warnstufe"] == "bald"
    assert bald["verbleibende_tage"] == 8

    abgelaufen = berechne_dreimonatsfrist(tage + [date(2026, 4, 12)], date(2026, 4, 12))
    assert abgelaufen["ueberschritten"] is True
    assert abgelaufen["warnstufe"] == "ueberschritten"

    # Unterbrechung >= 28 Kalendertage (2026-02-01 -> 2026-03-05 = 32 Tage) startet Frist neu!
    neubeginn = berechne_dreimonatsfrist(
        [date(2026, 1, 5), date(2026, 2, 1), date(2026, 3, 5), date(2026, 3, 25), date(2026, 4, 15)],
        date(2026, 4, 15),
    )
    assert neubeginn["aktiv"] is True
    assert neubeginn["beginn_datum"] == "2026-03-05"
    assert neubeginn["frist_ende"] == "2026-06-05"
    assert neubeginn["ueberschritten"] is False


@pytest.mark.asyncio
async def test_aussendienst_dreimonatsfrist_service():
    tid, uid, aid = uuid4(), uuid4(), uuid4()
    db = _SeqDb([
        _res(scalars_all=[
            datetime(2026, 1, 10, 7, 0, tzinfo=timezone.utc),
            datetime(2026, 4, 15, 7, 0, tzinfo=timezone.utc),
        ])
    ])
    # Abstand > 28 Tage -> zweite Buchung startet neu
    out = await AussendienstService(db).dreimonatsfrist_pruefen(
        tenant_id=tid, user_id=uid, auftrag_id=aid, stichtag=date(2026, 4, 20)
    )
    assert out["beginn_datum"] == "2026-04-15"
    assert out["ueberschritten"] is False


# 3. MiLoG Staffel- & Aktualitaets-Check (2026: 13.90 / 2027: 14.60) -------------

def test_milog_staffel_und_aktualitaet():
    assert gesetzlicher_mindestlohn_de(date(2026, 6, 1)) == Decimal("13.90")
    assert gesetzlicher_mindestlohn_de(date(2027, 1, 1)) == Decimal("14.60")

    ok_2026 = pruefe_mindestlohn_aktualitaet(Decimal("13.90"), date(2026, 12, 14))
    assert ok_2026["unterschreitet_referenz"] is False
    assert ok_2026["warnung"] is None

    veraltet_2027 = pruefe_mindestlohn_aktualitaet(Decimal("13.90"), date(2027, 2, 1))
    assert veraltet_2027["unterschreitet_referenz"] is True
    assert "14.60" in (veraltet_2027["warnung"] or "")

    ungeprueft_2028 = pruefe_mindestlohn_aktualitaet(Decimal("14.60"), date(2028, 1, 15))
    assert ungeprueft_2028["jahr_ungeprueft"] is True
    assert ungeprueft_2028["warnung"] is not None


@pytest.mark.asyncio
async def test_milog_service_meldet_veraltete_schwelle_ab_2027():
    tid, uid = uuid4(), uuid4()
    db = _SeqDb([
        _res(scalar_val=SimpleNamespace(id=uid, tenant_id=tid, stundenlohn_eur=Decimal("15.00"))),
        _res(scalar_val=Decimal("13.90")),
        _res(rows=[]),
        _res(rows=[]),
    ])
    status = await MiLoGService(db).berechne_milog_status(
        tenant_id=tid, user_id=uid, von=date(2027, 1, 1), bis=date(2027, 1, 31)
    )
    assert status is not None
    assert any("MiLoG-Aktualitaet" in h for h in status.hinweise)


# 4. GoBD Verfahrensdokumentation Generator --------------------------------------

@pytest.mark.asyncio
async def test_gobd_verfahrensdokumentation_und_markdown():
    tid = uuid4()
    tenant = SimpleNamespace(id=tid, name="Musterbau GmbH", slug="musterbau")
    ts = SimpleNamespace(
        pause_automatisch=True,
        pause_dauer=timedelta(minutes=30),
        pause_automatik_platzierung="mitte",
        pause_automatik_uhrzeit=time(12, 30),
        rundung="5_min",
        arbzg_zeitzone="Europe/Berlin",
        beginntag_prinzip="schichtbeginn",
        clock_drift_warn_sec=120,
        clock_drift_block_sec=600,
        gps_addon_aktiv=True,
        gps_modus="optional",
        gps_retention_days=90,
        mindestlohn_eur=Decimal("13.90"),
        branche_preset="bau_handwerk",
        erlaubte_edit_tage=7,
        mfa_pflicht_aktiv=False,
        mfa_pflicht_alle_rollen=False,
    )
    kalender = SimpleNamespace(arbeitstage="mo,di,mi,do,fr", soll_wochenstunden=Decimal("40.00"))
    db = _SeqDb([
        _res(scalar_val=tenant),
        _res(scalar_val=ts),
        _res(scalar_val=kalender),
        _res(rows=[("admin", 1), ("mitarbeiter", 4)]),
        _res(mappings_first={"total_entries": 12, "valid_entries": 12, "invalid_entries": 0, "integrity_percentage": 100.0}),
    ])
    doku = await erstelle_verfahrensdokumentation(db, tid)
    assert doku["mandant"]["slug"] == "musterbau"
    assert doku["revisionssicherheit_gobd"]["audit_integritaet_live"]["integrity_percentage"] == 100.0
    assert any("5 AZR 51/24" in p for p in doku["offene_klaerungspunkte"])
    md = rendere_markdown(doku)
    assert "# GoBD-Verfahrensdokumentation" in md
    assert "BAG 5 AZR 51/24" in md
    assert "https://github.com/Ralle1976/timestamps" in md


# 5. DSGVO Immediate Delete auf Demo Sandbox -------------------------------------

def test_delete_demo_sandbox_blocked_in_production_and_works_in_demo(monkeypatch):
    tid = uuid4()
    db = _SeqDb([])
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)
        monkeypatch.setattr(settings, "DEMO_MODE", False)
        monkeypatch.setattr(settings, "ENVIRONMENT", "production")
        r_prod = client.delete("/api/v1/auth/demo-sandbox")
        assert r_prod.status_code == 404

        deleted_calls = []

        async def _fake_delete(_db, tenant_uuid):
            deleted_calls.append(tenant_uuid)

        monkeypatch.setattr("app.routers.auth.delete_sandbox_tenant", _fake_delete)
        monkeypatch.setattr(settings, "DEMO_MODE", True)
        monkeypatch.setattr(settings, "ENVIRONMENT", "demo")
        cookie_val = sign_sandbox_cookie(tid, datetime.now(timezone.utc) + timedelta(minutes=30))
        client.cookies.set(SANDBOX_COOKIE_NAME, cookie_val)
        r_demo = client.delete("/api/v1/auth/demo-sandbox")
        assert r_demo.status_code == 200
        body = r_demo.json()
        assert body["deleted"] is True
        assert body["sandbox_id"] == str(tid)
        assert deleted_calls == [tid]
        assert db.committed is True
    finally:
        app.dependency_overrides.clear()


def test_audit_verfahrensdoku_endpoint_markdown_and_json():
    tid, uid = uuid4(), uuid4()
    db = _SeqDb([
        _res(scalar_val=SimpleNamespace(id=tid, name="Muster", slug="muster")),
        _res(scalar_val=None),
        _res(scalar_val=None),
        _res(rows=[]),
        _res(mappings_first=None),
    ] * 2)
    payload = TokenPayload({
        "sub": str(uid),
        "tenant_id": str(tid),
        "email": "admin@example.com",
        "exp": int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp()),
        "iat": int(datetime.now(timezone.utc).timestamp()),
    })
    payload.user_id = uid
    payload.tenant_id = tid
    payload.mitarbeiter = SimpleNamespace(id=uid, tenant_id=tid, rolle="admin", is_active=True)
    token = jwt.encode(
        {
            "sub": str(uid),
            "tenant_id": str(tid),
            "email": "admin@example.com",
            "aud": "authenticated",
            "exp": int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp()),
            "iat": int(datetime.now(timezone.utc).timestamp()),
        },
        settings.JWT_SECRET,
        algorithm=settings.JWT_ALGORITHM,
    )
    headers = {"Authorization": f"Bearer {token}"}
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_current_user] = lambda: payload
    app.dependency_overrides[require_audit_leser] = lambda: payload
    app.dependency_overrides[get_current_tenant_id] = lambda: tid
    try:
        client = TestClient(app)
        r_json = client.get("/api/v1/audit/verfahrensdokumentation", headers=headers)
        assert r_json.status_code == 200
        assert r_json.json()["mandant"]["slug"] == "muster"

        r_md = client.get("/api/v1/audit/verfahrensdokumentation?format=markdown", headers=headers)
        assert r_md.status_code == 200
        assert "text/markdown" in r_md.headers["content-type"]
        assert "GoBD_Verfahrensdokumentation_muster.md" in r_md.headers["content-disposition"]
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_x_api_key_in_demo_mode_resolves_payload_tenant_without_unbound_mitarbeiter(monkeypatch):
    from fastapi import HTTPException
    from starlette.requests import Request
    from app.core import auth as auth_mod

    tid = uuid4()
    other_tid = uuid4()
    uid = uuid4()
    token_row = SimpleNamespace(
        id=uuid4(),
        tenant_id=tid,
        name="Sandbox Showcase Key",
        prefix="zr_test_",
        scope="read_write",
        gueltig_bis=None,
        erstellt_von=uid,
        is_active=True,
        letzte_nutzung_am=None,
    )
    creator = SimpleNamespace(id=uid, tenant_id=tid, email="admin@demo.local", is_active=True)

    monkeypatch.setattr(settings, "DEMO_MODE", True)
    monkeypatch.setattr(auth_mod, "resolve_api_token", AsyncMock(return_value=token_row))

    cookie_ok = sign_sandbox_cookie(tid, datetime.now(timezone.utc) + timedelta(minutes=30))
    req_ok = Request({
        "type": "http",
        "method": "POST",
        "path": "/api/v1/integrations/orders/sync",
        "headers": [
            (b"x-api-key", b"zr_dummy_showcase_key"),
            (b"cookie", f"{SANDBOX_COOKIE_NAME}={cookie_ok}".encode("utf-8")),
        ],
    })
    db_ok = _SeqDb([_res(scalar_val=creator)])
    resolved = await get_current_user(req_ok, credentials=None, db=db_ok)
    assert resolved.tenant_id == tid
    assert resolved.api_token_scope == "read_write"

    cookie_wrong = sign_sandbox_cookie(other_tid, datetime.now(timezone.utc) + timedelta(minutes=30))
    req_wrong = Request({
        "type": "http",
        "method": "POST",
        "path": "/api/v1/integrations/orders/sync",
        "headers": [
            (b"x-api-key", b"zr_dummy_showcase_key"),
            (b"cookie", f"{SANDBOX_COOKIE_NAME}={cookie_wrong}".encode("utf-8")),
        ],
    })
    db_wrong = _SeqDb([_res(scalar_val=creator)])
    with pytest.raises(HTTPException) as exc_info:
        await get_current_user(req_wrong, credentials=None, db=db_wrong)
    assert exc_info.value.status_code == 401


@pytest.mark.asyncio
async def test_read_write_api_key_resolves_tenant_wide_scope():
    from types import SimpleNamespace
    from uuid import uuid4
    from app.core.abteilung_rbac import resolve_department_scope
    from app.core.auth import TokenPayload

    tid = uuid4()
    uid = uuid4()
    token_user = TokenPayload({"sub": str(uid), "tenant_id": str(tid), "email": "key@demo.local", "exp": 9999999999})
    token_user.user_id = uid
    token_user.tenant_id = tid
    token_user.api_token_scope = "read_write"
    token_user.mitarbeiter = SimpleNamespace(
        id=uid, tenant_id=tid, rolle="disponent", abteilung=None, kolonne_id=None, is_active=True
    )
    scope = await resolve_department_scope(None, token_user)
    assert scope.is_tenant_wide is True
    assert scope.is_self_only is False

    token_user.api_token_scope = None
    human_scope = await resolve_department_scope(None, token_user)
    assert human_scope.is_tenant_wide is False
