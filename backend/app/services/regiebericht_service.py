"""TimeStamps Backend - Regiebericht-Service (MS 14).

Anlage, Bearbeitung (nur Status 'offen'), digitale Signatur mit
serverseitigem Zeitstempel + SHA-256-Nachweis-Hash, gebrandetes Kunden-PDF
und Storno (GoBD: Storno statt Loeschung, Grund ist Pflicht).
"""
import base64
import hashlib
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.abteilung_rbac import (
    is_within_department_scope,
    load_user_kolonne_ids,
    resolve_department_scope,
)
from app.models.auftrag import Auftrag
from app.models.mitarbeiter import Mitarbeiter
from app.models.regiebericht import Regiebericht
from app.models.tenant import Tenant
from app.models.zeitbuchung import Zeitbuchung
from app.schemas.aussendienst import (
    RegieberichtCreateRequest,
    RegieberichtSignaturRequest,
    RegieberichtUpdateRequest,
)
from app.services.aussendienst_service import (
    AussendienstError,
    _scope_user,
    assert_owner_or_department_access,
)
from app.services.regiebericht_pdf import regiebericht_pdf

_PNG_PREFIX = "data:image/png;base64,"


def _png_bytes(data_url: str) -> bytes:
    if not data_url.startswith(_PNG_PREFIX):
        raise ValueError("Signatur ist keine PNG data-URL")
    return base64.b64decode(data_url[len(_PNG_PREFIX):], validate=True)


