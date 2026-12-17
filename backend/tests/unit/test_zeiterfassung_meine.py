"""Unit-Tests fuer /zeiterfassung/meine/* (D-R1/K-3/K-6)."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from starlette.requests import Request

import app.routers.zeiterfassung_meine as meine_mod
from app.routers.zeiterfassung_meine import MeineStempelEinstellungenRequest

TENANT = uuid4()


def make_request(method="GET", path="/api/v1/zeiterfassung/meine/status"):
    return Request({
        "type": "http",
        "method": method,
        "path": path,
        "headers": [(b"user-agent", b"pytest")],
        "client": ("127.0.0.1", 12345),
        "query_string": b"",
        "server": ("testserver", 80),
        "scheme": "http",
    })


def mitarbeiter_obj(**overrides):
    base = dict(
        id=uuid4(),
        tenant_id=TENANT,
        rolle="admin",
        erfasst_eigene_zeit=False,
        is_active=True,
    )
    base.update(overrides)
    return SimpleNamespace(**base)


BERLIN = meine_mod.LOKALE_ZEITZONE


class _Uhr(datetime):
    """Eingefrorene Uhr (Do 17.12.2026, 06:30 Berlin) fuer den Router.

    Eintraege der Tests mit _Uhr bauen: der Router prueft isinstance(ts, datetime)
    gegen seinen eigenen Modulnamen.
    """

    jetzt = datetime(2026, 12, 17, 6, 30, tzinfo=BERLIN)

    @classmethod
    def now(cls, tz=None):
        return cls.jetzt.astimezone(tz) if tz else cls.jetzt.replace(tzinfo=None)


def stempel_repo(*eintraege):
    """Repo-Fake wie list_for_user: neuester zuerst, nur Eintraege im angefragten Fenster."""

    async def list_for_user(*, von_datum=None, bis_datum=None, typen=None, limit=50, **_):
        res = sorted(eintraege, key=lambda e: e.timestamp, reverse=True)
        if von_datum is not None:
            res = [e for e in res if e.timestamp >= von_datum]
        if bis_datum is not None:
            res = [e for e in res if e.timestamp <= bis_datum]
        if typen is not None:
            res = [e for e in res if e.typ in typen]
        return res[:limit]

    return lambda db: SimpleNamespace(list_for_user=list_for_user)


def repo_mock(heute=(), vortag=()):
    """ZeiteintragRepo-Ersatz fuer Aufrufer, die das Repo direkt brauchen."""
    return stempel_repo(*heute, *vortag)(None)


@pytest.fixture
def status_abfragen(monkeypatch):
    """Friert die Uhr ein (Do 17.12.2026, 06:30 Berlin) und ruft meine_zeit_status
    gegen ein fenstertreues Repo auf."""
    monkeypatch.setattr(meine_mod, "datetime", _Uhr)
    monkeypatch.setattr(meine_mod, "lade_arbzg_zeitzone", AsyncMock(return_value="Europe/Berlin"))

    async def abfragen(*eintraege):
        monkeypatch.setattr(meine_mod, "ZeiteintragRepo", stempel_repo(*eintraege))
        m = mitarbeiter_obj(rolle="mitarbeiter", erfasst_eigene_zeit=True)
        payload = SimpleNamespace(user_id=m.id, tenant_id=TENANT, mitarbeiter=m)
        return await meine_mod.meine_zeit_status(
            make_request("GET"), current_user=payload, tenant_id=TENANT, db=AsyncMock()
        )

    return abfragen


@pytest.mark.asyncio
async def test_meine_status_liefert_laufenden_stempel(monkeypatch):
    m = mitarbeiter_obj(rolle="projektleiter", erfasst_eigene_zeit=True)
    ts = datetime(2026, 12, 11, 7, 30, tzinfo=timezone.utc)
    eintrag = SimpleNamespace(typ="kommen", timestamp=ts)
    monkeypatch.setattr(
        meine_mod,
        "ZeiteintragRepo",
        lambda db: SimpleNamespace(list_for_user=AsyncMock(return_value=[eintrag])),
    )
    payload = SimpleNamespace(user_id=m.id, tenant_id=TENANT, mitarbeiter=m)

    res = await meine_mod.meine_zeit_status(
        make_request("GET"), current_user=payload, tenant_id=TENANT, db=AsyncMock()
    )
    assert res.darf_stempeln is True
    assert res.status == "laeuft"
    assert res.letzter_eintrag_typ == "kommen"
    assert res.heute_eintraege == 1


@pytest.mark.asyncio
async def test_meine_einstellungen_blockiert_admin_und_aktiviert_fuer_projektleiter(monkeypatch):
    admin = mitarbeiter_obj(rolle="admin", erfasst_eigene_zeit=False)
    payload_admin = SimpleNamespace(user_id=admin.id, tenant_id=TENANT, mitarbeiter=admin)
    db_admin = AsyncMock()
    with pytest.raises(HTTPException) as exc:
        await meine_mod.meine_stempel_einstellungen_setzen(
            make_request("PUT", "/api/v1/zeiterfassung/meine/einstellungen"),
            MeineStempelEinstellungenRequest(erfasst_eigene_zeit=True),
            current_user=payload_admin,
            tenant_id=TENANT,
            db=db_admin,
        )
    assert exc.value.status_code == 403
    db_admin.commit.assert_not_awaited()

    m = mitarbeiter_obj(rolle="projektleiter", erfasst_eigene_zeit=False)
    db = AsyncMock()
    db.execute = AsyncMock(return_value=SimpleNamespace(scalar_one_or_none=lambda: m))
    audit = SimpleNamespace(log=AsyncMock())
    monkeypatch.setattr(meine_mod, "AuditRepo", lambda session: audit)
    payload = SimpleNamespace(user_id=m.id, tenant_id=TENANT, mitarbeiter=m)

    res = await meine_mod.meine_stempel_einstellungen_setzen(
        make_request("PUT", "/api/v1/zeiterfassung/meine/einstellungen"),
        MeineStempelEinstellungenRequest(erfasst_eigene_zeit=True),
        current_user=payload,
        tenant_id=TENANT,
        db=db,
    )
    assert res.erfasst_eigene_zeit is True
    assert res.darf_stempeln is True
    assert m.erfasst_eigene_zeit is True
    audit.log.assert_awaited_once()
    assert audit.log.call_args.kwargs["aktion"] == "stempel_recht_geaendert"
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_meine_einstellungen_blockiert_pruefer_readonly(monkeypatch):
    m = mitarbeiter_obj(rolle="pruefer_readonly", erfasst_eigene_zeit=False)
    payload = SimpleNamespace(user_id=m.id, tenant_id=TENANT, mitarbeiter=m)
    db = AsyncMock()

    with pytest.raises(HTTPException) as exc:
        await meine_mod.meine_stempel_einstellungen_setzen(
            make_request("PUT", "/api/v1/zeiterfassung/meine/einstellungen"),
            MeineStempelEinstellungenRequest(erfasst_eigene_zeit=True),
            current_user=payload,
            tenant_id=TENANT,
            db=db,
        )
    assert exc.value.status_code == 403
    assert exc.value.detail["fehler_code"] == "SELBST_STEMPELN_NICHT_FREIGEGEBEN"
    db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_meine_status_meldet_aktive_11h_ruhezeit_nach_gehen(monkeypatch):
    from datetime import timedelta

    m = mitarbeiter_obj(rolle="mitarbeiter", erfasst_eigene_zeit=True)
    vor_2h = datetime.now(timezone.utc) - timedelta(hours=2)
    gehen = SimpleNamespace(typ="gehen", timestamp=vor_2h)
    monkeypatch.setattr(
        meine_mod,
        "ZeiteintragRepo",
        lambda db: SimpleNamespace(list_for_user=AsyncMock(return_value=[gehen])),
    )
    monkeypatch.setattr(meine_mod, "lade_arbzg_zeitzone", AsyncMock(return_value="Europe/Berlin"))
    payload = SimpleNamespace(user_id=m.id, tenant_id=TENANT, mitarbeiter=m)

    res = await meine_mod.meine_zeit_status(
        make_request("GET"), current_user=payload, tenant_id=TENANT, db=AsyncMock()
    )
    assert res.status == "ruht"
    assert res.ruhezeit_aktiv is True
    assert res.letztes_schichtende_am is not None
    assert res.ruhezeit_frei_ab is not None
    assert round((res.ruhezeit_frei_ab - res.letztes_schichtende_am).total_seconds()) == 11 * 3600


@pytest.mark.asyncio
async def test_meine_status_keine_ruhezeit_wenn_schichtende_ueber_11h_her(monkeypatch):
    from datetime import timedelta

    m = mitarbeiter_obj(rolle="mitarbeiter", erfasst_eigene_zeit=True)
    vor_14h = datetime.now(timezone.utc) - timedelta(hours=14)
    gehen = SimpleNamespace(typ="gehen", timestamp=vor_14h)
    monkeypatch.setattr(
        meine_mod,
        "ZeiteintragRepo",
        lambda db: SimpleNamespace(list_for_user=AsyncMock(return_value=[gehen])),
    )
    monkeypatch.setattr(meine_mod, "lade_arbzg_zeitzone", AsyncMock(return_value="Europe/Berlin"))
    payload = SimpleNamespace(user_id=m.id, tenant_id=TENANT, mitarbeiter=m)

    res = await meine_mod.meine_zeit_status(
        make_request("GET"), current_user=payload, tenant_id=TENANT, db=AsyncMock()
    )
    assert res.status == "ruht"
    assert res.ruhezeit_aktiv is False
    assert res.ruhezeit_frei_ab is None


@pytest.mark.asyncio
async def test_meine_status_ruhezeit_aus_gehen_gestern(monkeypatch):
    monkeypatch.setattr(meine_mod, "datetime", _Uhr)
    m = mitarbeiter_obj(rolle="mitarbeiter", erfasst_eigene_zeit=True)
    gehen_gestern = _Uhr(2026, 12, 16, 22, 30, tzinfo=BERLIN)
    monkeypatch.setattr(
        meine_mod,
        "ZeiteintragRepo",
        stempel_repo(SimpleNamespace(typ="gehen", timestamp=gehen_gestern)),
    )
    monkeypatch.setattr(meine_mod, "lade_arbzg_zeitzone", AsyncMock(return_value="Europe/Berlin"))
    payload = SimpleNamespace(user_id=m.id, tenant_id=TENANT, mitarbeiter=m)

    res = await meine_mod.meine_zeit_status(
        make_request("GET"), current_user=payload, tenant_id=TENANT, db=AsyncMock()
    )
    assert res.status == "ruht"
    assert res.heute_eintraege == 0
    assert res.ruhezeit_aktiv is True
    assert res.letztes_schichtende_am == datetime(2026, 12, 16, 22, 30, tzinfo=BERLIN)
    assert res.ruhezeit_frei_ab == datetime(2026, 12, 17, 9, 30, tzinfo=BERLIN)
    assert str(res.ruhezeit_frei_ab.tzinfo) == "Europe/Berlin"


@pytest.mark.asyncio
async def test_meine_status_ruhezeit_bevorzugt_gehen_von_heute(monkeypatch):
    monkeypatch.setattr(meine_mod, "datetime", _Uhr)
    m = mitarbeiter_obj(rolle="mitarbeiter", erfasst_eigene_zeit=True)
    gehen_heute = _Uhr(2026, 12, 17, 6, 0, tzinfo=BERLIN)
    gehen_gestern = _Uhr(2026, 12, 16, 22, 30, tzinfo=BERLIN)
    monkeypatch.setattr(
        meine_mod,
        "ZeiteintragRepo",
        stempel_repo(
            SimpleNamespace(typ="gehen", timestamp=gehen_heute),
            SimpleNamespace(typ="gehen", timestamp=gehen_gestern),
        ),
    )
    monkeypatch.setattr(meine_mod, "lade_arbzg_zeitzone", AsyncMock(return_value="Europe/Berlin"))
    payload = SimpleNamespace(user_id=m.id, tenant_id=TENANT, mitarbeiter=m)

    res = await meine_mod.meine_zeit_status(
        make_request("GET"), current_user=payload, tenant_id=TENANT, db=AsyncMock()
    )
    assert res.heute_eintraege == 1
    assert res.ruhezeit_aktiv is True
    assert res.letztes_schichtende_am == datetime(2026, 12, 17, 6, 0, tzinfo=BERLIN)
    assert res.ruhezeit_frei_ab == datetime(2026, 12, 17, 17, 0, tzinfo=BERLIN)


@pytest.mark.asyncio
async def test_meine_status_ruhezeit_trotz_pause_status(monkeypatch):
    """Regression #38: Status 'pause' nach 'Gehen' darf die Ruhezeit nicht ausblenden."""
    from datetime import timedelta

    m = mitarbeiter_obj(rolle="mitarbeiter", erfasst_eigene_zeit=True)
    vor_1h = datetime.now(timezone.utc) - timedelta(hours=1)
    vor_2h = datetime.now(timezone.utc) - timedelta(hours=2)
    eintraege = [
        SimpleNamespace(typ="pause_start", timestamp=vor_1h),
        SimpleNamespace(typ="gehen", timestamp=vor_2h),
    ]
    monkeypatch.setattr(
        meine_mod,
        "ZeiteintragRepo",
        lambda db: SimpleNamespace(list_for_user=AsyncMock(return_value=eintraege)),
    )
    monkeypatch.setattr(meine_mod, "lade_arbzg_zeitzone", AsyncMock(return_value="Europe/Berlin"))
    payload = SimpleNamespace(user_id=m.id, tenant_id=TENANT, mitarbeiter=m)

    res = await meine_mod.meine_zeit_status(
        make_request("GET"), current_user=payload, tenant_id=TENANT, db=AsyncMock()
    )
    assert res.status == "pause"
    assert res.ruhezeit_aktiv is True
    assert res.ruhezeit_frei_ab is not None


