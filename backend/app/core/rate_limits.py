"""
TimeStamps Backend - Rate Limiting Strategy
Zentrale Konfiguration für API Rate Limits

WICHTIG: Diese Limits schützen die API vor Missbrauch und Denial-of-Service Attacken
"""
from typing import Dict
from enum import Enum


class RateLimitCategory(str, Enum):
    """Kategorien für Rate Limits"""
    CLOCKIN = "clockin"           # Zeit-Stempeln (kritisch)
    HISTORY = "history"            # Abfragen
    CREATE = "create"              # Erstellen
    UPDATE = "update"              # Bearbeiten
    DELETE = "delete"              # Löschen
    EXPORT = "export"              # Datenexport (rechenintensiv)
    ADMIN = "admin"                # Admin-Operationen
    AUTH = "auth"                  # Authentifizierung
    PUBLIC = "public"              # Öffentliche Endpoints


# =============================================================================
# RATE LIMIT DEFINITIONS
# =============================================================================

RATE_LIMITS: Dict[str, str] = {
    # === Zeiterfassung Endpoints ===
    "clockin": "10/minute",           # Max 10 Clock-Ins/min (verhindert Spam)
    "history": "300/minute",          # Max 300 Leseabfragen/min (Multi-User Office NAT + SPA Navigation)

    # === CRUD Operations ===
    "create": "30/minute",            # Max 30 Creates/min (Anträge, Aufträge, etc.)
    "update": "60/minute",            # Max 60 Updates/min
    "delete": "10/minute",            # Max 10 Deletes/min (kritisch)

    # === Rechenintensive Operations ===
    "export": "30/minute",            # Max 30 Exports/min (API-Pulls + PDF/Excel)
    "export_large": "2/minute",       # Max 2 große Exports/min (>1000 Zeilen)
    "report_generate": "10/minute",   # Max 10 Report-Generierungen/min

    # === Admin Operations ===
    "admin": "300/minute",            # Admin-Lese/Verwaltungs-Endpoints
    "admin_bulk": "10/minute",        # Bulk-Operationen (z.B. Bulk-Delete)
    "mail_test": "3/minute",          # Testmail aus den Einstellungen (Spam-Schutz)

    # === Compliance/Read-Heavy Router (früher ohne Limits, S6) ===
    "audit": "200/minute",            # Audit-Log-Abfragen
    "audit_heavy": "10/minute",       # Hash-Chain-Verifikation über alle Einträge
    "cockpit": "120/minute",          # Cockpit-Kennzahlen (Dashboard/NAT-Teilung)
    "data_breach": "20/minute",       # DSGVO-Art.33/34-Management (selten)
    "jarbschg": "180/minute",         # JArbSchG-Compliance-Checks
    "download": "30/minute",          # Export-Datei-Downloads

    # === Authentication ===
    "login": "5/minute",              # Max 5 Login-Versuche/min (Brute-Force Schutz)
    "demo_login": "30/minute",        # Max 30 1-Klick-Demo-Rollenwechsel/min je Besucher-IP
    "demo_sandbox": "25/hour",        # Max 25 isolierte Demo-Sandboxes/Stunde/IP (§ 10.4)
    "register": "3/minute",           # Max 3 Registrierungen/min
    "password_reset": "3/minute",     # Max 3 Password-Resets/min
    "token_refresh": "20/minute",     # Max 20 Token-Refreshs/min (Anti-Abuse Auth Limit)

    # === Public/Health Endpoints ===
    "public": "300/minute",           # Public Endpoints (z.B. Demo-Status Polling)
    "health": "200/minute",           # Health-Checks (sehr großzügig für Monitoring)
    "telemetry": "30/minute",         # Frontend Client-Error Telemetrie (Missbrauchsschutz)

    # MS 13: Kiosk-Terminal. Limits sitzen an der IP - und ein Terminal teilt
    # sich eine IP mit allen Mitarbeitern, die dort stempeln.
    "kiosk_login": "30/minute",       # PIN-/Badge-Erkennung (Sperrung je Zugang kommt dazu)
    "kiosk_stempeln": "60/minute",    # Kommen/Pause/Gehen am gemeinsamen Terminal

    # === Fallback ===
    # Endpunkte ohne eigene Richtlinie. Ohne diesen Key bricht der Import
    # eines Routers ab, der RATE_LIMITS["default"] benutzt (KeyError beim
    # Einhaengen - der Router ist dann gar nicht registrierbar).
    "default": "200/minute",
}


