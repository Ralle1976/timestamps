"""Unit-Tests fuer die Anomalie-Regeln der Audit-Forensik (ohne Datenbank)."""
from datetime import date, datetime, timedelta, timezone
from uuid import uuid4

from app.services.forensik_regeln import (
    Ereignis,
    ist_nachtstempel,
    pruefe_einzeln,
    pruefe_haeufung,
    schwellen_fuer_antwort,
)
from app.utils.schichtpaarung import LOKALE_ZEITZONE

MITARBEITER, ADMIN, PERSON = uuid4(), uuid4(), uuid4()


def _lokal(stunde, minute=0):
    return datetime(2026, 3, 12, stunde, minute, tzinfo=LOKALE_ZEITZONE)


def _ereignis(typ="stempel", **kwargs):
    felder = dict(
        id=f"{typ}:{uuid4()}",
        typ=typ,
        zeitpunkt=_lokal(9),
        titel=typ,
        mitarbeiter_id=MITARBEITER,
    )
    felder.update(kwargs)
    return Ereignis(**felder)


def _codes(ereignis):
    return [fund.code for fund in ereignis.anomalien]


def test_nachtstempel_grenzen():
    assert ist_nachtstempel(_lokal(22, 59)) is False
    assert ist_nachtstempel(_lokal(23, 0)) is True
    assert ist_nachtstempel(_lokal(3, 59)) is True
    assert ist_nachtstempel(_lokal(4, 0)) is False


def test_stempel_nach_festschreibung_ist_hoch():
    sperren = {(MITARBEITER, 2026, 3): datetime(2026, 4, 5, 8, 0, tzinfo=timezone.utc)}
    ereignis = _ereignis(
        zeitpunkt=datetime(2026, 4, 10, 8, 0, tzinfo=timezone.utc),
        wirksam_ab=date(2026, 3, 15),
    )

    pruefe_einzeln(ereignis, sperren, 300)

    assert _codes(ereignis) == ["NACH_FESTSCHREIBUNG"]
    assert ereignis.anomalien[0].grad == "hoch"
    assert "15.03.2026" in ereignis.anomalien[0].text
    assert "05.04.2026" in ereignis.anomalien[0].text


def test_vor_festschreibung_anderer_monat_und_abschluss_bleiben_stumm():
    sperren = {(MITARBEITER, 2026, 3): datetime(2026, 4, 5, 8, 0, tzinfo=timezone.utc)}
    vorher = _ereignis(
        zeitpunkt=datetime(2026, 4, 1, tzinfo=timezone.utc), wirksam_ab=date(2026, 3, 15)
    )
    anderer_monat = _ereignis(
        zeitpunkt=datetime(2026, 4, 10, tzinfo=timezone.utc), wirksam_ab=date(2026, 2, 15)
    )
    abschluss = _ereignis(
        "abschluss",
        zeitpunkt=datetime(2026, 4, 10, tzinfo=timezone.utc),
        wirksam_ab=date(2026, 3, 1),
    )

    for ereignis in (vorher, anderer_monat, abschluss):
        pruefe_einzeln(ereignis, sperren, 300)

    assert vorher.anomalien == []
    assert anderer_monat.anomalien == []
    assert abschluss.anomalien == []


def test_satz_weit_rueckwirkend():
    erfassung = datetime(2026, 5, 1, 12, 0, tzinfo=LOKALE_ZEITZONE)
    weit = _ereignis("satz", zeitpunkt=erfassung, wirksam_ab=date(2026, 3, 22))
    knapp = _ereignis("satz", zeitpunkt=erfassung, wirksam_ab=date(2026, 3, 31))
    stempel = _ereignis("stempel", zeitpunkt=erfassung, wirksam_ab=date(2026, 1, 1))

    for ereignis in (weit, knapp, stempel):
        pruefe_einzeln(ereignis, {}, 300)

    assert _codes(weit) == ["RUECKWIRKEND"]
    assert weit.anomalien[0].grad == "mittel"
    assert "40 Tage" in weit.anomalien[0].text
    assert knapp.anomalien == []
    assert stempel.anomalien == []


def test_nachgetragener_stempel_zaehlt_tage():
    stempelzeit = _lokal(8)
    vier_tage = _ereignis(
        zeitpunkt=stempelzeit + timedelta(hours=100), herkunft="manuell", stempelzeit=stempelzeit
    )
    genau_72_stunden = _ereignis(
        zeitpunkt=stempelzeit + timedelta(hours=72), herkunft="manuell", stempelzeit=stempelzeit
    )
    gestempelt = _ereignis(
        zeitpunkt=stempelzeit + timedelta(hours=100), herkunft="stempel", stempelzeit=stempelzeit
    )

    for ereignis in (vier_tage, genau_72_stunden, gestempelt):
        pruefe_einzeln(ereignis, {}, 300)

    assert _codes(vier_tage) == ["SPAET_ERFASST"]
    assert "4 Tage" in vier_tage.anomalien[0].text
    assert genau_72_stunden.anomalien == []
    assert gestempelt.anomalien == []


def test_drift_spitze_nennt_mandantenschwelle():
    plus = _ereignis(drift_sec=300)
    klein = _ereignis(drift_sec=-299)
    aufgebraucht = _ereignis(drift_sec=200)

    pruefe_einzeln(plus, {}, 300)
    pruefe_einzeln(klein, {}, 300)
    pruefe_einzeln(aufgebraucht, {}, 120)

    assert _codes(plus) == ["DRIFT_SPITZE"]
    assert "+300 Sekunden" in plus.anomalien[0].text
    assert "300 s" in plus.anomalien[0].text
    assert klein.anomalien == []
    assert _codes(aufgebraucht) == ["DRIFT_SPITZE"]
    assert "120 s" in aufgebraucht.anomalien[0].text


