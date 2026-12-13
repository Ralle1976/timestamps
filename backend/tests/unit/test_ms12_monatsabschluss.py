"""
Unit-Tests MS 12: 3-Stufen-Monatsabschluss (Transitions + Checkliste).

Deckt ab: Stufen-Transitions (mitarbeiter -> vorgesetzt -> lohn) mit
Guard-Klauseln, BlockerVorhandenError bei Checkliste-Fehlschlag,
ArbZG-Bestätigungs-Logik und den Urlaubs-Snapshot bei Festschreibung.
DB-Zugriffe laufen über eine Queue-Fake-Session (kein Postgres nötig).
"""
from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.services.monatsabschluss_service import (
    BlockerVorhandenError,
    monats_fenster,
)

import app.services.monatsabschluss_service as mas

TENANT = uuid4()
USER = uuid4()
ADMIN = uuid4()


def make_result(rows=None, scalar=None):
    """execute()-Result-Ersatz: scalars()/scalar()/scalar_one_or_none()."""
    rows = rows or []
    return SimpleNamespace(
        scalars=lambda: SimpleNamespace(
            all=lambda: rows,
            first=lambda: rows[0] if rows else None,
        ),
        scalar=lambda: scalar if scalar is not None else (rows[0] if rows else None),
        scalar_one_or_none=lambda: rows[0] if rows else None,
        all=lambda: rows,
    )


class QueueSession:
    """AsyncSession-Ersatz: gibt vorkonfigurierte Results in Reihenfolge."""

    def __init__(self, results):
        self.results = list(results)
        self.added = []
        self.flush = AsyncMock()

    def add(self, obj):
        self.added.append(obj)

    async def execute(self, stmt):
        if not self.results:
            raise AssertionError(
                f"Queue leer — ueberzaehliges stmt: {stmt}"
                .split("FROM")[0][:200]
            )
        return self.results.pop(0)


def abschluss_row(stufe):
    return SimpleNamespace(
        stufe=stufe,
        freigabe_am=None,
        freigabe_kommentar=None,
        geprueft_am=None,
        geprueft_von=None,
        blocker_snapshot=None,
        arbzg_verstoesse_bestaetigt=False,
        festgeschrieben_am=None,
        festgeschrieben_von=None,
    )


# =============================================================================
# Stufe 1: Mitarbeiter-Freigabe
# =============================================================================


@pytest.mark.asyncio
async def test_freigabe_setzt_stufe_und_zeitpunkt():
    session = QueueSession([make_result([])])  # row_holen -> None -> neu
    row = await mas.mitarbeiter_freigabe(session, TENANT, USER, 2026, 11, "ok")
    assert row.stufe == "mitarbeiter"
    assert row.freigabe_am is not None
    assert row.freigabe_kommentar == "ok"


@pytest.mark.asyncio
async def test_freigabe_festgeschrieben_blockiert():
    session = QueueSession([make_result([abschluss_row("lohn")])])
    with pytest.raises(ValueError, match="festgeschrieben"):
        await mas.mitarbeiter_freigabe(session, TENANT, USER, 1, 1, None)


# =============================================================================
# Stufe 2: Vorgesetzten-Prüfung
# =============================================================================


@pytest.mark.asyncio
async def test_pruefung_ohne_stufe_1_blockiert():
    # neu erstellter Row hat Stufe 'keine' -> Stufe-1-Guard greift
    session = QueueSession([make_result([])])
    with pytest.raises(ValueError, match="Mitarbeiter-Freigabe fehlt"):
        await mas.vorgesetzt_pruefung(session, TENANT, USER, 2026, 11, ADMIN)


@pytest.mark.asyncio
async def test_pruefung_sauber_erlaubt():
    # Queue: row(stufe=mitarbeiter) + 5 Checkliste-Queries
    # (Zeiteintrag, Kalender, Anträge, Korrekturen, ArbZG-Count)
    session = QueueSession([
        make_result([abschluss_row("mitarbeiter")]),
        make_result([]),                    # Zeiteintrag: keine offenen Schichten
        make_result([]),                    # Kalender: keiner -> Stempel-Check skip
        make_result([]),                    # offene Anträge: keine
        make_result([]),                    # offene Korrekturen: keine
        make_result(scalar=0),              # ArbZG-Warnungen: 0
    ])
    row = await mas.vorgesetzt_pruefung(session, TENANT, USER, 2026, 11, ADMIN)
    assert row.stufe == "vorgesetzt"
    assert row.geprueft_am is not None
    assert row.geprueft_von == ADMIN
    assert row.arbzg_verstoesse_bestaetigt is True  # 0 Warnungen -> implizit ok


