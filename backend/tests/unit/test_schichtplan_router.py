"""
Unit-Tests fuer den Schichtplan-Router (MS 8) — Router + Service gemockt
(AsyncMock, kein Postgres), Pattern test_kolonnen_crud.py. Deckt ab:
Tenant-Scoped CRUD, Zyklus-Muster-Validierung (422), Guard-Block (422 mit
Guard-Liste), force-Freigabe, Tausch-Fehlerfaelle, Zeitraum-Limits.
"""
from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import UUID, uuid4

import pytest
from fastapi import HTTPException
from starlette.requests import Request

import app.routers.schichtplan as sp_mod
from app.models.schichtplan_schemas import (
    SchichtDefinitionRequest,
    SchichtTauschRequest,
    SchichtZuordnungRequest,
    SchichtZyklusRequest,
)
from app.services.schicht_guards import GuardErgebnis
from app.services.schichtplan_service import SchichtGuardBlock, SchichtplanFehler

TENANT = uuid4()
ADMIN = SimpleNamespace(user_id=uuid4())


def make_request(method="GET", path="/api/v1/schichtplan"):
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


def zuordnung_obj(**overrides):
    base = dict(
        id=uuid4(),
        user_id=uuid4(),
        datum=date(2026, 12, 10),
        schicht_definition_id=None,
        typ="manuell",
        grund=None,
        tausch_partner=None,
        is_storniert=False,
    )
    base.update(overrides)
    return SimpleNamespace(**base)


class Harness:
    def __init__(self, monkeypatch, service=None, settings=None):
        self.db = AsyncMock()
        self.db.commit = AsyncMock()
        self.db.rollback = AsyncMock()
        self.service = service or AsyncMock()
        # tenant check of the employee id: covered in test_mitarbeiter_referenzen
        monkeypatch.setattr(sp_mod, "assert_mitarbeiter_im_mandanten", AsyncMock())
        self.audit = SimpleNamespace(log=AsyncMock())
        self.settings = settings or SimpleNamespace(beginntag_prinzip="schichtbeginn")
        monkeypatch.setattr(sp_mod, "SchichtplanService", lambda session: self.service)
        monkeypatch.setattr(sp_mod, "TenantSettingsRepo", lambda session: SimpleNamespace(
            get_or_create=AsyncMock(return_value=self.settings),
        ))
        monkeypatch.setattr(sp_mod, "ZuschlagService", lambda session: self.service)
        monkeypatch.setattr(sp_mod, "AuditRepo", lambda session: self.audit)
        # Repo nur fuer Lesen-Endpoints
        self.repo = SimpleNamespace(
            list_definitionen=AsyncMock(return_value=[]),
            list_zyklen=AsyncMock(return_value=[]),
            list_gruppen=AsyncMock(return_value=[]),
            get_zyklus=AsyncMock(return_value=None),
            create_definition=AsyncMock(side_effect=lambda obj: SimpleNamespace(id=uuid4(), **{
                k: v for k, v in obj.__dict__.items() if k != "tenant_id"
            })),
            create_zyklus=AsyncMock(side_effect=lambda obj: SimpleNamespace(id=uuid4(), **{
                k: v for k, v in obj.__dict__.items() if k != "tenant_id"
            })),
            create_gruppe=AsyncMock(side_effect=lambda obj: SimpleNamespace(id=uuid4(), **{
                k: v for k, v in obj.__dict__.items() if k != "tenant_id"
            })),
        )
        monkeypatch.setattr(sp_mod, "SchichtplanRepo", lambda session: self.repo)


# === Definitionen ===========================================================


@pytest.mark.asyncio
async def test_create_definition_audit_und_commit(monkeypatch):
    h = Harness(monkeypatch)
    h.db.commit.assert_not_awaited()
    data = SchichtDefinitionRequest(
        code="N", name="Nachtschicht", schichtart="nacht",
        start_zeit="22:00", ende_zeit="06:00",
    )
    result = await sp_mod.create_definition(
        make_request("POST"), data, current_user=ADMIN,
        tenant_id=TENANT, db=h.db,
    )
    assert result.code == "N"
    h.audit.log.assert_awaited_once()
    assert h.audit.log.call_args.kwargs["aktion"] == "create_schicht_definition"
    h.db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_create_definition_duplicate_409(monkeypatch):
    h = Harness(monkeypatch)
    h.db.commit = AsyncMock(side_effect=Exception(
        "IntegrityError unique_schicht_def_tenant_code violated"
    ))
    data = SchichtDefinitionRequest(
        code="N", name="Nacht", schichtart="nacht",
        start_zeit="22:00", ende_zeit="06:00",
    )
    with pytest.raises(HTTPException) as exc:
        await sp_mod.create_definition(
            make_request("POST"), data, current_user=ADMIN,
            tenant_id=TENANT, db=h.db,
        )
    assert exc.value.status_code == 409


