"""
TimeStamps Backend - ArbZG Compliance Engine

Erzwingt Arbeitszeitgesetz-Grundregeln serverseitig im Schreibpfad
(VOR dem clock_in). Compliance-Dokumente (LEGAL_COMPLIANCE_REQUIREMENTS.md
BR-001..BR-016) sind die fachliche Quelle.

Design-Regel: Zwei Eskalationsstufen.

1. BLOCK (raise 422): Was sich nicht nachtraeglich ausgleichen laesst.
   Bsp. 11h-Ruhezeit: wenn die letzte Schicht <11h zurueckliegt, darf
   nicht gestempelt werden.

2. WARNUNG + Audit: Was begruendet werden darf (Notfall, Bereitschaft,
   BV-Regel). Wird im Audit-Log als Compliance-Warning dokumentiert,
   geht aber durch.

Bezug:
- ArbZG §3   Max 8h werktäglich (netto, ohne Pausen), Ausnahme auf 10h
             wenn Ausgleich in 6 Monaten
- ArbZG §4   Ruhepausen: 30 min bei MEHR ALS 6h, 45 min bei MEHR ALS 9h
- ArbZG §5   Ruhezeit: mind. 11h zwischen zwei Schichten (nur bei
             Arbeitsaufnahme relevant, nicht beim Ausstempeln/Pause starten)

Tagesgrenzen werden in der konfigurierten Ortszeit gezogen (Mandant/Auftrag,
Default Europe/Berlin), nicht in UTC — sonst werden Nachtschichten und
frühe Schichten falsch zerschnitten.
"""
from datetime import datetime, timedelta, timezone
from typing import Iterable, List, Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.zeiteintrag_repo import ZeiteintragRepo
from app.repositories.audit_repo import AuditRepo
from app.utils.schichtpaarung import (  # noqa: F401 — LOKALE_ZEITZONE bleibt exportiert
    ARBEITSAUFNAHME_TYPEN,
    LOKALE_ZEITZONE,
    lokales_datum_in_tz,
    merge_intervalle,
    netto_je_schicht,
    paare_pausen,
    paare_schichten,
    pausen_in_fenster,
    resolve_zeitzone,
    SCHICHTBEGINN_TYPEN,
    SCHICHTGRENZEN_TYPEN,
)

# ArbZG-Schwellwerte (in Sekunden / Stunden)
MAX_TAGESARBEITSZEIT_REGULAER = 8 * 3600
MAX_TAGESARBEITSZEIT_AUSNAHME = 10 * 3600
MIN_RUHEZEIT = 11 * 3600
MIN_PAUSE_AB_6H = 30 * 60
MIN_PAUSE_AB_9H = 45 * 60


class ArbZGViolation(Exception):
    """Raised when a hard ArbZG constraint blocks the action (HTTP 422)."""

    def __init__(self, message: str, *, regel: str):
        super().__init__(message)
        self.regel = regel


def letztes_schichtende(eintraege: Iterable) -> Optional[datetime]:
    """
    Ende der letzten ABGESCHLOSSENEN Schicht = juengstes 'gehen', aber nur,
    wenn seitdem keine Schicht begonnen wurde: Eine offene Schicht
    (kommen/dienstgang nach dem gehen, auch in Pause) hat kein Ende und loest
    keine §5-Pruefung aus. 'pause_ende' ist weder Schichtende noch
    Schichtbeginn.

    Es zaehlen die zwei neuesten Schichtgrenzen (neueste zuerst); die Aufrufer
    lesen genau diese aus der DB. Ein 'gehen' im selben Augenblick wie ein
    Schichtbeginn (Korrektur, Klon) zaehlt als Schichtende: Die Reihenfolge
    gleichzeitiger Eintraege ist zufaellig.
    """
    grenzen = [e for e in eintraege if e.typ in SCHICHTGRENZEN_TYPEN]
    if not grenzen:
        return None
    if grenzen[0].typ == "gehen":
        return grenzen[0].timestamp
    zweites = grenzen[1] if len(grenzen) > 1 else None
    if (
        zweites is not None
        and zweites.typ == "gehen"
        and zweites.timestamp == grenzen[0].timestamp
    ):
        return zweites.timestamp
    return None