# =============================================================================
# ENDPOINT-SPEZIFISCHE LIMITS
# =============================================================================

ENDPOINT_LIMITS: Dict[str, str] = {
    # Zeiterfassung
    "/api/v1/zeiterfassung/clockin": RATE_LIMITS["clockin"],
    "/api/v1/zeiterfassung/history": RATE_LIMITS["history"],
    "/api/v1/zeiterfassung/entries/{entry_id}": RATE_LIMITS["update"],

    # Anträge (Urlaub, Krankheit, etc.)
    "/api/v1/antraege": RATE_LIMITS["history"],
    "/api/v1/antraege/create": RATE_LIMITS["create"],
    "/api/v1/antraege/{antrag_id}": RATE_LIMITS["update"],
    "/api/v1/antraege/{antrag_id}/approve": RATE_LIMITS["admin"],

    # Kolonnen
    "/api/v1/kolonnen": RATE_LIMITS["history"],
    "/api/v1/kolonnen/create": RATE_LIMITS["create"],
    "/api/v1/kolonnen/{kolonne_id}": RATE_LIMITS["update"],

    # Aufträge
    "/api/v1/auftraege": RATE_LIMITS["history"],
    "/api/v1/auftraege/create": RATE_LIMITS["create"],
    "/api/v1/auftraege/{auftrag_id}": RATE_LIMITS["update"],

    # Arbeitszeitkalender
    "/api/v1/arbeitszeitkalender": RATE_LIMITS["history"],
    "/api/v1/arbeitszeitkalender/feiertage": RATE_LIMITS["create"],
    "/api/v1/arbeitszeitkalender/feiertage/{datum}": RATE_LIMITS["delete"],

    # Export & Reports
    "/api/v1/export/excel": RATE_LIMITS["export"],
    "/api/v1/export/pdf": RATE_LIMITS["export"],
    "/api/v1/export/jobs": RATE_LIMITS["export"],
    "/api/v1/export/jobs/{job_id}/process": RATE_LIMITS["export"],
    "/api/v1/export/jobs/{job_id}/download": RATE_LIMITS["download"],
    "/api/v1/reports/monthly": RATE_LIMITS["report_generate"],

    # Analytics (Wochen-/Monatsauswertung + Exporte)
    "/api/v1/analytics/uebersicht": RATE_LIMITS["history"],
    "/api/v1/analytics/export/csv": RATE_LIMITS["export"],
    "/api/v1/analytics/export/datev": RATE_LIMITS["export"],
    "/api/v1/analytics/export/pdf": RATE_LIMITS["export"],

    # Lohn-Exporte (MS 5): Dry-Run und Festschreibung sind rechenintensiv
    "/api/v1/lohn-export/profile": RATE_LIMITS["history"],
    "/api/v1/lohn-export/vorschau": RATE_LIMITS["export"],
    "/api/v1/lohn-export/laeufe": RATE_LIMITS["export"],
    "/api/v1/lohn-export/laeufe/{batch_id}": RATE_LIMITS["history"],
    "/api/v1/lohn-export/laeufe/{batch_id}/datei": RATE_LIMITS["download"],
    "/api/v1/lohn-export/laeufe/{batch_id}/standard-ini": RATE_LIMITS["download"],
    "/api/v1/lohn-export/mappings": RATE_LIMITS["update"],

    # Auftrags-Inbound (MS 5)
    "/api/v1/integrations/orders/sync": RATE_LIMITS["create"],
    "/api/v1/integrations/orders/import/vorschau": RATE_LIMITS["export"],
    "/api/v1/integrations/orders/import": RATE_LIMITS["create"],
    "/api/v1/integrations/orders/import/vorlage": RATE_LIMITS["download"],

    # Audit (Hash-Chain-Verifikation ist teuer)
    "/api/v1/audit/verify-integrity": RATE_LIMITS["audit_heavy"],
    "/api/v1/audit/chain": RATE_LIMITS["audit"],
    "/api/v1/audit/objekt/{entitaet_typ}/{entitaet_id}": RATE_LIMITS["audit"],

    # MS3: Korrektur-Workflow, Kalender-Matrix, Klonen
    "/api/v1/korrekturen": RATE_LIMITS["history"],
    "/api/v1/korrekturen/inbox": RATE_LIMITS["admin"],
    "/api/v1/korrekturen/inbox/zaehler": RATE_LIMITS["admin"],
    "/api/v1/kalender/matrix": RATE_LIMITS["admin"],
    "/api/v1/kalender/mitarbeiter": RATE_LIMITS["history"],
    "/api/v1/zeiterfassung/entries/{entry_id}/klonen": RATE_LIMITS["create"],
    "/api/v1/zeiterfassung/entries/{entry_id}/klonen/vorschau": RATE_LIMITS["admin"],

    # Data Breach (DSGVO Art. 33/34)
    "/api/v1/data-breach/report": RATE_LIMITS["data_breach"],

    # Client Error Telemetry
    "/api/v1/telemetry/client-errors": RATE_LIMITS["telemetry"],

    # JArbSchG
    "/api/v1/jarbschg/validate": RATE_LIMITS["jarbschg"],

    # Auth
    "/api/v1/auth/login": RATE_LIMITS["login"],
    "/api/v1/auth/register": RATE_LIMITS["register"],
    "/api/v1/auth/password-reset": RATE_LIMITS["password_reset"],
    "/api/v1/auth/refresh": RATE_LIMITS["token_refresh"],
    "/api/v1/auth/logout": RATE_LIMITS["update"],
    "/api/v1/auth/me": RATE_LIMITS["history"],
    "/api/v1/auth/change-password": RATE_LIMITS["password_reset"],
    "/api/v1/auth/admin/reset-password": RATE_LIMITS["password_reset"],
    "/api/v1/auth/password-reset-request": RATE_LIMITS["password_reset"],
    "/api/v1/auth/password-reset-confirm": RATE_LIMITS["password_reset"],
}