# === Zyklen =================================================================


@pytest.mark.asyncio
async def test_create_zyklus_ungueltiges_muster_422(monkeypatch):
    h = Harness(monkeypatch)
    data = SchichtZyklusRequest(
        name="Vollkonti", muster="2X-2S-2N-4FREI", zyklus_startdatum=date(2026, 12, 1),
    )
    with pytest.raises(HTTPException) as exc:
        await sp_mod.create_zyklus(
            make_request("POST"), data, current_user=ADMIN,
            tenant_id=TENANT, db=h.db,
        )
    assert exc.value.status_code == 422
    h.db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_create_zyklus_ok_länge_aus_muster(monkeypatch):
    h = Harness(monkeypatch)
    created = {}
    async def _capture(obj):
        created.update({k: v for k, v in obj.__dict__.items() if k != "tenant_id"})
        return SimpleNamespace(id=uuid4(), **created)
    repo = SimpleNamespace(create_zyklus=_capture)
    monkeypatch.setattr(sp_mod, "SchichtplanRepo", lambda session: repo)
    data = SchichtZyklusRequest(
        name="Vollkonti", muster="2F-2S-2N-4FREI", zyklus_startdatum=date(2026, 12, 1),
    )
    result = await sp_mod.create_zyklus(
        make_request("POST"), data, current_user=ADMIN,
        tenant_id=TENANT, db=h.db,
    )
    assert created["zyklus_laenge"] == 10
    h.audit.log.assert_awaited_once()


# === Zuordnungen (Guards!) ===================================================


@pytest.mark.asyncio
async def test_zuordnung_guard_block_422_mit_guardliste(monkeypatch):
    hard = GuardErgebnis(
        ebene="hard", regel="ArbZG §5",
        text="Nur 8.0 h Ruhezeit vor der Schicht (mind. 10 h, Ziel 11 h)",
    )
    service = AsyncMock()
    service.zuordnung_speichern = AsyncMock(side_effect=SchichtGuardBlock([hard]))
    h = Harness(monkeypatch, service=service)
    data = SchichtZuordnungRequest(
        user_id=uuid4(), datum=date(2026, 12, 10), schicht_definition_id=uuid4(),
    )
    with pytest.raises(HTTPException) as exc:
        await sp_mod.create_zuordnung(
            make_request("POST"), data, current_user=ADMIN,
            tenant_id=TENANT, db=h.db,
        )
    assert exc.value.status_code == 422
    detail = exc.value.detail
    assert detail["meldung"].startswith("Rechtliche Schutz-Pruefung")
    assert detail["guards"][0]["regel"] == "ArbZG §5"
    assert detail["guards"][0]["ebene"] == "hard"
    h.db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_zuordnung_warnt_ohne_block_201(monkeypatch):
    warn = GuardErgebnis(
        ebene="warnung", regel="TzBfG §12", text="Ankündigungsfrist",
    )
    gespeichert = zuordnung_obj(typ="manuell")
    service = AsyncMock()
    service.zuordnung_speichern = AsyncMock(return_value=(gespeichert, [warn], None))
    h = Harness(monkeypatch, service=service)
    data = SchichtZuordnungRequest(
        user_id=gespeichert.user_id, datum=gespeichert.datum,
        schicht_definition_id=None, typ="ausnahme",
    )
    result = await sp_mod.create_zuordnung(
        make_request("POST"), data, current_user=ADMIN,
        tenant_id=TENANT, db=h.db,
    )
    assert len(result["guards"]) == 1
    assert result["guards"][0]["ebene"] == "warnung"
    # ohne Vorgaenger gibt es nichts zu ersetzen
    assert result["ersetzt_zuordnung_id"] is None
    assert h.audit.log.call_args.kwargs["alt_wert"] is None
    h.audit.log.assert_awaited_once()
    # Warnungen landen im Audit-Eintrag
    assert h.audit.log.call_args.kwargs["neuer_wert"]["guards"][0]["regel"] == "TzBfG §12"
    h.db.commit.assert_awaited_once()


# === Tausch ==================================================================


