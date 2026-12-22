"""
TimeStamps Backend - Urlaubskonto-Batch-Service (MS 12, #124)

Live-Staende fuer viele Urlaubskonten in O(1) SQL-Queries: Kalender,
Feiertage, Betriebsferien, Zeitmodell-Slices, genehmigte Urlaubsantraege
und Ledger-Summen werden einmalig je Gruppe geladen statt je Konto
(N+1). Der Einzelkontext und die Stand-Formel liegen in
app.services.urlaubskonto_service.
"""
from collections.abc import Sequence
from datetime import date
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.antrag import Antrag
from app.models.arbeitszeitkalender import WOCHENTAGE
from app.models.urlaubskonto import Urlaubskonto
from app.models.wave5 import KontoBewegung
from app.models.zeitmodell import MitarbeiterZeitmodell, Zeitmodell
from app.repositories.arbeitszeitkalender_repo import ArbeitszeitkalenderRepo
from app.services.feiertagskalender import FeiertagInfo
from app.services.urlaubskonto_engine import (
    arbeitstage_aus_zeitmodell,
    arbeitstage_im_zeitraum,
)
from app.services.urlaubskonto_service import (
    betriebsferien_zeitraeume,
    stand_berechnen,
)

# Vorbelegte Werte von auessen (z. B. Matrix) vom "nicht gesetzt" unterscheiden.
_UNSET = object()


async def konten_staende_batch(
    db: AsyncSession,
    tenant_id: UUID,
    konten: Sequence[Urlaubskonto],
    *,
    jahr: int | None = None,
    stichtag: date | None = None,
    arbeitstage_set: object = _UNSET,
    feiertage: object = _UNSET,
    betriebsferien: object = _UNSET,
) -> dict[UUID, dict]:
    """Berechnet Live-Staende fuer beliebig viele Urlaubskonten in O(1) SQL-Queries.

    Statt N * 6 Einzelqueries (N+1) werden Kalender, Feiertage, Betriebsferien,
    Mitarbeiter-Zeitmodelle, genehmigte Urlaubsantraege und Ledger-Summen
    einmalig im Batch geladen. Rueckgabe: {user_id: stand_dict}.
    """
    if not konten:
        return {}

    eff_jahr = jahr if jahr is not None else konten[0].jahr
    jahres_anfang, jahres_ende = date(eff_jahr, 1, 1), date(eff_jahr, 12, 31)
    user_ids = list({k.user_id for k in konten})

    repo = ArbeitszeitkalenderRepo(db)
    if arbeitstage_set is _UNSET:
        kalender = await repo.get_kalender(tenant_id=tenant_id)
        eff_arbeitstage: frozenset[int] | None = (
            frozenset(WOCHENTAGE.index(k) for k in kalender.arbeitstage_liste)
            if kalender is not None
            else None
        )
    else:
        eff_arbeitstage = arbeitstage_set  # type: ignore[assignment]

    if feiertage is _UNSET:
        raw_feiertage = await repo.list_feiertage(tenant_id=tenant_id)
        eff_feiertage = [
            FeiertagInfo(f.datum, f.bezeichnung or "Feiertag", f.halber_tag)
            for f in raw_feiertage
            if f.datum.year == eff_jahr
        ]
    else:
        eff_feiertage = list(feiertage)  # type: ignore[arg-type]

    if betriebsferien is _UNSET:
        eff_ferien = await betriebsferien_zeitraeume(db, tenant_id, eff_jahr)
    else:
        eff_ferien = list(betriebsferien)  # type: ignore[arg-type]

    # 1) Mitarbeiter-Zeitmodell-Slices fuer alle betroffenen user_ids
    zm_res = await db.execute(
        select(
            MitarbeiterZeitmodell.mitarbeiter_id,
            MitarbeiterZeitmodell.gueltig_von,
            MitarbeiterZeitmodell.gueltig_bis,
            Zeitmodell.konfiguration,
            Zeitmodell.regelwerk,
        )
        .join(Zeitmodell, MitarbeiterZeitmodell.zeitmodell_id == Zeitmodell.id)
        .where(
            MitarbeiterZeitmodell.tenant_id == tenant_id,
            MitarbeiterZeitmodell.mitarbeiter_id.in_(user_ids),
            MitarbeiterZeitmodell.gueltig_von <= jahres_ende,
            (MitarbeiterZeitmodell.gueltig_bis.is_(None))
            | (MitarbeiterZeitmodell.gueltig_bis >= jahres_anfang),
        )
        .order_by(MitarbeiterZeitmodell.mitarbeiter_id, MitarbeiterZeitmodell.gueltig_von)
    )
    slices_by_user: dict[UUID, list[tuple[date, date | None, frozenset[int]]]] = {}
    zm_all = getattr(zm_res, "all", None)
    if callable(zm_all):
        for uid, gueltig_von, gueltig_bis, konfig, regelwerk in zm_all():
            tage_set = arbeitstage_aus_zeitmodell(konfig, regelwerk)
            if tage_set is not None:
                slices_by_user.setdefault(uid, []).append((gueltig_von, gueltig_bis, tage_set))

    # 2) Genehmigte Urlaubsantraege im Jahr fuer alle user_ids
    antraege_res = await db.execute(
        select(Antrag).where(
            Antrag.tenant_id == tenant_id,
            Antrag.user_id.in_(user_ids),
            Antrag.typ == "urlaub",
            Antrag.status == "genehmigt",
            Antrag.von_datum <= jahres_ende,
            Antrag.bis_datum >= jahres_anfang,
        )
    )
    antraege_by_user: dict[UUID, list[Antrag]] = {}
    for antrag in antraege_res.scalars().all():
        antraege_by_user.setdefault(antrag.user_id, []).append(antrag)

    # 3) Ledger-Bewegungen aggregiert je user_id (eine SQL-SUM/GROUP-BY-Query)
    bewegungen_by_user: dict[UUID, Decimal] = {}
    bew_res = await db.execute(
        select(
            KontoBewegung.user_id,
            func.coalesce(func.sum(KontoBewegung.betrag), 0),
        )
        .where(
            KontoBewegung.tenant_id == tenant_id,
            KontoBewegung.user_id.in_(user_ids),
            KontoBewegung.konto_typ == "urlaub",
            KontoBewegung.periode_jahr == eff_jahr,
        )
        .group_by(KontoBewegung.user_id)
    )
    bew_all = getattr(bew_res, "all", None)
    if callable(bew_all):
        for uid, betrag_sum in bew_all():
            if betrag_sum is not None:
                bewegungen_by_user[uid] = Decimal(str(betrag_sum))

    out: dict[UUID, dict] = {}
    for konto in konten:
        kontext = {
            "arbeitstage_set": eff_arbeitstage,
            "feiertage": eff_feiertage,
            "betriebsferien": eff_ferien,
            "zeitmodell_slices": slices_by_user.get(konto.user_id, ()),
        }
        verbraucht = Decimal(0)
        for antrag in antraege_by_user.get(konto.user_id, ()):
            teil_von = max(antrag.von_datum, jahres_anfang)
            teil_bis = min(antrag.bis_datum, jahres_ende)
            verbraucht += arbeitstage_im_zeitraum(teil_von, teil_bis, kontext)

        bewegungen = bewegungen_by_user.get(konto.user_id, Decimal(0))
        out[konto.user_id] = stand_berechnen(
            konto,
            verbraucht=verbraucht,
            bewegungen=bewegungen,
            stichtag=stichtag,
        )
    return out
