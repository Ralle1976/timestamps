"""Analytics-Aggregation: Soll/Ist/Saldo, Zuschlaege, ArbZG-Ampel, Serien.

Alle Tests laufen rein in Python (keine DB, keine Uhr). Die Eingabezeilen
sind SimpleNamespace-Objekte mit den Feldern des arbeitstag-Aggregats.
"""
from datetime import date, datetime
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest

from app.services import analytics_auswertung as aa

BERLIN = ZoneInfo("Europe/Berlin")


def _dt(year, month, day, hour, minute=0):
    return datetime(year, month, day, hour, minute, tzinfo=BERLIN)


def zeile(
    tag: date,
    *,
    start: datetime | None = None,
    ende: datetime | None = None,
    weitere: tuple = (),
    pausen: tuple = (),
    soll: str = "8.00",
    saldierung: str = "arbeit",
):
    """arbeitstag-Zeile; Dauern werden aus den Schichtfenstern abgeleitet."""
    schichten = [(start, ende)] if start and ende else list(weitere)
    brutto = sum(int((e - s).total_seconds()) for s, e in schichten)
    pausen_sek = sum(int((e - s).total_seconds()) for s, e in pausen)
    netto = max(brutto - pausen_sek, 0)
    return SimpleNamespace(
        tag=tag,
        schicht_start=start,
        schicht_ende=ende,
        weitere_schichten=[
            {"start": s.isoformat(), "ende": e.isoformat()} for s, e in weitere
        ],
        pausen=[
            {"start": s.isoformat(), "ende": e.isoformat()} for s, e in pausen
        ],
        brutto_sek=brutto,
        pausen_sek=pausen_sek,
        netto_sek=netto,
        netto_gerundet_sek=netto,
        soll_stunden=Decimal(soll),
        saldierung_typ=saldierung,
    )


def mitarbeiter(**overrides):
    basis = dict(
        id=uuid4(),
        name="Max Mustermann",
        vorname=None,
        nachname=None,
        personalnummer="0042",
        kolonne_id=None,
    )
    basis.update(overrides)
    return SimpleNamespace(**basis)


def test_tag_kennzahlen_normaler_arbeitstag():
    z = zeile(
        date(2026, 11, 23),
        start=_dt(2026, 11, 23, 8),
        ende=_dt(2026, 11, 23, 17),
        pausen=[(_dt(2026, 11, 23, 12), _dt(2026, 11, 23, 13))],
    )

    k = aa.tag_kennzahlen(z, set())

    assert k.soll_stunden == Decimal("8.00")
    assert k.ist_stunden == Decimal("8.00")
    assert k.pausen_verstoss is False
    assert k.tages_verstoss is False
    assert k.warnungen == ()


def test_urlaub_und_krank_zaehlen_als_erfuellte_sollzeit():
    urlaub = zeile(date(2026, 11, 24), saldierung="urlaub")
    krank = zeile(date(2026, 11, 25), saldierung="krank")

    ku = aa.tag_kennzahlen(urlaub, set())
    kk = aa.tag_kennzahlen(krank, set())

    assert ku.ist_stunden == Decimal("8.00")
    assert ku.urlaub_stunden == Decimal("8.00")
    assert kk.ist_stunden == Decimal("8.00")
    assert kk.krank_stunden == Decimal("8.00")


def test_pausenverstoss_ueber_sechs_stunden():
    z = zeile(
        date(2026, 11, 23),
        start=_dt(2026, 11, 23, 8),
        ende=_dt(2026, 11, 23, 14, 30),
        pausen=[(_dt(2026, 11, 23, 10), _dt(2026, 11, 23, 10, 15))],
    )

    k = aa.tag_kennzahlen(z, set())

    assert k.pausen_verstoss is True
    assert "§4" in k.warnungen[0]


def test_45_minuten_pflicht_ueber_neun_stunden():
    z = zeile(
        date(2026, 11, 23),
        start=_dt(2026, 11, 23, 8),
        ende=_dt(2026, 11, 23, 19),
        pausen=[(_dt(2026, 11, 23, 12), _dt(2026, 11, 23, 12, 40))],
    )

    k = aa.tag_kennzahlen(z, set())

    assert k.pausen_verstoss is True
    assert "45 Min" in k.warnungen[0]