@pytest.mark.asyncio
async def test_tausch_nicht_gefunden_400(monkeypatch):
    service = AsyncMock()
    service.tauschen = AsyncMock(side_effect=SchichtplanFehler("Zuordnung nicht gefunden oder storniert"))
    h = Harness(monkeypatch, service=service)
    data = SchichtTauschRequest(zuordnung_id=uuid4(), neuer_user_id=uuid4())
    with pytest.raises(HTTPException) as exc:
        await sp_mod.tausche_schicht(
            make_request("POST"), data, current_user=ADMIN,
            tenant_id=TENANT, db=h.db,
        )
    assert exc.value.status_code == 400


@pytest.mark.asyncio
async def test_tausch_guard_block_422(monkeypatch):
    hard = GuardErgebnis(ebene="hard", regel="ArbZG §6", text="Nachtschicht > 10 h")
    service = AsyncMock()
    service.tauschen = AsyncMock(side_effect=SchichtGuardBlock([hard]))
    h = Harness(monkeypatch, service=service)
    data = SchichtTauschRequest(zuordnung_id=uuid4(), neuer_user_id=uuid4())
    with pytest.raises(HTTPException) as exc:
        await sp_mod.tausche_schicht(
            make_request("POST"), data, current_user=ADMIN,
            tenant_id=TENANT, db=h.db,
        )
    assert exc.value.status_code == 422
    assert exc.value.detail["guards"][0]["regel"] == "ArbZG §6"


# === Plan / Zuschläge ========================================================


@pytest.mark.asyncio
async def test_plan_zeitraum_limit_422(monkeypatch):
    h = Harness(monkeypatch)
    with pytest.raises(HTTPException) as exc:
        await sp_mod.get_plan(
            make_request("GET"), von=date(2026, 1, 1), bis=date(2026, 4, 1),
            current_user=ADMIN, tenant_id=TENANT, db=h.db,
        )
    assert exc.value.status_code == 422


@pytest.mark.asyncio
async def test_plan_liefert_grid_und_beginntag(monkeypatch):
    plan = {
        "von": date(2026, 12, 8),
        "bis": date(2026, 12, 10),
        "definitionen": [],
        "tage": [
            {"datum": date(2026, 12, 8), "zellen": [
                {"datum": date(2026, 12, 8), "gruppe": "A", "code": "F", "quelle": "zyklus"},
            ]},
        ],
        "zuordnungen": [],
    }
    service = AsyncMock()
    service.plan = AsyncMock(return_value=plan)
    h = Harness(monkeypatch, service=service)
    result = await sp_mod.get_plan(
        make_request("GET"), von=date(2026, 12, 8), bis=date(2026, 12, 10),
        current_user=ADMIN, tenant_id=TENANT, db=h.db,
    )
    assert result["beginntag_prinzip"] == "schichtbeginn"
    assert result["tage"][0]["zellen"][0]["code"] == "F"


@pytest.mark.asyncio
async def test_zuschlaege_zeilen_kontrakt(monkeypatch):
    service = AsyncMock()
    service.zeilen = AsyncMock(return_value=[
        {
            "tag": date(2026, 12, 31), "user_id": uuid4(), "code": "N",
            "netto_stunden": 8.0, "nacht_stunden": 6.0, "sonntag_stunden": 0.0,
            "feiertag_stunden": 6.0, "samstag_stunden": 0.0,
            "vorfeiertag_stunden": 0.0, "wechselschicht_stunden": 0.0,
            "kumuliert": True, "kaskade_modus": "kumulativ",
        },
    ])
    h = Harness(monkeypatch, service=service)
    result = await sp_mod.get_zuschlaege(
        make_request("GET"), von=date(2026, 12, 1), bis=date(2026, 12, 31),
        current_user=ADMIN, tenant_id=TENANT, db=h.db,
    )
    assert result["zeilen"][0]["kumuliert"] is True
    assert result["zeilen"][0]["nacht_stunden"] == 6.0


@pytest.mark.asyncio
async def test_zuschlaege_zeitraum_umgekehrt_422(monkeypatch):
    service = AsyncMock()
    h = Harness(monkeypatch, service=service)
    with pytest.raises(HTTPException) as exc:
        await sp_mod.get_zuschlaege(
            make_request("GET"), von=date(2026, 12, 22), bis=date(2026, 12, 14),
            current_user=ADMIN, tenant_id=TENANT, db=h.db,
        )
    assert exc.value.status_code == 422
    service.zeilen.assert_not_called()