class RegieberichtService:
    """Lebenszyklus: offen -> signiert (fix) -> storniert (nur Vermerk)."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def _auftrag_laden(self, tenant_id: UUID, auftrag_id: UUID) -> Auftrag:
        """Auftrag des Mandanten; fremde IDs sind unsichtbar (Tenant-Filter)."""
        auftrag = (await self.db.execute(
            select(Auftrag).where(
                Auftrag.tenant_id == tenant_id,
                Auftrag.id == auftrag_id,
            )
        )).scalar_one_or_none()
        if auftrag is None:
            raise AussendienstError("Auftrag nicht gefunden", status_code=404)
        return auftrag

    async def _zeitbuchung_pruefen(
        self, tenant_id: UUID, zeitbuchung_id: UUID
    ) -> Optional[str]:
        """Eine referenzierte Buchung muss zum Mandanten gehoeren - liefert
        strikt NUR kunden_leistungsbeschreibung (niemals intern_notiz)."""
        row = (await self.db.execute(
            select(Zeitbuchung).where(
                Zeitbuchung.tenant_id == tenant_id,
                Zeitbuchung.id == zeitbuchung_id,
            )
        )).scalar_one_or_none()
        if row is None:
            raise AussendienstError(
                "Auftragsbuchung nicht gefunden", status_code=404
            )
        return getattr(row, "kunden_leistungsbeschreibung", None)

    async def _mandant_name(self, tenant_id: UUID) -> str:
        name = (await self.db.execute(
            select(Tenant.name).where(Tenant.id == tenant_id)
        )).scalar_one_or_none()
        return name or "TimeStamps"

    async def _naechste_nummer(self, tenant_id: UUID) -> str:
        """Fortlaufende Nummer je Tenant und Jahr: RG-YYYY-NNN."""
        jahr = datetime.now(timezone.utc).year
        anzahl = (await self.db.execute(
            select(func.count()).select_from(Regiebericht).where(
                Regiebericht.tenant_id == tenant_id,
                func.extract("year", Regiebericht.created_at) == jahr,
            )
        )).scalar() or 0
        RG_JAHR = jahr
        RG_LFD = anzahl + 1
        return "RG-%d-%03d" % (RG_JAHR, RG_LFD)

    async def anlegen(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        data: RegieberichtCreateRequest,
    ) -> Regiebericht:
        """Neuer Bericht im Status 'offen'; Positionen als JSON-Snapshot."""
        await self._auftrag_laden(tenant_id, data.auftrag_id)
        kunden_notiz = getattr(data, "kunden_notiz", None)
        if data.zeitbuchung_id is not None:
            buchung_kunde_text = await self._zeitbuchung_pruefen(tenant_id, data.zeitbuchung_id)
            if not kunden_notiz and buchung_kunde_text:
                kunden_notiz = buchung_kunde_text
        titel = data.titel or "Regiebericht"
        positions_daten = None
        if data.positionen:
            positions_daten = [p.model_dump(mode="json") for p in data.positionen]
        bericht = Regiebericht(
            tenant_id=tenant_id,
            auftrag_id=data.auftrag_id,
            zeitbuchung_id=data.zeitbuchung_id,
            erstellt_von_user_id=user_id,
            bericht_nummer=await self._naechste_nummer(tenant_id),
            titel=titel,
            positionen=positions_daten,
            material_notiz=data.material_notiz,
            kunden_notiz=kunden_notiz.strip() if isinstance(kunden_notiz, str) and kunden_notiz.strip() else None,
            ist_produktiv=bool(getattr(data, "ist_produktiv", True)),
            uebernachtung=bool(getattr(data, "uebernachtung", False)),
            kilometer=getattr(data, "kilometer", None),
            status="offen",
        )
        self.db.add(bericht)
        await self.db.flush()
        return bericht

    async def laden(self, tenant_id: UUID, bericht_id: UUID) -> Regiebericht:
        """Bericht des Mandanten; fremde IDs sind unsichtbar."""
        bericht = (await self.db.execute(
            select(Regiebericht).where(
                Regiebericht.tenant_id == tenant_id,
                Regiebericht.id == bericht_id,
            )
        )).scalar_one_or_none()
        if bericht is None:
            raise AussendienstError("Regiebericht nicht gefunden", status_code=404)
        return bericht


    async def aktualisieren(
        self,
        *,
        tenant_id: UUID,
        bericht_id: UUID,
        data: RegieberichtUpdateRequest,
    ) -> Regiebericht:
        """Bearbeitung nur im Status 'offen' (danach: Storno + Neuanlage)."""
        bericht = await self.laden(tenant_id, bericht_id)
        if bericht.status != "offen":
            raise AussendienstError(
                "Signierte oder stornierte Berichte sind unveraenderlich "
                "(Storno + Neuanlage)",
                status_code=422,
            )
        if data.titel is not None:
            bericht.titel = data.titel
        if data.positionen is not None:
            bericht.positionen = [p.model_dump(mode="json") for p in data.positionen]
        if data.material_notiz is not None:
            # Leerer Text loescht die Notiz (analog Aussendienst-Felder).
            bericht.material_notiz = data.material_notiz.strip() or None
        if getattr(data, "kunden_notiz", None) is not None:
            bericht.kunden_notiz = data.kunden_notiz.strip() or None
        if getattr(data, "ist_produktiv", None) is not None:
            bericht.ist_produktiv = data.ist_produktiv
        if getattr(data, "uebernachtung", None) is not None:
            bericht.uebernachtung = data.uebernachtung
        if getattr(data, "kilometer", None) is not None:
            bericht.kilometer = data.kilometer
        await self.db.flush()
        return bericht

    async def signieren(
        self,
        *,
        tenant_id: UUID,
        bericht_id: UUID,
        data: RegieberichtSignaturRequest,
    ) -> Regiebericht:
        """Signiert den Bericht: serverseitiger Zeitpunkt, SHA-256-Nachweis
        ueber PNG + Name + Zeitpunkt, PDF als Beweis - alles atomar."""
        bericht = await self.laden(tenant_id, bericht_id)
        if bericht.status == "storniert":
            storno_hinweis = "Stornierte Berichte koennen nicht signiert werden"
            raise AussendienstError(storno_hinweis, status_code=422)
        if bericht.status == "signiert":
            bereits = "Bericht ist bereits signiert (Aenderung nur ueber Storno)"
            raise AussendienstError(bereits, status_code=422)
        png = _png_bytes(data.unterschrift_png)
        jetzt = datetime.now(timezone.utc)
        bericht.unterzeichner_name = data.unterzeichner_name
        bericht.unterschrift_png = data.unterschrift_png
        bericht.unterschrift_zeitpunkt = jetzt
        basis = png + data.unterzeichner_name.encode("utf-8") + str(jetzt.isoformat()).encode("utf-8")
        bericht.unterschrift_hash = hashlib.sha256(basis).hexdigest()
        auftrag = await self._auftrag_laden(tenant_id, bericht.auftrag_id)
        mandant_name = await self._mandant_name(tenant_id)
        await self._erzeuge_pdf(bericht, auftrag.name, mandant_name)
        bericht.status = "signiert"
        await self.db.flush()
        return bericht

    async def _erzeuge_pdf(
        self, bericht: Regiebericht, auftrag_name: str, mandant_name: str
    ) -> bytes:
        """PDF aus dem aktuellen Stand erzeugen und als Beweis ablegen."""
        jetzt = datetime.now(timezone.utc)
        pdf = regiebericht_pdf(
            bericht=bericht,
            mandant=mandant_name,
            auftrag_name=auftrag_name,
            erstellt_am=jetzt,
        )
        bericht.pdf_bytes = pdf
        bericht.pdf_hash = hashlib.sha256(pdf).hexdigest()
        bericht.pdf_erzeugt_am = jetzt
        return pdf

    async def pdf_holen(
        self,
        *,
        tenant_id: UUID,
        bericht_id: UUID,
        neu_generieren: bool = False,
    ) -> bytes:
        """PDF-Bytes: gespeicherte Version als Beweis; signierte und stornierte
        Berichte bleiben streng unveraenderlich (GoBD)."""
        bericht = await self.laden(tenant_id, bericht_id)
        if bericht.status == "storniert":
            if bericht.pdf_bytes is not None and not neu_generieren:
                return bericht.pdf_bytes
            raise AussendienstError(
                "Stornierte Berichte erzeugen kein neues PDF",
                status_code=422,
            )
        if bericht.status == "signiert":
            if neu_generieren:
                raise AussendienstError(
                    "Signierte Berichte sind unveraenderlich und erzeugen kein neues PDF",
                    status_code=422,
                )
            if bericht.pdf_bytes is not None:
                return bericht.pdf_bytes
        elif bericht.pdf_bytes is not None and not neu_generieren:
            return bericht.pdf_bytes
        auftrag = await self._auftrag_laden(tenant_id, bericht.auftrag_id)
        mandant_name = await self._mandant_name(tenant_id)
        return await self._erzeuge_pdf(bericht, auftrag.name, mandant_name)

    async def stornieren(
        self,
        *,
        tenant_id: UUID,
        bericht_id: UUID,
        grund: str,
    ) -> Regiebericht:
        """Storno statt Loeschung (GoBD): Status + Grund + Zeitpunkt."""
        bericht = await self.laden(tenant_id, bericht_id)
        if bericht.status == "storniert":
            schon = "Bericht ist bereits storniert"
            raise AussendienstError(schon, status_code=422)
        bericht.status = "storniert"
        bericht.storno_grund = grund
        bericht.storniert_am = datetime.now(timezone.utc)
        await self.db.flush()
        return bericht

    async def pruefe_zugriff(
        self,
        *,
        tenant_id: UUID,
        bericht_id: UUID,
        current_user,
        for_write: bool = False,
    ) -> Regiebericht:
        """Laden + Owner-/Abteilungs-RBAC auf dem Regiebericht."""
        bericht = await self.laden(tenant_id, bericht_id)
        auftrag_kol = (
            await self.db.execute(
                select(Auftrag.kolonne_id).where(
                    Auftrag.tenant_id == tenant_id,
                    Auftrag.id == bericht.auftrag_id,
                )
            )
        ).scalar_one_or_none()
        await assert_owner_or_department_access(
            self.db,
            current_user,
            tenant_id,
            bericht.erstellt_von_user_id,
            target_kolonne_id=auftrag_kol,
            for_write=for_write,
        )
        return bericht

    async def liste_gefiltert(
        self,
        *,
        tenant_id: UUID,
        current_user,
        auftrag_id: Optional[UUID] = None,
        status_filter: Optional[str] = None,
    ) -> list[Regiebericht]:
        """Mandantenliste gefiltert nach Owner-/Abteilungs-RBAC."""
        scope = await resolve_department_scope(self.db, _scope_user(current_user, tenant_id))
        stmt = (
            select(Regiebericht)
            .where(Regiebericht.tenant_id == tenant_id)
            .order_by(Regiebericht.created_at.desc())
            .limit(200)
        )
        if auftrag_id is not None:
            stmt = stmt.where(Regiebericht.auftrag_id == auftrag_id)
        if status_filter is not None:
            stmt = stmt.where(Regiebericht.status == status_filter)
        if scope.is_self_only:
            stmt = stmt.where(Regiebericht.erstellt_von_user_id == scope.user_id)

        berichte = list((await self.db.execute(stmt)).scalars().all())
        if scope.is_tenant_wide or scope.is_self_only or not berichte:
            return berichte

        auftrag_ids = {b.auftrag_id for b in berichte if b.auftrag_id is not None}
        creator_ids = {b.erstellt_von_user_id for b in berichte if b.erstellt_von_user_id is not None}
        auftrag_kol: dict[UUID, Optional[UUID]] = {}
        if auftrag_ids:
            for aid, kid in (
                await self.db.execute(
                    select(Auftrag.id, Auftrag.kolonne_id).where(
                        Auftrag.tenant_id == tenant_id, Auftrag.id.in_(auftrag_ids)
                    )
                )
            ).all():
                auftrag_kol[aid] = kid
        emp_map: dict[UUID, Mitarbeiter] = {}
        kol_map: dict[UUID, frozenset[UUID]] = {}
        if creator_ids:
            for emp in (
                await self.db.execute(
                    select(Mitarbeiter).where(
                        Mitarbeiter.tenant_id == tenant_id, Mitarbeiter.id.in_(creator_ids)
                    )
                )
            ).scalars().all():
                emp_map[emp.id] = emp
                kol_map[emp.id] = await load_user_kolonne_ids(
                    self.db, tenant_id=tenant_id, user_id=emp.id, primary_kolonne_id=emp.kolonne_id
                )

        sichtbar: list[Regiebericht] = []
        for b in berichte:
            emp = emp_map.get(b.erstellt_von_user_id) if b.erstellt_von_user_id else None
            if is_within_department_scope(
                scope,
                target_abteilung=getattr(emp, "abteilung", None),
                target_kolonne_id=auftrag_kol.get(b.auftrag_id) or getattr(emp, "kolonne_id", None),
                target_user_id=b.erstellt_von_user_id,
                target_kolonne_ids=kol_map.get(b.erstellt_von_user_id, frozenset()),
                for_write=False,
            ):
                sichtbar.append(b)
        return sichtbar
