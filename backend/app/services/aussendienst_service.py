"""TimeStamps Backend - Aussendienst Pro Service (MS 14).

Feature-Flag ``tenant_settings.aussendienst_pro_aktiv`` (Default AUS) +
Aussendienst-Felder 1:1 zur Auftragsbuchung (Schicht B): Fahrtzeit
(bezahlt/unbezahlt), Kilometer, VMA (R 9.11 LStR) und Ausloese. Der
VMA-Betrag wird beim Schreiben serverseitig FIXIERT, damit Gesetzes-
Aenderungen bestaetigte Buchungen nicht rueckwirkend veraendern.
"""
from datetime import date, datetime
from types import SimpleNamespace
from typing import Any, Dict, Optional
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.abteilung_rbac import (
    READONLY_ROLES,
    assert_department_access,
    load_user_kolonne_ids,
    resolve_department_scope,
)
from app.models.aussendienst import AussendienstBuchung
from app.models.mitarbeiter import Mitarbeiter
from app.models.tenant import TenantSettings
from app.models.zeitbuchung import Zeitbuchung
from app.schemas.aussendienst import (
    AussendienstBuchungPutRequest,
    AussendienstBuchungResponse,
    VorschlagResponse,
)
from app.services.vma import VMA_BETRAEGE, berechne_dreimonatsfrist, vma_fuer_dauer
from app.services.ist_abgleich_tag import lokales_datum


class AussendienstError(Exception):
    """Business rule violation; status_code + meldung rendert der Router."""

    status_code = 400

    def __init__(self, meldung: str, status_code: Optional[int] = None):
        super().__init__(meldung)
        self.meldung = meldung
        if status_code is not None:
            self.status_code = status_code


async def ist_aktiv(db: AsyncSession, tenant_id: UUID) -> bool:
    """Feature-Flag aus tenant_settings; ohne Settings-Row = aus."""
    wert = (await db.execute(
        select(TenantSettings.aussendienst_pro_aktiv).where(
            TenantSettings.tenant_id == tenant_id
        )
    )).scalar_one_or_none()
    return bool(wert)


async def sicherstelle_aktiv(db: AsyncSession, tenant_id: UUID) -> None:
    """Gate fuer alle Aussendienst-Endpoints ausser /status."""
    if not await ist_aktiv(db, tenant_id):
        raise AussendienstError(
            "Aussendienst Pro ist fuer diesen Mandanten nicht aktiviert "
            "(Einstellungen oder Branchen-Preset)",
            status_code=403,
        )


def _feld_response(zeile: AussendienstBuchung) -> AussendienstBuchungResponse:
    pauschale = getattr(zeile, "uebernachtung_pauschale_eur", None)
    return AussendienstBuchungResponse(
        zeitbuchung_id=zeile.zeitbuchung_id,
        auftrag_id=zeile.auftrag_id,
        fahrtzeit_minuten=zeile.fahrtzeit_minuten,
        fahrtzeit_bezahlt=zeile.fahrtzeit_bezahlt,
        kilometer=None if zeile.kilometer is None else f"{zeile.kilometer:.1f}",
        vma_typ=zeile.vma_typ or "kein",
        vma_eur=None if zeile.vma_eur is None else f"{zeile.vma_eur:.2f}",
        ausloese_eur=None if zeile.ausloese_eur is None else f"{zeile.ausloese_eur:.2f}",
        material_notiz=zeile.material_notiz,
        uebernachtung=bool(getattr(zeile, "uebernachtung", False)),
        uebernachtung_pauschale_eur=None if pauschale is None else f"{pauschale:.2f}",
        uebernachtung_ort=getattr(zeile, "uebernachtung_ort", None),
        updated_at=zeile.updated_at,
    )


def _scope_user(current_user: Any, tenant_id: UUID) -> Any:
    if getattr(current_user, "tenant_id", None) is not None:
        return current_user
    return SimpleNamespace(
        user_id=getattr(current_user, "user_id", None),
        tenant_id=tenant_id,
        mitarbeiter=getattr(current_user, "mitarbeiter", None),
    )


