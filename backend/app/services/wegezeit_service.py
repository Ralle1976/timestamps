"""
TimeStamps Backend - Wegezeit (Planer 2.0)

Deterministische Fahrzeit-/Puffer-Rechnung zwischen zwei Auftrags-
Standorten fuer die Planungstafel: Luftlinie (Haversine) geteilt durch die
Durchschnittsgeschwindigkeit, nie unter dem Mindestpuffer. Keine Datenbank,
kein HTTP, keine Routing-Engine - das Ergebnis ist ein Planungshinweis.
Die Regel, die daraus Board-Konflikte macht, liegt in
planungstafel_wegezeit (dort auch der Slot-Fallback ohne Uhrzeit).

shortcut: Luftlinie statt Strassenroute (unterschaetzt die Fahrzeit um
20-40 %). Tempo und Puffer sind Funktionsargumente, noch keine
Mandanten-Einstellung; Upgrade, sobald eine Routing-Engine oder
mandantenweise Werte gewuenscht sind.
"""
import math

from app.services.gps_service import haversine_distance_m

STANDARD_GESCHWINDIGKEIT_KMH = 45.0
STANDARD_MINDESTPUFFER_MIN = 30


def fahrzeit_minuten(
    distanz_m: float, *, geschwindigkeit_kmh: float = STANDARD_GESCHWINDIGKEIT_KMH,
) -> int:
    """Fahrzeit in Minuten, aufgerundet."""
    if geschwindigkeit_kmh <= 0:
        raise ValueError("geschwindigkeit_kmh muss groesser 0 sein")
    minuten = distanz_m / 1000.0 / geschwindigkeit_kmh * 60.0
    return math.ceil(round(minuten, 6))


def erforderliche_luecke_minuten(
    lat1: float, lng1: float, lat2: float, lng2: float, *,
    geschwindigkeit_kmh: float = STANDARD_GESCHWINDIGKEIT_KMH,
    mindestpuffer_min: float = STANDARD_MINDESTPUFFER_MIN,
) -> int:
    """Mindestabstand zwischen Einsatzende und Folgeeinsatz: die Fahrzeit,
    nie unter dem Mindestpuffer (Ruest- und Umladezeit)."""
    if mindestpuffer_min < 0:
        raise ValueError("mindestpuffer_min darf nicht negativ sein")
    fahrzeit = fahrzeit_minuten(
        haversine_distance_m(lat1, lng1, lat2, lng2),
        geschwindigkeit_kmh=geschwindigkeit_kmh,
    )
    return max(fahrzeit, math.ceil(mindestpuffer_min))