# =============================================================================
# EXEMPT ENDPOINTS (KEINE RATE LIMITS)
# =============================================================================

EXEMPT_ENDPOINTS = [
    "/health",
    "/ready",
    "/",
    "/api/v1/docs",
    "/api/v1/redoc",
    "/api/v1/openapi.json",
]


# =============================================================================
# RATE LIMIT RESPONSE MESSAGES
# =============================================================================

RATE_LIMIT_MESSAGES = {
    "default": "Too many requests. Please try again later.",
    "login": "Too many login attempts. Please wait before trying again.",
    "clockin": "Too many clock-in attempts. Please wait a moment.",
    "export": "Export limit reached. Please wait before generating another export.",
}


def get_rate_limit(endpoint: str = None, category: str = None) -> str:
    """
    Hole Rate Limit für einen Endpoint oder Kategorie

    Args:
        endpoint: Endpoint path (z.B. "/api/v1/zeiterfassung/clockin")
        category: Rate limit category (z.B. "clockin")

    Returns:
        Rate limit string (z.B. "10/minute")
    """
    if endpoint and endpoint in ENDPOINT_LIMITS:
        return ENDPOINT_LIMITS[endpoint]

    if category and category in RATE_LIMITS:
        return RATE_LIMITS[category]

    # Default: Moderate limit
    return "30/minute"


def is_exempt(endpoint: str) -> bool:
    """
    Prüfe ob Endpoint von Rate Limiting ausgenommen ist

    Args:
        endpoint: Endpoint path

    Returns:
        True wenn exempt, sonst False
    """
    return endpoint in EXEMPT_ENDPOINTS


def get_error_message(category: str = None) -> str:
    """
    Hole Error Message für Rate Limit

    Args:
        category: Rate limit category

    Returns:
        Error message string
    """
    if category and category in RATE_LIMIT_MESSAGES:
        return RATE_LIMIT_MESSAGES[category]

    return RATE_LIMIT_MESSAGES["default"]
