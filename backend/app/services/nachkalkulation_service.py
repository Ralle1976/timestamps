"""
TimeStamps Backend - Soll-Ist-Nachkalkulation (MS 4)

Pro (Mitarbeiter, Buchungstag) werden die historisch zum Buchungsdatum
gueltigen Saetze aufgeloest (nicht die von heute!): Mitarbeiter-Stundensatz
vor Tarifgruppen-Satz der Qualifikation. Zuschlaege je nach Typ auf die
passenden Stunden (Nacht 22-06 Berlin, Sonntag, Feiertag, UE > 8h/Tag,
Zulage alle Stunden). Verrechnung ueber den Auftragsnamen (auftragsspezifisch
vor mandantenweit). Gruppierung: Auftrag x Kolonne.
"""
from datetime import date, datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, List, Optional, Tuple
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.auftrag import Auftrag
from app.models.kolonne import Kolonne
from app.models.mitarbeiter import Mitarbeiter
from app.models.qualifikation import Qualifikation
from app.models.zeiteintrag import Zeiteintrag
from app.schemas.nachkalkulation import (
    NachkalkulationAnfrage,
    NachkalkulationGruppe,
    NachkalkulationResponse,
    NachkalkulationSumme,
    NachkalkulationZeile,
    NachkalkulationZuschlag,
)
from app.services import satz_service
from app.utils.schichtpaarung import (
    LOKALE_ZEITZONE as LOKAL,
    aware,
    lokales_datum,
)
from app.utils.zeitfenster import tageszeitraum

CENT = Decimal("0.01")
NACHT_BEGINN = time(22, 0)
NACHT_ENDE = time(6, 0)
UEBERSTUNDEN_AB_STUNDEN = 8.0  # Regelarbeitszeit (ArbZG) als Annahme
SOLLSTUNDE = Decimal("0.00")


def _geld(wert: Optional[Decimal]) -> Optional[str]:
    if wert is None:
        return None
    return str(wert.quantize(CENT, rounding=ROUND_HALF_UP))


def _mitarbeiter_name(m: Mitarbeiter) -> str:
    if m.vorname and m.nachname:
        return f"{m.vorname} {m.nachname}"
    return m.name


def _stunden(eintrag: Zeiteintrag) -> Optional[float]:
    """Netto-Arbeitsstunden eines Eintrags; None wenn Zeiten fehlen."""
    if eintrag.arbeitsbeginn is None or eintrag.arbeitsende is None:
        return None
    dauer = aware(eintrag.arbeitsende) - aware(eintrag.arbeitsbeginn)
    netto = dauer.total_seconds() / 3600.0 - float(eintrag.pause_dauer or 0)
    return max(0.0, netto)


def _nacht_stunden(eintrag: Zeiteintrag) -> float:
    """Stunden im Nachtfenster 22:00-06:00 Ortszeit (ueber Tagesgrenze hinweg)."""
    if eintrag.arbeitsbeginn is None or eintrag.arbeitsende is None:
        return 0.0
    beginn = aware(eintrag.arbeitsbeginn).astimezone(LOKAL)
    ende = aware(eintrag.arbeitsende).astimezone(LOKAL)
    if ende <= beginn:
        return 0.0
    gesamt = 0.0
    tag = (beginn - timedelta(days=1)).date()
    while tag <= ende.date():
        fenster_start = datetime.combine(tag, NACHT_BEGINN, LOKAL)
        fenster_ende = datetime.combine(
            tag + timedelta(days=1), NACHT_ENDE, LOKAL
        )
        von = max(beginn, fenster_start)
        bis = min(ende, fenster_ende)
        if bis > von:
            gesamt += (bis - von).total_seconds() / 3600.0
        tag += timedelta(days=1)
    return gesamt


def _zuschlags_stunden(
    typ: str, stunden: float, naechte: float, feiertag: bool, tag: date
) -> float:
    """Passende Stunden je Zuschlags-Typ (ehrlich: 0.0 wenn kein Trichter)."""
    if typ == "nacht":
        return naechte
    if typ == "sonntag":
        return stunden if tag.weekday() == 6 else 0.0
    if typ == "feiertag":
        return stunden if feiertag else 0.0
    if typ == "ueberstunden":
        return max(0.0, stunden - UEBERSTUNDEN_AB_STUNDEN)
    return stunden  # zulage: alle Stunden


