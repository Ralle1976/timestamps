"""Regressionstests fuer #89 (sichtbarkeit), #90 (Clockin-Stempelfolge) & #92 (Fenster)."""
from datetime import date, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest
from fastapi import HTTPException
from starlette.requests import Request

from app.models.buchung_schemas import ZeitbuchungStartRequest
from app.routers import zeiterfassung_kolonne as kolonne_mod
from app.routers.zeiterfassung_kolonne import KolonneStempelRequest
from app.services import clockin_service

BERLIN = ZoneInfo("Europe/Berlin")
HEUTE = date(2026, 12, 17)  # Donnerstag - passend zu den Stempeln unten


@pytest.mark.parametrize(
    ("last_typ", "requested_typ"),
    [
        (None, "kommen"),
        (None, "dienstgang"),
        ("gehen", "kommen"),
        ("gehen", "dienstgang"),
        ("kommen", "pause_start"),
        ("kommen", "dienstgang"),
        ("kommen", "gehen"),
        ("pause_ende", "pause_start"),
        ("pause_ende", "dienstgang"),
        ("pause_ende", "gehen"),
        ("dienstgang", "pause_start"),
        ("dienstgang", "gehen"),
        ("pause_start", "pause_ende"),
        ("pause_start", "gehen"),
    ],
)
async def test_gate_stempelfolge_allows_valid_transitions(monkeypatch, last_typ, requested_typ):
    recent = [SimpleNamespace(typ=last_typ)] if last_typ is not None else []
    repo = SimpleNamespace(list_for_user=AsyncMock(return_value=recent))
    monkeypatch.setattr(clockin_service, "ZeiteintragRepo", MagicMock(return_value=repo))

    await clockin_service.gate_stempelfolge(
        MagicMock(),
        heute=HEUTE,
        tenant_id=uuid4(),
        user_id=uuid4(),
        typ=requested_typ,
    )


@pytest.mark.parametrize(
    ("last_typ", "requested_typ"),
    [
        (None, "gehen"),
        (None, "pause_start"),
        (None, "pause_ende"),
        ("gehen", "gehen"),
        ("gehen", "pause_start"),
        ("gehen", "pause_ende"),
        ("kommen", "kommen"),
        ("kommen", "pause_ende"),
        ("pause_ende", "kommen"),
        ("pause_ende", "pause_ende"),
        ("dienstgang", "kommen"),
        ("dienstgang", "pause_ende"),
        ("pause_start", "kommen"),
        ("pause_start", "pause_start"),
        ("pause_start", "dienstgang"),
    ],
)
async def test_gate_stempelfolge_rejects_invalid_transitions(monkeypatch, last_typ, requested_typ):
    recent = [SimpleNamespace(typ=last_typ)] if last_typ is not None else []
    repo = SimpleNamespace(list_for_user=AsyncMock(return_value=recent))
    monkeypatch.setattr(clockin_service, "ZeiteintragRepo", MagicMock(return_value=repo))

    with pytest.raises(HTTPException) as exc:
        await clockin_service.gate_stempelfolge(
            MagicMock(),
            heute=HEUTE,
            tenant_id=uuid4(),
            user_id=uuid4(),
            typ=requested_typ,
        )
    assert exc.value.status_code == 422
    assert isinstance(exc.value.detail, dict)
    assert exc.value.detail.get("regel", "").startswith("Stempelfolge_")


# --- #92: Der letzte Stempel ueberhaupt sperrte "Arbeit starten" nach
# vergessenem Ausstempeln - Gate und Status zaehlen seit gestern Mitternacht. --


def repo_mit_fenster(*eintraege):
    """Repo-Fake wie list_for_user: neuester zuerst, nur Eintraege im Fenster."""

    async def list_for_user(*, von_datum=None, bis_datum=None, typen=None, limit=50, **_):
        res = sorted(eintraege, key=lambda e: e.timestamp, reverse=True)
        if von_datum is not None:
            res = [e for e in res if e.timestamp >= von_datum]
        if bis_datum is not None:
            res = [e for e in res if e.timestamp <= bis_datum]
        if typen is not None:
            res = [e for e in res if e.typ in typen]
        return res[:limit]

    return SimpleNamespace(
        list_for_user=list_for_user,
        create=AsyncMock(return_value=SimpleNamespace(id=uuid4())),
    )


def stempel(typ, timestamp):
    return SimpleNamespace(id=uuid4(), typ=typ, timestamp=timestamp)


@pytest.mark.parametrize("alt_typ", ["kommen", "dienstgang", "pause_ende", "pause_start"])
async def test_gate_ignoriert_stempel_vor_fenster(monkeypatch, alt_typ):
    """Repro #92: Kommen vor 45 Tagen, nie ausgestempelt. Der alte offene Stempel
    ist ein Korrekturfall und sperrt den heutigen Arbeitsbeginn nicht."""
    alt = stempel(alt_typ, datetime(2026, 11, 2, 7, 0, tzinfo=BERLIN))  # 45 Tage alt
    monkeypatch.setattr(clockin_service, "ZeiteintragRepo", MagicMock(return_value=repo_mit_fenster(alt)))

    await clockin_service.gate_stempelfolge(
        MagicMock(), heute=HEUTE, tenant_id=uuid4(), user_id=uuid4(), typ="kommen"
    )


