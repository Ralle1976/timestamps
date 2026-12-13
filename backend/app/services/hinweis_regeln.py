"""
TimeStamps Backend - Hinweisregeln (MS 13)

Pure evaluation of the five hint rules: no database, no I/O. The service
loads the rows of a tenant once (HinweisRepo), this module decides whether
there is a hint and with which severity, and builds the stable key and the
German texts. The thresholds are the rules of the tenant (table and checks:
app.schemas.hinweise), so every rule is table-testable.

Key: "{regel}:{schwere}:{entitaet_id}". A hint that rises from warnung to
kritisch gets a new key - and with it a new visibility after a quittung.
"""
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any, Iterable, Mapping, Optional, Sequence
from uuid import UUID

from app.utils.schichtpaarung import (
    LOKALE_ZEITZONE,
    aware,
    lokales_datum,
    paare_pausen,
    paare_schichten,
)

WARNUNG = "warnung"
KRITISCH = "kritisch"

REGEL_AUSSTEMPELUNG = "vergessene_ausstempelung"
REGEL_ANTRAG = "offener_antrag"
REGEL_ZERTIFIKAT = "zertifikat"
REGEL_BUDGET = "auftragsbudget"
REGEL_KONTO = "ampelkonto"
REGELN = (REGEL_AUSSTEMPELUNG, REGEL_ANTRAG, REGEL_ZERTIFIKAT, REGEL_BUDGET, REGEL_KONTO)

# Only the backoffice (admin/kolonnenfuehrer) sees these rules.
REGELN_NUR_BACKOFFICE = (REGEL_ZERTIFIKAT, REGEL_BUDGET)

QUITTIERUNG_TAGE = 7
# An open stamp is critical from this age on.
AUSSTEMPELUNG_KRITISCH_STUNDEN = 24
# status "laeuft_ab" in the certificate list: fixed, independent of the rules.
ZERTIFIKAT_STATUS_TAGE = 30

ANTRAG_BEZEICHNUNG = {
    "urlaub": "Urlaubsantrag",
    "krank": "Krankmeldung",
    "gleitzeit": "Gleitzeitantrag",
    "sonderurlaub": "Sonderurlaubsantrag",
    "unbezahlt": "Antrag auf unbezahlte Freistellung",
}
ZERTIFIKAT_BEZEICHNUNG = {
    "tuev": "TÜV-Nachweis",
    "uvv": "UVV-Prüfung",
    "ersthelfer": "Erste-Hilfe-Nachweis",
    "schulung": "Schulungsnachweis",
    "sonstige": "Nachweis",
}


@dataclass(frozen=True)
class Hinweis:
    """One hint exactly as the surface receives it."""

    schluessel: str
    regel: str
    schwere: str
    titel: str
    text: str
    entitaet_typ: str
    entitaet_id: UUID
    user_id: Optional[UUID] = None
    user_name: Optional[str] = None
    datum: Optional[date] = None


@dataclass(frozen=True)
class Auftragsbudget:
    """Booked hours against the budget of one order (only budget > 0)."""

    auftrag_id: UUID
    nummer: Optional[str]
    name: str
    budget_stunden: Decimal
    ist_stunden: Decimal


@dataclass(frozen=True)
class Kontosaldo:
    """Sum(ist - soll) over all account months of one employee."""

    user_id: UUID
    saldo: Decimal


@dataclass(frozen=True)
class HinweisDaten:
    """The rows of one tenant the rules look at - loaded once per request.
    stempel/antraege/korrektur_antraege/zertifikate are ORM rows; whether a
    row is really open is decided here, not in the query."""

    stempel: Sequence[Any] = ()
    antraege: Sequence[Any] = ()
    korrektur_antraege: Sequence[Any] = ()
    zertifikate: Sequence[Any] = ()
    auftragsbudgets: Sequence[Auftragsbudget] = ()
    kontosalden: Sequence[Kontosaldo] = ()
    namen: Mapping[UUID, str] = field(default_factory=dict)