async def _satz_aufloesen(
    db: AsyncSession,
    tenant_id: UUID,
    mitarbeiter: Mitarbeiter,
    tag: date,
    cache: Dict[Tuple[UUID, date], Tuple[str, Optional[Decimal], Optional[Decimal]]],
) -> Tuple[str, Optional[Decimal], Optional[Decimal]]:
    """Historischer Lohn-/Kostensatz zum Buchungstag: Mitarbeiter vor Qualifikation."""
    schluessel = (mitarbeiter.id, tag)
    if schluessel in cache:
        return cache[schluessel]
    ms = await satz_service.aufloesen_stundensatz(db, tenant_id, mitarbeiter.id, tag)
    if ms is not None:
        erg = ("mitarbeiter", ms.lohnsatz_eur, ms.kostensatz_eur)
    elif mitarbeiter.qualifikation_id is not None:
        qs = await satz_service.aufloesen_stundensatz_fuer_qualifikation(
            db, tenant_id, mitarbeiter.qualifikation_id, tag
        )
        erg = (
            "qualifikation" if qs is not None else "kein_satz",
            qs.lohnsatz_eur if qs else None,
            qs.kostensatz_eur if qs else None,
        )
    else:
        erg = ("kein_satz", None, None)
    cache[schluessel] = erg
    return erg


async def _zuschlaege_fuer(
    db: AsyncSession,
    tenant_id: UUID,
    tag: date,
    qualifikation_id: Optional[UUID],
    stunden: float,
    naechte: float,
    feiertag: bool,
    basis: Optional[Decimal],
) -> Tuple[List[NachkalkulationZuschlag], Decimal]:
    """Zuschlagsbetrage je Tag-Buchung; Basis = Lohn- sonst Kostensatz."""
    ergebnis: List[NachkalkulationZuschlag] = []
    summe = Decimal("0.00")
    if basis is None:
        return ergebnis, summe
    saetze = await satz_service.aufloesen_zuschlaege(db, tenant_id, tag, qualifikation_id)
    for satz in saetze:
        passende = _zuschlags_stunden(
            satz.typ, stunden, naechte, feiertag, tag
        )
        if passende <= 0.0:
            continue
        if satz.prozent is not None:
            betrag = (basis * Decimal(str(passende)) * satz.prozent / Decimal("100"))
            quelle = f"{satz.prozent}% auf Basis"
        else:
            betrag = satz.fix_eur * Decimal(str(passende))
            quelle = f"fix {satz.fix_eur} EUR/Std"
        betrag = betrag.quantize(CENT, rounding=ROUND_HALF_UP)
        ergebnis.append(
            NachkalkulationZuschlag(
                typ=satz.typ, stunden=round(passende, 2),
                betrag_eur=_geld(betrag), quelle=quelle,
            )
        )
        summe += betrag
    return ergebnis, summe


async def _map_laden(
    db: AsyncSession, modell, tenant_id: UUID, ids: set
) -> Dict[UUID, object]:
    """Tenant-scoped Bulk-Ladung fuer Name-Aufloesung."""
    if not ids:
        return {}
    rows = (
        await db.scalars(
            select(modell).where(modell.tenant_id == tenant_id, modell.id.in_(ids))
        )
    ).all()
    return {row.id: row for row in rows}


