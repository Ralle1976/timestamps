import pytest
"""Arbeitstage und Ausnahme-Flags des SOLL-Planers (MS 9)."""
from datetime import date, datetime, timedelta

from app.services.planung_arbeitstage import (
    ARBZG_ERSATZRUHETAG,
    ARBZG_VERSCHOBEN,
    ESTG_ZUSCHLAG,
    HINDERNIS_ARBEITSTAG,
    HINDERNIS_FEIERTAG,
    HINDERNIS_SAMSTAG,
    HINDERNIS_SONNTAG,
    arbzg_hinweise,
    erlaubte_tage,
    hindernis,
    tages_segmente,
)
from app.utils.schichtpaarung import LOKALE_ZEITZONE

MONTAG = date(2026, 3, 2)       # Monday
SAMSTAG = date(2026, 3, 7)
SONNTAG = date(2026, 3, 8)
FEIERTAG = date(2026, 3, 3)     # Tuesday


def tage(*werte):
    return [date(2026, 3, tag) for tag in werte]


def lokal(tag, stunde, minute=0):
    return datetime(tag.year, tag.month, tag.day, stunde, minute, tzinfo=LOKALE_ZEITZONE)


def test_standard_ueberspringt_sonntag_und_samstag():
    assert hindernis(SONNTAG) == HINDERNIS_SONNTAG
    assert hindernis(SAMSTAG) == HINDERNIS_SAMSTAG
    assert hindernis(MONTAG) is None


def test_standard_ueberspringt_feiertag():
    assert hindernis(FEIERTAG, feiertage={FEIERTAG: "Fastnacht"}) == HINDERNIS_FEIERTAG


def test_include_samstag_hebt_den_skip_auf():
    assert hindernis(SAMSTAG, include_saturdays=True) is None
    assert erlaubte_tage(MONTAG, SAMSTAG, include_saturdays=True) == tage(2, 3, 4, 5, 6, 7)


def test_include_sonntag_hebt_den_skip_auf():
    assert hindernis(SONNTAG, include_sundays=True) is None
    assert SONNTAG in erlaubte_tage(MONTAG, SONNTAG, include_sundays=True)


def test_include_feiertag_hebt_den_skip_auf():
    assert hindernis(
        FEIERTAG, feiertage={FEIERTAG: "Fastnacht"}, include_holidays=True
    ) is None


def test_arbeitszeitmodell_mit_samstag_erlaubt_samstag():
    assert hindernis(SAMSTAG, arbeitstage=("mo", "di", "mi", "do", "fr", "sa")) is None
    assert hindernis(MONTAG, arbeitstage=("di", "mi", "do", "fr")) == HINDERNIS_ARBEITSTAG


def test_erlaubte_tage_lassen_feiertag_aus():
    tage_im_fenster = erlaubte_tage(MONTAG, date(2026, 3, 4), feiertage={FEIERTAG: "F"})
    assert tage_im_fenster == tage(2, 4)


def test_mehrtagesspanne_ueberspringt_wochenende():
    # Friday 07:00 to Monday 16:00: weekend skipped, blocks stay 07:00-16:00
    segmente = tages_segmente(
        lokal(date(2026, 3, 6), 7), lokal(date(2026, 3, 9), 16), tage(6, 9)
    )
    assert [(s.von.date(), s.von.hour, s.bis.date(), s.bis.hour) for s in segmente] == [
        (date(2026, 3, 6), 7, date(2026, 3, 6), 16),
        (date(2026, 3, 9), 7, date(2026, 3, 9), 16),
    ]


def test_mehrtagesspanne_mit_feiertag_bleibt_zwei_bloecke():
    segmente = tages_segmente(
        lokal(MONTAG, 7), lokal(date(2026, 3, 4), 16), tage(2, 4)
    )
    assert [s.von.date() for s in segmente] == tage(2, 4)


def test_mehrtagesspanne_ohne_skip_bleibt_ein_block():
    start, ende = lokal(MONTAG, 7), lokal(date(2026, 3, 4), 16)
    segmente = tages_segmente(start, ende, tage(2, 3, 4))
    assert segmente == [type(segmente[0])(start, ende)]


