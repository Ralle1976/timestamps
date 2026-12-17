"""Unit-Tests Wave 10B: Registry der BMF-Pauschalen lesen, mit Standard-Fallback.

Im Vordergrund steht das Verhalten am Rand - Registry nicht lesbar, Eintrag
kaputt - weil Auswertung und Export daran niemals scheitern duerfen. Das
Schreiben (Import, Quelle, Bestaetigung) steht in test_bmf_schreiben.py.
"""
from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from sqlalchemy.exc import OperationalError, ProgrammingError

from app.core.config import settings
from app.services import bmf_sync
from app.services.bmf_registry import STANDARD_KENNUNG
from tests.unit.bmf_sync_fixtures import (
    QUELLE,
    TENANT,
    Db,
    bestaetigungs_zeile,
    leseergebnis,
    registry_zeile,
)

# 1. Lesen mit Standard-Fallback ----------------------------------------------------


async def test_ohne_eintraege_gilt_der_standard():
    ergebnis = await bmf_sync.aktualitaet_pruefen(
        Db(), TENANT, von=date(2026, 3, 1), bis=date(2026, 3, 31)
    )
    assert ergebnis["status"] == "standard" and ergebnis["fallback"] is False
    assert ergebnis["kennung"] == STANDARD_KENNUNG and ergebnis["geladen"] is False
    assert ergebnis["bezugsdatum"] == "2026-03-31" and len(ergebnis["jahre"]) == 1
    assert "Hinweis: " in ergebnis["warnung"] and "2026" in ergebnis["warnung"]


async def test_ohne_zeitraum_gilt_heute(monkeypatch):
    monkeypatch.setattr(bmf_sync, "heute", lambda: date(2027, 3, 9))
    ergebnis = await bmf_sync.aktualitaet_pruefen(Db(), TENANT)
    assert (ergebnis["bezugsdatum"], ergebnis["bezugsjahr"]) == ("2027-03-09", 2027)
    assert len(ergebnis["abschnitte"]) == 1


@pytest.mark.parametrize(
    "fehler",
    [
        OperationalError("SELECT 1", {}, Exception("connection refused")),
        ProgrammingError("SELECT 1", {}, Exception("relation does not exist")),
        ValueError("kaputter Eintrag"),
    ],
)
async def test_registry_nicht_lesbar_gilt_standard(fehler):
    db = Db(fehler=fehler)
    ergebnis = await bmf_sync.aktualitaet_pruefen(db, TENANT)
    assert ergebnis["status"] == "standard" and ergebnis["fallback"] is True
    assert ergebnis["kennung"] == STANDARD_KENNUNG and ergebnis["bestaetigt"] is False
    assert "Registry der BMF-Pauschalen ist gerade nicht lesbar" in ergebnis["warnung"]
    # die Ausnahme lief durch den Savepoint: eine echte Session rollt dort zurueck
    assert db.savepoints[0].fehler is fehler


async def test_ungueltiger_eintrag_rollt_zum_savepoint():
    db = Db([leseergebnis(zeilen=[registry_zeile(pauschalen=None)])])
    ergebnis = await bmf_sync.aktualitaet_pruefen(db, TENANT)
    assert ergebnis["fallback"] is True and ergebnis["status"] == "standard"
    # die Umrechnung laeuft nach dem Savepoint: die Session ist danach weiter nutzbar
    assert db.savepoints[0].fehler is None


async def test_session_ohne_savepoint_faellt_auch_zurueck():
    db = SimpleNamespace(execute=AsyncMock())
    ergebnis = await bmf_sync.aktualitaet_pruefen(db, TENANT)
    assert ergebnis["fallback"] is True
    db.execute.assert_not_awaited()


# 2. Tabellenstand fuer die Tabelle ----------------------------------------------------


async def test_stand_mit_tabelle_versionen_bestaetigungen():
    zeile = registry_zeile()
    db = Db([leseergebnis(zeilen=[zeile]), leseergebnis(zeilen=[bestaetigungs_zeile()])])

    stand = await bmf_sync.pauschalen_stand(db, TENANT, bezugsdatum=date(2027, 5, 1))

    assert stand["version"] == {
        "kennung": "bmf-ausland-2027",
        "gueltig_ab": "2027-01-01",
        "stand_datum": "2026-12-04",
        "quelle_hinweis": "BMF-Schreiben vom 04.12.2026",
        "quelle_url": None,
        "quelle_typ": "upload",
        "pruefsumme": zeile.pruefsumme,
        "importiert_am": "2026-12-10T09:30:00+00:00",
        "ist_standard": False,
    }
    assert stand["pauschalen"] == zeile.pauschalen
    assert [v["kennung"] for v in stand["versionen"]] == [STANDARD_KENNUNG, "bmf-ausland-2027"]
    assert stand["bestaetigungen"] == [
        {
            "jahr": 2027,
            "kennung": "bmf-ausland-2027",
            "bestaetigt_am": "2026-12-12T08:00:00+00:00",
            "gueltig": True,
        }
    ]
    assert stand["bmf_aktualitaet"]["status"] == "bestaetigt"
    assert stand["bmf_aktualitaet"]["bezugsdatum"] == "2027-05-01"


async def test_stand_meldet_konfigurierte_quelle(monkeypatch):
    monkeypatch.setattr(settings, "BMF_PAUSCHALEN_QUELLE_URL", None)
    ohne = await bmf_sync.pauschalen_stand(Db([leseergebnis(zeilen=[]), leseergebnis()]), TENANT)
    monkeypatch.setattr(settings, "BMF_PAUSCHALEN_QUELLE_URL", QUELLE)
    mit = await bmf_sync.pauschalen_stand(Db([leseergebnis(zeilen=[]), leseergebnis()]), TENANT)

    assert ohne["quelle_konfiguriert"] is False
    assert mit["quelle_konfiguriert"] is True


async def test_stand_vor_gueltigkeitsbeginn_ist_standard():
    stand = await bmf_sync.pauschalen_stand(
        Db([leseergebnis(zeilen=[registry_zeile()]), leseergebnis()]), TENANT, bezugsdatum=date(2026, 6, 1)
    )
    assert stand["version"]["ist_standard"] is True
    assert stand["pauschalen"][0]["code"] == "DE"


async def test_bestaetigung_nach_neuem_import_ungueltig():
    zeile = registry_zeile(pruefsumme="0" * 64)
    db = Db([leseergebnis(zeilen=[zeile]), leseergebnis(zeilen=[bestaetigungs_zeile(pruefsumme="1" * 64)])])

    stand = await bmf_sync.pauschalen_stand(db, TENANT, bezugsdatum=date(2027, 5, 1))

    assert stand["bestaetigungen"][0]["gueltig"] is False
    assert stand["bmf_aktualitaet"]["status"] == "standard"


async def test_stand_liefert_amtliche_quelle_und_pruefzeitpunkt():
    stand = await bmf_sync.pauschalen_stand(
        Db([leseergebnis(zeilen=[]), leseergebnis()]), TENANT, bezugsdatum=date(2026, 6, 1)
    )
    assert stand["amtliche_quelle_url"].startswith("https://www.bundesfinanzministerium.de/")
    assert stand["bmf_aktualitaet"]["quelle_url"] == stand["amtliche_quelle_url"]
    assert stand["bmf_aktualitaet"]["letzte_pruefung"] is None
    assert stand["bmf_aktualitaet"]["geprueft_am"] is not None
