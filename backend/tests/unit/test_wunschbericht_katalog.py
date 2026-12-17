"""Unit-Tests fuer Spaltenkatalog und Filterregeln des Wunschberichts."""
from datetime import date, time
from decimal import Decimal

import pytest
from pydantic import ValidationError
from sqlalchemy.dialects.postgresql import asyncpg as asyncpg_dialect

from app.schemas.wunschbericht import WunschberichtFilter, WunschberichtSpec
from app.services.wunschbericht_filter import (
    OPERATOREN,
    OPERATOREN_JE_ART,
    WunschberichtFehler,
    bedingung,
    typisiert,
)
from app.services.wunschbericht_service import katalog, pruefen
from app.services.wunschbericht_spalten import (
    BUCHUNGEN,
    QUELLEN,
    SPALTEN,
    STEMPELUNGEN,
    format_wert,
)

VON, BIS = date(2026, 3, 1), date(2026, 3, 31)
DIALEKT = asyncpg_dialect.dialect()


def _spec(**kwargs):
    return WunschberichtSpec(**{"spalten": ["mitarbeiter"], "von": VON, "bis": BIS, **kwargs})


def _regel(key, operator, wert=None, wert_2=None):
    quelle = BUCHUNGEN if BUCHUNGEN in SPALTEN[key].quellen else STEMPELUNGEN
    spalte = SPALTEN[key]
    return bedingung(spalte, spalte.ausdruck(QUELLEN[quelle]), operator, wert, wert_2)


def _sql(ausdruck, **kwargs) -> str:
    return " ".join(str(ausdruck.compile(dialect=DIALEKT, compile_kwargs=kwargs)).split())


def test_katalog_ohne_doppelte():
    antwort = katalog()

    schluessel = [s.key for s in antwort.spalten]
    assert len(schluessel) == len(set(schluessel)) == len(SPALTEN) == 32
    labels = [s.label for s in antwort.spalten]
    assert len(labels) == len(set(labels))
    assert antwort.max_zeitraum_tage == 366
    assert antwort.max_zeilen == 5000
    assert {o.key for o in antwort.operatoren} == set(OPERATOREN)
    assert {o.werte for o in antwort.operatoren} == {0, 1, 2, 3}
    for spalte in antwort.spalten:
        assert set(spalte.quellen) <= {BUCHUNGEN, STEMPELUNGEN}
        assert OPERATOREN_JE_ART[spalte.art]


def test_freitexte_werden_nicht_als_spalte_angeboten():
    verboten = {"notiz", "intern_notiz", "kunden_leistungsbeschreibung", "herkunft_grund", "storno_grund"}

    assert verboten.isdisjoint(SPALTEN)


@pytest.mark.parametrize("quelle", [BUCHUNGEN, STEMPELUNGEN])
def test_jede_spalte_ihrer_quelle_baut_sql(quelle):
    for spalte in SPALTEN.values():
        if quelle in spalte.quellen:
            assert _sql(spalte.ausdruck(QUELLEN[quelle]))


def test_unbekannte_und_falsche_spalten_werden_abgelehnt():
    with pytest.raises(WunschberichtFehler, match="Unbekannte Spalte 'lohnsumme'"):
        pruefen(_spec(spalten=["mitarbeiter", "lohnsumme"]))
    with pytest.raises(WunschberichtFehler, match="'Leistung' gibt es nicht bei Stempelungen"):
        pruefen(_spec(quelle=STEMPELUNGEN, spalten=["leistung"]))
    with pytest.raises(WunschberichtFehler, match="ist doppelt"):
        pruefen(_spec(spalten=["tag", "tag"]))
    with pytest.raises(WunschberichtFehler, match="Unbekannte Spalte 'xyz' \\(Filter\\)"):
        pruefen(_spec(filter=[WunschberichtFilter(spalte="xyz", operator="eq", wert=1)]))
    with pytest.raises(WunschberichtFehler, match="Unbekannte Spalte 'xyz' \\(Gruppierung\\)"):
        pruefen(_spec(gruppiere_nach=["mitarbeiter", "xyz"]))