@pytest.mark.parametrize(
    ("folge", "angefragt", "erlaubt"),
    [
        # vorgestern 23:59:59: vor dem Fenster
        ([(datetime(2026, 12, 15, 23, 59, 59, tzinfo=BERLIN), "kommen")], "kommen", True),
        # genau Mitternacht gestern: im Fenster (vergessenes Ausstempeln)
        ([(datetime(2026, 12, 16, 0, 0, tzinfo=BERLIN), "kommen")], "kommen", False),
        # Nachtschicht ueber Mitternacht
        (
            [
                (datetime(2026, 12, 16, 23, 50, tzinfo=BERLIN), "kommen"),
                (datetime(2026, 12, 16, 23, 55, tzinfo=BERLIN), "pause_start"),
            ],
            "pause_ende",
            True,
        ),
        (
            [
                (datetime(2026, 12, 16, 23, 50, tzinfo=BERLIN), "kommen"),
                (datetime(2026, 12, 16, 23, 55, tzinfo=BERLIN), "pause_start"),
            ],
            "kommen",
            False,
        ),
    ],
)
async def test_gate_zaehlt_stempel_ab_gestern_mitternacht(monkeypatch, folge, angefragt, erlaubt):
    eintraege = [stempel(typ, ts) for ts, typ in folge]
    monkeypatch.setattr(clockin_service, "ZeiteintragRepo", MagicMock(return_value=repo_mit_fenster(*eintraege)))

    aufruf = clockin_service.gate_stempelfolge(
        MagicMock(), heute=HEUTE, tenant_id=uuid4(), user_id=uuid4(), typ=angefragt
    )
    if erlaubt:
        await aufruf
        return
    with pytest.raises(HTTPException) as exc:
        await aufruf
    assert exc.value.detail["regel"].startswith("Stempelfolge_")


@pytest.mark.parametrize(
    ("tage_zurueck", "ergebnis", "grund"),
    [
        (45, "gebucht", None),
        (1, "uebersprungen", "Bereits eingestempelt"),
    ],
)
async def test_kolonne_stempeln_liest_wie_das_gate(monkeypatch, tage_zurueck, ergebnis, grund):
    """Schwester-Weg: das Kolonenn-Stempeln bewertet wie das eigene Gate seit
    gestern - ein alter offener Stempel fuehrt nicht mehr zum Ueberspringen."""
    heute = datetime.now(BERLIN).date()
    offen = stempel("kommen", datetime.combine(heute - timedelta(days=tage_zurueck), datetime.min.time(), tzinfo=BERLIN))
    mid = uuid4()
    kol = SimpleNamespace(id=uuid4(), kolonnenfuehrer_id=None)
    actor = SimpleNamespace(rolle="admin", is_active=True, name="Chefin")
    mitglied = SimpleNamespace(id=mid, name="Ma", rolle="mitarbeiter", erfasst_eigene_zeit=True)
    db = AsyncMock()
    db.execute = AsyncMock(
        side_effect=[
            SimpleNamespace(scalar_one_or_none=lambda: kol),
            SimpleNamespace(scalars=lambda: SimpleNamespace(all=lambda: [mid])),
            SimpleNamespace(scalars=lambda: SimpleNamespace(all=lambda: [mitglied])),
        ]
    )
    request = Request(
        {
            "type": "http",
            "method": "POST",
            "path": "/api/v1/zeiterfassung/kolonne-stempeln",
            "headers": [(b"user-agent", b"pytest")],
            "client": ("127.0.0.1", 12345),
            "query_string": b"",
            "server": ("testserver", 80),
            "scheme": "http",
        }
    )
    monkeypatch.setattr(kolonne_mod, "ZeiteintragRepo", MagicMock(return_value=repo_mit_fenster(offen)))
    monkeypatch.setattr(kolonne_mod, "AuditRepo", lambda session: SimpleNamespace(log=AsyncMock()))
    monkeypatch.setattr(
        kolonne_mod, "ArbZGService", lambda session: SimpleNamespace(validate_clock_in=AsyncMock(return_value=[]))
    )
    monkeypatch.setattr(kolonne_mod, "lade_mandanten_rundung", AsyncMock(return_value=None))
    monkeypatch.setattr(kolonne_mod, "rundung_service", SimpleNamespace(runde_zeit=lambda **kw: kw["timestamp"]))

    res = await kolonne_mod.kolonne_stempeln(
        request,
        KolonneStempelRequest(kolonne_id=kol.id, typ="kommen", mitglieder_ids=[mid]),
        current_user=SimpleNamespace(user_id=uuid4(), mitarbeiter=actor),
        tenant_id=uuid4(),
        db=db,
    )

    assert [(d.ergebnis, d.grund) for d in res.details] == [(ergebnis, grund)]


def test_zeitbuchung_sichtbarkeit_accepts_kundenrelevant_and_legacy_kunde():
    req = ZeitbuchungStartRequest(sichtbarkeit="kundenrelevant")
    assert req.sichtbarkeit == "kundenrelevant"
    legacy = ZeitbuchungStartRequest(sichtbarkeit="kunde")
    assert legacy.sichtbarkeit == "kundenrelevant"