def test_tageshoechstzeit_ueber_zehn_stunden():
    z = zeile(
        date(2026, 11, 23),
        start=_dt(2026, 11, 23, 8),
        ende=_dt(2026, 11, 23, 19, 30),
        pausen=[(_dt(2026, 11, 23, 12), _dt(2026, 11, 23, 13))],
    )

    k = aa.tag_kennzahlen(z, set())

    assert k.tages_verstoss is True
    assert "§3" in k.warnungen[0]
    # 11,5h brutto mit 1h Pause erfuellt die 45-Minuten-Pflicht
    assert k.pausen_verstoss is False


def test_nacht_sonntag_und_feiertagsstunden():
    nachtschicht = zeile(
        date(2026, 11, 29),
        start=_dt(2026, 11, 29, 22),
        ende=_dt(2026, 11, 30, 2),
    )
    feiertag = zeile(
        date(2026, 12, 25),
        start=_dt(2026, 12, 25, 8),
        ende=_dt(2026, 12, 25, 12),
    )

    k_nacht = aa.tag_kennzahlen(nachtschicht, set())
    k_feiertag = aa.tag_kennzahlen(feiertag, {date(2026, 12, 25)})

    assert k_nacht.sonntag_stunden == Decimal("2.00")
    assert k_nacht.nacht_stunden == Decimal("3.00")
    assert k_feiertag.feiertag_stunden == Decimal("4.00")


def test_ruhezeit_verstoss_unter_elf_stunden():
    tag1 = zeile(
        date(2026, 11, 25),
        start=_dt(2026, 11, 25, 20),
        ende=_dt(2026, 11, 25, 22),
    )
    tag2 = zeile(
        date(2026, 11, 26),
        start=_dt(2026, 11, 26, 5),
        ende=_dt(2026, 11, 26, 13),
        pausen=[(_dt(2026, 11, 26, 9), _dt(2026, 11, 26, 9, 30))],
    )

    auswertung = aa.werte_mitarbeiter_aus(
        zeilen=[tag1, tag2], mitarbeiter=mitarbeiter(), feiertage=set()
    )

    assert auswertung.kennzahlen.ruhezeit_verstoesse == 1
    assert auswertung.kennzahlen.pausen_verstoesse == 0
    assert auswertung.kennzahlen.compliance_status == "rot"
    assert any("§5" in w for w in auswertung.kennzahlen.warnungen)


def test_elf_stunden_ruhezeit_sind_kein_verstoss():
    tag1 = zeile(
        date(2026, 11, 25),
        start=_dt(2026, 11, 25, 8),
        ende=_dt(2026, 11, 25, 18),
        pausen=[(_dt(2026, 11, 25, 12), _dt(2026, 11, 25, 12, 45))],
    )
    tag2 = zeile(
        date(2026, 11, 26),
        start=_dt(2026, 11, 26, 6),
        ende=_dt(2026, 11, 26, 14),
        pausen=[(_dt(2026, 11, 26, 10), _dt(2026, 11, 26, 10, 30))],
    )

    auswertung = aa.werte_mitarbeiter_aus(
        zeilen=[tag1, tag2], mitarbeiter=mitarbeiter(), feiertage=set()
    )

    assert auswertung.kennzahlen.ruhezeit_verstoesse == 0
    assert auswertung.kennzahlen.compliance_status == "gruen"


