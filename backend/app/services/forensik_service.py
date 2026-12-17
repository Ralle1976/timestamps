"""Forensik-Zeitachse: Lader buendeln, Regeln anwenden, Budget verteilen.

Jeder Lader liest hoechstens `limit + 1` Zeilen seiner Quelle im Fenster.
Aenderungen (Saetze, Zeitmodelle, Stammdaten, ...) sind selten und tragen
viel; Stempel sind massehaft. Darum fuellen Aenderungen das Budget zuerst,
Stempel nur den Rest. Die Summe aller Quellen kann das Limit also
ueberschreiten, ohne dass es eine letzte Zeile gaebe.
"""
from collections import Counter
from datetime import date
from typing import Dict, List, Optional, Sequence, Tuple
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.forensik import ForensikAnomalie, ForensikAntwort, ForensikEreignis
from app.services import forensik_aenderungen, forensik_helfer, forensik_historie, forensik_stempel
from app.services.forensik_regeln import (
    Ereignis,
    als_utc,
    pruefe_einzeln,
    pruefe_haeufung,
    schwellen_fuer_antwort,
)
from app.utils.zeitfenster import pruefe_zeitraum, tageszeitraum

TYPEN = (
    "stempel",
    "storno",
    "korrektur",
    "entscheidung",
    "satz",
    "zeitmodell",
    "stammdaten",
    "vier_augen",
    "konto",
    "aenderung",
    "abschluss",
)
MAX_TAGE = 366

# (bediente Typen, Modul, Lader-Name, zusaetzliche Keyword-Argumente)
# Modul und Name statt Funktionsreferenz, damit Tests den Lader ersetzen.
_LADER: Sequence[Tuple[frozenset, object, str, Dict[str, str]]] = (
    (frozenset({"stempel"}), forensik_stempel, "lade_stempel", {}),
    (frozenset({"storno"}), forensik_stempel, "lade_stornos", {}),
    (frozenset({"korrektur", "entscheidung"}), forensik_stempel, "lade_korrekturen", {}),
    (frozenset({"satz"}), forensik_aenderungen, "lade_change_history", {"typ": "satz"}),
    (frozenset({"zeitmodell"}), forensik_aenderungen, "lade_change_history", {"typ": "zeitmodell"}),
    (frozenset({"aenderung"}), forensik_aenderungen, "lade_change_history", {"typ": "aenderung"}),
    (frozenset({"stammdaten"}), forensik_historie, "lade_stammdaten", {}),
    (frozenset({"konto"}), forensik_historie, "lade_kontobewegungen", {}),
    (frozenset({"vier_augen"}), forensik_historie, "lade_vier_augen", {}),
    (frozenset({"abschluss"}), forensik_historie, "lade_abschluesse", {}),
)