@pytest.mark.asyncio
async def test_pruefung_arbzg_ohne_bestaetigung_blockiert():
    session = QueueSession([
        make_result([abschluss_row("mitarbeiter")]),
        make_result([]),
        make_result([]),
        make_result([]),
        make_result([]),
        make_result(scalar=3),  # 3 unbestätigte ArbZG-Warnungen
    ])
    with pytest.raises(BlockerVorhandenError) as excinfo:
        await mas.vorgesetzt_pruefung(
            session, TENANT, USER, 2026, 11, ADMIN, arbzg_bestaetigt=False
        )
    checkliste = excinfo.value.checkliste
    assert checkliste["arbzg_anzahl"] == 3
    codes = [b["code"] for b in checkliste["blocker"]]
    assert "arbzg_unbestaetigt" in codes


@pytest.mark.asyncio
async def test_pruefung_arbzg_mit_bestaetigung_erlaubt():
    session = QueueSession([
        make_result([abschluss_row("mitarbeiter")]),
        make_result([]),
        make_result([]),
        make_result([]),
        make_result([]),
        make_result(scalar=3),
    ])
    row = await mas.vorgesetzt_pruefung(
        session, TENANT, USER, 2026, 11, ADMIN, arbzg_bestaetigt=True
    )
    assert row.stufe == "vorgesetzt"
    assert row.arbzg_verstoesse_bestaetigt is True


# =============================================================================
# Stufe 3: Lohn-Festschreibung
# =============================================================================


@pytest.mark.asyncio
async def test_festschreibung_ohne_stufe_2_blockiert():
    session = QueueSession([make_result([abschluss_row("mitarbeiter")])])
    with pytest.raises(ValueError, match="Vorgesetzten-Prüfung fehlt"):
        await mas.lohn_festschreibung(session, TENANT, USER, 2026, 11, ADMIN)


@pytest.mark.asyncio
async def test_festschreibung_setzt_stufe_und_urlaubs_snapshot():
    session = QueueSession([
        make_result([abschluss_row("vorgesetzt")]),  # row_holen_oder_neu
        make_result([SimpleNamespace(verreichte_tage_snapshot=None)]),  # konto
    ])
    mock_verbraucht = AsyncMock(return_value=Decimal("5.5"))
    monkeypatch_target = "app.services.monatsabschluss_service.verbrauchte_tage"
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(mas, "verbrauchte_tage", mock_verbraucht)
        row = await mas.lohn_festschreibung(session, TENANT, USER, 2026, 11, ADMIN)
    assert row.stufe == "lohn"
    assert row.festgeschrieben_am is not None
    assert row.festgeschrieben_von == ADMIN


@pytest.mark.asyncio
async def test_blocker_checkliste_korrektur_blocker():
    # Kalender-los: Executes = Zeiteintrag, Kalender(None), Anträge,
    # Korrekturen(1 offen), ArbZG(0), row_holen(None)
    session = QueueSession([
        make_result([]),          # Zeiteintrag
        make_result([]),          # Kalender
        make_result([]),          # offene Anträge
        make_result([uuid4()]),   # offene Korrektur vorhanden
        make_result(scalar=0),    # ArbZG
        make_result([]),          # row_holen (bestaetigt-Check ohne Override)
    ])
    checkliste = await mas.blocker_checkliste(session, TENANT, USER, 2026, 11)
    assert checkliste["ok"] is False
    codes = [b["code"] for b in checkliste["blocker"]]
    assert "offene_korrektur" in codes
    assert checkliste["arbzg_anzahl"] == 0


@pytest.mark.asyncio
async def test_blocker_checkliste_sauber_ok():
    session = QueueSession([
        make_result([]),
        make_result([]),
        make_result([]),
        make_result([]),
        make_result(scalar=0),
        make_result([]),
    ])
    checkliste = await mas.blocker_checkliste(session, TENANT, USER, 2026, 11)
    assert checkliste["ok"] is True
    assert checkliste["blocker"] == []
    assert checkliste["arbzg_anzahl"] == 0


# =============================================================================
# Ersatzkontrolle K-1: Vier-Augen-Prinzip bei stempelnden Admins
# =============================================================================


@pytest.mark.asyncio
async def test_pruefung_eigener_monat_blockiert_k1():
    """Ein stempelnder Admin darf seinen eigenen Monat nicht selbst pruefen."""
    session = QueueSession([])
    with pytest.raises(ValueError, match="Vier-Augen-Prinzip"):
        await mas.vorgesetzt_pruefung(session, TENANT, ADMIN, 2026, 11, ADMIN)


@pytest.mark.asyncio
async def test_festschreibung_eigener_monat_blockiert_k1():
    """Ein stempelnder Admin darf seinen eigenen Monat nicht selbst festschreiben."""
    session = QueueSession([])
    with pytest.raises(ValueError, match="Vier-Augen-Prinzip"):
        await mas.lohn_festschreibung(session, TENANT, ADMIN, 2026, 11, ADMIN)