def test_aggregation_summiert_und_addiert_vortrag():
    tag1 = zeile(
        date(2026, 11, 23),
        start=_dt(2026, 11, 23, 8),
        ende=_dt(2026, 11, 23, 17),
        pausen=[(_dt(2026, 11, 23, 12), _dt(2026, 11, 23, 13))],
        soll="8.00",
    )
    tag2 = zeile(
        date(2026, 11, 24),
        start=_dt(2026, 11, 24, 8),
        ende=_dt(2026, 11, 24, 16),
        soll="8.00",
    )

    auswertung = aa.werte_mitarbeiter_aus(
        zeilen=[tag1, tag2],
        mitarbeiter=mitarbeiter(),
        feiertage=set(),
        vortrag_stunden=Decimal("10.00"),
    )
    k = auswertung.kennzahlen

    assert k.soll_stunden == Decimal("16.00")
    assert k.ist_stunden == Decimal("16.00")
    assert k.saldo_stunden == Decimal("0.00")
    assert k.kumulativ_saldo_stunden == Decimal("10.00")
    assert k.tage == 2


def test_ampel_gelb_bei_sonntagsarbeit():
    z = zeile(
        date(2026, 11, 29),
        start=_dt(2026, 11, 29, 8),
        ende=_dt(2026, 11, 29, 16, 30),
        pausen=[(_dt(2026, 11, 29, 12), _dt(2026, 11, 29, 12, 30))],
    )

    k = aa.werte_mitarbeiter_aus(
        zeilen=[z], mitarbeiter=mitarbeiter(), feiertage=set()
    ).kennzahlen

    assert k.compliance_status == "gelb"
    assert any("§9" in w for w in k.warnungen)


def test_ampel_gruen_und_keine_daten():
    gruen = zeile(
        date(2026, 11, 23),
        start=_dt(2026, 11, 23, 8),
        ende=_dt(2026, 11, 23, 16, 30),
        pausen=[(_dt(2026, 11, 23, 12), _dt(2026, 11, 23, 12, 30))],
    )
    k_gruen = aa.werte_mitarbeiter_aus(
        zeilen=[gruen], mitarbeiter=mitarbeiter(), feiertage=set()
    ).kennzahlen
    k_leer = aa.werte_mitarbeiter_aus(
        zeilen=[], mitarbeiter=mitarbeiter(), feiertage=set()
    ).kennzahlen

    assert k_gruen.compliance_status == "gruen"
    assert k_leer.compliance_status == "keine_daten"


def test_zeitraum_fuer_woche_und_monat():
    assert aa.zeitraum_fuer("woche", date(2026, 11, 26)) == (
        date(2026, 11, 23), date(2026, 11, 29), "KW 48 2026",
    )
    assert aa.zeitraum_fuer("monat", date(2026, 11, 26)) == (
        date(2026, 11, 1), date(2026, 11, 30), "11/2026",
    )
    with pytest.raises(ValueError):
        aa.zeitraum_fuer("quartal", date(2026, 11, 26))


def test_serien_buckets_woche_und_monat():
    tage = aa.serien_buckets("woche", date(2026, 11, 23), date(2026, 11, 29))
    assert len(tage) == 7
    assert tage[0][0] == "2026-11-23"

    # November 2026 beginnt an einem Sonntag: KW 44 ist ein Ein-Tages-Bucket
    wochen = aa.serien_buckets("monat", date(2026, 11, 1), date(2026, 11, 30))
    assert len(wochen) == 6
    assert wochen[0] == ("KW 44", date(2026, 11, 1), date(2026, 11, 1))
    assert wochen[-1] == ("KW 49", date(2026, 11, 30), date(2026, 11, 30))
    assert aa.serien_buckets("monat", date(2026, 11, 2), date(2026, 11, 1)) == []


def test_serie_summiert_tage_in_buckets():
    montag = aa.tag_kennzahlen(
        zeile(
            date(2026, 11, 23),
            start=_dt(2026, 11, 23, 8),
            ende=_dt(2026, 11, 23, 16),
        ),
        set(),
    )
    dienstag = aa.tag_kennzahlen(
        zeile(
            date(2026, 11, 24),
            start=_dt(2026, 11, 24, 8),
            ende=_dt(2026, 11, 24, 12),
        ),
        set(),
    )

    serie = aa.serie_aus_tagen(
        [montag, dienstag],
        aa.serien_buckets("monat", date(2026, 11, 1), date(2026, 11, 30)),
    )

    kw48 = next(p for p in serie if p.label == "KW 48")
    assert kw48.ist_stunden == Decimal("12.00")  # 8h + 4h
    assert kw48.soll_stunden == Decimal("16.00")
    assert kw48.saldo_stunden == Decimal("-4.00")


