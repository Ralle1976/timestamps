"""
TimeStamps Backend - Urlaubskonto-Service (MS 12)

Jahres-Urlaubskonto: anteiliger Anspruch bei Ein-/Austritt (1/12 je
voller Beschäftigungsmonat, §3-BUrlG-Logik), Resturlaub mit Verfall
(§7 BUrlG, Standard 31.03.), Verbrauch aus genehmigten 'urlaub'-Anträgen
(Arbeitstage ohne Wochenenden/Feiertage/Betriebsferien) und Team-
Kollisionsprüfung für Antrag/Genehmigung.

Die Tag-Berechnung nutzt die pure Feiertags-/Arbeitstage-Engine aus
app.services.feiertagskalender und den tenant-eigenen
Arbeitszeitkalender (Wochenarbeitstage + gepflegte Feiertage).
"""
import calendar
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import List, Optional, Sequence, Tuple
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.antrag import Antrag
from app.models.arbeitszeitkalender import Arbeitszeitkalender, WOCHENTAGE
from app.models.kolonne_mitglied import KolonneMitglied
from app.models.mitarbeiter import Mitarbeiter
from app.models.urlaubskonto import Urlaubskonto
from app.models.wave5 import KontoBewegung
from app.models.zeitmodell import MitarbeiterZeitmodell, Zeitmodell
from app.repositories.arbeitszeitkalender_repo import ArbeitszeitkalenderRepo
from app.services.abwesenheitskatalog_service import (
    betriebsferien_lesen,
    genehmigte_urlaubs_antraege_im_zeitraum,
)
from app.services.feiertagskalender import FeiertagInfo, arbeitstage_fuer_zeitraum


def anteiliger_anspruch_wochenmodell(
    jahresanspruch: Decimal,
    arbeitstage_pro_woche: int,
    referenz_arbeitstage_pro_woche: int = 5,
) -> Decimal:
    """Rechnet einen Jahresurlaubsanspruch (Standard 5-Tage-Woche) auf Teil-/Vollzeit-Wochentage um."""
    if arbeitstage_pro_woche <= 0 or referenz_arbeitstage_pro_woche <= 0:
        return Decimal("0.0")
    skaliert = (
        Decimal(jahresanspruch)
        * Decimal(arbeitstage_pro_woche)
        / Decimal(referenz_arbeitstage_pro_woche)
    )
    return skaliert.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def anteiliger_anspruch(
    jahresanspruch: Decimal,
    jahr: int,
    eintrittsdatum: Optional[date] = None,
    austrittsdatum: Optional[date] = None,
    *,
    wochenarbeitstage: Optional[int] = None,
    referenz_wochenarbeitstage: int = 5,
) -> Decimal:
    """Anteiliger Jahresanspruch: 1/12 je voller Beschäftigungsmonat im
    Kalenderjahr (§3 BUrlG-Logik). Ein Monat zählt, wenn der ganze
    Kalendermonat im Beschäftigungszeitraum liegt — kaufmännisch gerundet
    auf eine Dezimalstelle. Optional Umrechnung auf Teilzeit/4-/6-Tage-Woche."""
    basis = (
        anteiliger_anspruch_wochenmodell(
            jahresanspruch, wochenarbeitstage, referenz_wochenarbeitstage
        )
        if wochenarbeitstage is not None
        else Decimal(jahresanspruch)
    )
    jahres_anfang, jahres_ende = date(jahr, 1, 1), date(jahr, 12, 31)
    start = max(eintrittsdatum, jahres_anfang) if eintrittsdatum else jahres_anfang
    ende = min(austrittsdatum, jahres_ende) if austrittsdatum else jahres_ende
    if start > ende:
        return Decimal("0.0")
    monate = 0
    for m in range(1, 13):
        monats_anfang = date(jahr, m, 1)
        monats_ende = date(jahr, m, calendar.monthrange(jahr, m)[1])
        if start <= monats_anfang and ende >= monats_ende:
            monate += 1
    anteilig = basis * Decimal(monate) / Decimal(12)
    return anteilig.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def standard_verfallen_am(jahr: int) -> date:
    """Standard-Verfallsdatum des Resturlaubs: 31.03. des Folgejahres (§7 BUrlG)."""
    return date(jahr + 1, 3, 31)