def test_unbekannte_felder_der_anfrage_werden_abgelehnt():
    with pytest.raises(ValidationError):
        WunschberichtSpec(von=VON, bis=BIS, spalten=["tag"], order_by="mitarbeiter; DROP TABLE x")
    with pytest.raises(ValidationError):
        WunschberichtFilter(spalte="tag", operator="eq", ausdruck="1=1")
    with pytest.raises(ValidationError):
        WunschberichtFilter(spalte="tag", operator="raw_sql", wert="1=1")
    with pytest.raises(ValidationError):
        WunschberichtSpec(von=VON, bis=BIS, spalten=[])
    with pytest.raises(ValidationError):
        WunschberichtSpec(von=VON, bis=BIS, spalten=["tag"] * 25)
    with pytest.raises(ValidationError):
        WunschberichtSpec(von=VON, bis=BIS, spalten=["tag"], gruppiere_nach=["tag"] * 7)
    with pytest.raises(ValidationError):
        WunschberichtSpec(von=VON, bis=BIS, spalten=["tag"], filter=[{"spalte": "tag", "operator": "eq"}] * 21)


def test_gruppierungsregeln():
    with pytest.raises(WunschberichtFehler, match="brauchen eine Gruppierung"):
        pruefen(_spec(spalten=["mitarbeiter", "summe_stunden"]))
    with pytest.raises(WunschberichtFehler, match="auch zur Gruppierung gehören: Tag"):
        pruefen(_spec(spalten=["mitarbeiter", "tag", "anzahl"], gruppiere_nach=["mitarbeiter"]))
    with pytest.raises(WunschberichtFehler, match="'Anzahl' ist ein Aggregat und kann nicht gruppiert"):
        pruefen(_spec(spalten=["mitarbeiter", "anzahl"], gruppiere_nach=["mitarbeiter", "anzahl"]))
    with pytest.raises(WunschberichtFehler, match="kann nicht gefiltert werden"):
        pruefen(
            _spec(
                spalten=["mitarbeiter", "anzahl"],
                gruppiere_nach=["mitarbeiter"],
                filter=[WunschberichtFilter(spalte="anzahl", operator="gt", wert=1)],
            )
        )

    geprueft = pruefen(
        _spec(spalten=["mitarbeiter", "auftrag", "summe_stunden"], gruppiere_nach=["mitarbeiter", "auftrag"])
    )

    assert [s.key for s in geprueft.gruppen] == ["mitarbeiter", "auftrag"]


def test_zeitraum_grenzen():
    assert pruefen(_spec(von=date(2025, 3, 1), bis=date(2026, 3, 1)))
    with pytest.raises(WunschberichtFehler, match="366 Tage"):
        pruefen(_spec(von=date(2025, 3, 1), bis=date(2026, 3, 2)))
    with pytest.raises(WunschberichtFehler, match="Von-Datum liegt nach dem Bis-Datum"):
        pruefen(_spec(von=date(2026, 4, 1)))


def test_werte_werden_in_den_spaltentyp_uebersetzt():
    assert typisiert(SPALTEN["mitarbeiter"], "Ana") == "Ana"
    assert typisiert(SPALTEN["storniert"], "nein") is False
    assert typisiert(SPALTEN["storniert"], True) is True
    assert typisiert(SPALTEN["dauer_stunden"], "7,5") == Decimal("7.5")
    assert typisiert(SPALTEN["jahr"], 2026) == Decimal(2026)
    assert typisiert(SPALTEN["tag"], "2026-03-14") == date(2026, 3, 14)
    assert typisiert(SPALTEN["start"], "7:30") == time(7, 30)


@pytest.mark.parametrize(
    "key,wert,text",
    [
        ("mitarbeiter", 5, "Text erwartet"),
        ("storniert", "vielleicht", "ja oder nein"),
        ("jahr", "alle", "Zahl erwartet"),
        ("jahr", "nan", "Zahl erwartet"),
        ("jahr", "1e999999", "Zahl im zulässigen Bereich"),
        ("dauer_stunden", None, "Wert fehlt"),
        ("tag", "14.03.2026", "JJJJ-MM-TT"),
        ("start", "25:00", "SS:MM"),
    ],
)
def test_unpassende_werte_werden_mit_klartext_abgelehnt(key, wert, text):
    with pytest.raises(WunschberichtFehler, match=text):
        typisiert(SPALTEN[key], wert)


