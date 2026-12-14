"""ArbZG-Auswertungskontext: Zeitzone + Clock-Drift-Policy (Wave 6).

Der clockin- (und Kiosk-)Pfad muss vor der ArbZG-Pruefung wissen, in welcher
Zeitzone die Tagesgrenzen (§3/§4) gezogen werden, und welche Drift-Schwellen
gelten. Auflösungsordnung für die Zeitzone: Auftrag (Einsatzort im Ausland)
> Mandant > Europe/Berlin. Drift-Policy gilt mandantenweit.

Tolerant by design: Fehlt die tenant_settings-Zeile (frischer Tenant, Unit-
Tests) oder ist der gespeicherte Name ungültig, greifen die Defaults — ein
kaputter Settings-Wert darf das Stempeln nie blockieren.
"""
import uuid
from dataclasses import dataclass
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.auftrag import Auftrag
from app.models.tenant_settings import TenantSettings
from app.utils.schichtpaarung import LOKALE_ZEITZONE

DEFAULT_ARBZG_ZEITZONE = "Europe/Berlin"
DEFAULT_DRIFT_WARN_SEC = 120
DEFAULT_DRIFT_BLOCK_SEC = 600


@dataclass(frozen=True)
class ClockDriftPolicy:
    """Schwellen in Sekunden; None = Stufe deaktiviert."""

    warn_sec: Optional[int]
    block_sec: Optional[int]


async def lade_arbzg_zeitzone(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    auftrag_id: Optional[uuid.UUID] = None,
) -> str:
    """Zeitzonen-Name für die ArbZG-Tagesgrenzen (Auftrag > Mandant > Default).

    Rückgabe ist der IANA-Name (nicht ZoneInfo): der ArbZGService und die
    Audit-Einträge sollen denselben String führen.
    """
    auftrag_tz = None
    if auftrag_id is not None:
        # tenant_id im Filter (Defense-in-Depth): der Router validiert die
        # Referenz zwar vorab, der Helper bleibt ohne diese Annahme korrekt.
        auftrag_tz = (
            await db.execute(
                select(Auftrag.arbzg_zeitzone).where(
                    Auftrag.id == auftrag_id,
                    Auftrag.tenant_id == tenant_id,
                )
            )
        ).scalar_one_or_none()
    mandant_tz = (
        await db.execute(
            select(TenantSettings.arbzg_zeitzone).where(
                TenantSettings.tenant_id == tenant_id
            )
        )
    ).scalar_one_or_none()
    return auftrag_tz or mandant_tz or DEFAULT_ARBZG_ZEITZONE


async def lade_clock_drift_policy(db: AsyncSession, tenant_id: uuid.UUID) -> ClockDriftPolicy:
    """Drift-Schwellen aus tenant_settings; Defaults, wenn Zeile/Wert fehlt."""
    row = (
        await db.execute(
            select(
                TenantSettings.clock_drift_warn_sec,
                TenantSettings.clock_drift_block_sec,
            ).where(TenantSettings.tenant_id == tenant_id)
        )
    ).first()
    if row is None:
        return ClockDriftPolicy(
            warn_sec=DEFAULT_DRIFT_WARN_SEC, block_sec=DEFAULT_DRIFT_BLOCK_SEC
        )
    warn, block = row
    return ClockDriftPolicy(
        warn_sec=warn if warn is not None else DEFAULT_DRIFT_WARN_SEC,
        block_sec=block if block is not None else DEFAULT_DRIFT_BLOCK_SEC,
    )


def bewerte_clock_drift(policy: ClockDriftPolicy, drift_sec: int) -> Optional[str]:
    """Einstufige Policy-Entscheidung: 'block', 'warn' oder None.

    Reine Funktion (kein I/O), damit der Block-Vorfall deterministisch und
    direkt testbar ist; der Router hält nur die Persistenz.
    """
    betrag = abs(drift_sec)
    if policy.block_sec is not None and betrag >= policy.block_sec:
        return "block"
    if policy.warn_sec is not None and betrag >= policy.warn_sec:
        return "warn"
    return None


def drift_warnung_text(drift_sec: int, policy: ClockDriftPolicy) -> str:
    """Nutzerlesbare Warnung für die clockin-Antwort und das Audit-Log."""
    vorzeichen = "vor" if drift_sec > 0 else "nach"
    minuten = abs(drift_sec) // 60
    sekunden = abs(drift_sec) % 60
    warn_min = (policy.warn_sec or 0) // 60
    return (
        f"Uhrzeit-Abweichung: Geräteuhr geht {minuten}:{sekunden:02d} min {vorzeichen} "
        f"(Toleranz {warn_min} min). Bitte Geräteuhr synchronisieren."
    )