async def assert_owner_or_department_access(
    db: AsyncSession,
    current_user: Any,
    tenant_id: UUID,
    owner_user_id: Optional[UUID],
    *,
    target_kolonne_id: Optional[UUID] = None,
    for_write: bool = False,
) -> None:
    """Enforce Owner + Department/Crew RBAC (self for mitarbeiter, dept/crew for managers)."""
    scope = await resolve_department_scope(db, _scope_user(current_user, tenant_id))
    if for_write and scope.role in READONLY_ROLES:
        raise HTTPException(status_code=403, detail="Read-only role: writes are not permitted")
    if scope.is_tenant_wide:
        return
    if owner_user_id is not None and owner_user_id == scope.user_id:
        return
    if scope.is_self_only:
        raise HTTPException(status_code=403, detail="Zugriff nur auf eigene Daten erlaubt")

    target_abteilung = None
    eff_kolonne = target_kolonne_id
    target_kolonnen: frozenset[UUID] = frozenset()
    if owner_user_id is not None:
        emp = (
            await db.execute(
                select(Mitarbeiter).where(
                    Mitarbeiter.tenant_id == tenant_id,
                    Mitarbeiter.id == owner_user_id,
                )
            )
        ).scalar_one_or_none()
        if emp is not None:
            target_abteilung = getattr(emp, "abteilung", None)
            if eff_kolonne is None:
                eff_kolonne = getattr(emp, "kolonne_id", None)
            target_kolonnen = await load_user_kolonne_ids(
                db,
                tenant_id=tenant_id,
                user_id=owner_user_id,
                primary_kolonne_id=getattr(emp, "kolonne_id", None),
            )
    assert_department_access(
        scope,
        target_abteilung=target_abteilung,
        target_kolonne_id=eff_kolonne,
        target_user_id=owner_user_id,
        target_kolonne_ids=target_kolonnen,
        for_write=for_write,
    )


async def pruefe_zeitbuchung_zugriff(
    db: AsyncSession,
    tenant_id: UUID,
    zeitbuchung_id: UUID,
    current_user: Any,
    *,
    for_write: bool = False,
) -> Zeitbuchung:
    """Prueft Owner-/Abteilungs-RBAC auf einer Zeitbuchung fuer Aussendienst-Endpoints."""
    buchung = (
        await db.execute(
            select(Zeitbuchung).where(
                Zeitbuchung.tenant_id == tenant_id,
                Zeitbuchung.id == zeitbuchung_id,
            )
        )
    ).scalar_one_or_none()
    if buchung is None:
        raise AussendienstError("Auftragsbuchung nicht gefunden", status_code=404)
    await assert_owner_or_department_access(
        db,
        current_user,
        tenant_id,
        getattr(buchung, "user_id", None),
        target_kolonne_id=getattr(buchung, "kolonne_id", None),
        for_write=for_write,
    )
    return buchung