class ArbZGService:
    """
    Compliance-Pruefungen fuer Zeiterfassungs-Operationen.

    Wird VOR dem clock_in aufgerufen. Wirft ArbZGViolation bei harten
    Verstößen, gibt Warnungs-Liste für dokumentierte Ausnahmen zurück.
    """

    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = ZeiteintragRepo(session)
        self.audit = AuditRepo(session)

    async def validate_clock_in(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        clock_time: datetime,
        typ: str = "kommen",
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
        zeitzone: Optional[str] = None,
    ) -> List[str]:
        """
        Prüft ArbZG-Regeln VOR dem clock_in.

        Args:
            typ: Event-Typ (kommen/gehen/pause_start/pause_ende/dienstgang).
                §5 (Ruhezeit) blockiert NUR bei Arbeitsaufnahme (kommen,
                dienstgang, pause_ende nach einem Schichtende) — Ausstempeln
                und Pause starten dürfen nie an der Ruhezeit scheitern.
            zeitzone: IANA-Name der Auswertungszeitzone (Mandant/Auftrag).
                None/leer/ungültig = Europe/Berlin — ein kaputter Settings-Wert
                darf das Stempeln nie blockieren.

        Returns:
            Liste von Warnungen (dokumentationspflichtig, aber nicht blockierend)

        Raises:
            ArbZGViolation: wenn eine harte Regel verletzt wird (422)
        """
        warnings: List[str] = []
        tz = resolve_zeitzone(zeitzone, fallback_on_invalid=True)

        # === BLOCK: ArbZG §5 — 11h-Ruhezeit (nur bei Arbeitsaufnahme) ===
        if typ in ARBEITSAUFNAHME_TYPEN:
            # Nur die zwei neuesten Schichtgrenzen: Ein Fenster ueber alle
            # Eintraege liesse sich mit Pausen-Stempeln fuellen, bis das Gehen
            # nicht mehr gelesen wuerde.
            eintraege = await self.repo.list_for_user(
                tenant_id=tenant_id,
                user_id=user_id,
                typen=SCHICHTGRENZEN_TYPEN,
                limit=2,
            )
            letzte_schicht_ende = letztes_schichtende(eintraege)
            if letzte_schicht_ende is not None:
                ruhezeit = (clock_time - letzte_schicht_ende).total_seconds()
                if ruhezeit < MIN_RUHEZEIT:
                    # the concrete local time instead of a minute count: the
                    # employee reads this message on the stamp button — in
                    # der Auswertungszeitzone des Mandanten/Auftrags (Wave 6)
                    frei_ab = (
                        letzte_schicht_ende + timedelta(seconds=MIN_RUHEZEIT)
                    ).astimezone(tz)
                    raise ArbZGViolation(
                        f"ArbZG §5: 11-Stunden-Ruhezeit nicht eingehalten. "
                        f"Arbeit darf erst wieder am {frei_ab:%d.%m.%Y} um {frei_ab:%H:%M} Uhr "
                        f"aufgenommen werden.",
                        regel="ArbZG_5_Ruhezeit",
                    )

        # === WARNUNG: ArbZG §3 — Tagesarbeitszeit 8h/10h ===
        tages_arbeitszeit = await self._berechne_tagesarbeitszeit(
            tenant_id=tenant_id, user_id=user_id, referenz_zeit=clock_time, tz=tz
        )
        if tages_arbeitszeit > MAX_TAGESARBEITSZEIT_AUSNAHME:
            warnings.append(
                f"ArbZG §3: Tagesarbeitszeit bereits "
                f"{tages_arbeitszeit / 3600:.1f}h (Maximum 10h). "
                f"Weiterarbeitszeit ist gesetzwidrig."
            )
        elif tages_arbeitszeit > MAX_TAGESARBEITSZEIT_REGULAER:
            warnings.append(
                f"ArbZG §3: Tagesarbeitszeit >8h "
                f"({tages_arbeitszeit / 3600:.1f}h). "
                f"10h sind nur mit Ausgleich innerhalb 6 Monaten zulässig."
            )

        # === WARNUNG: ArbZG §4 — Pausenregelung (Schwelle: MEHR ALS 6h/9h) ===
        if tages_arbeitszeit > 9 * 3600:
            min_pause = MIN_PAUSE_AB_9H
        elif tages_arbeitszeit > 6 * 3600:
            min_pause = MIN_PAUSE_AB_6H
        else:
            min_pause = 0

        if min_pause > 0:
            pause_sekunden = await self._berechne_pausenzeit_heute(
                tenant_id=tenant_id, user_id=user_id, referenz_zeit=clock_time, tz=tz
            )
            if pause_sekunden < min_pause:
                fehlende_min = (min_pause - pause_sekunden) // 60
                warnings.append(
                    f"ArbZG §4: Pausenzeit heute erst "
                    f"{pause_sekunden // 60} Minuten (Vorschrift: "
                    f"{min_pause // 60} Minuten). "
                    f"Fehlende {fehlende_min} Minuten bitte dokumentieren."
                )

        # Compliance-Warnungen im Audit-Log festhalten (GoBD-Vollständigkeit)
        if warnings:
            await self.audit.log(
                tenant_id=tenant_id,
                user_id=user_id,
                aktion="compliance_warning",
                entitaet_typ="zeiteintrag",
                entitaet_id=user_id,  # Referenz auf den betroffenen User
                neuer_wert={
                    "warnings": warnings,
                    "tages_arbeitszeit_sek": tages_arbeitszeit,
                    "kontext": "clock_in_pre_check",
                    "zeitzone": tz.key,
                },
                ip_adresse=ip_adresse,
                user_agent=user_agent,
            )

        return warnings

    # === Helper ===

    @staticmethod
    def _lokaler_tagesbeginn(zeit: datetime, tz=LOKALE_ZEITZONE) -> datetime:
        """Mitternacht des lokalen Kalendertags, als UTC-Zeitstempel."""
        lokal = zeit.astimezone(tz)
        return lokal.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(
            timezone.utc
        )

    async def _berechne_tagesarbeitszeit(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        referenz_zeit: datetime,
        tz=LOKALE_ZEITZONE,
    ) -> float:
        """
        Berechnet bisherige NETTO-Arbeitszeit des lokalen Kalendertages
        (kommen-gehen MINUS Pausen, §3 ArbZG).

        Zaehlt dieselben Schichten wie der Ist-Abgleich: eine Schicht gehoert
        zu ihrem Start-Tag, Pausen sind auf das Schichtfenster geclippt.
        Ohne Vorlauf um einen Tag fehlte das 'kommen' einer Nachtschicht
        (Vortag) - das 'gehen' am Folgetag wurde dann verworfen und die
        Tagesarbeitszeit war fuer jeden Nachtarbeiter dauerhaft 0, sodass
        §3 (8h/10h) und §4 (Pausenpflicht) nie gewarnt haben.
        """
        netto, _ = await self._tageswerte(
            tenant_id=tenant_id, user_id=user_id, referenz_zeit=referenz_zeit, tz=tz
        )
        return netto

    async def _berechne_pausenzeit_heute(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        referenz_zeit: datetime,
        tz=LOKALE_ZEITZONE,
    ) -> float:
        """Pausenzeit der heutigen Schichten, auf das Schichtfenster geclippt.

        Dieselbe Menge, die der Ist-Abgleich als 'pausen_sek' fuehrt - eine
        Pause teilweise ausserhalb der Schicht zaehlt nur anteilig.
        """
        _, pausen = await self._tageswerte(
            tenant_id=tenant_id, user_id=user_id, referenz_zeit=referenz_zeit, tz=tz
        )
        return pausen

    async def _tageswerte(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        referenz_zeit: datetime,
        tz=LOKALE_ZEITZONE,
    ) -> tuple[float, float]:
        """(netto_arbeitszeit_sek, pausen_sek) der Schichten des lokalen Tages."""
        tag = lokales_datum_in_tz(referenz_zeit, tz)
        tag_start = self._lokaler_tagesbeginn(referenz_zeit, tz)

        # Vorlauf um einen Tag: das 'kommen' einer Nachtschicht liegt am
        # Vortag, das 'gehen' am heutigen Tag.
        eintraege = await self.repo.list_for_user(
            tenant_id=tenant_id,
            user_id=user_id,
            von_datum=tag_start - timedelta(days=1),
            bis_datum=referenz_zeit,
            limit=500,
        )

        schichten, _ = paare_schichten(eintraege)
        pausen = paare_pausen(eintraege)

        arbeitszeit = 0.0
        pausen_sek = 0.0
        for start, ende, netto_sek in netto_je_schicht(
            schichten, pausen, offenes_ende=referenz_zeit
        ):
            if lokales_datum_in_tz(start, tz) != tag:
                continue
            arbeitszeit += netto_sek
            fenster = merge_intervalle(pausen_in_fenster(pausen, start, ende))
            pausen_sek += sum((pe - ps).total_seconds() for ps, pe in fenster)
        return arbeitszeit, pausen_sek
