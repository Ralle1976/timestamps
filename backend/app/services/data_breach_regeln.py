"""Zustandsregeln und Risikheuristik des Datenpannen-Registers (DSGVO Art. 33/34).

Reine Funktionen ohne Datenbankzugriff: sie lesen einen Register-Eintrag und
heben BreachStateError, wenn der Schritt nicht zu seinem Zustand passt.
"""
from __future__ import annotations

from app.models.data_breach import DataBreach
from app.schemas.data_breach import (
    ABGESCHLOSSEN,
    BreachStatus,
    RiskLevel,
    risiko_lesen,
    status_lesen,
)

# Bis zur Behoerdenmeldung darf ein Schritt den Status fortschreiben; danach
# bleibt der Register-Stand, wo er ist
VOR_MELDUNG = (BreachStatus.DETECTED, BreachStatus.RISK_ASSESSMENT, BreachStatus.NOTIFICATION_PENDING)


class BreachNotFound(ValueError):
    """Keine Datenpanne mit dieser Kennung im Mandanten."""


class BreachStateError(ValueError):
    """Der Schritt passt nicht zum Zustand der Panne; der Kode steht in der Antwort."""

    def __init__(self, code: str, text: str):
        super().__init__(f"{text} ({code})")
        self.code = code


def risiko_einstufen(breach: DataBreach) -> RiskLevel:
    """Finanz- und Gesundheitsdaten sind kritisch; sonst zaehlt die Zahl der betroffenen Personen."""
    kategorien = [str(kategorie).lower() for kategorie in breach.affected_data_categories or []]
    if any("financial" in kategorie or "health" in kategorie for kategorie in kategorien):
        return RiskLevel.CRITICAL
    personen = breach.approximate_data_subjects_count or 0
    if personen > 1000:
        return RiskLevel.HIGH
    if personen > 100:
        return RiskLevel.MEDIUM
    return RiskLevel.LOW


def offen_pruefen(breach: DataBreach) -> None:
    if status_lesen(breach.status) in ABGESCHLOSSEN:
        raise BreachStateError("ALREADY_CLOSED", "Die Datenpanne ist bereits abgeschlossen")


def abschluss_pruefen(breach: DataBreach) -> None:
    """Abschluss verlangt die Einstufung und - bei Meldepflicht - die Behoerdenmeldung."""
    offen_pruefen(breach)
    risiko = risiko_lesen(breach.risk_level)
    if risiko is None:
        raise BreachStateError("RISK_NOT_CLASSIFIED", "Das Risiko ist noch nicht eingestuft")
    if risiko != RiskLevel.LOW and breach.authority_notified_at is None:
        raise BreachStateError(
            "AUTHORITY_NOTIFICATION_MISSING", "Bei Meldepflicht ist zuerst die Aufsichtsbehörde zu melden"
        )


def betroffenen_info_pruefen(breach: DataBreach) -> None:
    """Art. 34: vorgeschrieben ab hohem Risiko - vorher gibt es nichts zu versenden."""
    offen_pruefen(breach)
    risiko = risiko_lesen(breach.risk_level)
    if risiko is None:
        raise BreachStateError("RISK_NOT_CLASSIFIED", "Das Risiko ist noch nicht eingestuft")
    if risiko not in (RiskLevel.HIGH, RiskLevel.CRITICAL):
        raise BreachStateError(
            "RISK_TOO_LOW", "Die Betroffenenbenachrichtigung ist erst ab hohem Risiko vorgeschrieben"
        )