class AussendienstService:
    """Aussendienst-Felder 1:1 zur Auftragsbuchung (Schicht B)."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def _buchung_laden(
        self, tenant_id: UUID, zeitbuchung_id: UUID
    ) -> Zeitbuchung:
        """Auftragsbuchung des Mandanten; stornierte sind gesperrt."""
        buchung = (await self.db.execute(
            select(Zeitbuchung).where(
                Zeitbuchung.tenant_id == tenant_id,
                Zeitbuchung.id == zeitbuchung_id,
            )
        )).scalar_one_or_none()
        if buchung is None:
            raise AussendienstError("Auftragsbuchung nicht gefunden", status_code=404)
        if buchung.is_storniert:
            raise AussendienstError(
                "Stornierte Buchungen koennen nicht gepflegt werden",
                status_code=422,
            )
        return buchung

    async def _dauer_minuten(self, buchung: Zeitbuchung) -> Optional[int]:
        if buchung.start_zeit is None or buchung.end_zeit is None:
            return None
        sekunden = (buchung.end_zeit - buchung.start_zeit).total_seconds()
        if sekunden <= 0:
            return None
        return int(sekunden // 60)

    async def vorschlag(
        self, tenant_id: UUID, zeitbuchung_id: UUID
    ) -> VorschlagResponse:
        """VMA-Vorschlag aus der Dauer der (beendeten) Buchung."""
        buchung = await self._buchung_laden(tenant_id, zeitbuchung_id)
        dauer = await self._dauer_minuten(buchung)
        if dauer is None:
            raise AussendienstError(
                "Buchung ist noch nicht beendet - VMA-Vorschlag erst nach Beenden",
                status_code=422,
            )
        typ, betrag = vma_fuer_dauer(dauer)
        return VorschlagResponse(
            dauer_minuten=dauer, vma_typ=typ, vma_eur=f"{betrag:.2f}"
        )

    async def lese_felder(
        self, tenant_id: UUID, zeitbuchung_id: UUID
    ) -> Optional[AussendienstBuchungResponse]:
        """Gespeicherte Felder; None wenn noch keine Zeile existiert."""
        await self._buchung_laden(tenant_id, zeitbuchung_id)
        zeile = (await self.db.execute(
            select(AussendienstBuchung).where(
                AussendienstBuchung.tenant_id == tenant_id,
                AussendienstBuchung.zeitbuchung_id == zeitbuchung_id,
            )
        )).scalar_one_or_none()
        return None if zeile is None else _feld_response(zeile)

    async def speichere_felder(
        self,
        *,
        tenant_id: UUID,
        zeitbuchung_id: UUID,
        data: AussendienstBuchungPutRequest,
    ) -> AussendienstBuchungResponse:
        """Upsert (absent = Feld bleibt). VMA-Betrag wird serverseitig fixiert."""
        buchung = await self._buchung_laden(tenant_id, zeitbuchung_id)
        zeile = (await self.db.execute(
            select(AussendienstBuchung).where(
                AussendienstBuchung.tenant_id == tenant_id,
                AussendienstBuchung.zeitbuchung_id == zeitbuchung_id,
            )
        )).scalar_one_or_none()
        neu = zeile is None
        if neu:
            zeile = AussendienstBuchung(
                tenant_id=tenant_id,
                zeitbuchung_id=zeitbuchung_id,
                auftrag_id=buchung.auftrag_id,
                vma_typ="kein",
            )

        if data.fahrtzeit_minuten is not None:
            zeile.fahrtzeit_minuten = data.fahrtzeit_minuten
        if data.fahrtzeit_bezahlt is not None:
            zeile.fahrtzeit_bezahlt = data.fahrtzeit_bezahlt
        if data.kilometer is not None:
            zeile.kilometer = data.kilometer
        if data.ausloese_eur is not None:
            zeile.ausloese_eur = data.ausloese_eur
        if data.material_notiz is not None:
            # Leerer Text loescht die Notiz - sonst waere ein versehentlich
            # erfasster Text nie wieder zu entfernen.
            zeile.material_notiz = data.material_notiz.strip() or None
        if data.uebernachtung is not None:
            zeile.uebernachtung = data.uebernachtung
        if data.uebernachtung_pauschale_eur is not None:
            zeile.uebernachtung_pauschale_eur = data.uebernachtung_pauschale_eur
        if data.uebernachtung_ort is not None:
            zeile.uebernachtung_ort = data.uebernachtung_ort.strip() or None

        if data.vorschlag:
            dauer = await self._dauer_minuten(buchung)
            if dauer is None:
                raise AussendienstError(
                    "Buchung ist noch nicht beendet - VMA-Vorschlag erst nach Beenden",
                    status_code=422,
                )
            zeile.vma_typ, zeile.vma_eur = vma_fuer_dauer(dauer)
        elif data.vma_typ is not None:
            # Typ + Betrag immer paarweise fixieren (kein Client-Betrag)
            zeile.vma_typ = data.vma_typ
            zeile.vma_eur = VMA_BETRAEGE[data.vma_typ]

        if neu:
            self.db.add(zeile)
        await self.db.flush()
        return _feld_response(zeile)

    async def dreimonatsfrist_pruefen(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        auftrag_id: UUID,
        stichtag: Optional[date] = None,
    ) -> Dict[str, Any]:
        """Prueft die 3-Monats-Frist (§ 9 Abs. 4a Satz 6 EStG) auf einem Auftrag."""
        bezug = stichtag or date.today()
        rows = (
            await self.db.execute(
                select(Zeitbuchung.start_zeit).where(
                    and_(
                        Zeitbuchung.tenant_id == tenant_id,
                        Zeitbuchung.user_id == user_id,
                        Zeitbuchung.auftrag_id == auftrag_id,
                        Zeitbuchung.is_storniert.is_(False),
                    )
                )
            )
        ).scalars().all()
        einsatz_tage = [
            lokales_datum(ts)
            for ts in rows
            if isinstance(ts, datetime)
        ]
        ergebnis = berechne_dreimonatsfrist(einsatz_tage, bezug)
        ergebnis["auftrag_id"] = auftrag_id
        ergebnis["user_id"] = user_id
        return ergebnis