def quittierung_gueltig_bis(jetzt: datetime) -> datetime:
    """A quittung hides its hint until this moment."""
    return aware(jetzt) + timedelta(days=QUITTIERUNG_TAGE)


def hinweis_schluessel(regel: str, schwere: str, entitaet_id: Any) -> str:
    return f"{regel}:{schwere}:{entitaet_id}"


def offene_stempel(eintraege: Iterable[Any]) -> list[Any]:
    """The kommen/pause_start rows without a counterpart - paired like the
    working-time checks do (app.utils.schichtpaarung), so a second kommen or
    a pause_ende without start behave the same here."""
    eintraege = sorted(eintraege, key=lambda eintrag: eintrag.timestamp)
    schichten, _ = paare_schichten(eintraege)
    offene_zeiten = [(start, "kommen") for start, ende in schichten if ende is None]
    offene_zeiten += [(start, "pause_start") for start, ende in paare_pausen(eintraege) if ende is None]
    zeile = {(e.typ, e.timestamp): e for e in eintraege if e.typ in ("kommen", "pause_start")}
    return [zeile[(typ, start)] for start, typ in offene_zeiten]


def zertifikat_status(gueltig_bis: Optional[date], *, heute: date, warnung_tage: int) -> tuple:
    """(status, days until expiry): 'gueltig' | 'laeuft_ab' (within warnung_tage,
    the last day included) | 'abgelaufen'. None = unbefristet."""
    if gueltig_bis is None:
        return "gueltig", None
    tage = (gueltig_bis - heute).days
    if tage < 0:
        return "abgelaufen", tage
    return ("laeuft_ab" if tage <= warnung_tage else "gueltig"), tage


def _stunden_seit(jetzt: datetime, stempel: datetime) -> Decimal:
    """Whole seconds since the stamp, as hours."""
    return Decimal(int((aware(jetzt) - aware(stempel)).total_seconds())) / Decimal(3600)


def _stunden_text(stunden: Decimal, stellen: int = 2) -> str:
    return f"{Decimal(str(stunden)):.{stellen}f}".replace(".", ",")


def _datum_text(datum: date) -> str:
    return datum.strftime("%d.%m.%Y")


def _zeit_text(stempel: datetime) -> str:
    lokal = aware(stempel).astimezone(LOKALE_ZEITZONE)
    return f"{_datum_text(lokal.date())} um {lokal:%H:%M} Uhr"


def _name(namen: Mapping[UUID, str], user_id: Optional[UUID]) -> str:
    return namen.get(user_id, "Unbekannt") if user_id is not None else "Unbekannt"


def _hinweis(
    regel: str,
    schwere: str,
    titel: str,
    text: str,
    entitaet_typ: str,
    entitaet_id: UUID,
    *,
    user_id: Optional[UUID] = None,
    namen: Optional[Mapping[UUID, str]] = None,
    datum: Optional[date] = None,
) -> Hinweis:
    """Assembles a hint; the key is built in this one place."""
    return Hinweis(
        schluessel=hinweis_schluessel(regel, schwere, entitaet_id),
        regel=regel,
        schwere=schwere,
        titel=titel,
        text=text,
        entitaet_typ=entitaet_typ,
        entitaet_id=entitaet_id,
        user_id=user_id,
        user_name=namen.get(user_id) if namen else None,
        datum=datum,
    )