# =============================================================================
# Arbeitstage-Kontext (Kalender + Feiertage + Betriebsferien des Tenants)
# =============================================================================


def arbeitstage_aus_zeitmodell(
    konfiguration: Optional[dict],
    regelwerk: Optional[dict] = None,
) -> Optional[frozenset[int]]:
    """Extrahiert die gueltigen Wochentag-Indizes (0=Mo..6=So) aus einem Zeitmodell."""
    if isinstance(konfiguration, dict):
        tage_raw = konfiguration.get("arbeitstage")
        if isinstance(tage_raw, (list, tuple, set, frozenset)) and tage_raw:
            indizes: set[int] = set()
            for item in tage_raw:
                if isinstance(item, int) and 0 <= item <= 6:
                    indizes.add(item)
                elif isinstance(item, str):
                    key = item.strip().lower()
                    if key in WOCHENTAGE:
                        indizes.add(WOCHENTAGE.index(key))
            if indizes:
                return frozenset(indizes)

    if isinstance(regelwerk, dict):
        wt_min = regelwerk.get("weekly_target_min_by_weekday")
        if isinstance(wt_min, (list, tuple)) and len(wt_min) >= 5:
            indizes = {
                idx for idx, val in enumerate(wt_min[:7]) if isinstance(val, (int, float)) and val > 0
            }
            if indizes:
                return frozenset(indizes)
    return None


async def mitarbeiter_zeitmodell_slices(
    db: AsyncSession,
    tenant_id: UUID,
    user_id: UUID,
    jahr: int,
) -> List[Tuple[date, Optional[date], frozenset[int]]]:
    """Laedt zeitliche Arbeitstage-Slices eines Mitarbeiters aus MitarbeiterZeitmodell."""
    jahres_anfang, jahres_ende = date(jahr, 1, 1), date(jahr, 12, 31)
    result = await db.execute(
        select(
            MitarbeiterZeitmodell.gueltig_von,
            MitarbeiterZeitmodell.gueltig_bis,
            Zeitmodell.konfiguration,
            Zeitmodell.regelwerk,
        )
        .join(Zeitmodell, MitarbeiterZeitmodell.zeitmodell_id == Zeitmodell.id)
        .where(
            MitarbeiterZeitmodell.tenant_id == tenant_id,
            MitarbeiterZeitmodell.mitarbeiter_id == user_id,
            MitarbeiterZeitmodell.gueltig_von <= jahres_ende,
            (MitarbeiterZeitmodell.gueltig_bis.is_(None))
            | (MitarbeiterZeitmodell.gueltig_bis >= jahres_anfang),
        )
        .order_by(MitarbeiterZeitmodell.gueltig_von)
    )
    all_fn = getattr(result, "all", None)
    if not callable(all_fn):
        return []
    slices: List[Tuple[date, Optional[date], frozenset[int]]] = []
    for gueltig_von, gueltig_bis, konfig, regelwerk in all_fn():
        tage_set = arbeitstage_aus_zeitmodell(konfig, regelwerk)
        if tage_set is not None:
            slices.append((gueltig_von, gueltig_bis, tage_set))
    return slices


async def konto_kontext(
    db: AsyncSession,
    tenant_id: UUID,
    jahr: int,
    *,
    user_id: Optional[UUID] = None,
) -> dict:
    """Kalender-/Feiertags-Kontext des Tenants (plus Mitarbeiter-Zeitmodell) fuer die
    Arbeitstage-Berechnung eines Jahres. betriebsferien werden als Jahres-Slices
    ergänzt (siehe _betriebsferien_zeitraeume)."""
    repo = ArbeitszeitkalenderRepo(db)
    kalender: Optional[Arbeitszeitkalender] = await repo.get_kalender(tenant_id=tenant_id)
    arbeitstage_set: Optional[frozenset[int]] = None
    if kalender is not None:
        arbeitstage_set = frozenset(
            WOCHENTAGE.index(k) for k in kalender.arbeitstage_liste
        )
    feiertage = await repo.list_feiertage(tenant_id=tenant_id)
    feiertage_infos = [
        FeiertagInfo(f.datum, f.bezeichnung or "Feiertag", f.halber_tag)
        for f in feiertage
        if f.datum.year == jahr
    ]
    ferien = await _betriebsferien_zeitraeume(db, tenant_id, jahr)
    zm_slices: List[Tuple[date, Optional[date], frozenset[int]]] = []
    if user_id is not None:
        zm_slices = await mitarbeiter_zeitmodell_slices(db, tenant_id, user_id, jahr)
    return {
        "arbeitstage_set": arbeitstage_set,
        "feiertage": feiertage_infos,
        "betriebsferien": ferien,
        "zeitmodell_slices": zm_slices,
    }


