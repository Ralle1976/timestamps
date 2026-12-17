"""EFZG §3 Entgeltfortzahlungs-Ueberwachung (> 6 Wochen / 42 Kalendertage).

Reine Logik fuer Einzelstrecken und rollierende 12-Monats-Fortsetzungserkrankungen
sowie Loader fuer Fehlzeitenstatistik und die automatische Warnung beim Antrag.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.antrag import Antrag
from app.services.analytics_auswertung import anzeige_name
from app.services.vma import _add_months

EFZG_SCHWELLE_TAGE = 42
EFZG_FENSTER_MONATE = 12
EFZG_WARN_REST_TAGE = 7
EFZG_RELEVANTE_TYPEN = ("krank", "krank_ohne_lfz")
EFZG_RELEVANTE_STATI = ("angezeigt", "genehmigt")


def _merge_intervalle(intervalle: Sequence[Tuple[date, date]]) -> List[Tuple[date, date]]:
    if not intervalle:
        return []
    sortiert = sorted(intervalle, key=lambda x: (x[0], x[1]))
    merged: List[Tuple[date, date]] = [sortiert[0]]
    for von, bis in sortiert[1:]:
        p_von, p_bis = merged[-1]
        if von <= p_bis + timedelta(days=1):
            merged[-1] = (p_von, max(p_bis, bis))
        else:
            merged.append((von, bis))
    return merged


def _alle_tage_im_fenster(
    intervalle: Sequence[Tuple[date, date]], fenster_von: date, fenster_bis: date
) -> List[date]:
    tage: Set[date] = set()
    for von, bis in intervalle:
        s = max(von, fenster_von)
        e = min(bis, fenster_bis)
        cur = s
        while cur <= e:
            tage.add(cur)
            cur += timedelta(days=1)
    return sorted(tage)


def berechne_efzg_status(
    eintraege: Iterable[Any],
    *,
    stichtag: date,
    schwelle_tage: int = EFZG_SCHWELLE_TAGE,
    warn_rest_tage: int = EFZG_WARN_REST_TAGE,
) -> Dict[str, Any]:
    """Berechnet EFZG-LFZ-Status (> 42 Kalendertage) fuer einen Mitarbeiter zum Stichtag."""
    relevante: List[Tuple[date, date, str]] = []
    for a in eintraege:
        typ = getattr(a, "typ", None)
        status = getattr(a, "status", None)
        von = getattr(a, "von_datum", None)
        bis = getattr(a, "bis_datum", None)
        if typ not in EFZG_RELEVANTE_TYPEN or status not in EFZG_RELEVANTE_STATI:
            continue
        if von is None or bis is None or von > stichtag or bis < von:
            continue
        relevante.append((von, min(bis, stichtag), typ))

    if not relevante:
        return {
            "status": "ok",
            "aktuell_krank": False,
            "aktuelle_strecke_tage": 0,
            "aktuelle_strecke_von": None,
            "aktuelle_strecke_bis": None,
            "kumulierte_tage_12m": 0,
            "massgebliche_tage": 0,
            "rest_lfz_tage": schwelle_tage,
            "tage_ueber_lfz": 0,
            "lfz_ueberschritten": False,
            "uebergang_k_zu_k0_datum": None,
            "uebergang_typ": None,
            "offene_umstellung_k_zu_k0": False,
            "episoden_12m": 0,
            "hinweis": "Keine relevanten Krankmeldungen im 12-Monats-Fenster.",
        }

    fenster_start = _add_months(stichtag, -EFZG_FENSTER_MONATE) + timedelta(days=1)
    abgeschnittene_intervalle = [(v, b) for v, b, _ in relevante]
    merged_alle = _merge_intervalle(abgeschnittene_intervalle)
    letzte_von, letzte_bis = merged_alle[-1]
    aktuelle_strecke_tage = (letzte_bis - letzte_von).days + 1
    aktuell_krank = letzte_bis == stichtag

    tage_12m = _alle_tage_im_fenster(abgeschnittene_intervalle, fenster_start, stichtag)
    kum_12m = len(tage_12m)
    intervalle_12m = [
        (max(v, fenster_start), b)
        for v, b in merged_alle
        if b >= fenster_start
    ]
    episoden_12m = len(intervalle_12m)

    massgeblich = max(aktuelle_strecke_tage, kum_12m)
    lfz_ueberschritten = massgeblich > schwelle_tage
    rest_lfz = max(0, schwelle_tage - massgeblich)
    tage_ueber = max(0, massgeblich - schwelle_tage)

    uebergang_datum: Optional[date] = None
    uebergang_typ: Optional[str] = None
    if lfz_ueberschritten:
        uebergang_typ = "erreicht"
        if aktuelle_strecke_tage >= kum_12m and aktuelle_strecke_tage > schwelle_tage:
            uebergang_datum = letzte_von + timedelta(days=schwelle_tage)
        elif len(tage_12m) > schwelle_tage:
            uebergang_datum = tage_12m[schwelle_tage]
    elif aktuell_krank:
        uebergang_typ = "prognose"
        uebergang_datum = stichtag + timedelta(days=rest_lfz + 1)

    offene_umstellung = False
    if lfz_ueberschritten and uebergang_datum is not None:
        offene_umstellung = any(
            typ == "krank" and bis >= uebergang_datum
            for _, bis, typ in relevante
        )

    if lfz_ueberschritten:
        status_code = "ueberschritten"
        umstell_text = " Umstellung K -> K0 erforderlich." if offene_umstellung else ""
        hinweis = (
            f"EFZG 6-Wochen-Grenze (42 Kalendertage) ueberschritten: {massgeblich} Tage "
            f"(+{tage_ueber} Tage ueber LFZ). Uebergang K -> K0 ab "
            f"{uebergang_datum.isoformat() if uebergang_datum else '-'}.{umstell_text}"
        )
    elif rest_lfz <= warn_rest_tage:
        status_code = "kritisch"
        hinweis = (
            f"EFZG-Grenze fast erreicht: {massgeblich}/42 Kalendertage verbraucht "
            f"(noch {rest_lfz} Rest-LFZ-Tag(e)"
            + (f", K -> K0 voraussichtlich am {uebergang_datum.isoformat()}" if uebergang_datum else "")
            + ")."
        )
    else:
        status_code = "beobachtung"
        hinweis = f"{massgeblich}/42 Kalendertage im 12-Monats-Fenster (Rest-LFZ: {rest_lfz} Tage)."

    return {
        "status": status_code,
        "aktuell_krank": aktuell_krank,
        "aktuelle_strecke_tage": aktuelle_strecke_tage,
        "aktuelle_strecke_von": letzte_von.isoformat(),
        "aktuelle_strecke_bis": letzte_bis.isoformat(),
        "kumulierte_tage_12m": kum_12m,
        "massgebliche_tage": massgeblich,
        "rest_lfz_tage": rest_lfz,
        "tage_ueber_lfz": tage_ueber,
        "lfz_ueberschritten": lfz_ueberschritten,
        "uebergang_k_zu_k0_datum": uebergang_datum.isoformat() if uebergang_datum else None,
        "uebergang_typ": uebergang_typ,
        "offene_umstellung_k_zu_k0": offene_umstellung,
        "episoden_12m": episoden_12m,
        "hinweis": hinweis,
    }


async def _lade_krank_antraege(
    db: AsyncSession, *, tenant_id: UUID, user_ids: Sequence[UUID], stichtag: date
) -> List[Antrag]:
    if not user_ids:
        return []
    # 12 Monate + Puffer laden, damit auch >42d-Altstrecken bis zum Stichtag erfasst werden
    such_ab = _add_months(stichtag, -EFZG_FENSTER_MONATE) - timedelta(days=90)
    res = await db.execute(
        select(Antrag).where(
            Antrag.tenant_id == tenant_id,
            Antrag.user_id.in_(list(user_ids)),
            Antrag.typ.in_(EFZG_RELEVANTE_TYPEN),
            Antrag.status.in_(EFZG_RELEVANTE_STATI),
            Antrag.von_datum <= stichtag,
            Antrag.bis_datum >= such_ab,
        )
    )
    return list(res.scalars().all())


async def lade_efzg_ueberwachung(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    mitarbeiter: Sequence[Any],
    stichtag: date,
) -> Dict[str, Any]:
    """Erstellt das EFZG-Ueberwachungspaket fuer die Fehlzeitenstatistik."""
    user_ids = [m.id for m in mitarbeiter]
    antraege = await _lade_krank_antraege(db, tenant_id=tenant_id, user_ids=user_ids, stichtag=stichtag)
    nach_user: Dict[UUID, List[Antrag]] = {uid: [] for uid in user_ids}
    for a in antraege:
        nach_user.setdefault(a.user_id, []).append(a)

    items: List[Dict[str, Any]] = []
    for emp in mitarbeiter:
        befund = berechne_efzg_status(nach_user.get(emp.id, []), stichtag=stichtag)
        if befund["massgebliche_tage"] == 0:
            continue
        items.append(
            {
                "user_id": str(emp.id),
                "name": anzeige_name(emp),
                "personalnummer": getattr(emp, "personalnummer", None),
                **befund,
            }
        )

    prio = {"ueberschritten": 0, "kritisch": 1, "beobachtung": 2, "ok": 3}
    items.sort(key=lambda x: (prio.get(x["status"], 9), -x["massgebliche_tage"], x["name"]))

    return {
        "stichtag": stichtag.isoformat(),
        "schwelle_kalendertage": EFZG_SCHWELLE_TAGE,
        "rollierendes_fenster_monate": EFZG_FENSTER_MONATE,
        "warnung_ab_rest_tagen": EFZG_WARN_REST_TAGE,
        "mitarbeiter": items,
        "summe": {
            "ueberwacht_mitarbeiter": len(items),
            "ueberschritten": sum(1 for x in items if x["lfz_ueberschritten"]),
            "kritisch": sum(1 for x in items if x["status"] == "kritisch"),
            "umstellung_noetig": sum(1 for x in items if x["offene_umstellung_k_zu_k0"]),
            "aktuell_krank": sum(1 for x in items if x["aktuell_krank"]),
        },
    }


async def pruefe_efzg_bei_antrag(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    user_id: UUID,
    typ: str,
    von_datum: date,
    bis_datum: date,
) -> Optional[Dict[str, Any]]:
    """Prueft beim Anlegen einer Krankmeldung, ob die 42-Kalendertage-Grenze erreicht/ueberschritten wird."""
    if typ not in EFZG_RELEVANTE_TYPEN:
        return None
    bisher = await _lade_krank_antraege(db, tenant_id=tenant_id, user_ids=[user_id], stichtag=bis_datum)

    class _Kandidat:
        def __init__(self, v: date, b: date, t: str) -> None:
            self.von_datum = v
            self.bis_datum = b
            self.typ = t
            self.status = "angezeigt"

    befund = berechne_efzg_status([*bisher, _Kandidat(von_datum, bis_datum, typ)], stichtag=bis_datum)
    if not befund["lfz_ueberschritten"] and befund["status"] != "kritisch":
        return None

    return {
        "lfz_ueberschritten": befund["lfz_ueberschritten"],
        "kritisch": befund["status"] == "kritisch",
        "massgebliche_tage": befund["massgebliche_tage"],
        "rest_lfz_tage": befund["rest_lfz_tage"],
        "tage_ueber_lfz": befund["tage_ueber_lfz"],
        "uebergang_k_zu_k0_datum": befund["uebergang_k_zu_k0_datum"],
        "uebergang_typ": befund["uebergang_typ"],
        "meldung": befund["hinweis"],
    }
