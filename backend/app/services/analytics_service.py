"""
TimeStamps Backend - Analytics-Service (DB-Zugriff + Scope)

Laedt arbeitstag-Zeilen strikt tenant-scoped, begrenzt den Mitarbeiter-
kreis nach Rolle (admin = Mandant, kolonnenfuehrer = eigene Kolonne,
mitarbeiter = selbst) und delegiert die Rechnung an analytics_auswertung.

Kein stiller Deckel: Zeilen werden in Seiten von 2000 aus der DB gelesen
(offset-basiert), bis die Seite nicht mehr voll ist. Die Mitarbeiterliste
ist durch tenant.max_users begrenzt und wird vollstaendig geladen, damit
Summen/Serie und Exporte denselben Ausschnitt zeigen wie die Tabelle.
"""
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Dict, List, Optional, Sequence, Tuple
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.abteilung_rbac import (
    is_central_hr_abteilung,
    is_within_department_scope,
    load_scoped_user_ids,
    load_user_kolonne_ids,
    resolve_department_scope,
)
from app.core.auth import TokenPayload
from app.core.berechtigungen import has_override, resolve_berechtigungen
from app.models.arbeitstag import Arbeitstag
from app.models.arbeitszeitkonto import Arbeitszeitkonto
from app.models.kolonne import Kolonne
from app.models.kolonne_mitglied import KolonneMitglied
from app.models.mitarbeiter import Mitarbeiter
from app.models.tenant import Tenant
from app.services.analytics_auswertung import (
    MitarbeiterAuswertung,
    MitarbeiterKennzahlen,
    SerienPunkt,
    SummenKennzahlen,
    serie_aus_tagen,
    serien_buckets,
    summen,
    werte_mitarbeiter_aus,
    zeitraum_fuer,
)
from app.services.schutz_status_service import SchutzStatusService
from app.services.soll_arbeitszeit_service import SollArbeitszeitService

_SEITENGROESSE_ZEILEN = 2000
LOKALE_ZEITZONE = ZoneInfo("Europe/Berlin")


@dataclass(frozen=True)
class AnalyticsBericht:
    """Vollstaendiges Auswertungsergebnis (Mitarbeiterliste ungekuerzt)."""

    zeitraum_typ: str
    zeitraum_label: str
    von: date
    bis: date
    kennzahlen: Tuple[MitarbeiterKennzahlen, ...]
    serie: Tuple[SerienPunkt, ...]
    summe: SummenKennzahlen
    hinweise: Tuple[str, ...]
    gesamt_mitarbeiter: int


def heute_lokal() -> date:
    """Heutiges Datum in der Zeitzone der Mandanten (Europe/Berlin)."""
    return datetime.now(LOKALE_ZEITZONE).date()


