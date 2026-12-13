"""Hint rules (MS 13): pure evaluation of the five rules, role visibility,
quittungen and the counters - no database."""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

from app.schemas.hinweise import STANDARD_REGELN
from app.services import hinweis_regeln as regeln
from app.services.hinweis_regeln import (
    Auftragsbudget,
    HinweisDaten,
    Kontosaldo,
    zertifikat_status,
)

TENANT = uuid4()
USER = uuid4()
AUFTRAG = uuid4()
JETZT = datetime(2026, 12, 8, 12, 0, tzinfo=timezone.utc)
NAMEN = {USER: "Erika Muster"}


def eintrag(typ, zeitpunkt, ident=None):
    return SimpleNamespace(
        id=ident or uuid4(), typ=typ, user_id=USER, timestamp=zeitpunkt
    )


def daten(**abweichungen):
    basis = dict(stempel=[], antraege=[], korrektur_antraege=[], zertifikate=[],
                 auftragsbudgets=[], kontosalden=[], namen=NAMEN)
    basis.update(abweichungen)
    return HinweisDaten(**basis)


def bewerte(d):
    return regeln.bewerte_hinweise(d, regeln=STANDARD_REGELN, jetzt=JETZT)


def test_zertifikat_status():
    heute = date(2026, 12, 8)
    assert zertifikat_status(None, heute=heute, warnung_tage=30) == ("gueltig", None)
    assert zertifikat_status(date(2027, 1, 20), heute=heute, warnung_tage=30)[0] == "gueltig"
    assert zertifikat_status(date(2027, 1, 7), heute=heute, warnung_tage=30) == ("laeuft_ab", 30)
    assert zertifikat_status(date(2026, 12, 7), heute=heute, warnung_tage=30) == ("abgelaufen", -1)


def test_vergessene_ausstempelung_ist_warnung_und_wird_kritisch():
    warnung = bewerte(daten(stempel=[eintrag("kommen", JETZT - timedelta(hours=13))]))
    assert warnung[0].regel == "vergessene_ausstempelung"
    assert warnung[0].schwere == "warnung"
    kritisch = bewerte(daten(stempel=[eintrag("kommen", JETZT - timedelta(hours=25))]))
    assert kritisch[0].schwere == "kritisch"


def test_junge_stempel_erzeugen_keinen_hinweis():
    assert bewerte(daten(stempel=[eintrag("kommen", JETZT - timedelta(hours=3))])) == []


def test_offener_antrag_wird_nach_48h_gemeldet_und_nach_96h_kritisch():
    alt = JETZT - timedelta(hours=50)
    antrag = SimpleNamespace(id=uuid4(), user_id=USER, typ="urlaub", status="offen", created_at=alt)
    warnung = bewerte(daten(antraege=[antrag]))
    assert warnung[0].schwere == "warnung"
    assert "Urlaubsantrag" in warnung[0].text
    alt = JETZT - timedelta(hours=100)
    antrag.created_at = alt
    assert bewerte(daten(antraege=[antrag]))[0].schwere == "kritisch"


def test_auftragsbudget_schwellen():
    budget = Auftragsbudget(
        auftrag_id=AUFTRAG, nummer="A-1", name="Neubau",
        budget_stunden=Decimal("100"), ist_stunden=Decimal("80"),
    )
    hinweis = bewerte(daten(auftragsbudgets=[budget]))[0]
    assert hinweis.schwere == "warnung"
    assert hinweis.entitaet_typ == "auftrag"
    budget = Auftragsbudget(
        auftrag_id=AUFTRAG, nummer="A-1", name="Neubau",
        budget_stunden=Decimal("100"), ist_stunden=Decimal("101"),
    )
    assert bewerte(daten(auftragsbudgets=[budget]))[0].schwere == "kritisch"


def test_ampelkonto_gelb_und_rot():
    gelb = Kontosaldo(user_id=USER, saldo=Decimal("25"))
    assert bewerte(daten(kontosalden=[gelb]))[0].schwere == "warnung"
    rot = Kontosaldo(user_id=USER, saldo=Decimal("-41"))
    assert bewerte(daten(kontosalden=[rot]))[0].schwere == "kritisch"


def test_zertifikat_hinweis_nennt_ablauf():
    zertifikat = SimpleNamespace(
        id=uuid4(), mitarbeiter_id=USER, typ="tuev", bezeichnung="Kran TÜV",
        gueltig_bis=date(2026, 12, 1),
    )
    hinweis = bewerte(daten(zertifikate=[zertifikat]))[0]
    assert hinweis.schwere == "kritisch"
    assert "Kran TÜV" in hinweis.text
    assert "abgelaufen" in hinweis.titel


def test_rolle_sieht_nur_eigenes_und_keine_budgets():
    fremd = uuid4()
    hinweise = bewerte(daten(
        stempel=[eintrag("kommen", JETZT - timedelta(hours=13), ident=uuid4())],
        auftragsbudgets=[Auftragsbudget(
            auftrag_id=AUFTRAG, nummer="A-1", name="Neubau",
            budget_stunden=Decimal("10"), ist_stunden=Decimal("9"),
        )],
    ))
    mitarbeiter_sicht = regeln.filtere_nach_rolle(hinweise, user_id=fremd, ist_backoffice=False)
    assert mitarbeiter_sicht == []
    assert len(regeln.filtere_nach_rolle(hinweise, user_id=fremd, ist_backoffice=True)) == 2


def test_quittierte_verschwinden_und_zaehler():
    hinweise = bewerte(daten(stempel=[eintrag("kommen", JETZT - timedelta(hours=25))]))
    schluessel = hinweise[0].schluessel
    assert regeln.ohne_quittierte(hinweise, {schluessel}) == []
    assert regeln.zaehle_hinweise(hinweise) == {"warnung": 0, "kritisch": 1}


def test_schluessel_enthaelt_regel_schwere_und_id():
    hinweise = bewerte(daten(stempel=[eintrag("kommen", JETZT - timedelta(hours=13))]))
    assert hinweise[0].schluessel.startswith("vergessene_ausstempelung:warnung:")
    assert regeln.quittierung_gueltig_bis(JETZT) == JETZT + timedelta(days=7)


def test_kritische_kommen_zuerst():
    hinweise = bewerte(daten(
        stempel=[
            eintrag("kommen", JETZT - timedelta(hours=26)),
            eintrag("pause_start", JETZT - timedelta(hours=13)),
        ],
    ))
    assert hinweise[0].schwere == "kritisch"
    assert hinweise[0].text.endswith("Stunden).") or "bis jetzt nicht gegangen" in hinweise[0].text
    assert hinweise[1].schwere == "warnung"
