"""
Unit-Tests fuer Wave A–Z Features:
- Mitarbeiter- & Rollenverwaltung (/mitarbeiter CRUD + RBAC)
- Kolonnen-Umlaut-Namen (z. B. Kolonne Süd)
- Multikolonne Auto-Mitgliederladen bei start_buchung
- Offener Vortag (vergessenes Ausstempeln) & Rundung in /zeiterfassung/meine/status
- Kolonnen-Sammelstempeln & Demo-Vortag-Simulation Guardrails
"""
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
import uuid

import pytest
from fastapi import HTTPException
from starlette.requests import Request

import app.routers.mitarbeiter as mitarbeiter_mod
import app.routers.zeiterfassung_kolonne as kolonne_stempel_mod
import app.routers.zeiterfassung_meine as meine_mod
from app.core.config import settings
from app.models.schemas import KolonneCreateRequest
from app.services.buchung_service import BuchungService


def _req(method: str = "GET", path: str = "/api/v1/mitarbeiter") -> Request:
    return Request(
        {
            "type": "http",
            "method": method,
            "path": path,
            "headers": [],
            "client": ("127.0.0.1", 12345),
        }
    )


def test_kolonne_name_allows_german_umlauts():
    req = KolonneCreateRequest(name="Kolonne Süd - Rohbau Straße")
    assert req.name == "Kolonne Süd - Rohbau Straße"


@pytest.mark.asyncio
async def test_mitarbeiter_list_forbids_plain_employee():
    actor = SimpleNamespace(id=uuid.uuid4(), rolle="mitarbeiter", is_active=True)
    token = SimpleNamespace(user_id=actor.id, mitarbeiter=actor)
    db = AsyncMock()
    with pytest.raises(HTTPException) as exc:
        await mitarbeiter_mod.list_mitarbeiter(
            request=_req(),
            include_inactive=False,
            current_user=token,
            tenant_id=uuid.uuid4(),
            db=db,
        )
    assert exc.value.status_code == 403


@pytest.mark.asyncio
async def test_create_mitarbeiter_forces_backoffice_no_self_stamp():
    tenant_id = uuid.uuid4()
    admin = SimpleNamespace(id=uuid.uuid4(), rolle="admin", is_active=True)
    token = SimpleNamespace(user_id=admin.id, mitarbeiter=admin)

    db = MagicMock()
    existing_res = MagicMock()
    existing_res.scalar_one_or_none.return_value = None
    db.execute = AsyncMock(return_value=existing_res)

    def fake_add(obj):
        if getattr(obj, "id", None) is None:
            obj.id = uuid.uuid4()
        if getattr(obj, "created_at", None) is None:
            obj.created_at = datetime.now(timezone.utc)

    db.add = MagicMock(side_effect=fake_add)
    db.flush = AsyncMock()
    db.commit = AsyncMock()
    db.refresh = AsyncMock()

    with (
        patch.object(mitarbeiter_mod, "record_change_history", new=AsyncMock()),
        patch.object(mitarbeiter_mod.AuditRepo, "log", new=AsyncMock()),
    ):
        payload = mitarbeiter_mod.MitarbeiterCreateRequest(
            vorname="Clara",
            nachname="Planer",
            email="clara@example.com",
            password="DemoPassword123!",
            rolle="disponent",
            erfasst_eigene_zeit=True,
        )
        res = await mitarbeiter_mod.create_mitarbeiter(
            request=_req("POST"),
            data=payload,
            current_user=token,
            tenant_id=tenant_id,
            db=db,
        )

    assert res.rolle == "disponent"
    # Backoffice-Rollen erhalten serverseitig zwingend erfasst_eigene_zeit=False
    assert res.erfasst_eigene_zeit is False


@pytest.mark.asyncio
async def test_kolonne_stempeln_rejects_plain_employee():
    actor = SimpleNamespace(id=uuid.uuid4(), rolle="mitarbeiter", is_active=True)
    token = SimpleNamespace(user_id=actor.id, mitarbeiter=actor)
    db = AsyncMock()
    payload = kolonne_stempel_mod.KolonneStempelRequest(
        kolonne_id=uuid.uuid4(),
        typ="kommen",
        alle_mitglieder=True,
    )
    with pytest.raises(HTTPException) as exc:
        await kolonne_stempel_mod.kolonne_stempeln(
            request=_req("POST", "/api/v1/zeiterfassung/kolonne-stempeln"),
            data=payload,
            current_user=token,
            tenant_id=uuid.uuid4(),
            db=db,
        )
    assert exc.value.status_code == 403


@pytest.mark.asyncio
async def test_demo_simulate_forgotten_clockout_blocked_outside_demo(monkeypatch):
    monkeypatch.setattr(settings, "DEMO_MODE", False)
    actor = SimpleNamespace(id=uuid.uuid4(), rolle="mitarbeiter", is_active=True)
    token = SimpleNamespace(user_id=actor.id, mitarbeiter=actor)
    with pytest.raises(HTTPException) as exc:
        await kolonne_stempel_mod.demo_simulate_forgotten_clockout(
            request=_req("POST", "/api/v1/zeiterfassung/demo/simulate-forgotten-clockout"),
            current_user=token,
            tenant_id=uuid.uuid4(),
            db=AsyncMock(),
        )
    assert exc.value.status_code == 404