def test_summen_ampel_ist_die_schlechteste():
    rot = SimpleNamespace(
        soll_stunden=Decimal("8"), ist_stunden=Decimal("8"), saldo_stunden=Decimal("0"),
        kumulativ_saldo_stunden=Decimal("0"), urlaub_stunden=Decimal("0"),
        krank_stunden=Decimal("0"), nacht_stunden=Decimal("0"),
        sonntag_stunden=Decimal("0"), feiertag_stunden=Decimal("0"),
        pausen_verstoesse=1, tages_verstoesse=0, ruhezeit_verstoesse=0,
        tage=1, compliance_status="rot",
    )
    gruen = SimpleNamespace(**{**rot.__dict__, "pausen_verstoesse": 0, "compliance_status": "gruen"})

    summe = aa.summen([gruen, rot])

    assert summe.compliance_status == "rot"
    assert summe.mitarbeiter == 2
    assert summe.pausen_verstoesse == 1


def test_anzeige_name_bevorzugt_vor_nachname():
    assert aa.anzeige_name(mitarbeiter(name="Fallback", vorname="Erika", nachname="Muster")) == "Erika Muster"
    assert aa.anzeige_name(mitarbeiter(name="Fallback")) == "Fallback"


# =============================================================================
# JArbSchG / MuSchG (Schutzstatus)
# =============================================================================


def _arbeitstag_gruen():
    return zeile(
        date(2026, 11, 23),
        start=_dt(2026, 11, 23, 8),
        ende=_dt(2026, 11, 23, 16, 30),
        pausen=[(_dt(2026, 11, 23, 12), _dt(2026, 11, 23, 12, 30))],
    )


def test_minderjaehrig_hebt_die_ampel_auf_gelb():
    k = aa.werte_mitarbeiter_aus(
        zeilen=[_arbeitstag_gruen()],
        mitarbeiter=mitarbeiter(),
        feiertage=set(),
        schutz=aa.SchutzStatus(minderjaehrig=True),
    ).kennzahlen

    assert k.compliance_status == "gelb"
    assert k.schutz_warnungen and "JArbSchG" in k.schutz_warnungen[0]


def test_kritischer_jarbschg_verstoss_ist_rot():
    k = aa.werte_mitarbeiter_aus(
        zeilen=[_arbeitstag_gruen()],
        mitarbeiter=mitarbeiter(),
        feiertage=set(),
        schutz=aa.SchutzStatus(jarbschg_verstoesse=1, jarbschg_kritisch=1),
    ).kennzahlen

    assert k.compliance_status == "rot"
    assert k.jarbschg_verstoesse == 1


def test_beschaeftigungsverbot_mit_arbeit_ist_rot():
    k = aa.werte_mitarbeiter_aus(
        zeilen=[_arbeitstag_gruen()],
        mitarbeiter=mitarbeiter(),
        feiertage=set(),
        schutz=aa.SchutzStatus(beschaeftigungsverbot=True),
    ).kennzahlen

    assert k.compliance_status == "rot"
    assert any("Beschäftigungsverbot" in w for w in k.schutz_warnungen)


def test_mutterschutz_aktiv_macht_die_ampel_gelb():
    k = aa.werte_mitarbeiter_aus(
        zeilen=[],
        mitarbeiter=mitarbeiter(),
        feiertage=set(),
        schutz=aa.SchutzStatus(mutterschutz_aktiv=True),
    ).kennzahlen

    assert k.mutterschutz_aktiv is True
    assert k.compliance_status == "gelb"
    assert any("MuSchG" in w for w in k.schutz_warnungen)


def test_alter_am_stichtag_zaehlt_vollendete_jahre():
    from app.services.schutz_status_service import alter_am

    assert alter_am(date(2008, 11, 27), date(2026, 11, 26)) == 17
    assert alter_am(date(2008, 11, 26), date(2026, 11, 26)) == 18
