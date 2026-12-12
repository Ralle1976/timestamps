"""Pure rules of the project time sheet (MS 13): sums, input checks, the stamp
conflict and the audit image. No database."""
from datetime import date, datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest

from app.services.stundenzettel_regeln import (
    StundenzettelFehler,
    auftrag_summen,
    gesamt_stunden,
    matrixbild,
    pruefe_grund,
    pruefe_kw_start,
    pruefe_positionen,
    stempel_konflikt_tage,
    tages_summen,
    tages_ueberschreitung,
)

A, B = uuid4(), uuid4()
KW = date(2026, 12, 7)  # Monday


def pos(auftrag_id, wochentag, stunden, notiz=None):
    return SimpleNamespace(
        auftrag_id=auftrag_id, wochentag=wochentag,
        stunden=Decimal(str(stunden)), notiz=notiz,
    )


def datetime_lokal(tag):
    """Local 08:00 as UTC - the conflict check compares local dates."""
    return datetime(
        tag.year, tag.month, tag.day, 8, tzinfo=ZoneInfo("Europe/Berlin")
    ).astimezone(timezone.utc)


def test_summen_je_tag_und_auftrag():
    positionen = [pos(A, 0, "2.50"), pos(A, 1, "1.50"), pos(B, 0, "4.00")]
    assert [str(w) for w in tages_summen(positionen)] == [
        "6.50", "1.50", "0", "0", "0", "0", "0",
    ]
    assert {k: str(v) for k, v in auftrag_summen(positionen).items()} == {
        A: "4.00", B: "4.00",
    }
    assert str(gesamt_stunden(positionen)) == "8.00"


def test_kw_start_muss_montag_sein():
    with pytest.raises(StundenzettelFehler) as fehler:
        pruefe_kw_start(date(2026, 12, 8), heute=date(2026, 12, 8))
    assert fehler.value.status_code == 422


def test_zukunftswoche_wird_abgelehnt():
    with pytest.raises(StundenzettelFehler):
        pruefe_kw_start(date(2026, 12, 14), heute=date(2026, 12, 8))


def test_montag_der_woche_ist_erlaubt():
    pruefe_kw_start(KW, heute=date(2026, 12, 8))


def test_fremder_auftrag_ist_422():
    with pytest.raises(StundenzettelFehler):
        pruefe_positionen([pos(A, 0, "1")], auftrag_ids={B})


def test_doppelte_zelle_ist_422():
    with pytest.raises(StundenzettelFehler):
        pruefe_positionen([pos(A, 0, "1"), pos(A, 0, "2")], auftrag_ids={A})


def test_negative_und_zu_grosse_und_zu_genaue_stunden():
    for wert in ("-1", "1000", "1.234"):
        with pytest.raises(StundenzettelFehler):
            pruefe_positionen([pos(A, 0, wert)], auftrag_ids={A})


def test_saubere_positionen_gehen_durch():
    pruefe_positionen(
        [pos(A, 0, "7.50", "Baustelle"), pos(A, 3, "0.25")], auftrag_ids={A}
    )


def test_grund_braucht_drei_zeichen():
    with pytest.raises(StundenzettelFehler):
        pruefe_grund(" ab ")
    assert pruefe_grund(" Fehler ") == "Fehler"


def test_tagesgrenze_16_stunden():
    assert tages_ueberschreitung(KW, [pos(A, 0, "16")]) is None
    assert tages_ueberschreitung(KW, [pos(A, 0, "10"), pos(B, 0, "7")]) == KW


def test_stempel_konflikt_nennt_die_tage():
    stempel = [SimpleNamespace(timestamp=datetime_lokal(KW))]
    konflikte = stempel_konflikt_tage(KW, [pos(A, 0, "8"), pos(A, 1, "8")], stempel)
    assert konflikte == [KW]


def test_stempel_ohne_stunden_am_tag_ist_kein_konflikt():
    stempel = [SimpleNamespace(timestamp=datetime_lokal(KW))]
    assert stempel_konflikt_tage(KW, [pos(A, 1, "8")], stempel) == []


def test_matrixbild_ist_vollstaendig_und_sortiert():
    bild = matrixbild(KW, [pos(B, 1, "2"), pos(A, 0, "3.5")])
    assert bild["kw_start"] == "2026-12-07"
    assert bild["gesamt_stunden"] == "5.50"
    assert [z["wochentag"] for z in bild["positionen"]] == [0, 1]
