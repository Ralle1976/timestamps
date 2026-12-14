"""
TimeStamps Backend - BuchungsService (MS 2, Schicht B)
Geschaeftsregeln der Auftrags-/Leistungsbuchung:

- Interner Sammelauftrag: Zeiten ohne auftrag_id laufen auf den internen
  Gemeinkosten-Sammelauftrag des Mandanten (Werkstatt, Lager, Ruestzeit,
  Buero). Der interne Auftrag ist nicht loesch-/deaktivierbar.
- Ueberschneidungsschutz pro MITARBEITER: ein Mensch kann nicht zweimal
  gleichzeitig arbeiten. Parallele Buchungen verschiedener Mitarbeiter
  (Kolonne/Multikolonne, Tageswechsel) sind kein Konflikt.
- Maximal eine offene Buchung je Mitarbeiter (SELECT ... FOR UPDATE gegen
  das Doppel-Start-Rennen).
- Kolonnen-/Multikolonnen-Buchung erzeugt je ausgewaehltem Mitglied eine
  eigene Buchungszeile; der Aufrufer (kolonnenfuehrer-Rolle) darf nur
  Mitglieder eigener Kolonnen buchen, admins beliebige eigene Mandanten-
  Mitglieder.
"""
from datetime import date, datetime, timezone
from typing import List, Optional
import uuid

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
import structlog

from app.models.auftrag import Auftrag
from app.models.auftrag_leistung import AuftragsLeistung
from app.models.kolonne import Kolonne
from app.models.kolonne_mitglied import KolonneMitglied
from app.models.zeitbuchung import Zeitbuchung
from app.models.tenant import TenantSettings
from app.core.auth import TokenPayload
from app.repositories.zeitbuchung_repo import ZeitbuchungRepo
from app.utils.schichtpaarung import lokales_datum

logger = structlog.get_logger()

LEISTUNG_ENTITAET = "auftrag_leistung"
BUCHUNG_ENTITAET = "zeitbuchung"

# Fehler-Schluessel, die der Router in HTTP-Status uebersetzt
class BuchungError(Exception):
    """Business rule violation — Router mappt auf 409/422."""

    def __init__(self, meldung: str, status_code: int = 409):
        super().__init__(meldung)
        self.meldung = meldung
        self.status_code = status_code