@pytest.mark.asyncio
async def test_meine_zeit_status_detects_open_yesterday_shift():
    uid = uuid.uuid4()
    tid = uuid.uuid4()
    actor = SimpleNamespace(id=uid, rolle="mitarbeiter", is_active=True, erfasst_eigene_zeit=True)
    token = SimpleNamespace(user_id=uid, mitarbeiter=actor)

    yesterday_id = uuid.uuid4()
    yesterday_ts = datetime(2026, 12, 16, 12, 0, tzinfo=meine_mod.LOKALE_ZEITZONE)
    yesterday_entry = SimpleNamespace(id=yesterday_id, typ="kommen", timestamp=yesterday_ts)

    class Uhr(datetime):
        """Do 17.12.2026, 06:30 Berlin - feste Uhr statt Laufzeit-abhaengigem Gestern."""

        jetzt = datetime(2026, 12, 17, 6, 30, tzinfo=meine_mod.LOKALE_ZEITZONE)

        @classmethod
        def now(cls, tz=None):
            return cls.jetzt.astimezone(tz) if tz else cls.jetzt.replace(tzinfo=None)

    mock_repo = MagicMock()

    # Fenster wie das echte Repo; Schichtgrenzen (Ruhezeit) haben kein Gehen
    async def list_for_user(*, von_datum=None, bis_datum=None, typen=None, limit=50, **kwargs):
        if typen is not None:
            return []
        if von_datum is not None and yesterday_ts < von_datum:
            return []
        if bis_datum is not None and yesterday_ts > bis_datum:
            return []
        return [yesterday_entry]

    mock_repo.list_for_user = AsyncMock(side_effect=list_for_user)

    with (
        patch.object(meine_mod, "ZeiteintragRepo", return_value=mock_repo),
        patch.object(meine_mod, "datetime", new=Uhr),
        patch.object(meine_mod, "lade_mandanten_rundung", new=AsyncMock(return_value="5_min")),
    ):
        res = await meine_mod.meine_zeit_status(
            request=_req("GET", "/api/v1/zeiterfassung/meine/status"),
            current_user=token,
            tenant_id=tid,
            db=AsyncMock(),
        )

    # Der Status folgt dem Stempel wie das Gate (#92): "ruht" bot "Arbeit
    # starten" an, den das Gate ablehnte.
    assert res.status == "laeuft"
    assert res.letzter_eintrag_typ == "kommen"
    assert res.offener_vortag_eintrag_id == yesterday_id
    assert res.offener_vortag_am == yesterday_ts
    assert res.rundung_einstellung == "5_min"


@pytest.mark.asyncio
async def test_multikolonne_start_buchung_loads_members_from_db():
    tid = uuid.uuid4()
    uid = uuid.uuid4()
    kolonne_id = uuid.uuid4()
    member2 = uuid.uuid4()
    auftrag_id = uuid.uuid4()
    token = SimpleNamespace(user_id=uid, tenant_id=tid)

    db = MagicMock()
    scalars_mock = MagicMock()
    scalars_mock.all.return_value = [uid, member2]
    res_mock = MagicMock()
    res_mock.scalars.return_value = scalars_mock
    db.execute = AsyncMock(return_value=res_mock)

    svc = BuchungService(db)
    svc.pruefe_kolonnen_autorisierung = AsyncMock()
    svc.pruefe_auftrag_buchbar = AsyncMock(
        return_value=SimpleNamespace(id=auftrag_id, name="Rohbau Nord", is_active=True)
    )

    mock_repo = MagicMock()
    mock_repo.offene_buchung_sperrend = AsyncMock(return_value=None)
    mock_repo.ueberschneidung = AsyncMock(return_value=None)
    mock_repo.create = AsyncMock(
        side_effect=lambda **kw: SimpleNamespace(id=uuid.uuid4(), **kw)
    )

    with patch("app.services.buchung_service.ZeitbuchungRepo", return_value=mock_repo):
        out = await svc.start_buchung(
            current_user=token,
            tenant_id=tid,
            auftrag_id=auftrag_id,
            auftrag_leistung_id=None,
            modus="multikolonne",
            kolonne_id=kolonne_id,
            mitglieder_ids=None,
            start=None,
            notiz=None,
        )

    assert len(out) == 2
    assert mock_repo.create.await_count == 2


def test_demo_sandbox_clones_kolonne_mitglied_user_id():
    import inspect
    from app.services import demo_sandbox_service

    src = inspect.getsource(demo_sandbox_service.clone_sandbox_from_template)
    assert 'KolonneMitglied,\n            ("kolonne_id", "user_id")' in src or '("kolonne_id", "user_id")' in src


@pytest.mark.asyncio
async def test_zeitbuchung_repo_beenden_real_signature_no_notiz_error():
    from app.repositories.zeitbuchung_repo import ZeitbuchungRepo

    session = MagicMock()
    session.flush = AsyncMock()
    repo = ZeitbuchungRepo(session)
    entry = SimpleNamespace(end_zeit=None)
    now = datetime.now(timezone.utc)
    res = await repo.beenden(entry, end_zeit=now)
    assert res.end_zeit == now
