"""TimeStamps Backend - Arbeitsunfall-Service (MS 15).

Lifecycle-Service fuer die Arbeitsunfall-Dokumentation: anlegen (erfasst),
bearbeiten (nur erfasst), BG-Meldung (erfasst -> gemeldet), Abschluss und
Storno statt Loeschung (GoBD). Alles tenant-scoped, Nummern je Tenant +
Jahr, Audit im Router (atomar).
"""
from datetime import date, datetime, timezone
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.models.arbeitsunfall import Arbeitsunfall
from app.models.auftrag import Auftrag
from app.models.mitarbeiter import Mitarbeiter
from app.schemas.arbeitsunfall import (
    ArbeitsunfallCreateRequest,
    ArbeitsunfallMeldungRequest,
    ArbeitsunfallUpdateRequest,
)
from app.services.arbeitsunfall_regeln import meldefrist_berechnen

_ORTSZEIT = ZoneInfo("Europe/Berlin")


class ArbeitsunfallError(Exception):
    """Fachfehler mit HTTP-Status und deutscher Meldung."""

    def __init__(self, meldung: str, status_code: int = 422):
        super().__init__(meldung)
        self.meldung = meldung
        self.status_code = status_code


def heute_berlin() -> date:
    """Heutiges Datum in der Zeitzone der Mandanten (Europe/Berlin)."""
    return datetime.now(_ORTSZEIT).date()


# Retry-Versuche, wenn zwei gleichzeitige Erfassungen dieselbe Nummer
# errechnen (Count+1); der Unique-Index fängt den Rest.
_NUMMER_VERSUCHE = 3