def test_eigenentscheid_ist_hoch():
    eigen = _ereignis("entscheidung", akteur_id=MITARBEITER)
    fremd = _ereignis("entscheidung", akteur_id=ADMIN)

    pruefe_einzeln(eigen, {}, 300)
    pruefe_einzeln(fremd, {}, 300)

    assert eigen.anomalien[0].grad == "hoch"
    assert _codes(eigen) == ["EIGENENTSCHEID"]
    assert fremd.anomalien == []


def test_hoch_steht_vor_mittel_vor_niedrig():
    nacht = _lokal(23, 30)
    sperren = {(MITARBEITER, 2026, 3): nacht - timedelta(days=2)}
    ereignis = _ereignis(
        zeitpunkt=nacht + timedelta(minutes=5),
        wirksam_ab=date(2026, 3, 12),
        herkunft="stempel",
        stempelzeit=nacht,
        drift_sec=900,
    )

    pruefe_einzeln(ereignis, sperren, 300)

    assert _codes(ereignis) == ["NACH_FESTSCHREIBUNG", "DRIFT_SPITZE", "NACHTSTEMPEL"]
    assert "23:30 Uhr" in ereignis.anomalien[2].text


def test_storno_serie_zaehlt_den_ganzen_block():
    basis = datetime(2026, 3, 12, 10, 0, tzinfo=timezone.utc)
    serie = [
        _ereignis("storno", zeitpunkt=basis + timedelta(minutes=m), akteur_id=ADMIN)
        for m in (50, 0, 20)
    ]

    pruefe_haeufung(serie)

    assert [_codes(e) for e in serie] == [["HAEUFUNG_STORNO"]] * 3
    # der Text nennt die Spanne des Blocks, nicht das Suchfenster
    assert {e.anomalien[0].text for e in serie} == {"3 Stornos desselben Akteurs innerhalb von 50 Minuten."}


def test_storno_kette_und_getrennte_serien():
    basis = datetime(2026, 3, 12, 10, 0, tzinfo=timezone.utc)

    def serie(start, minuten):
        return [
            _ereignis("storno", zeitpunkt=basis + timedelta(minutes=start + m), akteur_id=ADMIN)
            for m in minuten
        ]

    # jedes Fenster von 60 Minuten deckt drei Stornos, die Kette ist aber 90 Minuten lang
    kette = serie(0, (0, 30, 60, 90))
    # zwei Serien 150 Minuten auseinander sind zwei Bloecke, nicht einer mit sechs
    erste, zweite = serie(400, (0, 20, 50)), serie(600, (0, 20, 50))

    pruefe_haeufung(kette + erste + zweite)

    assert [_codes(e) for e in kette + erste + zweite] == [["HAEUFUNG_STORNO"]] * 10
    assert {e.anomalien[0].text for e in kette} == {"4 Stornos desselben Akteurs innerhalb von 90 Minuten."}
    assert {e.anomalien[0].text for e in erste + zweite} == {"3 Stornos desselben Akteurs innerhalb von 50 Minuten."}


def test_gleichzeitige_stornos_nennen_keine_spanne():
    basis = datetime(2026, 3, 12, 10, 0, tzinfo=timezone.utc)
    gleichzeitig = [_ereignis("storno", zeitpunkt=basis, akteur_id=ADMIN) for _ in range(3)]

    pruefe_haeufung(gleichzeitig)

    assert {e.anomalien[0].text for e in gleichzeitig} == {"3 Stornos desselben Akteurs zur gleichen Zeit."}


def test_storno_ausserhalb_des_fensters_und_fremder_akteur_bleiben_unmarkiert():
    basis = datetime(2026, 3, 12, 10, 0, tzinfo=timezone.utc)
    erste_serie = [
        _ereignis("storno", zeitpunkt=basis + timedelta(minutes=m), akteur_id=ADMIN)
        for m in (0, 20, 50)
    ]
    viel_spaeter = _ereignis(
        "storno", zeitpunkt=basis + timedelta(minutes=180), akteur_id=ADMIN
    )
    anderer = [
        _ereignis("storno", zeitpunkt=basis + timedelta(minutes=m), akteur_id=PERSON)
        for m in (0, 20)
    ]

    pruefe_haeufung(erste_serie + [viel_spaeter] + anderer)

    assert viel_spaeter.anomalien == []
    assert all(e.anomalien == [] for e in anderer)


def test_korrektur_haeufung_je_person_und_monat():
    maerz = [
        _ereignis("korrektur", zeitpunkt=datetime(2026, 3, tag, 9, tzinfo=timezone.utc))
        for tag in range(1, 6)
    ]
    april = [
        _ereignis("korrektur", zeitpunkt=datetime(2026, 4, tag, 9, tzinfo=timezone.utc))
        for tag in range(1, 5)
    ]

    pruefe_haeufung(maerz + april)

    assert [_codes(e) for e in maerz] == [["HAEUFUNG_KORREKTUREN"]] * 5
    assert "5 Korrekturantraege" in maerz[0].anomalien[0].text
    assert "März 2026" in maerz[0].anomalien[0].text
    assert all(e.anomalien == [] for e in april)


def test_schwellen_nennen_die_driftschwelle_des_mandanten():
    schwellen = schwellen_fuer_antwort(120)

    assert schwellen["drift_sec"] == 120
    assert schwellen["drift_standard_sec"] == 300
