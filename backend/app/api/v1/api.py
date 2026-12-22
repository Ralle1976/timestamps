"""
TimeStamps Backend - API V1 Router
Zusammenführung aller API Endpoints mit Pydantic Input-Validation
"""
from fastapi import APIRouter
from app.routers import (
    zeiterfassung_secure,
    zeiterfassung_meine,
    zeiterfassung_kolonne,
    mitarbeiter,
    antraege,
    antraege_gegenvorschlag,
    antraege_storno,
    kolonnen,
    auftraege,
    auftrag_leistungen,
    leistungen,
    zeitbuchungen,
    datev,
    gdpr,
    gdpr_deletion,
    audit,
    audit_objekt,
    export,
    data_breach,
    data_breach_abfragen,
    jarbschg,
    abwesenheiten,
    urlaubskonten,
    urlaubskonten_abfragen,
    urlaubskonten_bewegungen,
    monatsabschluesse,
    arbeitszeitkalender,
    arbeitszeitkonto,
    auth,
    kalender,
    klonen,
    korrekturen,
    korrekturen_entscheidung,
    lohn_export,
    integrations,
    milog,
    password_reset,
    settings,
    settings_arbzg,
    analytics,
    analytics_export,
    saetze,
    vier_augen,
    nachkalkulation,
    schichtplan,
    planung_qualifikationen,
    planung_ressourcen,
    planung_ressource_details,
    planung_eintraege,
    planung_meine_termine,
    planung_serien,
    planung_maschinenzeiten,
    planung_einstellungen,
    planungstafel,
    planungstafel_monitor,
    planungstafel_assistent,
    mfa,
    passkey,
    zeitmodelle,
    aussendienst,
    regieberichte,
    # Wave 10B
    vma,
    # MS 15
    arbeitsunfaelle,
    arbeitsunfall_meldung,
    # MS 13
    branchen,
    stundenzettel,
    stundenzettel_entscheidung,
    kiosk,
    kiosk_admin,
    pausen_automatik,
    hinweise,
    zertifikate,
    cockpit,
    # Wave 2A
    regeln,
    tarif_slices,
    inbox,
    notifications,
    # Wave 3A
    bauakte,
    # Wave 4
    arbeitsplaene,
    # Wave 5
    merkmale,
    # GPS & OSM Add-on
    gps,
    # Tenant Branding / UI-Theme
    branding,
    # Wave 11: Forensik-Zeitachse und Wunschbericht
    audit_forensik,
    analytics_enterprise,
    analytics_wunschbericht,
    # Pillar 3: Frontend Client Error Telemetry
    telemetry,
    # Pillar 4: DB-gestuetzte Hilfe-Szenarien & Spotlight-Wizards
    help_scenarios,
    # Mobile Wrapper / Client Crash Telemetry
    client_errors,
    # Checklisten & Prüfprotokolle
    pruefprotokolle,
)


# =============================================================================
# API V1 ROUTER
# =============================================================================

api_router = APIRouter()

api_router.include_router(
    auth.router,
    tags=["Auth"]
)

api_router.include_router(
    password_reset.router,
    tags=["Auth"]
)

api_router.include_router(
    passkey.router,
    tags=["Auth"]
)

api_router.include_router(
    zeiterfassung_secure.router,
    tags=["Zeiterfassung"]
)

api_router.include_router(
    zeiterfassung_meine.router,
    tags=["Zeiterfassung"]
)

api_router.include_router(
    zeiterfassung_kolonne.router,
    tags=["Zeiterfassung"]
)

api_router.include_router(
    mitarbeiter.router,
    tags=["Mitarbeiter"]
)

# Klonen liegt auf demselben Prefix, aber in einer eigenen Datei
# (Zeiteintrag-Schreibpfad mit eigenem Konflikt-/Audit-Ablauf).
api_router.include_router(
    klonen.router,
    tags=["Zeiterfassung"]
)

# Entscheidungen VOR der Mitarbeiter-Sicht einhaengen: /korrekturen/inbox
# wuerde sonst als /korrekturen/{antrag_id} geparst (422 statt Inbox).
api_router.include_router(
    korrekturen_entscheidung.router,
    tags=["Korrekturen"]
)

api_router.include_router(
    korrekturen.router,
    tags=["Korrekturen"]
)

api_router.include_router(
    kalender.router,
    tags=["Kalender"]
)

api_router.include_router(
    antraege.router,
    tags=["Anträge"]
)

