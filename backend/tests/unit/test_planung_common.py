"""Router helpers of the planner: bounded window and domain-error mapping (MS 9)."""
from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi import HTTPException

from app.routers.planung_common import als_http_fehler, fenster, standard_fenster
from app.services.planung_fehler import (
    KonfliktBlockiert,
    NichtGefunden,
    RegelVerletzt,
    Ungueltig,
)
from app.services.planung_konflikt import Konflikt
from app.services.planung_serie import SerienRegelUngueltig

CET = timezone(timedelta(hours=1))


def test_fenster_liest_lokale_kalendertage():
    # 22:00 UTC on 08.12. is 23:00 local, still the same calendar day
    von, bis = fenster(
        datetime(2026, 12, 8, 0, 0, tzinfo=CET),
        datetime(2026, 12, 8, 23, 0, tzinfo=CET),
    )
    assert (von, bis) == (date(2026, 12, 8), date(2026, 12, 8))


def test_fenster_schneidet_letzten_tag_nicht_ab():
    # 23:59 UTC is 00:59 local on the next day -> inclusive window keeps it
    von, bis = fenster(
        datetime(2026, 12, 8, 0, 0, tzinfo=timezone.utc),
        datetime(2026, 12, 9, 23, 59, tzinfo=timezone.utc),
    )
    assert von == date(2026, 12, 8)
    assert bis == date(2026, 12, 10)


def test_fenster_lehnt_verdrehten_zeitraum_ab():
    with pytest.raises(HTTPException) as fehler:
        fenster(
            datetime(2026, 12, 9, 8, 0, tzinfo=CET),
            datetime(2026, 12, 8, 8, 0, tzinfo=CET),
        )
    assert fehler.value.status_code == 422


def test_fenster_deckelt_auf_93_tage():
    with pytest.raises(HTTPException) as fehler:
        fenster(
            datetime(2026, 1, 1, 8, 0, tzinfo=CET),
            datetime(2026, 4, 5, 8, 0, tzinfo=CET),
        )
    assert fehler.value.status_code == 422
    assert "93" in fehler.value.detail


def test_fenster_erlaubt_genau_93_tage():
    von, bis = fenster(
        datetime(2026, 1, 1, 8, 0, tzinfo=CET),
        datetime(2026, 4, 3, 8, 0, tzinfo=CET),
    )
    assert (bis - von).days + 1 == 93


def test_standard_fenster_ohne_angaben_nutzt_heute_und_30_tage():
    von, bis = standard_fenster(None, None)
    assert von == date.today()
    assert (bis - von).days == 30


def test_standard_fenster_nimmt_nur_eine_grenze_an():
    von, bis = standard_fenster(datetime(2026, 12, 1, 0, 0, tzinfo=CET), None)
    assert von == date(2026, 12, 1)
    assert (bis - von).days == 30


def test_konflikt_wird_zu_409_mit_konfliktliste():
    konflikt = Konflikt("doppelt_gebucht", "blockiert", "Überschneidung")
    fehler = als_http_fehler(KonfliktBlockiert("1 blockierende Konflikte, 0 Warnungen", [konflikt]))
    assert fehler.status_code == 409
    assert fehler.detail["message"].startswith("1 blockierende")
    assert fehler.detail["konflikte"][0]["typ"] == "doppelt_gebucht"


def test_regelverletzt_wird_zu_409_mit_text():
    fehler = als_http_fehler(RegelVerletzt("Satz überschneidet sich"))
    assert fehler.status_code == 409
    assert fehler.detail == "Satz überschneidet sich"


@pytest.mark.parametrize("fehler", [
    Ungueltig("unbekannte Referenz"),
    SerienRegelUngueltig("Regel ist nicht lesbar"),
])
def test_inhaltliche_fehler_werden_zu_422(fehler):
    antwort = als_http_fehler(fehler)
    assert antwort.status_code == 422


def test_pfad_id_wird_zu_404():
    assert als_http_fehler(NichtGefunden("Termin nicht gefunden")).status_code == 404


def test_unbekannter_fehler_wird_weitergereicht():
    with pytest.raises(RuntimeError):
        als_http_fehler(RuntimeError("kaputt"))
