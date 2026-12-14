"""Temporale Zeitmodell-Engine (MS 7) - Soll-Arbeitszeit je Typ.

Reine Soll-Rechnung (deterministisch, ohne DB) in den Funktionen unten;
die Fassade `soll_zeitraum` loest pro Tag das gueltige Zeitmodell des
Mitarbeiters (zeitliche Gueltigkeit ohne Ueberschneidung, DB-Trigger
erzwingt das) und faellt auf den Tenant-Kalender zurueck.

Konfigurationsvertraege (JSONB, je Typ):
  woche:    {"soll_wochenstunden": 38.0, "arbeitstage": ["mo",...,"fr"],
             "tagesstunden": {"fr": 6.0}}            # kurzer Freitag/4-Tage/Teilzeit
  monat:    {"soll_monatsstunden": 160.0, "bundesland": "NW",
             "dezember_sondertage": true}            # 24.12./31.12. = 0h
  jahr:     {"soll_jahresstunden": 1928.0, "bundesland": "NW"}
  saison:   {"sommer_wochenstunden": 41.0, "winter_wochenstunden": 38.0,
             "sommer_von": "04-01", "sommer_bis": "10-31",
             "arbeitstage": [...], "bundesland": "NW",
             "ausgleichszeitraum_monate": 6,
             "ampelkonto": {"gruen": 40, "gelb": 100, "rot": 150}}  # BRTV Bau
  gleitzeit: {"soll_wochenstunden": 40.0, "arbeitstage": [...],
             "rahmenzeit_von": "06:00", "rahmenzeit_bis": "20:00",
             "kernzeit_von": "09:30", "kernzeit_bis": "14:30",
             "kernzeit_tage": ["mo",...,"fr"]}       # ArbZG §4 Rahmenzeit
"""
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Iterable, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.arbeitszeitkalender import WOCHENTAGE, Arbeitszeitkalender
from app.models.zeitmodell import ZEITMODELL_TYPEN, MitarbeiterZeitmodell, Zeitmodell
from app.services.feiertagskalender import feiertage_bundesland

CENT = Decimal("0.01")


def _d(wert) -> Decimal:
    """JSON-Zahl (float) deterministisch nach Cent-Quantisierung."""
    if isinstance(wert, Decimal):
        return wert.quantize(CENT, rounding=ROUND_HALF_UP)
    return Decimal(str(wert)).quantize(CENT, rounding=ROUND_HALF_UP)


def _wochen_index(datum: date) -> str:
    return WOCHENTAGE[datum.weekday()]


def _jahr_feiertage(jahr: int, bundesland: Optional[str]) -> dict[date, str]:
    if not bundesland:
        return {}
    try:
        return feiertage_bundesland(jahr, bundesland)
    except ValueError:
        return {}


def _ist_sondertag(datum: date, konfig: dict) -> bool:
    """24.12./31.12. als arbeitsfreie Sondertage (Monatsmodell-Opt-in)."""
    return bool(konfig.get("dezember_sondertage")) and datum.month == 12 and \
        datum.day in (24, 31)


def pruefe_konfiguration(typ: str, konfig: dict) -> list[str]:
    """Validierungsfehler der Konfiguration (leer = ok)."""
    fehler: list[str] = []
    if typ not in ZEITMODELL_TYPEN:
        return [f"Unbekannter Typ: {typ}"]
    if not isinstance(konfig, dict):
        return ["konfiguration muss ein JSON-Objekt sein"]

    arbeitstage = konfig.get("arbeitstage")
    if arbeitstage is not None:
        if not arbeitstage or not set(arbeitstage) <= set(WOCHENTAGE):
            fehler.append("arbeitstage: nicht-leere Teilmenge von mo..so erwartet")

    if typ == "woche":
        soll = konfig.get("soll_wochenstunden")
        if not soll or _d(soll) <= 0 or _d(soll) > 60:
            fehler.append("soll_wochenstunden: 0 < x <= 60 erwartet")
        if arbeitstage is None:
            fehler.append("arbeitstage fehlt (Wochenmodell)")
        override = konfig.get("tagesstunden") or {}
        if set(override) - set(arbeitstage or []):
            fehler.append("tagesstunden darf nur Arbeitstage ueberschreiben")
    elif typ == "monat":
        soll = konfig.get("soll_monatsstunden")
        if not soll or _d(soll) <= 0 or _d(soll) > 300:
            fehler.append("soll_monatsstunden: 0 < x <= 300 erwartet")
    elif typ == "jahr":
        soll = konfig.get("soll_jahresstunden")
        if not soll or _d(soll) <= 0 or _d(soll) > 3000:
            fehler.append("soll_jahresstunden: 0 < x <= 3000 erwartet")
    elif typ == "saison":
        for feld in ("sommer_wochenstunden", "winter_wochenstunden"):
            if konfig.get(feld) is None:
                fehler.append(f"{feld} fehlt (Saisonmodell)")
        for feld in ("sommer_von", "sommer_bis"):
            wert = konfig.get(feld)
            if not (isinstance(wert, str) and len(wert) == 5 and wert[2] == "-"):
                fehler.append(f"{feld}: 'MM-DD' erwartet")
        if arbeitstage is None:
            fehler.append("arbeitstage fehlt (Saisonmodell)")
    elif typ == "gleitzeit":
        for feld in ("rahmenzeit_von", "rahmenzeit_bis", "kernzeit_von", "kernzeit_bis"):
            wert = konfig.get(feld)
            if not (isinstance(wert, str) and len(wert) == 5 and wert[2] == ":"):
                fehler.append(f"{feld}: 'HH:MM' erwartet")
        if arbeitstage is None:
            fehler.append("arbeitstage fehlt (Gleitzeitmodell)")
        kern_tage = konfig.get("kernzeit_tage")
        if kern_tage and not set(kern_tage) <= set(konfig.get("arbeitstage") or []):
            fehler.append("kernzeit_tage muessen Arbeitstage sein")
        soll = konfig.get("soll_wochenstunden")
        if soll is None or _d(soll) <= 0 or _d(soll) > 60:
            fehler.append("soll_wochenstunden: 0 < x <= 60 erwartet (Gleitzeitmodell)")
    return fehler