def _ausstempelungen(daten: HinweisDaten, regeln: Mapping[str, int], jetzt: datetime) -> list[Hinweis]:
    heute = lokales_datum(jetzt)
    hinweise = []
    for eintrag in offene_stempel(daten.stempel):
        stunden = _stunden_seit(jetzt, eintrag.timestamp)
        if stunden < regeln["ausstempelung_stunden"]:
            continue
        # "vom Vortag" escalates a warning. A stamp younger than the threshold
        # is not suspicious yet - a night shift starts before midnight.
        vortag = lokales_datum(eintrag.timestamp) < heute
        schwere = KRITISCH if vortag or stunden >= AUSSTEMPELUNG_KRITISCH_STUNDEN else WARNUNG
        pause = eintrag.typ == "pause_start"
        offen = "eine Pause begonnen und bis jetzt nicht beendet" if pause else "bis jetzt nicht gegangen"
        hinweise.append(_hinweis(
            REGEL_AUSSTEMPELUNG, schwere, "Vergessene Ausstempelung",
            f"{_name(daten.namen, eintrag.user_id)} hat {offen}: offen seit {_stunden_text(stunden, 1)} "
            f"Stunden (Stempel vom {_zeit_text(eintrag.timestamp)}).",
            "zeiteintrag", eintrag.id, user_id=eintrag.user_id, namen=daten.namen,
            datum=lokales_datum(eintrag.timestamp),
        ))
    return hinweise


def _antraege(daten: HinweisDaten, regeln: Mapping[str, int], jetzt: datetime) -> list[Hinweis]:
    schwelle = regeln["antrag_stunden"]
    # (row, entity type, since) of everything that waits for a decision or an
    # answer. A correction request counts from its last change: that is when
    # it entered its current state (offen -> rueckfrage -> offen).
    wartend = [(row, "antrag", row.created_at) for row in daten.antraege]
    wartend += [(row, "korrektur_antrag", row.updated_at) for row in daten.korrektur_antraege]
    hinweise = []
    for row, entitaet_typ, seit in wartend:
        stunden = _stunden_seit(jetzt, seit)
        if stunden < schwelle:
            continue
        schwere = KRITISCH if stunden >= 2 * schwelle else WARNUNG
        name = _name(daten.namen, row.user_id)
        korrektur = entitaet_typ == "korrektur_antrag"
        if korrektur and row.status == "rueckfrage":
            titel = "Offene Rückfrage"
            text = f"Zum Korrekturantrag von {name} ist die Rückfrage seit {_stunden_text(stunden, 1)} Stunden unbeantwortet."
        else:
            bezeichnung = "Korrekturantrag" if korrektur else ANTRAG_BEZEICHNUNG.get(row.typ, "Antrag")
            titel = "Offener Korrekturantrag" if korrektur else "Offener Antrag"
            text = (f"{bezeichnung} von {name} vom {_zeit_text(seit)} wartet seit "
                    f"{_stunden_text(stunden, 1)} Stunden auf eine Entscheidung.")
        hinweise.append(_hinweis(
            REGEL_ANTRAG, schwere, titel, text, entitaet_typ, row.id,
            user_id=row.user_id, namen=daten.namen, datum=lokales_datum(seit),
        ))
    return hinweise


def _zertifikate(daten: HinweisDaten, regeln: Mapping[str, int], jetzt: datetime) -> list[Hinweis]:
    heute = lokales_datum(jetzt)
    hinweise = []
    for row in daten.zertifikate:
        status, tage = zertifikat_status(row.gueltig_bis, heute=heute, warnung_tage=regeln["zertifikat_tage"])
        if status == "gueltig":
            continue
        nachweis = (f"{row.bezeichnung} ({ZERTIFIKAT_BEZEICHNUNG.get(row.typ, 'Nachweis')}) "
                    f"von {_name(daten.namen, row.mitarbeiter_id)}")
        if status == "abgelaufen":
            schwere, titel = KRITISCH, "Zertifikat abgelaufen"
            text = f"{nachweis} ist am {_datum_text(row.gueltig_bis)} abgelaufen."
        else:
            schwere, titel = WARNUNG, "Zertifikat läuft ab"
            frist = "heute" if tage == 0 else ("morgen" if tage == 1 else f"in {tage} Tagen")
            text = f"{nachweis} läuft {frist} ab ({_datum_text(row.gueltig_bis)})."
        hinweise.append(_hinweis(
            REGEL_ZERTIFIKAT, schwere, titel, text, "mitarbeiter_zertifikat", row.id,
            user_id=row.mitarbeiter_id, namen=daten.namen, datum=row.gueltig_bis,
        ))
    return hinweise


