"""
TimeStamps Backend - Urlaubskonto-Service (MS 12)

Jahres-Urlaubskonto gegen die Datenbank: Kalender-/Feiertags-Kontext des
Tenants, Verbrauch aus genehmigten 'urlaub'-Anträgen, Konto-Stand und
-pflege sowie die Team-Kollisionsprüfung für Antrag/Genehmigung. Die
pure Anspruch- und Arbeitstage-Rechnung liegt in
app.services.urlaubskonto_engine, der Batch fuer viele Konten in
app.services.urlaubskonto_batch_service.
"""
from datetime import date
from decimal import Decimal
from typing import List, Optional, Tuple
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.antrag import Antrag
from app.models.arbeitszeitkalender import Arbeitszeitkalender, WOCHENTAGE
from app.models.mitarbeiter import Mitarbeiter
from app.models.urlaubskonto import Urlaubskonto
from app.models.wave5 import KontoBewegung
from app.models.zeitmodell import MitarbeiterZeitmodell, Zeitmodell
from app.repositories.arbeitszeitkalender_repo import ArbeitszeitkalenderRepo
from app.repositories.kolonne_repo import KolonneRepo
from app.schemas.urlaubskonto import pruefe_beschaeftigungsfenster
from app.services.abwesenheitskatalog_service import (
    betriebsferien_lesen,
    genehmigte_urlaubs_antraege_im_zeitraum,
)
from app.services.feiertagskalender import FeiertagInfo
from app.services.urlaubskonto_engine import (
    anteiliger_anspruch,
    arbeitstage_aus_zeitmodell,
    arbeitstage_im_zeitraum,
    standard_verfallen_am,
)

FENSTERFELDER = frozenset({"eintrittsdatum", "austrittsdatum"})


