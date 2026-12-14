"""
TimeStamps Backend - Kiosk Terminal Service (MS 13)

State and stamping at the shared device: pair the stamps of yesterday and
today, name the legal next step, and write kommen/pause/gehen onto an order -
server time, tenant rounding, ArbZG pre-check and audit in the same
transaction.

After a fixed 'gehen' the pause automation runs in a second transaction: a
failure there must not undo the stamp (the response carries a warning instead).
"""
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID

import structlog

from app.models.mitarbeiter import Mitarbeiter
from app.schemas.kiosk import KIOSK_SCHRITTE
from app.services.arbzg_service import ArbZGService, ArbZGViolation
from app.services.arbzg_kontext import lade_arbzg_zeitzone
from app.services.kiosk_service import KioskFehler, KioskService, jetzt_utc, mitarbeiter_kurz
from app.services.pausen_automatik_service import PausenAutomatikService
from app.services.tenant_rundung import lade_mandanten_rundung
from app.utils.rundung import rundung_service
from app.utils.schichtpaarung import aware, lokales_datum, paare_pausen, paare_schichten

logger = structlog.get_logger()

GERAET = "kiosk"


def schritte(
    schichten: List[Tuple[datetime, Optional[datetime]]],
    pausen: List[Tuple[datetime, Optional[datetime]]],
) -> List[str]:
    """The legal next steps, in the order the buttons appear."""
    offen = [schicht for schicht in schichten if schicht[1] is None]
    if not offen:
        return ["kommen"]
    if any(pause[1] is None for pause in pausen):
        return ["pause_ende"]
    return ["pause_start", "gehen"]