api_router.include_router(
    antraege_gegenvorschlag.router,
    tags=["Anträge"]
)

api_router.include_router(
    antraege_storno.router,
    tags=["Anträge"]
)

api_router.include_router(
    kolonnen.router,
    tags=["Kolonnen"]
)

api_router.include_router(
    schichtplan.router,
    tags=["Schichtplan"]
)

# MS 10 Leitstand: Planungstafel + abkoppelbarer DSGVO-Zweitmonitor
api_router.include_router(
    planungstafel.router,
    tags=["Planungstafel"]
)

api_router.include_router(
    planungstafel_monitor.router,
    tags=["Planungstafel"]
)

# Planer 2.0: Woche kopieren, Ersatz-Vorschlag und Hinweise (gleicher Prefix, eigene Datei)
api_router.include_router(
    planungstafel_assistent.router,
    tags=["Planungstafel"]
)

# GPS & OpenStreetMap VOR auftraege.router einhaengen, damit
# GET /auftraege/geocode nicht als /auftraege/{auftrag_id} geparst wird.
api_router.include_router(
    gps.router,
    tags=["GPS & OpenStreetMap"]
)

api_router.include_router(
    auftraege.router,
    tags=["Aufträge"]
)

api_router.include_router(
    leistungen.router,
    tags=["Leistungen"]
)

api_router.include_router(
    zeitbuchungen.router,
    tags=["Zeitbuchungen"]
)

api_router.include_router(
    gdpr.router,
    tags=["GDPR/DSGVO"]
)

api_router.include_router(
    gdpr_deletion.router,
    tags=["GDPR/DSGVO"]
)

api_router.include_router(
    audit.router,
    tags=["Audit Log"]
)

api_router.include_router(
    audit_objekt.router,
    tags=["Audit Log"]
)

# Wave 11: read-only forensik timeline on the same audit prefix
api_router.include_router(
    audit_forensik.router,
    tags=["Audit Log"]
)

api_router.include_router(
    export.router,
    prefix="/export",
    tags=["Export"]
)

api_router.include_router(
    data_breach.router,
    tags=["Data Breach"]
)

api_router.include_router(
    data_breach_abfragen.router,
    tags=["Data Breach"]
)

api_router.include_router(
    jarbschg.router,
    tags=["JArbSchG"]
)

api_router.include_router(
    arbeitszeitkalender.router,
    tags=["Arbeitszeitkalender"]
)

api_router.include_router(
    arbeitszeitkonto.router,
    tags=["Arbeitszeitkonto"]
)

# MS 12: Abwesenheitskatalog + Betriebsferien (Auto-Seed beim Erstlesen)
api_router.include_router(
    abwesenheiten.router,
    tags=["Abwesenheiten (MS 12)"]
)

# MS 12: Jahres-Urlaubskonten - eigener Stand, Team-Kollisionen, Abwesenheitsmatrix
api_router.include_router(urlaubskonten_abfragen.router, tags=["Urlaubskonten (MS 12)"])

# MS 12: Jahres-Urlaubskonten (Anspruch, Übertrag, Verfall, Team-Kollisionen)
api_router.include_router(
    urlaubskonten.router,
    tags=["Urlaubskonten (MS 12)"]
)

# MS 12 / Wave 5: Urlaubskonto-Ledger (+/- Tage, Storno), eigener Router auf demselben Prefix
api_router.include_router(
    urlaubskonten_bewegungen.router,
    tags=["Urlaubskonten (MS 12)"]
)

# MS 12: 3-Stufen-Monatsabschluss (Freigabe → Prüfung → Festschreibung)
api_router.include_router(
    monatsabschluesse.router,
    tags=["Monatsabschluss (MS 12)"]
)

api_router.include_router(
    analytics.router
)

api_router.include_router(
    analytics_export.router
)

# Wave 11: typed wish report (JSON + CSV/XLSX/PDF export)
api_router.include_router(
    analytics_wunschbericht.router
)

api_router.include_router(
    analytics_enterprise.router
)

# MS 5: Lohn-Exporte (Festschreibung/Delta) und Auftrags-Inbound
api_router.include_router(
    lohn_export.router
)

api_router.include_router(
    integrations.router
)

api_router.include_router(
    milog.router,
    tags=["MiLoG"]
)

api_router.include_router(
    settings.router,
    tags=["Einstellungen"]
)

api_router.include_router(
    settings_arbzg.router,
    tags=["Einstellungen"]
)