def test_nachtschicht_rollt_in_den_naechsten_tag():
    segmente = tages_segmente(
        lokal(MONTAG, 22), lokal(date(2026, 3, 2), 6, 0) + timedelta(days=1), tage(2)
    )
    assert segmente[0].bis.date() == date(2026, 3, 3)


def test_ueberlappende_segmente_werden_auf_den_antrag_geklippt():
    segmente = tages_segmente(
        lokal(MONTAG, 7), lokal(MONTAG, 9), tage(2)
    )
    assert segmente[0].von.hour == 7 and segmente[0].bis.hour == 9


def test_arbzg_hinweise_bei_sonntag_und_feiertag():
    hinweise = arbzg_hinweise(include_sundays=True, include_holidays=True)
    assert ARBZG_ERSATZRUHETAG in hinweise
    assert ESTG_ZUSCHLAG in hinweise


def test_arbzg_hinweis_bei_verschobenem_feiertag():
    assert ARBZG_VERSCHOBEN in arbzg_hinweise(
        include_sundays=False, include_holidays=False, verschoben=True
    )


def test_ohne_ausnahmen_keine_hinweise():
    assert arbzg_hinweise(include_sundays=False, include_holidays=False) == []


class _FakeStammdaten:
    """Tenant calendar and holidays without a database."""

    def __init__(self, feiertage=None, arbeitstage=None):
        self._feiertage = feiertage or {}
        self._arbeitstage = arbeitstage

    async def get_kalender(self, *, tenant_id):
        if self._arbeitstage is None:
            return None
        return type("Kalender", (), {"arbeitstage_liste": self._arbeitstage})()

    async def feiertage(self, *, tenant_id, von, bis):
        return {tag: name for tag, name in self._feiertage.items() if von <= tag <= bis}


def _service(feiertage=None, arbeitstage=None):
    from app.services.planung_arbeitstage_service import PlanungArbeitstageService

    service = PlanungArbeitstageService.__new__(PlanungArbeitstageService)
    service.stammdaten = _FakeStammdaten(feiertage, arbeitstage)
    return service


@pytest.mark.asyncio
async def test_service_teilt_spanne_ueber_das_wochenende():
    service = _service()
    segmente = await service.segmente(
        "tenant",
        start=lokal(date(2026, 3, 6), 7),
        ende=lokal(date(2026, 3, 9), 16),
        include_saturdays=False,
        include_sundays=False,
        include_holidays=False,
    )
    assert [s.von.date() for s in segmente] == [date(2026, 3, 6), date(2026, 3, 9)]


@pytest.mark.asyncio
async def test_service_mit_ausnahmen_bleibt_durchgehend():
    service = _service()
    segmente = await service.segmente(
        "tenant",
        start=lokal(date(2026, 3, 6), 7),
        ende=lokal(date(2026, 3, 9), 16),
        include_saturdays=True,
        include_sundays=True,
        include_holidays=False,
    )
    assert len(segmente) == 1


@pytest.mark.asyncio
async def test_service_nutzt_kalender_arbeitstage():
    service = _service(arbeitstage=["mo", "di", "mi", "do", "fr", "sa"])
    segmente = await service.segmente(
        "tenant",
        start=lokal(date(2026, 3, 6), 7),
        ende=lokal(date(2026, 3, 7), 16),
        include_saturdays=False,
        include_sundays=False,
        include_holidays=False,
    )
    assert len(segmente) == 1


@pytest.mark.asyncio
async def test_service_lehnt_zeitraum_mit_wochenende_ab():
    from app.services.planung_fehler import Ungueltig

    service = _service()
    with pytest.raises(Ungueltig):
        await service.pruefe_zeitraum(
            "tenant",
            start=lokal(date(2026, 3, 6), 7),
            ende=lokal(date(2026, 3, 9), 16),
            include_saturdays=False,
            include_sundays=False,
            include_holidays=False,
        )