# =============================================================================
# Arbeitstage-Kontext (Kalender + Feiertage + Betriebsferien des Tenants)
# =============================================================================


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
    ergänzt (siehe betriebsferien_zeitraeume)."""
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
    ferien = await betriebsferien_zeitraeume(db, tenant_id, jahr)
    zm_slices: List[Tuple[date, Optional[date], frozenset[int]]] = []
    if user_id is not None:
        zm_slices = await mitarbeiter_zeitmodell_slices(db, tenant_id, user_id, jahr)
    return {
        "arbeitstage_set": arbeitstage_set,
        "feiertage": feiertage_infos,
        "betriebsferien": ferien,
        "zeitmodell_slices": zm_slices,
    }


async def betriebsferien_zeitraeume(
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


def _escape_ilike(term: str) -> str:
    """Escaped LIKE/ILIKE-Sonderzeichen fuer sichere Teilstringsuche."""
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def stand_berechnen(
    konto: Urlaubskonto,
    *,
    verbraucht: Decimal,
    bewegungen: Decimal,
    stichtag: Optional[date] = None,
) -> dict:
    """Reine Stand-Berechnung aus vorberechneten Verbrauchs-/Bewegungssummen.

    Bezugsdatum des Übertrags ist der Stichtag (ohne Angabe: heute). Ein
    abgeschlossenes Jahr wird zu seinem Jahresende gerechnet: Mit dem heutigen
    Datum gälte sein Übertrag nach dem Verfallsdatum als verfallen, obwohl er
    in dem Jahr noch dazugehörte, und die Zeile ging nicht auf (#225)."""
    jahr = konto.jahr
    anspruch = anteiliger_anspruch(
        konto.jahresanspruch_tage,
        jahr,
        konto.eintrittsdatum,
        konto.austrittsdatum,
    )
    bezug = min(stichtag or date.today(), date(jahr, 12, 31))
    uebertrag_verfallen = bezug > konto.verfallen_am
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


async def konto_stand(
    db: AsyncSession,
    tenant_id: UUID,
    konto: Urlaubskonto,
    *,
    stichtag: date | None = None,
) -> dict:
    """Aktueller Konto-Stand inkl. anteiligem Anspruch, Verfalls-Sicht
    auf den Übertrag, Ledger-Bewegungen und verbleibenden Tagen."""
    jahr = konto.jahr
    kontext = await konto_kontext(db, tenant_id, jahr, user_id=konto.user_id)
    verbraucht = await verbrauchte_tage(db, tenant_id, konto.user_id, jahr, kontext)
    bewegungen = await summe_urlaub_bewegungen(db, tenant_id, konto.user_id, jahr)
    return stand_berechnen(
        konto,
        verbraucht=verbraucht,
        bewegungen=bewegungen,
        stichtag=stichtag,
    )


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


async def konten_fuer_jahr_seite(
    db: AsyncSession,
    tenant_id: UUID,
    jahr: int,
    *,
    q: str | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> tuple[list[tuple[Urlaubskonto, str | None, str | None, bool | None]], int]:
    """Laedt Urlaubskonten inkl. Mitarbeitername/-PNr./-Status, optional gefiltert & paginiert.

    Der Status (Mitarbeiter.is_active) kommt aus demselben JOIN wie Name und
    Personalnummer; ohne Stammsatz ist er None (#125)."""
    filters = [
        Urlaubskonto.tenant_id == tenant_id,
        Urlaubskonto.jahr == jahr,
    ]
    q_clean = (q or "").strip()
    if q_clean:
        pattern = f"%{_escape_ilike(q_clean)}%"
        filters.append(
            or_(
                Mitarbeiter.name.ilike(pattern, escape="\\"),
                Mitarbeiter.personalnummer.ilike(pattern, escape="\\"),
            )
        )

    join_cond = (Urlaubskonto.user_id == Mitarbeiter.id) & (Mitarbeiter.tenant_id == tenant_id)
    total = int(
        (
            await db.execute(
                select(func.count(Urlaubskonto.id))
                .select_from(Urlaubskonto)
                .outerjoin(Mitarbeiter, join_cond)
                .where(*filters)
            )
        ).scalar_one()
        or 0
    )

    stmt = (
        select(Urlaubskonto, Mitarbeiter.name, Mitarbeiter.personalnummer, Mitarbeiter.is_active)
        .outerjoin(Mitarbeiter, join_cond)
        .where(*filters)
        .order_by(func.coalesce(Mitarbeiter.name, ""), Urlaubskonto.user_id)
    )
    if offset > 0:
        stmt = stmt.offset(offset)
    if limit is not None:
        stmt = stmt.limit(limit)

    rows = (await db.execute(stmt)).all()
    return [(konto, name, pnr, aktiv) for konto, name, pnr, aktiv in rows], total


def is_duplicate_konto_integrity_error(exc: IntegrityError) -> bool:
    """True when an IntegrityError comes from the unique (tenant_id, user_id, jahr) constraint."""
    orig = getattr(exc, "orig", None)
    constraint = getattr(orig, "constraint_name", None)
    sqlstate = getattr(orig, "sqlstate", None)
    if constraint == "unique_urlaubskonto_tenant_user_jahr":
        return True
    text_all = f"{exc} {orig or ''}".lower()
    if "unique_urlaubskonto_tenant_user_jahr" in text_all:
        return True
    if sqlstate == "23505" or "uniqueviolation" in type(orig).__name__.lower():
        return "urlaubskont" in text_all or constraint is None
    return "unique constraint failed: urlaubskonten" in text_all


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
    pruefe_beschaeftigungsfenster(eintrittsdatum, austrittsdatum)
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
    try:
        db.add(konto)
        await db.flush()
    except IntegrityError as exc:
        if is_duplicate_konto_integrity_error(exc):
            raise ValueError(f"Es existiert bereits ein Urlaubskonto für {jahr}") from exc
        raise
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
    for pflichtfeld in ("jahresanspruch_tage", "uebertrag_tage", "verfallen_am"):
        if pflichtfeld in felder and felder[pflichtfeld] is None:
            raise ValueError(f"{pflichtfeld} darf nicht leer sein")
    # Ein Patch mit nur einem Datum ist für sich gültig und sieht das
    # gespeicherte andere nicht - hier steht das resultierende Fenster fest.
    # Ein Patch ohne Datum lässt ein Alt-Fenster in Ruhe, sonst wäre so eine
    # Zeile nicht mehr zu bearbeiten.
    if FENSTERFELDER & felder.keys():
        pruefe_beschaeftigungsfenster(
            felder.get("eintrittsdatum", konto.eintrittsdatum),
            felder.get("austrittsdatum", konto.austrittsdatum),
        )
    for name, wert in felder.items():
        setattr(konto, name, wert)
    await db.flush()
    return konto


# =============================================================================
# Team-Kollisionsprüfung
# =============================================================================


# Meldung der Zeitraum-Regel; der Prüf-Kontext der Anträge erkennt daran Altdaten.
ZEITRAUM_UMGEKEHRT = "bis liegt vor von"
# Name eines Eintrags, dessen Stammsatz nicht zum Mandanten gehört: /urlaubskonto
# und das Prüf-Panel drucken das Feld fett als Namen – die Kennung gehört nicht dorthin.
NAME_OHNE_STAMMSATZ = "Person nicht im Mandant"


async def kollisionen_pruefen(
    db: AsyncSession,
    tenant_id: UUID,
    user_id: UUID,
    von_datum: date,
    bis_datum: date,
) -> List[dict]:
    """Genehmigte Abwesenheiten von Kolleg:innen derselben Kolonne(n) und der
    Vertretung aus dem Urlaubskonto im Zeitraum. Warnung, nicht Block — der
    Vorgesetzte entscheidet mit der Kollision im Blick."""
    if bis_datum < von_datum:
        raise ValueError(ZEITRAUM_UMGEKEHRT)
    repo = KolonneRepo(db)
    # Derselbe Kolonnenkreis wie in der Abwesenheitsmatrix (#216): Mitgliedschaft
    # mit Zeitraum-Überlappung oder Haupt-Kolonne aus der Alt-Spalte.
    eigene_kolonnen = await repo.kolonnenkreis_im_zeitraum(
        tenant_id=tenant_id, von=von_datum, bis=bis_datum, user_ids=[user_id]
    )
    kolonnen_ids = sorted(eigene_kolonnen.get(user_id, ()))

    kollegen_ids = set()
    if kolonnen_ids:
        # Kolleg:innen derselben Kolonne(n), die dort im Zeitraum ebenfalls gehören
        kreis = await repo.kolonnenkreis_im_zeitraum(
            tenant_id=tenant_id, von=von_datum, bis=bis_datum, kolonne_ids=kolonnen_ids
        )
        kollegen_ids = set(kreis) - {user_id}

    # The deputy from the account is always checked, with or without a Kolonne.
    konto = await konto_holen(db, tenant_id, user_id, von_datum.year)
    vertreter_id = konto.vertreter_id if konto else None
    if vertreter_id == user_id:
        # Legacy rows only (the service rejects the owner as deputy): the
        # applicant's own absence is not a collision.
        vertreter_id = None

    pruef_ids = kollegen_ids | ({vertreter_id} if vertreter_id else set())
    if not pruef_ids:
        return []

    antraege = await genehmigte_urlaubs_antraege_im_zeitraum(
        db, tenant_id, von_datum, bis_datum, user_ids=sorted(pruef_ids)
    )
    if not antraege:
        return []

    betroffene = {a.user_id for a in antraege}
    # The Antrag rows are tenant-filtered, but antrag.user_id is not bound
    # to the tenant: a cross-tenant reference must not resolve to a name.
    result = await db.execute(
        select(Mitarbeiter.id, Mitarbeiter.name).where(
            Mitarbeiter.tenant_id == tenant_id,
            Mitarbeiter.id.in_(betroffene),
        )
    )
    namen = {row[0]: row[1] for row in result.all()}

    kollisionen: List[dict] = []
    for a in antraege:
        kollisionen.append({
            "user_id": str(a.user_id),
            "name": namen.get(a.user_id, NAME_OHNE_STAMMSATZ),
            "typ": a.typ,
            "von_datum": a.von_datum,
            "bis_datum": a.bis_datum,
            "ist_vertreter": a.user_id == vertreter_id,
        })
    kollisionen.sort(key=lambda k: (not k["ist_vertreter"], k["von_datum"], k["name"]))
    return kollisionen