def tages_soll_wochenmodell(konfig: dict, datum: date) -> Decimal:
    """Tages-Soll eines Wochenmodells; Feiertag = 0 (Bundesland-Feiertage)."""
    arbeitstage = konfig["arbeitstage"]
    bundesland = konfig.get("bundesland")
    feiertage = _jahr_feiertage(datum.year, bundesland)
    if _wochen_index(datum) not in arbeitstage:
        return Decimal("0.00")
    if datum in feiertage:
        return Decimal("0.00")
    override = {k: _d(v) for k, v in (konfig.get("tagesstunden") or {}).items()}
    if _wochen_index(datum) in override:
        return override[_wochen_index(datum)]
    rest_tage = [t for t in arbeitstage if t not in override]
    rest_stunden = _d(konfig["soll_wochenstunden"]) - sum(override.values(), Decimal("0.00"))
    if not rest_tage or rest_stunden <= 0:
        return Decimal("0.00")
    return (rest_stunden / len(rest_tage)).quantize(CENT, rounding=ROUND_HALF_UP)


def _saisonphase(konfig: dict, datum: date) -> str:
    mmdd = f"{datum.month:02d}-{datum.day:02d}"
    von, bis = konfig.get("sommer_von"), konfig.get("sommer_bis")
    if von and bis and von <= mmdd <= bis:
        return "sommer"
    return "winter"


def saison_wochen_soll(konfig: dict, datum: date) -> Decimal:
    """BRTV-Bau-Wechselsoll: Sommer-/Winterwochenstunden je Phase."""
    feld = "sommer_wochenstunden" if _saisonphase(konfig, datum) == "sommer" \
        else "winter_wochenstunden"
    return _d(konfig.get(feld) or 0)


def tages_soll(typ: str, konfig: dict, datum: date) -> Decimal:
    """Tages-Soll in Stunden fuer einen Kalendertag (Feiertag = 0)."""
    bundesland = konfig.get("bundesland")
    feiertage = _jahr_feiertage(datum.year, bundesland)
    if datum in feiertage or _ist_sondertag(datum, konfig):
        return Decimal("0.00")

    if typ == "woche":
        return tages_soll_wochenmodell(konfig, datum)

    arbeitstage = konfig.get("arbeitstage") or []
    if typ in ("saison", "gleitzeit"):
        if _wochen_index(datum) not in arbeitstage:
            return Decimal("0.00")
        if typ == "saison":
            wochen = saison_wochen_soll(konfig, datum)
        else:
            wochen = _d(konfig["soll_wochenstunden"])
        return (wochen / len(arbeitstage)).quantize(CENT, rounding=ROUND_HALF_UP)

    if typ == "monat":
        # Sonn-/Samstage tragen kein Soll (sie sind im Netto abgezogen)
        if _wochen_index(datum) in ("sa", "so"):
            return Decimal("0.00")
        soll = _d(konfig["soll_monatsstunden"])
        netto = _monat_arbeitstage(datum.year, datum.month, konfig)
        if netto <= 0:
            return Decimal("0.00")
        return (soll / netto).quantize(CENT, rounding=ROUND_HALF_UP)

    if typ == "jahr":
        jahr_arbeitstage = arbeitstage or ["mo", "di", "mi", "do", "fr"]
        if _wochen_index(datum) not in jahr_arbeitstage:
            return Decimal("0.00")
        soll = _d(konfig["soll_jahresstunden"])
        netto = 0
        cursor = date(datum.year, 1, 1)
        while cursor.year == datum.year:
            if _wochen_index(cursor) in jahr_arbeitstage and cursor not in feiertage:
                netto += 1
            cursor += timedelta(days=1)
        if netto <= 0:
            return Decimal("0.00")
        return (soll / netto).quantize(CENT, rounding=ROUND_HALF_UP)

    raise ValueError(f"Unbekannter Typ: {typ}")