api_router.include_router(
    branding.router,
    tags=["Branding"]
)

api_router.include_router(
    saetze.router,
    tags=["Saetze (MS 4)"]
)

api_router.include_router(
    vier_augen.router,
    tags=["Vier-Augen (MS 4)"]
)

api_router.include_router(
    nachkalkulation.router,
    tags=["Nachkalkulation (MS 4)"]
)

api_router.include_router(
    auftrag_leistungen.router,
    tags=["Auftrags-Leistungen"]
)

api_router.include_router(
    datev.router,
    tags=["DATEV"]
)

# MS 14: Aussendienst Pro (Fahrtzeit/Kilometer/VMA/Ausloese) und der
# digitale Kunden-Regiebericht mit Signatur + PDF.
api_router.include_router(
    aussendienst.router,
    tags=["Aussendienst (MS 14)"]
)

api_router.include_router(
    regieberichte.router,
    tags=["Regieberichte (MS 14)"]
)

# Wave 10B: BMF-Auslandspauschalen - Aktualitaet vor Auswertung und Export,
# Import/Abruf und Jahres-Bestaetigung durch den Mandant-Admin.
api_router.include_router(
    vma.router,
    tags=["BMF-Pauschalen"]
)

# MS 15: Arbeitsunfall-Dokumentation (SGB VII §193) mit BG-Meldung,
# Melde-PDF und Storno statt Loeschung (GoBD).
api_router.include_router(
    arbeitsunfaelle.router,
    tags=["Arbeitsunfaelle (MS 15)"]
)

api_router.include_router(
    arbeitsunfall_meldung.router,
    tags=["Arbeitsunfaelle (MS 15)"]
)

# MS 7: Pflicht-2FA (TOTP) und zeitmodell-basierte Kapazitaet
api_router.include_router(
    mfa.router,
    tags=["MFA"]
)

api_router.include_router(
    zeitmodelle.router,
    tags=["Zeitmodelle (MS 7)"]
)

# MS 9: Kapazitaets- & Ressourcenplaner (resources, board, series, machine hours)
api_router.include_router(planung_qualifikationen.router)
api_router.include_router(planung_ressourcen.router)
api_router.include_router(planung_ressource_details.router)
api_router.include_router(planung_eintraege.router)
api_router.include_router(planung_meine_termine.router)
api_router.include_router(planung_serien.router)
api_router.include_router(planung_maschinenzeiten.router)
api_router.include_router(planung_einstellungen.router)

# MS 13: Branchen-Presets, Projekt-Stundenzettel, Kiosk-Terminal, Mahnwesen.
# Die terminlosen Kiosk-Pfade stehen in PUBLIC_PATHS und tragen PUBLIC_TAG.
api_router.include_router(branchen.router)

# Entscheidungen zuerst: /stundenzettel/inbox darf nie als /{bogen_id} landen.
api_router.include_router(stundenzettel_entscheidung.router, tags=["Stundenzettel (MS 13)"])
api_router.include_router(stundenzettel.router)

api_router.include_router(kiosk_admin.router)
api_router.include_router(kiosk.router)

api_router.include_router(pausen_automatik.router)
api_router.include_router(hinweise.router)
api_router.include_router(zertifikate.router)

# MS 11: Live-Kennzahlen des Verwaltungs-Cockpits.
api_router.include_router(cockpit.router)

# Wave 2A
api_router.include_router(regeln.router)
api_router.include_router(tarif_slices.router)
api_router.include_router(inbox.router)
api_router.include_router(notifications.router)

# Wave 3A
api_router.include_router(bauakte.router)

# Wave 4
api_router.include_router(arbeitsplaene.router)

# Wave 5
api_router.include_router(merkmale.router)

# Pillar 3: Frontend Client Error Telemetry
api_router.include_router(telemetry.router)

# Pillar 4: DB-gestuetzte Hilfe-Szenarien & Spotlight-Wizards
api_router.include_router(help_scenarios.router)

# Client Error / Crash Telemetry
api_router.include_router(client_errors.router)

# Handwerker-Checklisten & Prüfprotokolle
api_router.include_router(pruefprotokolle.router)

# Health check endpoint (included in API v1)
@api_router.get("/ping", tags=["Health"])
async def ping():
    """Simple ping endpoint for API health check"""
    return {"status": "ok", "message": "pong"}
# api_router.include_router(reports.router, tags=["Reports"])
# api_router.include_router(admin.router, tags=["Admin"])