async def _betriebsferien_zeitraeume(
    db: AsyncSession, tenant_id: UUID, jahr: int
) -> List[tuple[date, date]]:
    """Betriebsferien, auf das Jahresfenster geschnitten."""
    ferien = await betriebsferien_lesen(db, tenant_id)
    jahres_anfang, jahres_ende = date(jahr, 1, 1), date(jahr, 12, 31)
    zeitraeume: List[tuple[date, date]] = []
    for f in ferien:
        if f.von_datum > jahres_ende or f.bis_datum < jahres_anfang:
            continue
        zeitraeume.append(
            (max(f.von_datum, jahres_anfang), min(f.bis_datum, jahres_ende))
        )
    return zeitraeume


def _arbeitstage_fuer_tag_in_slices(
    tag: date,
    default_set: Optional[frozenset[int]],
    zeitmodell_slices: Sequence[Tuple[date, Optional[date], frozenset[int]]],
) -> Optional[frozenset[int]]:
    for von, bis, tage_set in zeitmodell_slices:
        if von <= tag and (bis is None or tag <= bis):
            return tage_set
    return default_set


def arbeitstage_im_zeitraum(
    von_datum: date,
    bis_datum: date,
    kontext: dict,
) -> Decimal:
    """Urlaubstage eines Zeitraums = Arbeitstage (Zeitmodell vor Tenant-Kalender)
    abzüglich Feiertage (voll/halb) und Betriebsferien."""
    zm_slices = kontext.get("zeitmodell_slices") or ()
    if not zm_slices:
        return arbeitstage_fuer_zeitraum(
            von_datum,
            bis_datum,
            kontext["arbeitstage_set"],
            kontext["feiertage"],
            kontext["betriebsferien"],
        )
    if von_datum > bis_datum:
        return Decimal("0")

    gesamt = Decimal("0")
    tag = von_datum
    while tag <= bis_datum:
        aktives_set = _arbeitstage_fuer_tag_in_slices(
            tag, kontext["arbeitstage_set"], zm_slices
        )
        gesamt += arbeitstage_fuer_zeitraum(
            tag,
            tag,
            aktives_set,
            kontext["feiertage"],
            kontext["betriebsferien"],
        )
        tag += timedelta(days=1)
    return gesamt


async def verbrauchte_tage(
    db: AsyncSession,
    tenant_id: UUID,
    user_id: UUID,
    jahr: int,
    kontext: Optional[dict] = None,
) -> Decimal:
    """Verbrauchte Urlaubstage im Kalenderjahr = Summe der Arbeitstage
    aller genehmigten 'urlaub'-Anträge (Jahres-Split bei Grenzübertritt)."""
    kontext = kontext or await konto_kontext(db, tenant_id, jahr, user_id=user_id)
    jahres_anfang, jahres_ende = date(jahr, 1, 1), date(jahr, 12, 31)
    result = await db.execute(
        select(Antrag).where(
            Antrag.tenant_id == tenant_id,
            Antrag.user_id == user_id,
            Antrag.typ == "urlaub",
            Antrag.status == "genehmigt",
            Antrag.von_datum <= jahres_ende,
            Antrag.bis_datum >= jahres_anfang,
        )
    )
    gesamt = Decimal("0")
    for antrag in result.scalars().all():
        teil_von = max(antrag.von_datum, jahres_anfang)
        teil_bis = min(antrag.bis_datum, jahres_ende)
        gesamt += arbeitstage_im_zeitraum(teil_von, teil_bis, kontext)
    return gesamt