async def lade_forensik(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    von: date,
    bis: date,
    mitarbeiter_id: Optional[UUID] = None,
    typen: Sequence[str] = TYPEN,
    nur_anomalien: bool = False,
    limit: int = 200,
) -> ForensikAntwort:
    """Wirft ValueError fuer ungueltige Zeitraeume oder Typen."""
    pruefe_zeitraum(von, bis, MAX_TAGE)
    unbekannt = sorted(set(typen) - set(TYPEN))
    if unbekannt:
        raise ValueError(f"Unbekannte Ereignistypen: {', '.join(unbekannt)}")
    gewaehlt = set(typen) or set(TYPEN)
    start, ende = tageszeitraum(von, bis)
    drift_schwelle = await forensik_helfer.drift_schwelle_laden(db, tenant_id)

    ereignisse: List[Ereignis] = []
    limit_erreicht = False
    for bediente, modul, name, kwargs in _LADER:
        if not gewaehlt & bediente:
            continue
        lader = getattr(modul, name)
        if bediente == {"stempel"}:
            kwargs = {**kwargs, "nur_anomalien": nur_anomalien, "drift_schwelle": drift_schwelle}
        geladen = await lader(
            db,
            tenant_id=tenant_id,
            start=start,
            ende=ende,
            limit=limit,
            mitarbeiter_id=mitarbeiter_id,
            **kwargs,
        )
        limit_erreicht = limit_erreicht or len(geladen) > limit
        ereignisse.extend(geladen[: limit + 1])

    # Ein Lader liefert mehrere Typen (Antrag und Entscheidung): nur die gewaehlten zaehlen
    ereignisse = [e for e in ereignisse if e.typ in gewaehlt]
    await _namen_einsetzen(db, tenant_id, ereignisse)
    sperren = await forensik_helfer.festschreibungen_laden(
        db, tenant_id, _fruehester_wirksamkeit(ereignisse, von)
    )
    for ereignis in ereignisse:
        pruefe_einzeln(ereignis, sperren, drift_schwelle)
    pruefe_haeufung(ereignisse)

    if nur_anomalien:
        ereignisse = [e for e in ereignisse if e.anomalien]
    angezeigt, limit_erreicht = _budget(ereignisse, limit, limit_erreicht)

    anzahl_typ = Counter(e.typ for e in angezeigt)
    anzahl_anomalie = Counter(fund.code for e in angezeigt for fund in e.anomalien)
    return ForensikAntwort(
        von=von,
        bis=bis,
        ereignisse=[_als_antwort(e) for e in angezeigt],
        gesamt=len(angezeigt),
        limit_erreicht=limit_erreicht,
        anzahl_nach_typ=dict(sorted(anzahl_typ.items())),
        anzahl_nach_anomalie=dict(sorted(anzahl_anomalie.items())),
        schwellen=schwellen_fuer_antwort(drift_schwelle),
    )


async def _namen_einsetzen(db: AsyncSession, tenant_id: UUID, ereignisse: Sequence[Ereignis]) -> None:
    kennungen = set()
    for ereignis in ereignisse:
        kennungen.update((ereignis.mitarbeiter_id, ereignis.akteur_id))
    namen = await forensik_helfer.namen_laden(db, tenant_id, kennungen)
    for ereignis in ereignisse:
        ereignis.mitarbeiter_name = namen.get(ereignis.mitarbeiter_id)
        ereignis.akteur_name = namen.get(ereignis.akteur_id)


def _fruehester_wirksamkeit(ereignisse: Sequence[Ereignis], von: date) -> int:
    """Jahr, ab dem Festschreibungen gebraucht werden: frueheste Wirksamkeit."""
    jahre = [e.wirksam_ab.year for e in ereignisse if e.wirksam_ab is not None]
    return min(jahre, default=von.year)


def _budget(
    ereignisse: Sequence[Ereignis], limit: int, limit_erreicht: bool
) -> Tuple[List[Ereignis], bool]:
    stempel = [e for e in ereignisse if e.typ == "stempel"]
    rest = sorted((e for e in ereignisse if e.typ != "stempel"), key=_neueste_zuerst, reverse=True)
    platz_fuer_stempel = max(limit - len(rest), 0)
    limit_erreicht = limit_erreicht or len(rest) > limit or len(stempel) > platz_fuer_stempel
    angezeigt = rest[:limit] + stempel[:platz_fuer_stempel]
    angezeigt.sort(key=_neueste_zuerst, reverse=True)
    return angezeigt, limit_erreicht


def _neueste_zuerst(ereignis: Ereignis) -> Tuple:
    return (als_utc(ereignis.zeitpunkt), ereignis.id)


def _als_antwort(ereignis: Ereignis) -> ForensikEreignis:
    return ForensikEreignis(
        id=ereignis.id,
        typ=ereignis.typ,
        zeitpunkt=ereignis.zeitpunkt,
        titel=ereignis.titel,
        mitarbeiter_id=ereignis.mitarbeiter_id,
        mitarbeiter_name=ereignis.mitarbeiter_name,
        akteur_id=ereignis.akteur_id,
        akteur_name=ereignis.akteur_name,
        wirksam_ab=ereignis.wirksam_ab,
        details=ereignis.details,
        anomalien=[
            ForensikAnomalie(code=fund.code, grad=fund.grad, text=fund.text)
            for fund in ereignis.anomalien
        ],
    )