def _monat_arbeitstage(jahr: int, monat: int, konfig: dict) -> int:
    """Arbeitstage des Monats abzgl. Wochenende/Feiertage/Sondertage."""
    feiertage = _jahr_feiertage(jahr, konfig.get("bundesland"))
    netto = 0
    cursor = date(jahr, monat, 1)
    while cursor.month == monat:
        if (_wochen_index(cursor) in ("sa", "so")
                or cursor in feiertage
                or _ist_sondertag(cursor, konfig)):
            cursor += timedelta(days=1)
            continue
        netto += 1
        cursor += timedelta(days=1)
    return netto


def soll_zeitraum_fuer_modell(typ: str, konfig: dict, von: date, bis: date) -> Decimal:
    """Soll-Stunden eines Zeitraums (inklusive) fuer ein konkretes Modell."""
    gesamt = Decimal("0.00")
    cursor = von
    while cursor <= bis:
        gesamt += tages_soll(typ, konfig, cursor)
        cursor += timedelta(days=1)
    return gesamt


def ampel_status(saldo_stunden: Decimal, ampelkonto: Optional[dict]) -> str:
    """Ampelkonto (BRTV Bau): gruen/gelb/rot nach |Saldo|.

    Schwellen in Stunden (Summenkonto ueber den Ausgleichszeitraum):
    gruen = bis gruen-Stunden, gelb = bis gelben, rot = darueber.
    """
    schwellen = ampelkonto or {"gruen": 40, "gelb": 100, "rot": 150}
    betrag = abs(Decimal(str(saldo_stunden)))
    if betrag <= _d(schwellen.get("gruen", 40)):
        return "gruen"
    if betrag <= _d(schwellen.get("gelb", 100)):
        return "gelb"
    return "rot"


async def aktives_modell_am(
    db: AsyncSession, tenant_id, mitarbeiter_id, stichtag: date
) -> Optional[tuple[str, dict]]:
    """Gueltiges (typ, konfiguration) des Mitarbeiters am Stichtag oder None."""
    erg = await db.execute(
        select(Zeitmodell.typ, Zeitmodell.konfiguration)
        .join(MitarbeiterZeitmodell, MitarbeiterZeitmodell.zeitmodell_id == Zeitmodell.id)
        .where(
            Zeitmodell.tenant_id == tenant_id,
            Zeitmodell.is_active.is_(True),
            MitarbeiterZeitmodell.tenant_id == tenant_id,
            MitarbeiterZeitmodell.mitarbeiter_id == mitarbeiter_id,
            MitarbeiterZeitmodell.gueltig_von <= stichtag,
            (MitarbeiterZeitmodell.gueltig_bis.is_(None))
            | (MitarbeiterZeitmodell.gueltig_bis >= stichtag),
        )
        .order_by(MitarbeiterZeitmodell.gueltig_von.desc())
        .limit(1)
    )
    zeile = erg.first()
    return (zeile.typ, zeile.konfiguration) if zeile else None


async def kalender_fallback_soll(
    db: AsyncSession, tenant_id, stichtag: date
) -> Optional[Decimal]:
    """Fallback: Tenant-Kalender-Tages-Soll (Feiertage pro Tenant gepflegt)."""
    from app.models.arbeitszeitkalender import Feiertag

    erg = await db.execute(
        select(Arbeitszeitkalender)
        .where(Arbeitszeitkalender.tenant_id == tenant_id)
        .order_by(Arbeitszeitkalender.gueltig_ab.desc())
        .limit(1)
    )
    kalender = erg.scalar_one_or_none()
    if kalender is None:
        return None

    feiertag_erg = await db.execute(
        select(Feiertag.id).where(
            Feiertag.tenant_id == tenant_id, Feiertag.datum == stichtag
        )
    )
    if feiertag_erg.scalar_one_or_none() is not None:
        return Decimal("0.00")
    if _wochen_index(stichtag) not in kalender.arbeitstage_liste:
        return Decimal("0.00")
    return kalender.tages_soll


async def soll_zeitraum(
    db: AsyncSession, tenant_id, mitarbeiter_id, von: date, bis: date
) -> Decimal:
    """Prognose: Soll-Stunden des Zeitraums; pro Tag Modell oder Kalender-Fallback."""
    gesamt = Decimal("0.00")
    cursor = von
    while cursor <= bis:
        modell = await aktives_modell_am(db, tenant_id, mitarbeiter_id, cursor)
        if modell is not None:
            gesamt += tages_soll(modell[0], modell[1], cursor)
        else:
            fallback = await kalender_fallback_soll(db, tenant_id, cursor)
            if fallback is not None:
                gesamt += fallback
        cursor += timedelta(days=1)
    return gesamt


def arbeitstage_normalisieren(tage: Iterable[str]) -> list[str]:
    """Duplikate raus, Reihenfolge mo..so beibehalten."""
    menge = set(tage)
    return [t for t in WOCHENTAGE if t in menge]