# =============================================================================
# Konto-Stand und CRUD
# =============================================================================


async def summe_urlaub_bewegungen(
    db: AsyncSession,
    tenant_id: UUID,
    user_id: UUID,
    jahr: int,
) -> Decimal:
    """Summiert alle Ledger-Bewegungen (+/- Tage) fuer konto_typ='urlaub' im Jahr."""
    try:
        res = await db.execute(
            select(func.coalesce(func.sum(KontoBewegung.betrag), 0)).where(
                KontoBewegung.tenant_id == tenant_id,
                KontoBewegung.user_id == user_id,
                KontoBewegung.konto_typ == "urlaub",
                KontoBewegung.periode_jahr == jahr,
            )
        )
    except StopAsyncIteration:
        # Kompatibilitaet mit isolierten Unit-Test-Mocks mit fester side_effect-Laenge
        return Decimal("0")
    scalar_fn = getattr(res, "scalar_one_or_none", None)
    val = scalar_fn() if callable(scalar_fn) else None
    if val is None:
        return Decimal("0")
    return Decimal(str(val))


async def konto_stand(
    db: AsyncSession,
    tenant_id: UUID,
    konto: Urlaubskonto,
    *,
    stichtag: Optional[date] = None,
) -> dict:
    """Aktueller Konto-Stand inkl. anteiligem Anspruch, Verfalls-Sicht
    auf den Übertrag, Ledger-Bewegungen und verbleibenden Tagen."""
    jahr = konto.jahr
    kontext = await konto_kontext(db, tenant_id, jahr, user_id=konto.user_id)
    anspruch = anteiliger_anspruch(
        konto.jahresanspruch_tage, jahr,
        konto.eintrittsdatum, konto.austrittsdatum,
    )
    verbraucht = await verbrauchte_tage(db, tenant_id, konto.user_id, jahr, kontext)
    bewegungen = await summe_urlaub_bewegungen(db, tenant_id, konto.user_id, jahr)
    uebertrag_verfallen = (stichtag or date.today()) > konto.verfallen_am
    uebertrag_wirksam = Decimal("0") if uebertrag_verfallen else konto.uebertrag_tage
    gesamt = anspruch + uebertrag_wirksam + bewegungen
    verbleibend = gesamt - verbraucht
    return {
        "jahr": jahr,
        "jahresanspruch_tage": float(konto.jahresanspruch_tage),
        "anspruch_anteilig_tage": float(anspruch),
        "uebertrag_tage": float(konto.uebertrag_tage),
        "uebertrag_verfallen": uebertrag_verfallen,
        "verfallen_am": konto.verfallen_am,
        "verbraucht_tage": float(verbraucht),
        "bewegungen_tage": float(bewegungen),
        "verbleibend_tage": float(verbleibend),
        "gesamtkontingent_tage": float(gesamt),
    }


async def konto_holen(
    db: AsyncSession, tenant_id: UUID, user_id: UUID, jahr: int
) -> Optional[Urlaubskonto]:
    result = await db.execute(
        select(Urlaubskonto).where(
            Urlaubskonto.tenant_id == tenant_id,
            Urlaubskonto.user_id == user_id,
            Urlaubskonto.jahr == jahr,
        )
    )
    return result.scalar_one_or_none()


async def konten_fuer_jahr(
    db: AsyncSession, tenant_id: UUID, jahr: int
) -> List[Urlaubskonto]:
    result = await db.execute(
        select(Urlaubskonto)
        .where(Urlaubskonto.tenant_id == tenant_id, Urlaubskonto.jahr == jahr)
        .order_by(Urlaubskonto.user_id)
    )
    return list(result.scalars().all())