@pytest.mark.asyncio
async def test_meine_status_keine_ruhezeit_in_offener_schicht(monkeypatch):
    from datetime import timedelta

    m = mitarbeiter_obj(rolle="mitarbeiter", erfasst_eigene_zeit=True)
    jetzt = datetime.now(timezone.utc)
    # Schicht vor 5 h aufgenommen, obwohl das letzte Gehen erst 10 h her ist
    eintraege = [
        SimpleNamespace(typ="pause_start", timestamp=jetzt - timedelta(minutes=30)),
        SimpleNamespace(typ="kommen", timestamp=jetzt - timedelta(hours=5)),
        SimpleNamespace(typ="gehen", timestamp=jetzt - timedelta(hours=10)),
    ]
    monkeypatch.setattr(
        meine_mod,
        "ZeiteintragRepo",
        lambda db: SimpleNamespace(list_for_user=AsyncMock(return_value=eintraege)),
    )
    monkeypatch.setattr(meine_mod, "lade_arbzg_zeitzone", AsyncMock(return_value="Europe/Berlin"))
    payload = SimpleNamespace(user_id=m.id, tenant_id=TENANT, mitarbeiter=m)

    res = await meine_mod.meine_zeit_status(
        make_request("GET"), current_user=payload, tenant_id=TENANT, db=AsyncMock()
    )
    assert res.status == "pause"
    assert res.ruhezeit_aktiv is False
    assert res.ruhezeit_frei_ab is None