async def nachkalkulieren(
    db: AsyncSession, tenant_id: UUID, anfrage: NachkalkulationAnfrage
) -> NachkalkulationResponse:
    """Soll-Ist pro Auftrag x Kolonne mit historisch gueltigen Saetzen."""
    von, bis = tageszeitraum(anfrage.zeitraum_von, anfrage.zeitraum_bis)
    warnungen: List[str] = []
    stmt = (
        select(Zeiteintrag)
        .where(
            Zeiteintrag.tenant_id == tenant_id,
            Zeiteintrag.is_storniert.is_(False),
            Zeiteintrag.timestamp >= von,
            Zeiteintrag.timestamp <= bis,
        )
        .order_by(Zeiteintrag.timestamp)
    )
    if anfrage.auftrag_id is not None:
        stmt = stmt.where(Zeiteintrag.auftrag_id == anfrage.auftrag_id)
    if anfrage.kolonne_id is not None:
        stmt = stmt.where(Zeiteintrag.kolonne_id == anfrage.kolonne_id)
    eintraege = list((await db.scalars(stmt)).all())
    if not eintraege:
        return NachkalkulationResponse(
            zeitraum_von=anfrage.zeitraum_von,
            zeitraum_bis=anfrage.zeitraum_bis,
            gruppen=[],
            summen=NachkalkulationSumme(
                stunden=0.0, zuschlag_eur="0.00", lohn_eur="0.00",
                kosten_eur="0.00", verrechnung_eur="0.00",
                deckungsbeitrag_eur="0.00",
            ),
            warnungen=warnungen,
        )
    mitarbeiter_map = await _map_laden(
        db, Mitarbeiter, tenant_id, {e.user_id for e in eintraege}
    )
    auftrag_map = await _map_laden(
        db, Auftrag, tenant_id, {e.auftrag_id for e in eintraege if e.auftrag_id}
    )
    kolonne_map = await _map_laden(
        db, Kolonne, tenant_id, {e.kolonne_id for e in eintraege if e.kolonne_id}
    )
    qual_ids = {
        m.qualifikation_id
        for m in mitarbeiter_map.values()
        if m.qualifikation_id is not None
    }
    qual_map = await _map_laden(db, Qualifikation, tenant_id, qual_ids)
    # Aggregation pro (Auftrag, Kolonne, Mitarbeiter, Buchungstag)
    tage: Dict[tuple, Dict[str, float]] = {}
    for e in eintraege:
        stunden = _stunden(e)
        if stunden is None:
            warnungen.append(
                f"Zeiteintrag {e.id}: fehlende Zeiten (beginn/ende) - nicht bewertet"
            )
            continue
        buchungs_tag = lokales_datum(e.arbeitsbeginn or e.timestamp)
        schluessel = (e.auftrag_id, e.kolonne_id, e.user_id, buchungs_tag)
        buch = tage.setdefault(schluessel, {"stunden": 0.0, "naechte": 0.0})
        buch["stunden"] += stunden
        buch["naechte"] += _nacht_stunden(e)
    satz_cache: Dict[tuple, tuple] = {}
    feiertag_cache: Dict[date, bool] = {}
    verrechnung_cache: Dict[tuple, Optional[Decimal]] = {}
    gruppen: Dict[tuple, List[NachkalkulationZeile]] = {}
    for schluessel, buch in sorted(
        tage.items(), key=lambda kv: (kv[0][3], str(kv[0][2]))
    ):
        auftrag_id, kolonne_id, mit_id, tag = schluessel
        mitarbeiter = mitarbeiter_map.get(mit_id)
        if mitarbeiter is None:
            warnungen.append(f"Zeiteintrag ohne Mitarbeiter: {mit_id}")
            continue
        stunden = round(buch["stunden"], 2)
        naechte = round(buch["naechte"], 2)
        satz_basis, lohnsatz, kostensatz = await _satz_aufloesen(
            db, tenant_id, mitarbeiter, tag, satz_cache
        )
        if satz_basis == "kein_satz":
            warnungen.append(
                f"{_mitarbeiter_name(mitarbeiter)} am {tag}: kein historischer Satz"
            )
        if tag not in feiertag_cache:
            feiertag_cache[tag] = await satz_service.ist_feiertag(
                db, tenant_id, tag
            )
        feiertag = feiertag_cache[tag]
        basis_satz = lohnsatz if lohnsatz is not None else kostensatz
        zuschlaege, zus_summe = await _zuschlaege_fuer(
            db, tenant_id, tag, mitarbeiter.qualifikation_id,
            stunden, naechte, feiertag, basis_satz,
        )
        auftrag = auftrag_map.get(auftrag_id) if auftrag_id else None
        verrechnung_einzel = Decimal("0.00")
        if auftrag is None:
            if auftrag_id is not None:
                warnungen.append(f"Zeiteintrag auf unbekanntem Auftrag: {auftrag_id}")
        else:
            v_schluessel = (auftrag.id, tag)
            if v_schluessel not in verrechnung_cache:
                v = await satz_service.aufloesen_verrechnungssatz(
                    db, tenant_id, auftrag.name, tag, auftrag.id
                )
                verrechnung_cache[v_schluessel] = v.satz_eur if v else None
                if v is None:
                    warnungen.append(
                        f"Auftrag '{auftrag.name}' am {tag}: "
                        "kein gueltiger Verrechnungssatz - verrechnet 0"
                    )
            einzelsatz = verrechnung_cache[v_schluessel]
            if einzelsatz is not None:
                verrechnung_einzel = einzelsatz * Decimal(str(stunden))
        lohn = (lohnsatz or SOLLSTUNDE) * Decimal(str(stunden))
        kosten = (kostensatz or SOLLSTUNDE) * Decimal(str(stunden))
        if lohnsatz is not None:
            lohn += zus_summe
        else:
            kosten += zus_summe
        deckungsbeitrag = verrechnung_einzel - kosten
        zeile = NachkalkulationZeile(
            mitarbeiter_id=mit_id,
            mitarbeiter_name=_mitarbeiter_name(mitarbeiter),
            qualifikation_name=(
                qual_map[mitarbeiter.qualifikation_id].name
                if mitarbeiter.qualifikation_id in qual_map
                else None
            ),
            tag=tag,
            stunden=stunden,
            satz_basis=satz_basis,
            lohnsatz_eur=_geld(lohnsatz),
            kostensatz_eur=_geld(kostensatz),
            zuschlaege=zuschlaege,
            lohn_eur=_geld(lohn),
            kosten_eur=_geld(kosten),
            verrechnung_eur=_geld(verrechnung_einzel),
            deckungsbeitrag_eur=_geld(deckungsbeitrag),
        )
        gruppen.setdefault((auftrag_id, kolonne_id), []).append(zeile)

    gruppen_liste: List[NachkalkulationGruppe] = []
    total = {"stunden": 0.0, "zuschlag": Decimal("0.00"), "lohn": Decimal("0.00"),
             "kosten": Decimal("0.00"), "verrechnung": Decimal("0.00"),
             "db": Decimal("0.00")}
    for (auftrag_id, kolonne_id), zeilen in gruppen.items():
        auftrag = auftrag_map.get(auftrag_id) if auftrag_id else None
        kolonne = kolonne_map.get(kolonne_id) if kolonne_id else None
        summe = NachkalkulationSumme(
            stunden=round(sum(z.stunden for z in zeilen), 2),
            zuschlag_eur=_geld(sum(Decimal(z.betrag_eur) for z in [
                zs for z in zeilen for zs in z.zuschlaege
            ]) or SOLLSTUNDE),
            lohn_eur=_geld(sum(Decimal(z.lohn_eur) for z in zeilen)),
            kosten_eur=_geld(sum(Decimal(z.kosten_eur) for z in zeilen)),
            verrechnung_eur=_geld(sum(Decimal(z.verrechnung_eur) for z in zeilen)),
            deckungsbeitrag_eur=_geld(
                sum(Decimal(z.deckungsbeitrag_eur) for z in zeilen)
            ),
        )
        gruppen_liste.append(
            NachkalkulationGruppe(
                auftrag_id=auftrag_id,
                auftrag_name=auftrag.name if auftrag else None,
                kolonne_id=kolonne_id,
                kolonne_name=kolonne.name if kolonne else None,
                zeilen=zeilen,
                summe=summe,
            )
        )
        total["stunden"] += summe.stunden
        total["zuschlag"] += Decimal(summe.zuschlag_eur)
        total["lohn"] += Decimal(summe.lohn_eur)
        total["kosten"] += Decimal(summe.kosten_eur)
        total["verrechnung"] += Decimal(summe.verrechnung_eur)
        total["db"] += Decimal(summe.deckungsbeitrag_eur)

    summen = NachkalkulationSumme(
        stunden=round(total["stunden"], 2),
        zuschlag_eur=_geld(total["zuschlag"]),
        lohn_eur=_geld(total["lohn"]),
        kosten_eur=_geld(total["kosten"]),
        verrechnung_eur=_geld(total["verrechnung"]),
        deckungsbeitrag_eur=_geld(total["db"]),
    )
    return NachkalkulationResponse(
        zeitraum_von=anfrage.zeitraum_von,
        zeitraum_bis=anfrage.zeitraum_bis,
        gruppen=gruppen_liste,
        summen=summen,
        warnungen=warnungen,
    )