class KioskTerminalService(KioskService):
    async def status(
        self, mitarbeiter: Mitarbeiter, *, jetzt: Optional[datetime] = None
    ) -> Dict[str, Any]:
        jetzt = jetzt or jetzt_utc()
        eintraege = await self.stempel_seit_gestern(mitarbeiter)
        schichten, _ = paare_schichten(eintraege)
        pausen = paare_pausen(eintraege)
        erlaubt = schritte(schichten, pausen)
        offene = [schicht for schicht in schichten if schicht[1] is None]
        laufende = [pause for pause in pausen if pause[1] is None]
        letzter = max(eintraege, key=lambda eintrag: eintrag.timestamp) if eintraege else None
        auftrag_name = None
        if letzter is not None and letzter.auftrag_id:
            auftrag_name = await self.repo.auftrag_name(
                tenant_id=mitarbeiter.tenant_id, auftrag_id=letzter.auftrag_id
            )
        return {
            "mitarbeiter": mitarbeiter_kurz(mitarbeiter),
            "offene_schicht": {"kommen_am": aware(offene[-1][0])} if offene else None,
            "laufende_pause": {"seit": aware(laufende[-1][0])} if laufende else None,
            "letzter_stempel": (
                {
                    "typ": letzter.typ,
                    "timestamp": aware(letzter.timestamp),
                    "auftrag_name": auftrag_name,
                }
                if letzter is not None
                else None
            ),
            "naechster_schritt": erlaubt[0],
            "erlaubte_schritte": erlaubt,
        }

    async def auftraege(self, tenant_id: UUID) -> List[Dict[str, Any]]:
        return [
            {"id": auftrag.id, "nummer": auftrag.nummer, "name": auftrag.name}
            for auftrag in await self.repo.aktive_auftraege(tenant_id=tenant_id)
        ]

    async def stempeln(
        self,
        mitarbeiter: Mitarbeiter,
        *,
        typ: str,
        auftrag_id: Optional[UUID] = None,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
        jetzt: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """Stamps for the identified employee; a wrong step answers 409 with
        the legal next one."""
        jetzt = jetzt or jetzt_utc()
        if typ not in KIOSK_SCHRITTE:
            raise KioskFehler(422, "Unbekannter Stempeltyp.")
        tenant_id = mitarbeiter.tenant_id
        eintraege = await self.stempel_seit_gestern(mitarbeiter)
        schichten, _ = paare_schichten(eintraege)
        pausen = paare_pausen(eintraege)
        erlaubt = schritte(schichten, pausen)
        if typ not in erlaubt:
            raise KioskFehler(
                409, f"Der Schritt {typ} ist jetzt nicht möglich.",
                naechster_schritt=erlaubt[0],
            )
        if auftrag_id is not None:
            if await self.repo.auftrag_name(tenant_id=tenant_id, auftrag_id=auftrag_id) is None:
                raise KioskFehler(422, "Der Auftrag gehört nicht zu Ihrem Mandanten.")

        warnungen: List[str] = []
        # Wave 6: ArbZG-Tagesgrenzen in der konfigurierten Zeitzone ziehen
        # (Auftrag-Override > Mandant > Europe/Berlin); Drift-Policy gilt
        # nur im App-clockin, nicht am Kiosk-Terminal.
        stempel_tz = await lade_arbzg_zeitzone(self.session, tenant_id, auftrag_id=auftrag_id)
        try:
            warnungen = await ArbZGService(self.session).validate_clock_in(
                tenant_id=tenant_id,
                user_id=mitarbeiter.id,
                clock_time=jetzt,
                typ=typ,
                ip_adresse=ip_adresse,
                user_agent=user_agent,
                zeitzone=stempel_tz,
            )
        except ArbZGViolation as exc:
            await self.session.rollback()
            raise KioskFehler(422, str(exc), regel=exc.regel)

        rundung = await lade_mandanten_rundung(self.session, tenant_id)
        gerundet = rundung_service.runde_zeit(
            timestamp=jetzt, rundung=rundung, richtung="mathematisch"
        )
        eintrag = await self.zeit_repo.create(
            tenant_id=tenant_id,
            user_id=mitarbeiter.id,
            typ=typ,
            timestamp=jetzt,
            timestamp_gerundet=gerundet,
            auftrag_id=auftrag_id,
            device_info=GERAET,
            is_manual=False,
            herkunft="stempel",
        )
        await self.log(
            tenant_id, mitarbeiter.id, "kiosk_clockin",
            {
                "typ": typ,
                "timestamp": jetzt.isoformat(),
                "timestamp_gerundet": gerundet.isoformat(),
                "auftrag_id": str(auftrag_id) if auftrag_id else None,
            },
            entitaet_id=eintrag.id,
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )
        # first transaction: the stamp and its audit entry are final
        await self.session.commit()

        pausen_ergaenzt: List[Dict[str, Any]] = []
        if typ == "gehen":
            pausen_ergaenzt, hinweis = await self._pausen_ergaenzen(mitarbeiter)
            if hinweis:
                warnungen.append(hinweis)

        return {
            "id": eintrag.id,
            "typ": typ,
            "timestamp": jetzt,
            "timestamp_gerundet": gerundet,
            "auftrag_id": auftrag_id,
            "pause_ergaenzt": pausen_ergaenzt[0] if pausen_ergaenzt else None,
            "pausen_ergaenzt": pausen_ergaenzt,
            "warnungen": warnungen,
        }

    async def _pausen_ergaenzen(
        self, mitarbeiter: Mitarbeiter
    ) -> Tuple[List[Dict[str, Any]], Optional[str]]:
        """Second transaction: a failure must not undo the stamp."""
        heute = lokales_datum(jetzt_utc())
        try:
            ergebnis = await PausenAutomatikService(self.session).ergaenze_fuer_zeitraum(
                tenant_id=mitarbeiter.tenant_id,
                user_ids=[mitarbeiter.id],
                von=heute,
                bis=heute,
            )
            await self.session.commit()
        except Exception:
            await self.session.rollback()
            logger.error(
                "kiosk_pausen_automatik_failed",
                tenant_id=str(mitarbeiter.tenant_id),
                user_id=str(mitarbeiter.id),
            )
            return [], "Der Stempel ist gespeichert, die Pausenautomatik ist fehlgeschlagen."
        return ergebnis.ergaenzt, None