@pytest.mark.asyncio
async def test_meine_status_kein_banner_nach_gehen(status_abfragen):
    """Gehen gestern Abend, heute noch kein Eintrag: der uebliche Feierabend -
    auch wenn davor einmal ein Stempel offen blieb. Fuer Hinweis und Ruhezeit
    zaehlt nur der juengste Stempel vor heute."""
    alt = SimpleNamespace(id=uuid4(), typ="kommen", timestamp=_Uhr(2026, 11, 2, 7, 0, tzinfo=BERLIN))
    gehen_gestern = SimpleNamespace(
        id=uuid4(), typ="gehen", timestamp=_Uhr(2026, 12, 16, 22, 30, tzinfo=BERLIN)
    )

    res = await status_abfragen(alt, gehen_gestern)

    assert res.status == "ruht"
    assert res.heute_eintraege == 0
    assert res.letzter_eintrag_typ == "gehen"
    assert res.offener_vortag_eintrag_id is None
    assert res.ruhezeit_frei_ab == datetime(2026, 12, 17, 9, 30, tzinfo=BERLIN)


@pytest.mark.asyncio
async def test_meine_status_vortag_gehen_ueber_11h(monkeypatch):
    """Gegenfall: das Gehen vom Vortag liegt bereits ueber 11 h zurueck."""
    m = mitarbeiter_obj(rolle="mitarbeiter", erfasst_eigene_zeit=True)
    gehen = SimpleNamespace(
        typ="gehen", timestamp=datetime.now(timezone.utc) - timedelta(hours=14)
    )
    monkeypatch.setattr(meine_mod, "ZeiteintragRepo", lambda db: repo_mock(vortag=[gehen]))
    monkeypatch.setattr(meine_mod, "lade_arbzg_zeitzone", AsyncMock(return_value="Europe/Berlin"))
    payload = SimpleNamespace(user_id=m.id, tenant_id=TENANT, mitarbeiter=m)

    res = await meine_mod.meine_zeit_status(
        make_request("GET"), current_user=payload, tenant_id=TENANT, db=AsyncMock()
    )
    assert res.ruhezeit_aktiv is False
    assert res.ruhezeit_frei_ab is None