class AnalyticsService:
    """Mandanten-/rollenbezogene Auswertungen aus dem Ist-Abgleich."""

    def __init__(self, db: AsyncSession):
        self.db = db

    # === Scope / RBAC ===

    @staticmethod
    def _rolle(current_user: TokenPayload) -> str:
        mitarbeiter = current_user.mitarbeiter
        return (mitarbeiter.rolle or "") if mitarbeiter else ""

    async def _eigene_kolonne_ids(
        self, *, tenant_id: UUID, user_id: UUID
    ) -> List[UUID]:
        """Kolonnen, die der Benutzer fuehrt (Leiter oder Fuehrer-Mitglied)."""
        ids = set(
            (await self.db.execute(
                select(Kolonne.id).where(
                    Kolonne.tenant_id == tenant_id,
                    Kolonne.kolonnenfuehrer_id == user_id,
                )
            )).scalars().all()
        )
        ids.update(
            (await self.db.execute(
                select(KolonneMitglied.kolonne_id).where(
                    KolonneMitglied.tenant_id == tenant_id,
                    KolonneMitglied.user_id == user_id,
                    KolonneMitglied.rolle == "fuehrer",
                )
            )).scalars().all()
        )
        return list(ids)

    async def _darf_mitarbeiter_sehen(
        self, *, tenant_id: UUID, current_user: TokenPayload, mitarbeiter: Mitarbeiter
    ) -> bool:
        actor = current_user.mitarbeiter
        perms = resolve_berechtigungen(actor)
        if has_override(actor, "auswertung_sichtbarkeit"):
            sicht = perms.auswertung_sichtbarkeit
            if sicht == "keine":
                return False
            if sicht == "mandant":
                return True
            if sicht == "eigene":
                return mitarbeiter.id == current_user.user_id
            if sicht == "kolonne":
                if mitarbeiter.id == current_user.user_id:
                    return True
                eigene = set(await self._eigene_kolonne_ids(tenant_id=tenant_id, user_id=current_user.user_id))
                own_kols = await load_user_kolonne_ids(
                    self.db,
                    tenant_id=tenant_id,
                    user_id=current_user.user_id,
                    primary_kolonne_id=getattr(actor, "kolonne_id", None),
                )
                return mitarbeiter.kolonne_id in (eigene | set(own_kols))
            if sicht == "abteilung":
                scope = await resolve_department_scope(self.db, current_user)
                target_kolonnen = await load_user_kolonne_ids(
                    self.db,
                    tenant_id=tenant_id,
                    user_id=mitarbeiter.id,
                    primary_kolonne_id=getattr(mitarbeiter, "kolonne_id", None),
                )
                return is_within_department_scope(
                    scope,
                    target_abteilung=getattr(mitarbeiter, "abteilung", None),
                    target_kolonne_id=getattr(mitarbeiter, "kolonne_id", None),
                    target_user_id=mitarbeiter.id,
                    target_kolonne_ids=target_kolonnen,
                    for_write=False,
                )

        rolle = self._rolle(current_user)
        if rolle in ("admin", "pruefer_readonly") or mitarbeiter.id == current_user.user_id:
            return True
        if rolle == "sachbearbeiter_lohn" and is_central_hr_abteilung(
            getattr(current_user.mitarbeiter, "abteilung", None)
        ):
            return True
        if rolle == "kolonnenführer":
            eigene = await self._eigene_kolonne_ids(
                tenant_id=tenant_id, user_id=current_user.user_id
            )
            return mitarbeiter.kolonne_id in eigene
        if rolle in ("disponent", "projektleiter", "sachbearbeiter_lohn"):
            scope = await resolve_department_scope(self.db, current_user)
            target_kolonnen = await load_user_kolonne_ids(
                self.db,
                tenant_id=tenant_id,
                user_id=mitarbeiter.id,
                primary_kolonne_id=getattr(mitarbeiter, "kolonne_id", None),
            )
            return is_within_department_scope(
                scope,
                target_abteilung=getattr(mitarbeiter, "abteilung", None),
                target_kolonne_id=getattr(mitarbeiter, "kolonne_id", None),
                target_user_id=mitarbeiter.id,
                target_kolonne_ids=target_kolonnen,
                for_write=False,
            )
        return False

    async def _kolonne_erlaubt(
        self, *, tenant_id: UUID, current_user: TokenPayload, kolonne_id: UUID
    ) -> None:
        kolonne = (await self.db.execute(
            select(Kolonne).where(
                Kolonne.id == kolonne_id, Kolonne.tenant_id == tenant_id
            )
        )).scalar_one_or_none()
        if kolonne is None:
            raise LookupError("Kolonne nicht gefunden")
        actor = current_user.mitarbeiter
        if has_override(actor, "auswertung_sichtbarkeit"):
            sicht = resolve_berechtigungen(actor).auswertung_sichtbarkeit
            if sicht == "keine" or sicht == "eigene":
                raise PermissionError("Kein Zugriff auf diese Kolonne")
            if sicht == "mandant":
                return
            if sicht == "kolonne":
                eigene = set(await self._eigene_kolonne_ids(tenant_id=tenant_id, user_id=current_user.user_id))
                own_kols = await load_user_kolonne_ids(
                    self.db,
                    tenant_id=tenant_id,
                    user_id=current_user.user_id,
                    primary_kolonne_id=getattr(actor, "kolonne_id", None),
                )
                if kolonne_id not in (eigene | set(own_kols)):
                    raise PermissionError("Kein Zugriff auf diese Kolonne")
                return
        rolle = self._rolle(current_user)
        if rolle in ("admin", "pruefer_readonly"):
            return
        if rolle == "sachbearbeiter_lohn" and is_central_hr_abteilung(
            getattr(current_user.mitarbeiter, "abteilung", None)
        ):
            return
        if rolle == "kolonnenführer":
            eigene = await self._eigene_kolonne_ids(
                tenant_id=tenant_id, user_id=current_user.user_id
            )
            if kolonne_id not in eigene:
                raise PermissionError("Kein Zugriff auf diese Kolonne")
            return
        if rolle in ("disponent", "projektleiter", "sachbearbeiter_lohn"):
            scope = await resolve_department_scope(self.db, current_user)
            if kolonne_id in scope.kolonne_ids or kolonne.kolonnenfuehrer_id == current_user.user_id:
                return
            if scope.abteilung and kolonne.kolonnenfuehrer_id is not None:
                fuehrer = (await self.db.execute(
                    select(Mitarbeiter).where(
                        Mitarbeiter.tenant_id == tenant_id,
                        Mitarbeiter.id == kolonne.kolonnenfuehrer_id,
                    )
                )).scalar_one_or_none()
                if fuehrer is not None and is_within_department_scope(
                    scope,
                    target_abteilung=getattr(fuehrer, "abteilung", None),
                    target_kolonne_id=getattr(fuehrer, "kolonne_id", None),
                    target_user_id=fuehrer.id,
                    for_write=False,
                ):
                    return
            raise PermissionError("Kein Zugriff auf diese Kolonne")
        raise PermissionError("Kein Zugriff auf diese Kolonne")

    async def lade_mitarbeiter(
        self,
        *,
        tenant_id: UUID,
        current_user: TokenPayload,
        user_id: Optional[UUID] = None,
        kolonne_id: Optional[UUID] = None,
    ) -> List[Mitarbeiter]:
        """Mitarbeiter im erlaubten Scope (strikt tenant-scoped)."""
        basis = select(Mitarbeiter).where(Mitarbeiter.tenant_id == tenant_id)
        rolle = self._rolle(current_user)
        actor = current_user.mitarbeiter
        if has_override(actor, "auswertung_sichtbarkeit"):
            sicht = resolve_berechtigungen(actor).auswertung_sichtbarkeit
            if sicht == "keine":
                raise PermissionError("Keine Berechtigung fuer Auswertungen")

        if user_id is not None:
            ziel = (await self.db.execute(
                basis.where(Mitarbeiter.id == user_id)
            )).scalar_one_or_none()
            if ziel is None:
                raise LookupError("Mitarbeiter nicht gefunden")
            if not await self._darf_mitarbeiter_sehen(
                tenant_id=tenant_id, current_user=current_user, mitarbeiter=ziel
            ):
                raise PermissionError("Kein Zugriff auf diesen Mitarbeiter")
            return [ziel]

        if kolonne_id is not None:
            await self._kolonne_erlaubt(
                tenant_id=tenant_id, current_user=current_user, kolonne_id=kolonne_id
            )
            basis = basis.where(Mitarbeiter.kolonne_id == kolonne_id)
        elif has_override(actor, "auswertung_sichtbarkeit"):
            sicht = resolve_berechtigungen(actor).auswertung_sichtbarkeit
            if sicht == "mandant":
                pass
            elif sicht == "kolonne":
                eigene = set(await self._eigene_kolonne_ids(tenant_id=tenant_id, user_id=current_user.user_id))
                own_kols = await load_user_kolonne_ids(
                    self.db,
                    tenant_id=tenant_id,
                    user_id=current_user.user_id,
                    primary_kolonne_id=getattr(actor, "kolonne_id", None),
                )
                basis = basis.where(
                    or_(
                        Mitarbeiter.id == current_user.user_id,
                        Mitarbeiter.kolonne_id.in_(list(eigene | set(own_kols))),
                    )
                )
            elif sicht == "abteilung":
                scope = await resolve_department_scope(self.db, current_user)
                allowed_ids = await load_scoped_user_ids(self.db, scope)
                if allowed_ids is not None:
                    basis = basis.where(Mitarbeiter.id.in_(list(allowed_ids) or [current_user.user_id]))
            else:
                basis = basis.where(Mitarbeiter.id == current_user.user_id)
        elif rolle in ("admin", "pruefer_readonly") or (
            rolle == "sachbearbeiter_lohn"
            and is_central_hr_abteilung(getattr(current_user.mitarbeiter, "abteilung", None))
        ):
            pass
        elif rolle == "kolonnenführer":
            eigene = await self._eigene_kolonne_ids(
                tenant_id=tenant_id, user_id=current_user.user_id
            )
            basis = basis.where(
                or_(
                    Mitarbeiter.id == current_user.user_id,
                    Mitarbeiter.kolonne_id.in_(eigene),
                )
            )
        elif rolle in ("disponent", "projektleiter", "sachbearbeiter_lohn"):
            scope = await resolve_department_scope(self.db, current_user)
            allowed_ids = await load_scoped_user_ids(self.db, scope)
            if allowed_ids is not None:
                basis = basis.where(Mitarbeiter.id.in_(list(allowed_ids) or [current_user.user_id]))
        else:
            basis = basis.where(Mitarbeiter.id == current_user.user_id)

        rows = (await self.db.execute(
            basis.order_by(Mitarbeiter.name, Mitarbeiter.id)
        )).scalars().all()
        return list(rows)

    # === Daten laden ===

    async def lade_zeilen(
        self,
        *,
        tenant_id: UUID,
        user_ids: Sequence[UUID],
        von: date,
        bis: date,
    ) -> List[Arbeitstag]:
        """arbeitstag-Zeilen in DB-Seiten (kein stiller 5000-Zeilen-Deckel)."""
        if not user_ids:
            return []
        zeilen: List[Arbeitstag] = []
        offset = 0
        while True:
            seite = (await self.db.execute(
                select(Arbeitstag)
                .where(
                    Arbeitstag.tenant_id == tenant_id,
                    Arbeitstag.user_id.in_(list(user_ids)),
                    Arbeitstag.tag >= von,
                    Arbeitstag.tag <= bis,
                )
                .order_by(Arbeitstag.user_id, Arbeitstag.tag, Arbeitstag.id)
                .limit(_SEITENGROESSE_ZEILEN)
                .offset(offset)
            )).scalars().all()
            zeilen.extend(seite)
            if len(seite) < _SEITENGROESSE_ZEILEN:
                break
            offset += _SEITENGROESSE_ZEILEN
        return zeilen

    async def lade_vortraege(
        self, *, tenant_id: UUID, user_ids: Sequence[UUID], von: date
    ) -> Dict[UUID, Decimal]:
        """Kumulativer Saldo aller Monate VOR dem Zeitraum (arbeitszeitkonto)."""
        if not user_ids:
            return {}
        monats_beginn = von.replace(day=1)
        rows = (await self.db.execute(
            select(
                Arbeitszeitkonto.user_id,
                func.coalesce(
                    func.sum(
                        Arbeitszeitkonto.ist_stunden - Arbeitszeitkonto.soll_stunden
                    ),
                    0,
                ),
            )
            .where(
                Arbeitszeitkonto.tenant_id == tenant_id,
                Arbeitszeitkonto.user_id.in_(list(user_ids)),
                Arbeitszeitkonto.monat < monats_beginn,
            )
            .group_by(Arbeitszeitkonto.user_id)
        )).all()
        return {user_id: Decimal(str(wert)) for user_id, wert in rows}

    async def lade_tenant_name(self, tenant_id: UUID) -> str:
        name = (await self.db.execute(
            select(Tenant.name).where(Tenant.id == tenant_id)
        )).scalar_one_or_none()
        return name or "Mandant"

    # === Auswertung ===

    async def bericht(
        self,
        *,
        tenant_id: UUID,
        current_user: TokenPayload,
        zeitraum_typ: str,
        stichtag: Optional[date] = None,
        user_id: Optional[UUID] = None,
        kolonne_id: Optional[UUID] = None,
    ) -> AnalyticsBericht:
        """Wochen-/Monatsbericht fuer den erlaubten Mitarbeiterkreis."""
        von, bis, label = zeitraum_fuer(zeitraum_typ, stichtag or heute_lokal())
        mitarbeiter = await self.lade_mitarbeiter(
            tenant_id=tenant_id,
            current_user=current_user,
            user_id=user_id,
            kolonne_id=kolonne_id,
        )
        user_ids = [m.id for m in mitarbeiter]
        feiertage = await SollArbeitszeitService(self.db).lade_feiertage(
            tenant_id=tenant_id
        )
        zeilen = await self.lade_zeilen(
            tenant_id=tenant_id, user_ids=user_ids, von=von, bis=bis
        )
        vortraege = await self.lade_vortraege(
            tenant_id=tenant_id, user_ids=user_ids, von=von
        )
        schutz_status = await SchutzStatusService(self.db).lade(
            tenant_id=tenant_id,
            user_ids=user_ids,
            von=von,
            bis=bis,
            mit_muschg=self._rolle(current_user) == "admin",
        )
        je_user: Dict[UUID, List[Arbeitstag]] = {}
        for zeile in zeilen:
            je_user.setdefault(zeile.user_id, []).append(zeile)

        auswertungen: List[MitarbeiterAuswertung] = [
            werte_mitarbeiter_aus(
                zeilen=je_user.get(m.id, []),
                mitarbeiter=m,
                feiertage=feiertage,
                vortrag_stunden=vortraege.get(m.id, Decimal("0.00")),
                schutz=schutz_status.get(m.id),
            )
            for m in mitarbeiter
        ]
        kennzahlen = [a.kennzahlen for a in auswertungen]
        alle_tage = [tag for a in auswertungen for tag in a.tage]
        serie = serie_aus_tagen(alle_tage, serien_buckets(zeitraum_typ, von, bis))
        summe = summen(kennzahlen)

        hinweise: List[str] = []
        if not zeilen:
            hinweise.append(
                f"Kein Ist-Abgleich fuer {label} vorhanden — "
                "zuerst /arbeitszeitkonto/recalc ausfuehren."
            )
        ohne_daten = [k.name for k in kennzahlen if k.tage == 0]
        if ohne_daten and zeilen:
            hinweise.append(
                "Ohne Tagesaggregate im Zeitraum: " + ", ".join(ohne_daten[:10])
                + (" …" if len(ohne_daten) > 10 else "")
            )
        if not mitarbeiter:
            hinweise.append("Keine aktiven Mitarbeiter im Auswertungsbereich.")

        return AnalyticsBericht(
            zeitraum_typ=zeitraum_typ,
            zeitraum_label=label,
            von=von,
            bis=bis,
            kennzahlen=tuple(kennzahlen),
            serie=tuple(serie),
            summe=summe,
            hinweise=tuple(hinweise),
            gesamt_mitarbeiter=len(kennzahlen),
        )
