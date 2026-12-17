"""Demo-Seed SüdWerk: Stempelarten-Verteilung (5 Arten).

Alle 5 Stempelarten nach Personalnummer-Hash deterministisch verteilt:
- web: Browser-basierte Zeiterfassung (30%)
- mobile_pwa: PWA App auf Smartphone (25%)
- kiosk_terminal: Stationäres Wandterminal/Kiosk (20%)
- offline_sync: Offline-PWA mit späterer Synchronisation (15%)
- kolonnen_sammel: Kolonnenführer stempelt für ganze Gruppe (10%)
"""
from __future__ import annotations

from typing import Dict, List
from uuid import UUID

from app.models.mitarbeiter import Mitarbeiter


STEMPELARTEN = ("web", "mobile_pwa", "kiosk_terminal", "offline_sync", "kolonnen_sammel")


def verteilen_stempeltypen(
    employees: List[Mitarbeiter],
    anteil: Dict[str, float],
) -> Dict[UUID, str]:
    """Weist jedem MA deterministisch eine Stempelart zu (nach personalnummer Hash).

    Args:
        employees: Liste der Mitarbeiter
        anteil: Dict mit Stempelart -> Anteil (Summe = 1.0)

    Returns:
        Dict: Mitarbeiter-ID -> Stempelart
    """
    # Validierung
    total = sum(anteil.values())
    if abs(total - 1.0) > 0.001:
        raise ValueError(f"Anteile summieren sich auf {total}, muss 1.0 sein")

    # Kumulative Grenzen berechnen
    boundaries = []
    cumsum = 0.0
    for art, share in anteil.items():
        cumsum += share
        boundaries.append((art, cumsum))

    result: Dict[UUID, str] = {}
    for emp in employees:
        if not emp.erfasst_eigene_zeit:
            continue
        # Hash aus Personalnummer (deterministisch)
        if emp.personalnummer:
            h = hash(emp.personalnummer) % 10000 / 10000.0  # 0.0 - 1.0
        else:
            h = hash(str(emp.id)) % 10000 / 10000.0

        # In Bucket einsortieren
        for art, boundary in boundaries:
            if h <= boundary:
                result[emp.id] = art
                break

    return result


def get_stempeltyp_fuer_mitarbeiter(emp: Mitarbeiter, mapping: Dict[UUID, str]) -> str:
    """Liefert Stempelart für einen Mitarbeiter (Fallback: web)."""
    return mapping.get(emp.id, "web")


# Für Plan-Integration: Funktion wird in plan_2y.py als _stempeletyp_fuer_emp verwendet
# basierend auf emp_idx Hash (nicht personalnummer, da Plan vor MA-Erstellung läuft)