# --- #92: Der Stempel-Status zaehlt wie das Gate (seit gestern), der Hinweis
# auf einen offenen Stempel gilt bis zur Korrektur statt sieben Tage. ----------


@pytest.mark.asyncio
async def test_meine_status_offener_stempel_vor_fenster(status_abfragen):
    """Repro #92: vor 45 Tagen eingestempelt, nie ausgestempelt. Der Status ruht
    (Arbeit starten ist moeglich) und der Hinweis bleibt - vorher verschwand er
    nach sieben Tagen, waehrend das Gate den Start weiter ablehnte."""
    alt = SimpleNamespace(id=uuid4(), typ="kommen", timestamp=_Uhr(2026, 11, 2, 7, 0, tzinfo=BERLIN))

    res = await status_abfragen(alt)

    assert res.status == "ruht"
    assert res.letzter_eintrag_typ is None
    assert res.heute_eintraege == 0
    assert res.offener_vortag_eintrag_id == alt.id
    assert res.offener_vortag_am == alt.timestamp


@pytest.mark.asyncio
async def test_meine_status_ruhezeit_trotz_pausenstempeln(monkeypatch):
    """Das Gehen darf nicht aus dem Tagesfenster rutschen, wenn danach mehr
    Pause-Stempel stehen als Zeilen gelesen werden."""
    m = mitarbeiter_obj(rolle="mitarbeiter", erfasst_eigene_zeit=True)
    jetzt = datetime.now(timezone.utc)
    gehen = SimpleNamespace(typ="gehen", timestamp=jetzt - timedelta(hours=2))
    pauk = [
        SimpleNamespace(typ="pause_start", timestamp=jetzt - timedelta(minutes=1) - timedelta(seconds=i))
        for i in range(101)
    ]
    monkeypatch.setattr(meine_mod, "ZeiteintragRepo", lambda db: repo_mock(heute=pauk + [gehen]))
    monkeypatch.setattr(meine_mod, "lade_arbzg_zeitzone", AsyncMock(return_value="Europe/Berlin"))
    payload = SimpleNamespace(user_id=m.id, tenant_id=TENANT, mitarbeiter=m)

    res = await meine_mod.meine_zeit_status(
        make_request("GET"), current_user=payload, tenant_id=TENANT, db=AsyncMock()
    )
    assert res.ruhezeit_aktiv is True
    assert res.ruhezeit_frei_ab is not None