class BuchungService:
    """Rules for Schicht-B bookings. All methods require tenant_id."""

    def __init__(self, db: AsyncSession):
        self.db = db

    # ------------------------------------------------------------------
    # Interner Sammelauftrag
    # ------------------------------------------------------------------

    async def interner_auftrag(self, tenant_id: uuid.UUID) -> Auftrag:
        """Der interne Gemeinkosten-Sammelauftrag des Mandanten (aktiv).

        Die Migration seeded einen; fehlt er (z.B. geloescht ausserhalb
        der App), wird er idempotent nachgelegt statt die Buchung zu
        verwerfen.
        """
        auftrag = (
            await self.db.execute(
                select(Auftrag)
                .where(Auftrag.tenant_id == tenant_id)
                .where(Auftrag.typ == "intern")
                .limit(1)
            )
        ).scalar_one_or_none()
        if auftrag is not None:
            return auftrag

        auftrag = Auftrag(
            tenant_id=tenant_id,
            name="Interne Zeiten (Gemeinkosten)",
            nummer=None,
            typ="intern",
            status="aktiv",
            is_active=True,
        )
        self.db.add(auftrag)
        await self.db.flush()
        logger.info("interner_auftrag_nachgelegt", tenant_id=str(tenant_id))
        return auftrag

    async def pruefe_auftrag_buchbar(
        self, tenant_id: uuid.UUID, auftrag_id: uuid.UUID
    ) -> Auftrag:
        """Auftrag muss im Mandanten existieren und aktiv sein."""
        auftrag = (
            await self.db.execute(
                select(Auftrag)
                .where(Auftrag.tenant_id == tenant_id)
                .where(Auftrag.id == auftrag_id)
            )
        ).scalar_one_or_none()
        if auftrag is None:
            raise BuchungError("Auftrag gehoert nicht zum eigenen Mandanten", 422)
        if auftrag.typ == "intern":
            return auftrag  # intern ist immer buchbar
        if not auftrag.is_active or auftrag.status != "aktiv":
            raise BuchungError(
                "Auftrag ist nicht aktiv und kann nicht gebucht werden", 409
            )
        return auftrag

    async def pruefe_leistung(
        self,
        tenant_id: uuid.UUID,
        leistung_id: uuid.UUID,
        auftrag_id: uuid.UUID,
    ) -> Optional[AuftragsLeistung]:
        """Leistung muss existieren und zum gleichen Auftrag gehoeren."""
        leistung = (
            await self.db.execute(
                select(AuftragsLeistung)
                .where(AuftragsLeistung.tenant_id == tenant_id)
                .where(AuftragsLeistung.id == leistung_id)
            )
        ).scalar_one_or_none()
        if leistung is None:
            raise BuchungError("Leistung gehoert nicht zum eigenen Mandanten", 422)
        if leistung.auftrag_id != auftrag_id:
            raise BuchungError(
                "Leistung gehoert zu einem anderen Auftrag", 422
            )
        if not leistung.is_active:
            raise BuchungError("Leistung ist deaktiviert", 409)
        return leistung

    # ------------------------------------------------------------------
    # Buchungsmodus & Kolonnen-Autorisierung
    # ------------------------------------------------------------------

    async def lade_buchungsmodus(self, tenant_id: uuid.UUID) -> str:
        """Mandanten-Default (UI-Voreinstellung); der Request entscheidet."""
        wert = (
            await self.db.execute(
                select(TenantSettings.buchungsmodus).where(
                    TenantSettings.tenant_id == tenant_id
                )
            )
        ).scalar_one_or_none()
        return wert or "einzelbuchung"

    async def pruefe_kolonnen_autorisierung(
        self,
        *,
        current_user: TokenPayload,
        tenant_id: uuid.UUID,
        kolonne_id: uuid.UUID,
        mitglieder_ids: List[uuid.UUID],
    ) -> None:
        """Kolonnen-/Multikolonnen-Buchung: nur ADMIN_ROLES, und ein
        kolonnenfuehrer darf nur eigene Kolonnen buchen. Jedes gewaehlte
        Mitglied muss aktiv in genau dieser Kolonne sein."""
        rolle = current_user.mitarbeiter.rolle if current_user.mitarbeiter else None
        if rolle not in ("admin", "kolonnenführer"):
            raise BuchungError(
                "Kolonnen-Buchung erfordert die Rolle kolonnenfuehrer oder admin",
                403,
            )

        kolonne = (
            await self.db.execute(
                select(Kolonne)
                .where(Kolonne.tenant_id == tenant_id)
                .where(Kolonne.id == kolonne_id)
            )
        ).scalar_one_or_none()
        if kolonne is None:
            raise BuchungError("Kolonne gehoert nicht zum eigenen Mandanten", 422)
        if rolle == "kolonnenführer" and kolonne.kolonnenfuehrer_id != current_user.user_id:
            raise BuchungError(
                "Kolonnen-Buchung nur fuer eigene Kolonnen erlaubt", 403
            )

        stichtag = date.today()
        aktive_mitglieder = (
            await self.db.execute(
                select(KolonneMitglied.user_id).where(
                    KolonneMitglied.tenant_id == tenant_id,
                    KolonneMitglied.kolonne_id == kolonne_id,
                    or_(KolonneMitglied.gueltig_von.is_(None), KolonneMitglied.gueltig_von <= stichtag),
                    or_(KolonneMitglied.gueltig_bis.is_(None), KolonneMitglied.gueltig_bis >= stichtag),
                )
            )
        ).scalars().all()
        aktive = set(aktive_mitglieder)
        for member_id in mitglieder_ids:
            if member_id not in aktive:
                raise BuchungError(
                    "Ein gewaehltes Mitglied gehoert nicht zu dieser Kolonne", 422
                )

    # ------------------------------------------------------------------
    # Start / Beenden / Storno
    # ------------------------------------------------------------------

    async def start_buchung(
        self,
        *,
        current_user: TokenPayload,
        tenant_id: uuid.UUID,
        auftrag_id: Optional[uuid.UUID],
        auftrag_leistung_id: Optional[uuid.UUID],
        modus: str,
        kolonne_id: Optional[uuid.UUID],
        mitglieder_ids: Optional[List[uuid.UUID]],
        start: Optional[datetime],
        notiz: Optional[str],
        intern_notiz: Optional[str] = None,
        kunden_leistungsbeschreibung: Optional[str] = None,
        ist_produktiv: Optional[bool] = None,
        ist_bezahlt: Optional[bool] = None,
        unproduktiv_grund: Optional[str] = None,
        start_gps: Optional[dict] = None,
    ) -> List[Zeitbuchung]:
        """Startet Buchungen (je Ziel-Mitarbeiter eine Zeile).

        Rueckgabe: erzeugte Buchungen (bei Kolonne mehrere).
        """
        repo = ZeitbuchungRepo(self.db)

        # Ziel-Mitarbeiter bestimmen
        if modus == "einzelbuchung":
            if kolonne_id is not None or mitglieder_ids:
                raise BuchungError(
                    "kolonne_id/mitglieder_ids nur bei modus kolonne/multikolonne",
                    422,
                )
            ziel_ids: List[uuid.UUID] = [current_user.user_id]
        else:
            if kolonne_id is None:
                raise BuchungError(
                    "modus kolonne/multikolonne braucht kolonne_id",
                    422,
                )
            resolved_mitglieder = list(mitglieder_ids or [])
            if modus == "multikolonne" and not resolved_mitglieder:
                stichtag = date.today()
                member_rows = (
                    await self.db.execute(
                        select(KolonneMitglied.user_id).where(
                            KolonneMitglied.tenant_id == tenant_id,
                            KolonneMitglied.kolonne_id == kolonne_id,
                            or_(KolonneMitglied.gueltig_von.is_(None), KolonneMitglied.gueltig_von <= stichtag),
                            or_(KolonneMitglied.gueltig_bis.is_(None), KolonneMitglied.gueltig_bis >= stichtag),
                        )
                    )
                ).scalars().all()
                resolved_mitglieder = list(member_rows)
            if not resolved_mitglieder:
                raise BuchungError(
                    "Diese Kolonne hat noch keine zugewiesenen Mitglieder.",
                    422,
                )
            await self.pruefe_kolonnen_autorisierung(
                current_user=current_user,
                tenant_id=tenant_id,
                kolonne_id=kolonne_id,
                mitglieder_ids=resolved_mitglieder,
            )
            ziel_ids = list(dict.fromkeys(resolved_mitglieder))  # dedupe, Reihenfolge

        # Auftrag aufloesen (Fallback: interner Sammelauftrag)
        if auftrag_id is None:
            auftrag = await self.interner_auftrag(tenant_id)
            auftrag_id = auftrag.id
        else:
            await self.pruefe_auftrag_buchbar(tenant_id, auftrag_id)

        leistung: Optional[AuftragsLeistung] = None
        if auftrag_leistung_id is not None:
            leistung = await self.pruefe_leistung(
                tenant_id, auftrag_leistung_id, auftrag_id
            )

        resolved_produktiv = (
            ist_produktiv
            if ist_produktiv is not None
            else (bool(getattr(leistung, "ist_produktiv", True)) if leistung is not None else True)
        )
        resolved_bezahlt = (
            ist_bezahlt
            if ist_bezahlt is not None
            else (bool(getattr(leistung, "ist_bezahlt", True)) if leistung is not None else True)
        )
        resolved_unprod_grund = unproduktiv_grund if not resolved_produktiv else None

        start_zeit = start or datetime.now(timezone.utc)

        erzeugt: List[Zeitbuchung] = []
        for ziel_id in ziel_ids:
            # Maximal eine offene Buchung je Mitarbeiter (gesperrt gegen Rennen)
            offene = await repo.offene_buchung_sperrend(
                tenant_id=tenant_id, user_id=ziel_id
            )
            if offene is not None:
                raise BuchungError(
                    "Es laeuft bereits eine offene Buchung fuer diesen Mitarbeiter",
                    409,
                )
            ueberschneidung = await repo.ueberschneidung(
                tenant_id=tenant_id,
                user_id=ziel_id,
                start_zeit=start_zeit,
                end_zeit=None,
            )
            if ueberschneidung is not None:
                raise BuchungError(
                    "Die Buchung ueberschneidet sich mit einer bestehenden Buchung",
                    409,
                )
            zb_kwargs = dict(
                tenant_id=tenant_id,
                user_id=ziel_id,
                auftrag_id=auftrag_id,
                auftrag_leistung_id=auftrag_leistung_id,
                kolonne_id=kolonne_id,
                start_zeit=start_zeit,
                notiz=notiz,
                intern_notiz=intern_notiz,
                kunden_leistungsbeschreibung=kunden_leistungsbeschreibung,
                ist_produktiv=resolved_produktiv,
                ist_bezahlt=resolved_bezahlt,
                unproduktiv_grund=resolved_unprod_grund,
            )
            if start_gps:
                zb_kwargs.update(start_gps)
            buchung = await repo.create(**zb_kwargs)
            erzeugt.append(buchung)
        return erzeugt

    async def beenden_buchung(
        self,
        *,
        current_user: TokenPayload,
        tenant_id: uuid.UUID,
        buchung_id: uuid.UUID,
        end: Optional[datetime],
        end_gps: Optional[dict] = None,
    ) -> Zeitbuchung:
        repo = ZeitbuchungRepo(self.db)
        buchung = await self._hol_buchung_mit_recht(
            current_user=current_user, tenant_id=tenant_id, buchung_id=buchung_id
        )
        if buchung.is_storniert:
            raise BuchungError("Buchung ist storniert und kann nicht beendet werden", 409)
        if buchung.end_zeit is not None:
            raise BuchungError("Buchung ist bereits beendet", 409)
        end_zeit = end or datetime.now(timezone.utc)
        if end_zeit <= buchung.start_zeit:
            raise BuchungError("Ende muss nach dem Start liegen", 422)
        end_kwargs = {"end_zeit": end_zeit}
        if end_gps:
            end_kwargs.update(end_gps)
        return await repo.beenden(buchung, **end_kwargs)

    async def storno_buchung(
        self,
        *,
        current_user: TokenPayload,
        tenant_id: uuid.UUID,
        buchung_id: uuid.UUID,
        grund: str,
    ) -> Zeitbuchung:
        repo = ZeitbuchungRepo(self.db)
        buchung = await self._hol_buchung_mit_recht(
            current_user=current_user, tenant_id=tenant_id, buchung_id=buchung_id
        )
        if buchung.is_storniert:
            raise BuchungError("Buchung ist bereits storniert", 409)
        return await repo.storno(
            buchung, storniert_von=current_user.user_id, grund=grund
        )

    async def aktualisiere_notiz(
        self,
        *,
        current_user: TokenPayload,
        tenant_id: uuid.UUID,
        buchung_id: uuid.UUID,
        notiz: Optional[str] = None,
        intern_notiz: Optional[str] = None,
        kunden_leistungsbeschreibung: Optional[str] = None,
    ) -> Zeitbuchung:
        repo = ZeitbuchungRepo(self.db)
        buchung = await self._hol_buchung_mit_recht(
            current_user=current_user, tenant_id=tenant_id, buchung_id=buchung_id
        )
        if buchung.is_storniert:
            raise BuchungError("Stornierte Buchungen koennen nicht geaendert werden", 409)
        hat_sperre = getattr(repo, "hat_gobd_notiz_sperre", None)
        if callable(hat_sperre):
            sperr_grund = await hat_sperre(tenant_id=tenant_id, buchung=buchung)
            if sperr_grund:
                raise BuchungError(sperr_grund, 409)
        if intern_notiz is None and kunden_leistungsbeschreibung is None:
            return await repo.set_notiz(buchung, notiz)
        return await repo.set_notiz(
            buchung,
            notiz,
            intern_notiz=intern_notiz,
            kunden_leistungsbeschreibung=kunden_leistungsbeschreibung,
        )

    # ------------------------------------------------------------------

    async def _hol_buchung_mit_recht(
        self,
        *,
        current_user: TokenPayload,
        tenant_id: uuid.UUID,
        buchung_id: uuid.UUID,
    ) -> Zeitbuchung:
        """Buchung laden mit Zugriffsrecht: eigene immer; ADMIN_ROLES
        alle im Mandanten (Korrektur im Backoffice)."""
        repo = ZeitbuchungRepo(self.db)
        buchung = await repo.get(tenant_id=tenant_id, buchung_id=buchung_id)
        if buchung is None:
            raise BuchungError("Buchung nicht gefunden", 404)
        rolle = current_user.mitarbeiter.rolle if current_user.mitarbeiter else None
        if buchung.user_id != current_user.user_id and rolle not in (
            "admin",
            "kolonnenführer",
        ):
            raise BuchungError("Buchung nicht gefunden", 404)
        return buchung