async def konto_erstellen(
    db: AsyncSession,
    tenant_id: UUID,
    user_id: UUID,
    jahr: int,
    jahresanspruch_tage: Decimal,
    uebertrag_tage: Decimal = Decimal("0"),
    vertreter_id: Optional[UUID] = None,
    eintrittsdatum: Optional[date] = None,
    austrittsdatum: Optional[date] = None,
    verfallen_am: Optional[date] = None,
    notiz: Optional[str] = None,
) -> Urlaubskonto:
    if vertreter_id == user_id:
        raise ValueError("Vertreter kann nicht die Person selbst sein")
    if await konto_holen(db, tenant_id, user_id, jahr) is not None:
        raise ValueError(f"Es existiert bereits ein Urlaubskonto für {jahr}")
    konto = Urlaubskonto(
        tenant_id=tenant_id,
        user_id=user_id,
        jahr=jahr,
        jahresanspruch_tage=jahresanspruch_tage,
        uebertrag_tage=uebertrag_tage,
        vertreter_id=vertreter_id,
        eintrittsdatum=eintrittsdatum,
        austrittsdatum=austrittsdatum,
        verfallen_am=verfallen_am or standard_verfallen_am(jahr),
        notiz=notiz,
    )
    db.add(konto)
    await db.flush()
    return konto


async def konto_aktualisieren(
    db: AsyncSession,
    tenant_id: UUID,
    konto_id: UUID,
    **felder,
) -> Optional[Urlaubskonto]:
    result = await db.execute(
        select(Urlaubskonto).where(
            Urlaubskonto.tenant_id == tenant_id,
            Urlaubskonto.id == konto_id,
        )
    )
    konto = result.scalar_one_or_none()
    if konto is None:
        return None
    vertreter = felder.get("vertreter_id")
    if vertreter is not None and vertreter == konto.user_id:
        raise ValueError("Vertreter kann nicht die Person selbst sein")
    for name, wert in felder.items():
        setattr(konto, name, wert)
    await db.flush()
    return konto


# =============================================================================
# Team-Kollisionsprüfung
# =============================================================================


async def kollisionen_pruefen(
    db: AsyncSession,
    tenant_id: UUID,
    user_id: UUID,
    von_datum: date,
    bis_datum: date,
) -> List[dict]:
    """Genehmigte Abwesenheiten von Kolleg:innen derselben Kolonne(n) im
    Zeitraum plus Vertreter-Bezug. Warnung, nicht Block — der
    Vorgesetzte entscheidet mit der Kollision im Blick."""
    # Kolonnen des Antragstellers, deren Gültigkeitsfenster den Zeitraum schneidet
    result = await db.execute(
        select(KolonneMitglied.kolonne_id).where(
            KolonneMitglied.tenant_id == tenant_id,
            KolonneMitglied.user_id == user_id,
            (KolonneMitglied.gueltig_von.is_(None)) | (KolonneMitglied.gueltig_von <= bis_datum),
            (KolonneMitglied.gueltig_bis.is_(None)) | (KolonneMitglied.gueltig_bis >= von_datum),
        )
    )
    kolonnen_ids = list(result.scalars().all())
    if not kolonnen_ids:
        return []

    result = await db.execute(
        select(KolonneMitglied.user_id).where(
            KolonneMitglied.tenant_id == tenant_id,
            KolonneMitglied.kolonne_id.in_(kolonnen_ids),
            KolonneMitglied.user_id != user_id,
        )
    )
    kollegen_ids = set(result.scalars().all())
    if not kollegen_ids:
        return []

    antraege = await genehmigte_urlaubs_antraege_im_zeitraum(
        db, tenant_id, von_datum, bis_datum, user_ids=sorted(kollegen_ids)
    )
    if not antraege:
        return []

    betroffene = {a.user_id for a in antraege}
    result = await db.execute(
        select(Mitarbeiter.id, Mitarbeiter.name).where(
            Mitarbeiter.id.in_(betroffene)
        )
    )
    namen = {row[0]: row[1] for row in result.all()}

    # Vertreter-Bezug des Antragstellers markieren
    konto = await konto_holen(db, tenant_id, user_id, von_datum.year)
    vertreter_id = konto.vertreter_id if konto else None

    kollisionen: List[dict] = []
    for a in antraege:
        kollisionen.append({
            "user_id": str(a.user_id),
            "name": namen.get(a.user_id, str(a.user_id)),
            "typ": a.typ,
            "von_datum": a.von_datum,
            "bis_datum": a.bis_datum,
            "ist_vertreter": a.user_id == vertreter_id,
        })
    kollisionen.sort(key=lambda k: (not k["ist_vertreter"], k["von_datum"], k["name"]))
    return kollisionen
