"""Zusaetzliche eingebaute Hilfe-Szenarien (Swarm 16 Cross-App Coverage).

Ergaenzt `BUILTIN_HELP_SCENARIOS` additiv um Schichtplan, Auswertung/Feldzeit,
Auftraege/Bauakte/Regiebericht, Urlaub/Abwesenheiten (§5 EFZG) sowie
Admin-BMF/Zeitquelle/Audit — jeweils mit stabiler UUID5 ueber `slug` + `step_order`.
"""
from __future__ import annotations

from typing import Any, Dict, List

EXTRA_BUILTIN_HELP_SCENARIOS: List[Dict[str, Any]] = [
    {
        "slug": "schichtplan-zyklus-zuschlaege",
        "title": "Schichtplan: Zyklen, Schichtraster & §3b-Zuschläge",
        "category": "planer",
        "role_scope": ["admin", "disponent", "projektleiter", "kolonnenführer", "mitarbeiter"],
        "module_flag": "schichtplan",
        "description": (
            "Schichtzeitraum wählen, Schichtraster prüfen, Zyklus-Vorlagen zuordnen "
            "und steuerfreie §3b-EStG-Zuschläge nachvollziehen."
        ),
        "estimated_sec": 120,
        "sort_order": 80,
        "steps": [
            {
                "step_order": 1,
                "title": "Schichtplan-Zeitraum & Navigation wählen",
                "body": (
                    "Schalten Sie oben zwischen 1 Woche, 2 Wochen und 4 Wochen um und "
                    "blättern Sie mit den Pfeilen oder „Heute“ durch die Schichtwochen."
                ),
                "route": "/schichtplan",
                "target_selectors": ["[aria-label='Schichtplan Zeitraum']", "main h1"],
                "action_type": "click",
                "action_payload": None,
                "arrow_placement": "bottom",
                "mobile_hint": (
                    "Auf Smartphones stehen die Zeitraum-Tasten (1W / 2W / 4W) direkt "
                    "unter der Überschrift."
                ),
            },
            {
                "step_order": 2,
                "title": "Zwischen Schichtraster, Zyklen & Zuschlägen wechseln",
                "body": (
                    "Wechseln Sie über die Reiter zwischen Schichtraster, Zuordnung & "
                    "Ausnahme, Zyklen & Vorlagen sowie den steuerfreien §3b-Zuschlägen."
                ),
                "route": "/schichtplan",
                "target_selectors": ["[aria-label='Schichtplan-Bereiche']", "[role='tablist']"],
                "action_type": "click",
                "action_payload": None,
                "arrow_placement": "bottom",
                "mobile_hint": "Admins sehen zusätzlich die Reiter für Zuordnung und §3b-Zuschläge.",
            },
            {
                "step_order": 3,
                "title": "Schichtraster, ArbZG-Blocker & §3b-Zuschläge prüfen",
                "body": (
                    "Kontrollieren Sie eingeteilte Schichten, etwaige 11-Stunden-Ruhezeit-Blocker "
                    "und den Zuschlagssatz im aktiven Bereich."
                ),
                "route": "/schichtplan",
                "target_selectors": ["[data-testid='schichtplan-inhalt']", "main"],
                "action_type": "observe",
                "action_payload": None,
                "arrow_placement": "top",
                "mobile_hint": "Im Hochformat lässt sich das Schichtraster horizontal wischen.",
            },
        ],
    },
    {
        "slug": "auswertung-feldzeit-betrieb-dsgvo",
        "title": "Auswertung: Leistungsnachweis, Fehlzeiten, GPS-Route & Wunschbericht",
        "category": "lohn_datev",
        "role_scope": [
            "admin",
            "disponent",
            "projektleiter",
            "sachbearbeiter_lohn",
            "pruefer_readonly",
        ],
        "module_flag": None,
        "description": (
            "Zeitkarten, Auftrags-Leistungsnachweise inkl. BMF-Pauschalen, "
            "Fehlzeitenstatistik, Feldzeit/GPS-Route und DSGVO-konforme Wunschberichte abrufen."
        ),
        "estimated_sec": 150,
        "sort_order": 90,
        "steps": [
            {
                "step_order": 1,
                "title": "Auswertungsansicht & Berichtstyp wählen",
                "body": (
                    "Wählen Sie in der oberen Tab-Leiste zwischen Zeitkarte, Leistungsnachweis, "
                    "Fehlzeiten, Gesamtübersicht, GPS & Route sowie Wunschbericht."
                ),
                "route": "/auswertung",
                "target_selectors": ["[aria-label='Auswertungsansicht']", "main h1"],
                "action_type": "click",
                "action_payload": None,
                "arrow_placement": "bottom",
                "mobile_hint": "Auf kleinen Displays lassen sich alle Tabs nebeneinander durchtippen.",
            },
            {
                "step_order": 2,
                "title": "Leistungsnachweis & BMF-Pauschalen prüfen",
                "body": (
                    "Im Leistungsnachweis sehen Sie Produktivstunden, VMA, Übernachtungen und "
                    "das BMF-Aktualitätsbanner vor jedem CSV-/XLSX-/PDF-Export."
                ),
                "route": "/auswertung",
                "target_selectors": [
                    "[data-testid='analytics-tab-leistungsnachweis']",
                    "[data-testid='leistungsnachweis-panel']",
                ],
                "action_type": "click",
                "action_payload": None,
                "arrow_placement": "bottom",
                "mobile_hint": None,
            },
            {
                "step_order": 3,
                "title": "Fehlzeiten, Feldzeit/GPS & Wunschbericht auswerten",
                "body": (
                    "Wechseln Sie zu Fehlzeiten, GPS & Route oder Wunschbericht, um Betriebsquoten, "
                    "Baustellen-Feldzeiten und DSGVO-gefilterte Exportlisten abzurufen."
                ),
                "route": "/auswertung",
                "target_selectors": [
                    "[data-testid='analytics-tab-fehlzeiten']",
                    "[data-testid='analytics-tab-gps']",
                    "[data-testid='analytics-tab-wunschbericht']",
                ],
                "action_type": "observe",
                "action_payload": None,
                "arrow_placement": "bottom",
                "mobile_hint": "GPS-Auswertungen berücksichtigen automatisch die mandantenweite DSGVO-Sichtbarkeit.",
            },
            {
                "step_order": 4,
                "title": "GoBD-Audit, Hash-Chain & Verfahrensdokumentation prüfen",
                "body": (
                    "Unter „Audit & Integrität“ prüfen Sie die lückenlose Hash-Chain und laden "
                    "die GoBD-Verfahrensdokumentation samt Export-Nachweisen."
                ),
                "route": "/audit",
                "target_selectors": [
                    "[data-testid='verfahrensdoku-karte']",
                    "[data-testid='audit-suche-panel']",
                    "main h1",
                ],
                "action_type": "navigate",
                "action_payload": None,
                "arrow_placement": "top",
                "mobile_hint": None,
            },
        ],
    },
    {
        "slug": "auftraege-bauakte-pruefprotokoll",
        "title": "Aufträge & Bauakte: Auftragsliste, Leistungsnachweis & Regiebericht",
        "category": "auftraege",
        "role_scope": ["admin", "disponent", "projektleiter", "kolonnenführer"],
        "module_flag": "auftragsbuchung",
        "description": (
            "Aufträge und Baustellen-Tätigkeiten verwalten, Projekt-Leistungsnachweise "
            "öffnen und digitale Regieberichte mit Kundenunterschrift abschließen."
        ),
        "estimated_sec": 140,
        "sort_order": 100,
        "steps": [
            {
                "step_order": 1,
                "title": "Zwischen Aufträgen & Projekt-Leistungsnachweis wechseln",
                "body": (
                    "Schalten Sie oben zwischen der Auftrags-/Leistungsansicht (inkl. Bauakte "
                    "pro Auftrag) und dem auftragsbezogenen Leistungsnachweis um."
                ),
                "route": "/auftraege",
                "target_selectors": ["[aria-label='Auftrags-Ansicht']", "main h1"],
                "action_type": "click",
                "action_payload": None,
                "arrow_placement": "bottom",
                "mobile_hint": "Tippen Sie in der Liste auf einen Auftrag, um Details und Bauakte zu öffnen.",
            },
            {
                "step_order": 2,
                "title": "Status filtern oder Auftrag auswählen",
                "body": (
                    "Grenzen Sie aktive, geplante oder abgeschlossene Baustellen über den "
                    "Statusfilter ein und öffnen Sie über die Karte direkt die digitale Bauakte."
                ),
                "route": "/auftraege",
                "target_selectors": ["#status-select", "main h1"],
                "action_type": "observe",
                "action_payload": None,
                "arrow_placement": "bottom",
                "mobile_hint": None,
            },
            {
                "step_order": 3,
                "title": "Regiebericht anlegen & Kunden-Unterschrift einholen",
                "body": (
                    "Unter „Regieberichte“ dokumentieren Sie Zusatzarbeiten, Material und "
                    "lassen den Bericht direkt vor Ort rechtsverbindlich unterschreiben."
                ),
                "route": "/regieberichte",
                "target_selectors": [
                    "[data-testid='rb-ist-produktiv']",
                    "[data-testid='signatur-flow']",
                    "main h1",
                ],
                "action_type": "navigate",
                "action_payload": None,
                "arrow_placement": "top",
                "mobile_hint": "Auf Tablets und Smartphones signiert der Kunde direkt per Touch im Feld.",
            },
        ],
    },
    {
        "slug": "urlaub-abwesenheit-efzg",
        "title": "Urlaub, Abwesenheiten & Krankmeldung (§5 EFZG)",
        "category": "zeiterfassung",
        "role_scope": ["mitarbeiter", "kolonnenführer", "disponent", "admin"],
        "module_flag": None,
        "description": (
            "Urlaubskonto und Übertragsfrist (§7 BUrlG) prüfen, Urlaubsanträge oder "
            "Krankmeldungen einreichen sowie Betriebsferien im Blick behalten."
        ),
        "estimated_sec": 130,
        "sort_order": 110,
        "steps": [
            {
                "step_order": 1,
                "title": "Eigenen Urlaubsstand & Übertragsfrist prüfen",
                "body": (
                    "Die Kennzahl-Karten zeigen Ihren Jahresanspruch, Resturlaub, genommene Tage "
                    "sowie die gesetzliche Übertragsfrist nach §7 BUrlG."
                ),
                "route": "/urlaubskonto",
                "target_selectors": [
                    "#stand-heading",
                    "[data-testid='urlaubskonto-ledger-section']",
                    "main h1",
                ],
                "action_type": "observe",
                "action_payload": None,
                "arrow_placement": "bottom",
                "mobile_hint": "Die Urlaubskonto-Karten passen sich zweispaltig an das Smartphone an.",
            },
            {
                "step_order": 2,
                "title": "Team-Zeitachse & Kolonnen-Kollision vorab checken",
                "body": (
                    "Prüfen Sie in der Abwesenheits-Zeitachse und der Kollisionsabfrage, ob "
                    "Kolonnenkollegen oder Ihr Vertreter im Wunschzeitraum abwesend sind."
                ),
                "route": "/urlaubskonto",
                "target_selectors": [
                    "[data-testid='abwesenheits-matrix-scroll']",
                    "#kollision-heading",
                ],
                "action_type": "observe",
                "action_payload": None,
                "arrow_placement": "top",
                "mobile_hint": "Die Team-Zeitachse lässt sich auf Smartphones horizontal wischen.",
            },
            {
                "step_order": 3,
                "title": "Urlaubsantrag oder Krankmeldung (§5 EFZG) einreichen",
                "body": (
                    "Wählen Sie unter Anträge die Art (Urlaub, Krankmeldung, Sonderurlaub) und "
                    "das Bundesland für automatische Feiertagsberechnung."
                ),
                "route": "/antraege",
                "target_selectors": [
                    "[data-testid='tab-urlaub-abwesenheit']",
                    "[data-testid='antrag-region-select']",
                    "main h1",
                ],
                "action_type": "navigate",
                "action_payload": None,
                "arrow_placement": "bottom",
                "mobile_hint": "Krankmeldungen zählen rechtlich sofort als Anzeige (§5 EFZG).",
            },
            {
                "step_order": 4,
                "title": "Betriebsferien & Fehlzeiten-Katalog prüfen",
                "body": (
                    "Auf der Abwesenheits-Seite verwalten bzw. prüfen Sie betriebsweite Sperrzeiten "
                    "sowie die Lohn- und Entgeltfortzahlungswertung im Fehlzeiten-Katalog."
                ),
                "route": "/abwesenheiten",
                "target_selectors": ["#ferien-heading", "#katalog-heading", "main h1"],
                "action_type": "navigate",
                "action_payload": None,
                "arrow_placement": "top",
                "mobile_hint": None,
            },
        ],
    },
    {
        "slug": "admin-bmf-zeitquelle-sicherheit",
        "title": "Admin: BMF-Reisepauschalen, Zeitquelle & GoBD-Audit-Protokoll",
        "category": "admin",
        "role_scope": ["admin"],
        "module_flag": None,
        "description": (
            "Jahresstand der BMF-Auslandspauschalen bestätigen, autoritative NTP-Zeitquelle "
            "& ArbZG-Zeitzone prüfen und Änderungen im GoBD-Audit nachverfolgen."
        ),
        "estimated_sec": 150,
        "sort_order": 120,
        "steps": [
            {
                "step_order": 1,
                "title": "BMF-Reisepauschalen prüfen & für Auswertung bestätigen",
                "body": (
                    "Kontrollieren Sie die BMF-Ampel, prüfen Sie bei Bedarf die amtliche Quelle "
                    "und bestätigen Sie den Tabellenstand des Jahres für Auswertung & Export."
                ),
                "route": "/einstellungen",
                "target_selectors": [
                    "#bmf-pauschalen",
                    "[data-testid='bmf-pauschalen-card']",
                    "#bmf-jahr",
                ],
                "action_type": "observe",
                "action_payload": None,
                "arrow_placement": "top",
                "mobile_hint": "Die Ländersätze inkl. DACH- & Frankreich-Pauschalen sind direkt durchsuchbar.",
            },
            {
                "step_order": 2,
                "title": "ArbZG-Zeitzone & öffentliche NTP-Zeitserver testen",
                "body": (
                    "Legen Sie die Auswertungs-Zeitzone (z. B. Europe/Berlin) sowie Clock-Drift-Schwellen "
                    "fest und prüfen Sie die öffentlichen NTP-Zeitserver per Live-Test."
                ),
                "route": "/einstellungen",
                "target_selectors": [
                    "#arbzg-zeitzone",
                    "#zeitquelle-modus",
                    "[data-testid='zeitquelle-test-btn']",
                ],
                "action_type": "click",
                "action_payload": None,
                "arrow_placement": "top",
                "mobile_hint": None,
            },
            {
                "step_order": 3,
                "title": "GoBD-Integrität, Verfahrensdoku & Änderungshistorie sichern",
                "body": (
                    "Unter „Audit & Integrität“ kontrollieren Sie die Hash-Chain, exportieren "
                    "die GoBD-Verfahrensdokumentation oder laden das Z1/Z2/Z3-Prüfpaket."
                ),
                "route": "/audit",
                "target_selectors": [
                    "[data-testid='verfahrensdoku-karte']",
                    "[data-testid='audit-gobd-zip-btn']",
                    "main h1",
                ],
                "action_type": "navigate",
                "action_payload": None,
                "arrow_placement": "bottom",
                "mobile_hint": "Alle Einstellungsänderungen werden unveränderlich protokolliert.",
            },
        ],
    },
    {
        "slug": "schichtplan-zyklus-einrichten",
        "title": "Schichtplan: Zyklus, Kolonne & §3b-Zuschläge einrichten",
        "category": "planer",
        "role_scope": ["admin", "backoffice", "kolonnenfuehrer"],
        "module_flag": "modul_schichtplan",
        "description": (
            "In 4 Schritten von Schicht-Definitionen über das Zyklus-Muster und "
            "die zwingende Kolonnen-Verknüpfung bis zur Kontrolle von Raster und §3b-Zuschlägen."
        ),
        "estimated_sec": 180,
        "sort_order": 130,
        "steps": [
            {
                "step_order": 1,
                "title": "Schicht-Definitionen & Codes prüfen",
                "body": (
                    "Öffnen Sie den Tab „Zyklen & Vorlagen“. Prüfen Sie, ob alle Kürzel Ihres Musters "
                    "(z. B. F, S, N, WE) mit Anfangs- und Endzeit als aktive Definition angelegt sind."
                ),
                "route": "/schichtplan",
                "target_selectors": [
                    "[data-testid='schichtplan-tab-stammdaten']",
                    "[data-testid='schichtplan-tabs']",
                ],
                "action_type": "click",
                "action_payload": None,
                "arrow_placement": "bottom",
                "mobile_hint": "Auf dem Smartphone wischen Sie bei den Tabs nach rechts zu „Zyklen & Vorlagen“.",
            },
            {
                "step_order": 2,
                "title": "Zyklus-Muster & Startdatum festlegen",
                "body": (
                    "Wählen Sie eine Vorlage (z. B. 2F-2S-2N-4FREI) und legen Sie ein Startdatum "
                    "innerhalb oder vor Ihrem gewünschten Planungszeitraum fest, damit keine Tage vor Zyklusbeginn leer bleiben."
                ),
                "route": "/schichtplan",
                "target_selectors": [
                    "[data-testid='schichtplan-tab-stammdaten']",
                    "[data-testid='schichtplan-tabs']",
                ],
                "action_type": "observe",
                "action_payload": None,
                "arrow_placement": "bottom",
                "mobile_hint": None,
            },
            {
                "step_order": 3,
                "title": "Schichtgruppe zwingend mit Kolonne verknüpfen",
                "body": (
                    "Wählen Sie beim Anlegen der Schichtgruppe eine aktive Kolonne aus. "
                    "Ohne Kolonnen-Zuordnung greift kein Schichtzyklus für Mitarbeiter."
                ),
                "route": "/schichtplan",
                "target_selectors": [
                    "[data-testid='schichtgruppe-kolonne-select']",
                    "[data-testid='schichtplan-tab-stammdaten']",
                ],
                "action_type": "observe",
                "action_payload": None,
                "arrow_placement": "top",
                "mobile_hint": None,
            },
            {
                "step_order": 4,
                "title": "Schichtraster & §3b-Zuschläge prüfen",
                "body": (
                    "Wechseln Sie zurück auf „Schichtraster“ (inkl. Vollbild-Modus per Doppelklick) "
                    "und kontrollieren Sie im Tab „§3b-Zuschläge“ die minutengenauen Zuschläge."
                ),
                "route": "/schichtplan",
                "target_selectors": [
                    "[data-testid='schichtplan-tab-plan']",
                    "[data-testid='schichtplan-tab-zuschlaege']",
                ],
                "action_type": "click",
                "action_payload": None,
                "arrow_placement": "bottom",
                "mobile_hint": None,
            },
        ],
    },
]