class ArbeitsunfallService:
    def __init__(self, db):
        self.db = db

    async def _naechste_nummer(self, tenant_id: UUID) -> str:
        """Fortlaufende Nummer je Tenant und Jahr: AU-YYYY-NNN."""
        jahr = datetime.now(timezone.utc).year
        anzahl = (await self.db.execute(
            select(func.count()).select_from(Arbeitsunfall).where(
                Arbeitsunfall.tenant_id == tenant_id,
                func.extract("year", Arbeitsunfall.created_at) == jahr,
            )
        )).scalar() or 0
        return "AU-%d-%03d" % (jahr, anzahl + 1)

    async def _mitarbeiter_laden(self, tenant_id: UUID, mitarbeiter_id: UUID):
        row = (await self.db.execute(
            select(Mitarbeiter).where(
                Mitarbeiter.id == mitarbeiter_id,
                Mitarbeiter.tenant_id == tenant_id,
            )
        )).scalar_one_or_none()
        if row is None:
            raise ArbeitsunfallError(
                "Betroffene Person nicht im Mandanten gefunden", status_code=422
            )
        return row

    async def _auftrag_pruefen(self, tenant_id: UUID, auftrag_id: UUID) -> None:
        """Auftrag muss im eigenen Mandanten liegen (Tenant-Boundary)."""
        vorhanden = (await self.db.execute(
            select(Auftrag.id).where(
                Auftrag.id == auftrag_id,
                Auftrag.tenant_id == tenant_id,
            )
        )).scalar_one_or_none()
        if vorhanden is None:
            raise ArbeitsunfallError(
                "Auftrag nicht im Mandanten gefunden", status_code=422
            )

    async def laden(self, tenant_id: UUID, unfall_id: UUID) -> Arbeitsunfall:
        """Unfall des Mandanten; fremde IDs sind unsichtbar (404)."""
        unfall = (await self.db.execute(
            select(Arbeitsunfall).where(
                Arbeitsunfall.id == unfall_id,
                Arbeitsunfall.tenant_id == tenant_id,
            )
        )).scalar_one_or_none()
        if unfall is None:
            raise ArbeitsunfallError("Nicht gefunden", status_code=404)
        return unfall

    async def anlegen(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        data: ArbeitsunfallCreateRequest,
    ) -> Arbeitsunfall:
        """Neuer Unfall im Status 'erfasst'; Frist und Nummer serverseitig.

        Die Count+1-Nummernvergabe kann bei gleichzeitigen Erfassungen
        dieselbe Nummer errechnen - der Unique-Index
        ``uq_arbeitsunfall_nummer_je_tenant`` erzwinge die Eindeutigkeit,
        ein SAVEPOINT-Retry zaehlt bei Kollision neu.
        """
        mitarbeiter = await self._mitarbeiter_laden(tenant_id, data.mitarbeiter_id)
        if data.auftrag_id is not None:
            await self._auftrag_pruefen(tenant_id, data.auftrag_id)
        name = " ".join(filter(None, [mitarbeiter.vorname, mitarbeiter.nachname]))
        if not name:
            name = "Unbekannt"
        kenntnis = data.kenntnisnahme_am or heute_berlin()

        for versuch in range(_NUMMER_VERSUCHE):
            unfall = self._unfall_bauen(
                tenant_id=tenant_id,
                user_id=user_id,
                data=data,
                name=name,
                kenntnis=kenntnis,
                unfall_nummer=await self._naechste_nummer(tenant_id),
            )
            try:
                # add im Savepoint-Scope: beim Rollback wird das Objekt
                # verworfen, statt mit alter Nummer pending zu bleiben.
                async with self.db.begin_nested():
                    self.db.add(unfall)
                    await self.db.flush()
                return unfall
            except IntegrityError:
                # Eine Konkurrenz-Erfassung hat die Nummer gewonnen ->
                # neu zaehlen und erneut einfuegen.
                if versuch == _NUMMER_VERSUCHE - 1:
                    raise ArbeitsunfallError(
                        "Unfall-Nummer konnte nicht eindeutig vergeben "
                        "werden, bitte erneut speichern",
                        status_code=409,
                    ) from None
        raise ArbeitsunfallError(
            "Unfall-Nummer konnte nicht eindeutig vergeben werden",
            status_code=409,
        )

    def _unfall_bauen(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        data: ArbeitsunfallCreateRequest,
        name: str,
        kenntnis: date,
        unfall_nummer: str,
    ) -> Arbeitsunfall:
        """Unfall-Objekt mit serverseitigen Feldern (Nummer, Frist) bauen."""
        return Arbeitsunfall(
            tenant_id=tenant_id,
            mitarbeiter_id=data.mitarbeiter_id,
            betroffener_name=name,
            auftrag_id=data.auftrag_id,
            erfasst_durch_user_id=user_id,
            unfall_nummer=unfall_nummer,
            ereignis_zeitpunkt=data.ereignis_zeitpunkt,
            ort=data.ort,
            unfallhergang=data.unfallhergang,
            verletzungsart=data.verletzungsart,
            koerperstelle=data.koerperstelle,
            toedlich=data.toedlich,
            arbeitsunfaehig_tage=data.arbeitsunfaehig_tage,
            erste_hilfe=data.erste_hilfe,
            erste_hilfe_durch=data.erste_hilfe_durch,
            zeugen=[z.model_dump() for z in (data.zeugen or [])] or None,
            kenntnisnahme_am=kenntnis,
            meldefrist_bis=meldefrist_berechnen(kenntnis),
            status="erfasst",
        )

    async def aktualisieren(
        self,
        *,
        tenant_id: UUID,
        unfall_id: UUID,
        data: ArbeitsunfallUpdateRequest,
    ) -> Arbeitsunfall:
        """Felder nur im Status 'erfasst' aenderbar; Kenntnisnahme-Aenderung
        setzt die Meldefrist neu."""
        unfall = await self.laden(tenant_id, unfall_id)
        if unfall.status != "erfasst":
            raise ArbeitsunfallError(
                "Nur erfasste Unfaelle sind bearbeitbar (gemeldete laufen "
                "ueber Storno + Neuanlage)",
                status_code=409,
            )
        if data.auftrag_id is not None:
            await self._auftrag_pruefen(tenant_id, data.auftrag_id)
        gesetzt = data.model_fields_set
        if "ort" in gesetzt:
            unfall.ort = data.ort
        if "unfallhergang" in gesetzt:
            unfall.unfallhergang = data.unfallhergang
        if "verletzungsart" in gesetzt:
            unfall.verletzungsart = data.verletzungsart
        if "koerperstelle" in gesetzt:
            unfall.koerperstelle = data.koerperstelle
        if "toedlich" in gesetzt:
            unfall.toedlich = data.toedlich
        if "arbeitsunfaehig_tage" in gesetzt:
            unfall.arbeitsunfaehig_tage = data.arbeitsunfaehig_tage
        if "erste_hilfe" in gesetzt:
            unfall.erste_hilfe = data.erste_hilfe
        if "erste_hilfe_durch" in gesetzt:
            unfall.erste_hilfe_durch = data.erste_hilfe_durch
        if "zeugen" in gesetzt:
            unfall.zeugen = [z.model_dump() for z in (data.zeugen or [])] or None
        if "kenntnisnahme_am" in gesetzt and data.kenntnisnahme_am is not None:
            unfall.kenntnisnahme_am = data.kenntnisnahme_am
            unfall.meldefrist_bis = meldefrist_berechnen(data.kenntnisnahme_am)
        if "auftrag_id" in gesetzt:
            unfall.auftrag_id = data.auftrag_id
        unfall.updated_at = datetime.now(timezone.utc)
        return unfall

    async def melden(
        self,
        *,
        tenant_id: UUID,
        unfall_id: UUID,
        data: ArbeitsunfallMeldungRequest,
    ) -> Arbeitsunfall:
        """BG-Meldung registrieren: erfasst -> gemeldet. Ab hier ist der
        Eintrag unveraenderlich (Korrektur nur Storno + Neuanlage)."""
        unfall = await self.laden(tenant_id, unfall_id)
        if unfall.status != "erfasst":
            raise ArbeitsunfallError(
                "Nur erfasste Unfaelle koennen gemeldet werden", status_code=409
            )
        gemeldet_am = data.gemeldet_am or heute_berlin()
        if gemeldet_am < unfall.kenntnisnahme_am:
            raise ArbeitsunfallError(
                "Meldedatum liegt vor der Kenntnisnahme", status_code=422
            )
        unfall.bg_gemeldet_am = gemeldet_am
        unfall.bg_aktenzeichen = data.bg_aktenzeichen
        unfall.status = "gemeldet"
        unfall.updated_at = datetime.now(timezone.utc)
        return unfall

    async def abschliessen(self, *, tenant_id: UUID, unfall_id: UUID) -> Arbeitsunfall:
        """Abschluss der Doku: erfasst|gemeldet -> abgeschlossen."""
        unfall = await self.laden(tenant_id, unfall_id)
        if unfall.status not in ("erfasst", "gemeldet"):
            raise ArbeitsunfallError(
                "Nur offene Unfaelle koennen abgeschlossen werden",
                status_code=409,
            )
        unfall.status = "abgeschlossen"
        unfall.updated_at = datetime.now(timezone.utc)
        return unfall

    async def stornieren(
        self,
        *,
        tenant_id: UUID,
        unfall_id: UUID,
        user_id: UUID,
        grund: str,
    ) -> Arbeitsunfall:
        """Storno statt Loeschung (GoBD) - nur admin/kolonnenfuehrer (Router).
        Stornierte Eintraege bleiben sichtbar (Belegkette)."""
        unfall = await self.laden(tenant_id, unfall_id)
        if unfall.status == "storniert":
            raise ArbeitsunfallError("Bereits storniert", status_code=409)
        unfall.status = "storniert"
        unfall.storno_grund = grund
        unfall.storniert_am = datetime.now(timezone.utc)
        unfall.storniert_durch_user_id = user_id
        unfall.updated_at = datetime.now(timezone.utc)
        return unfall