def _auftragsbudgets(daten: HinweisDaten, regeln: Mapping[str, int]) -> list[Hinweis]:
    warnung, kritisch = regeln["budget_warnung_prozent"], regeln["budget_kritisch_prozent"]
    hinweise = []
    for budget in daten.auftragsbudgets:
        if budget.budget_stunden <= 0:
            continue
        anteil = budget.ist_stunden * 100 / budget.budget_stunden
        if anteil >= kritisch:
            schwere, titel = KRITISCH, "Auftragsbudget überschritten"
        elif anteil >= warnung:
            schwere, titel = WARNUNG, "Auftragsbudget fast erreicht"
        else:
            continue
        auftrag = " ".join(teil for teil in (budget.nummer, budget.name) if teil)
        hinweise.append(_hinweis(
            REGEL_BUDGET, schwere, titel,
            f"Auftrag {auftrag}: {_stunden_text(budget.ist_stunden)} von "
            f"{_stunden_text(budget.budget_stunden)} Stunden gebucht ({_stunden_text(anteil, 1)} %).",
            "auftrag", budget.auftrag_id,
        ))
    return hinweise


def _konten(daten: HinweisDaten, regeln: Mapping[str, int]) -> list[Hinweis]:
    gelb, rot = regeln["ampel_gelb_stunden"], regeln["ampel_rot_stunden"]
    hinweise = []
    for konto in daten.kontosalden:
        if abs(konto.saldo) >= rot:
            schwere, titel = KRITISCH, "Arbeitszeitkonto: sehr hoher Saldo"
        elif abs(konto.saldo) >= gelb:
            schwere, titel = WARNUNG, "Arbeitszeitkonto: hoher Saldo"
        else:
            continue
        hinweise.append(_hinweis(
            REGEL_KONTO, schwere, titel,
            f"Konto-Saldo von {_name(daten.namen, konto.user_id)}: {_stunden_text(konto.saldo)} "
            f"Stunden (gelb ab {gelb}, rot ab {rot} Stunden).",
            "arbeitszeitkonto", konto.user_id, user_id=konto.user_id, namen=daten.namen,
        ))
    return hinweise


def _sortierschluessel(hinweis: Hinweis) -> tuple:
    return (
        0 if hinweis.schwere == KRITISCH else 1,
        REGELN.index(hinweis.regel),
        hinweis.datum or date.min,
        hinweis.user_name or "",
        str(hinweis.entitaet_id),
    )


def bewerte_hinweise(daten: HinweisDaten, *, regeln: Mapping[str, int], jetzt: datetime) -> list[Hinweis]:
    """All hints of one tenant, critical first - before role and quittung."""
    hinweise = _ausstempelungen(daten, regeln, jetzt) + _antraege(daten, regeln, jetzt)
    hinweise += _zertifikate(daten, regeln, jetzt) + _auftragsbudgets(daten, regeln) + _konten(daten, regeln)
    return sorted(hinweise, key=_sortierschluessel)


def filtere_nach_rolle(hinweise: Iterable[Hinweis], *, user_id: UUID, ist_backoffice: bool) -> list[Hinweis]:
    """admin/kolonnenfuehrer see everything; everyone else only their own
    stamps, their own requests and their own account."""
    if ist_backoffice:
        return list(hinweise)
    return [h for h in hinweise if h.user_id == user_id and h.regel not in REGELN_NUR_BACKOFFICE]


def ohne_quittierte(hinweise: Iterable[Hinweis], quittierte_schluessel: set[str]) -> list[Hinweis]:
    return [h for h in hinweise if h.schluessel not in quittierte_schluessel]


def zaehle_hinweise(hinweise: Iterable[Hinweis]) -> dict[str, int]:
    zaehler = {WARNUNG: 0, KRITISCH: 0}
    for hinweis in hinweise:
        zaehler[hinweis.schwere] += 1
    return zaehler
