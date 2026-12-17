"""Unit-Tests Wave 10B: BMF-Pauschalen ueber einen Zeitraum bewerten, Fussnote des Exports."""
from datetime import date

import pytest

from app.services.bmf_bewertung import bewerte_zeitraum, export_fussnote
from app.services.bmf_registry import GEWAHRLEISTUNGSHINWEIS
from app.services.gobd_verfahrensdoku_service import _fmt_bmf_stand
from tests.unit.bmf_fixtures import STANDARD, bestaetigt, version

# 1. Zeitraum -------------------------------------------------------------------


def test_zeitraum_am_jahreswechsel():
    stand = version()
    ergebnis = bewerte_zeitraum(date(2026, 11, 1), date(2027, 2, 28), [STANDARD, stand], [bestaetigt(2027, stand)])
    assert ergebnis["status"] == "standard"
    assert (ergebnis["bezugsdatum"], ergebnis["bezugsjahr"]) == ("2027-02-28", 2027)
    assert [jahr["bezugsjahr"] for jahr in ergebnis["jahre"]] == [2026, 2027]
    assert [jahr["status"] for jahr in ergebnis["jahre"]] == ["standard", "bestaetigt"]
    assert [abschnitt["bezugsdatum"] for abschnitt in ergebnis["abschnitte"]] == ["2026-11-01", "2027-01-01"]
    assert "2026" in ergebnis["warnung"] and "2027" not in ergebnis["warnung"]


def test_wechsel_unterjahrig():
    ab_juli = version(gueltig_ab=date(2027, 7, 1), kennung="ab-juli")
    versionen = [STANDARD, version(), ab_juli]
    nur_zweiter = bewerte_zeitraum(date(2027, 1, 1), date(2027, 12, 31), versionen, [bestaetigt(2027, ab_juli)])
    assert nur_zweiter["status"] == "standard"
    beide = bewerte_zeitraum(
        date(2027, 1, 1), date(2027, 12, 31), versionen,
        [bestaetigt(2027, versionen[1]), bestaetigt(2027, ab_juli)],
    )
    assert beide["status"] == "bestaetigt" and beide["warnung"] == ""
    assert beide["bezugsjahr"] == 2027


def test_wechsel_im_jahr_nennt_beide_staende():
    ab_juli = version(
        gueltig_ab=date(2027, 7, 1),
        stand_datum=date(2027, 5, 20),
        kennung="ab-juli",
        quelle_hinweis="BMF-Schreiben vom 20.05.2027",
    )
    ergebnis = bewerte_zeitraum(date(2027, 1, 1), date(2027, 12, 31), [STANDARD, version(), ab_juli], [])

    # das Jahr zaehlt einen schlimmsten Tag, der Hinweis nennt beide Stände
    assert len(ergebnis["jahre"]) == 1 and ergebnis["warnung"].count(GEWAHRLEISTUNGSHINWEIS) == 2
    assert "(2026-12-04) ist noch nicht bestätigt" in ergebnis["warnung"]
    assert "(2027-05-20) ist noch nicht bestätigt" in ergebnis["warnung"]

    fussnote = export_fussnote(ergebnis)
    assert fussnote.count("BMF-Pauschalen 2027:") == 2
    assert "gültig ab 2027-01-01), nicht bestätigt" in fussnote
    assert "gültig ab 2027-07-01), nicht bestätigt" in fussnote


def test_offener_stand_im_sonst_bestaetigten_jahr():
    stand = version()
    ab_juli = version(gueltig_ab=date(2027, 7, 1), kennung="ab-juli")
    ergebnis = bewerte_zeitraum(
        date(2027, 1, 1), date(2027, 12, 31), [STANDARD, stand, ab_juli], [bestaetigt(2027, stand)]
    )
    assert ergebnis["warnung"].count(GEWAHRLEISTUNGSHINWEIS) == 1
    assert export_fussnote(ergebnis).count("BMF-Pauschalen 2027:") == 1


def test_zeitraum_mit_bis_vor_von_wird_abgelehnt():
    with pytest.raises(ValueError, match="vor von_datum"):
        bewerte_zeitraum(date(2027, 1, 1), date(2026, 12, 31), [STANDARD], [])


# 2. Fussnote -------------------------------------------------------------------


def test_fussnote_im_bestaetigten_fall():
    ergebnis = bewerte_zeitraum(date(2026, 1, 1), date(2026, 12, 31), [STANDARD], [bestaetigt(2026, STANDARD)])
    fussnote = export_fussnote(ergebnis)
    assert fussnote.startswith("BMF-Pauschalen 2026: Tabellenstand vom 2025-12-05")
    assert "bestätigt" in fussnote and "ohne Gewähr" not in fussnote


def test_fussnote_alle_jahre_latin1():
    ergebnis = bewerte_zeitraum(date(2026, 11, 1), date(2027, 2, 28), [STANDARD, version()], [])
    fussnote = export_fussnote(ergebnis)
    assert fussnote.count("BMF-Pauschalen ") == 2
    assert fussnote.endswith("Aktualität der BMF-Auslandspauschalen prüfen - Standard ohne Gewähr.")
    assert not set("—„“") & set(fussnote)
    fussnote.encode("latin-1")


def test_fussnote_fallback():
    fussnote = export_fussnote({"fallback": True})
    assert fussnote.startswith("BMF-Pauschalen: Registry nicht lesbar")
    assert fussnote.endswith("Aktualität der BMF-Auslandspauschalen prüfen - Standard ohne Gewähr.")


# 3. Zeile der GoBD-Verfahrensdoku -----------------------------------------------


def test_verfahrensdoku_nennt_den_lesefehler():
    ergebnis = bewerte_zeitraum(date(2026, 6, 15), date(2026, 6, 15), [STANDARD], [])

    zeile = _fmt_bmf_stand(ergebnis)
    assert zeile.startswith("Stand vom 2025-12-05 (gültig ab 2026-01-01), Zustand `standard`")
    assert "Registry nicht lesbar" not in zeile
    # im Fallback darf der Pruefer keinen gewoehlichen unbestaetigten Stand vermuten
    assert _fmt_bmf_stand({**ergebnis, "fallback": True}).endswith(
        "Registry nicht lesbar - Bestätigungen konnten nicht geprüft werden."
    )