def test_filterwerte_haben_eine_obergrenze():
    """Endlose Einzelwerte und Riesenlisten sprengen sonst Parametermenge und Exportkopf."""
    def filter_(**abweichung):
        return WunschberichtFilter(**{"spalte": "auftrag", "operator": "eq", **abweichung})

    assert filter_(wert="Brücke").wert == "Brücke"
    assert len(filter_(spalte="wochentag", operator="in", wert=[f"Tag {n}" for n in range(100)]).wert) == 100

    # Ziffernfolgen liest Pydantic als Zahl; zu grosse Zahlen weist typisiert ab
    with pytest.raises(ValidationError):
        filter_(wert="B" * 201)
    with pytest.raises(ValidationError):
        filter_(operator="between", wert="10", wert_2="x" * 201)
    with pytest.raises(ValidationError):
        filter_(spalte="wochentag", operator="in", wert=[f"Tag {n}" for n in range(101)])
    with pytest.raises(ValidationError):
        filter_(spalte="wochentag", operator="in", wert=["B" * 201])


def test_operatoren_muessen_zur_spaltenart_und_wertform_passen():
    with pytest.raises(WunschberichtFehler, match="'enthält' passt nicht zu Zahl"):
        _regel("jahr", "contains", "20")
    with pytest.raises(WunschberichtFehler, match="passt nicht zu Ja/Nein"):
        _regel("storniert", "between", "ja", "nein")
    with pytest.raises(WunschberichtFehler, match="braucht zwei Werte"):
        _regel("tag", "between", "2026-03-10")
    with pytest.raises(WunschberichtFehler, match="braucht eine Werteliste"):
        _regel("wochentag", "in", "Montag")
    with pytest.raises(WunschberichtFehler, match="braucht eine Werteliste"):
        _regel("wochentag", "not_in", [])
    with pytest.raises(WunschberichtFehler, match="zweite Grenze liegt vor der ersten"):
        _regel("tag", "between", "2026-03-20", "2026-03-10")
    with pytest.raises(WunschberichtFehler, match="Wert fehlt"):
        _regel("jahr", "gt", None)


def test_werte_sind_parameter_und_stehen_nie_im_sql():
    angriff = "x'; DROP TABLE zeiteintrag_leistungen; --"

    kompilat = _regel("auftrag", "contains", angriff).compile(dialect=DIALEKT)

    # Unterstrich ist ein LIKE-Platzhalter und wird mit maskiert
    assert angriff not in str(kompilat)
    assert list(kompilat.params.values()) == ["%x'; DROP TABLE zeiteintrag\\_leistungen; --%"]


def test_freitextsuche_maskiert_wildcards():
    kompilat = _regel("auftrag", "contains", "50%_Brücke").compile(dialect=DIALEKT)

    assert list(kompilat.params.values()) == ["%50\\%\\_Brücke%"]
    assert "ESCAPE" in str(kompilat)


def test_ist_nicht_und_keines_von_schliessen_leere_werte_ein():
    ist_nicht = _sql(_regel("kolonne", "ne", "Brücke"), literal_binds=True)
    assert "!=" in ist_nicht and "IS NULL" in ist_nicht
    keines = _sql(_regel("wochentag", "not_in", ["Montag"]), literal_binds=True)
    assert "NOT IN" in keines and "IS NULL" in keines
    assert "IS NULL" not in _sql(_regel("wochentag", "in", ["Montag"]), literal_binds=True)


def test_format_wert():
    assert format_wert(SPALTEN["mitarbeiter"], None) is None
    assert format_wert(SPALTEN["storniert"], True) == "ja"
    assert format_wert(SPALTEN["storniert"], False) == "nein"
    assert format_wert(SPALTEN["dauer_stunden"], Decimal("7.5")) == "7,50"
    assert format_wert(SPALTEN["tag"], date(2026, 3, 14)) == "14.03.2026"
    assert format_wert(SPALTEN["start"], time(7, 30)) == "07:30"
    assert format_wert(SPALTEN["woche"], 12) == "KW 12"
    assert format_wert(SPALTEN["monat"], "2026-03") == "März 2026"
    assert format_wert(SPALTEN["jahr"], 2026) == "2026"
