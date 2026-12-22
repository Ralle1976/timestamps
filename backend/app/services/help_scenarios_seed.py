"""
Idempotenter Seed fuer die 13 eingebauten deutschen Hilfe-Szenarien (Pillar 4).

Wird sowohl von der Alembic-Migration `c0d1e2f3a4b5` als auch bei Bedarf
idempotent zur Laufzeit (`ensure_builtin_help_scenarios`) genutzt, damit
jeder Text jederzeit ueber seine DB-ID gepflegt und abgerufen werden kann.
"""
from __future__ import annotations

import json
from typing import Any, Dict, List, Optional
from uuid import NAMESPACE_URL, UUID, uuid5

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.help_scenario import HelpScenario, HelpWizardStep
from app.services.help_scenarios_seed_extra import EXTRA_BUILTIN_HELP_SCENARIOS


def builtin_scenario_uuid(slug: str) -> UUID:
    return uuid5(NAMESPACE_URL, f"timestamps:help-scenario:{slug}")


def builtin_step_uuid(slug: str, step_order: int) -> UUID:
    return uuid5(NAMESPACE_URL, f"timestamps:help-step:{slug}:{step_order}")


BUILTIN_HELP_SCENARIOS: List[Dict[str, Any]] = [
    {
        "slug": "planer-wochenplaner",
        "title": "Planer 2.0: Wochenplaner & Auftragszuweisung",
        "category": "planer",
        "role_scope": ["admin", "disponent", "projektleiter", "kolonnenführer"],
        "module_flag": None,
        "description": (
            "Zeithorizont wählen, Aufträge aus dem Dock zuweisen, Zellen markieren, "
            "Live-Konflikte prüfen und Entwürfe in einem Schritt bestätigen."
        ),
        "estimated_sec": 120,
        "sort_order": 10,
        "steps": [
            {
                "step_order": 1,
                "title": "Zeithorizont & Planungszeitraum wählen",
                "body": (
                    "Schalten Sie oben zwischen Woche, 2 Wochen, Monat und Quartal um. "
                    "Die Pfeile blättern vor und zurück, „Heute“ springt zur aktuellen Woche."
                ),
                "route": "/planer",
                "target_selectors": [
                    "[data-testid='planer-horizont-woche']",
                    "[data-testid='planer-horizont-zweiwochen']",
                ],
                "action_type": "click",
                "action_payload": None,
                "arrow_placement": "bottom",
                "mobile_hint": (
                    "Auf Smartphones steht über der Tafel die Zoom-Leiste (65% / 80% / 100%) "
                    "sowie „Kompakt-Fokus“ bereit."
                ),
            },
            {
                "step_order": 2,
                "title": "Auftrag im Auftrags-Dock auswählen",
                "body": (
                    "Wählen Sie im linken Auftrags-Dock per Klick auf „Zuweisen“ einen Auftrag "
                    "aus oder ziehen Sie die Auftragskarte direkt per Drag & Drop auf die Tafel."
                ),
                "route": "/planer",
                "target_selectors": [
                    "[data-testid='planer-dock']",
                    "[data-testid='planer-dock-suche']",
                ],
                "action_type": "observe",
                "action_payload": None,
                "arrow_placement": "right",
                "mobile_hint": (
                    "Auf kleinen Bildschirmen öffnen Sie das Auftrags-Dock über den Button „Zeigen“."
                ),
            },
            {
                "step_order": 3,
                "title": "Tage auf den Ressourcen-Spuren markieren",
                "body": (
                    "Überstreichen oder klicken Sie freie Tageszellen für Mitarbeiter, Kolonnen, "
                    "Fahrzeuge oder Maschinen. Abwesenheiten und Feiertage bleiben klar erkennbar."
                ),
                "route": "/planer",
                "target_selectors": [
                    "[data-testid='planer-tafel']",
                    "[data-testid='planer-mobile-tageskarten']",
                ],
                "action_type": "observe",
                "action_payload": None,
                "arrow_placement": "top",
                "mobile_hint": (
                    "Im Tab „Volle Tafel (Quer)“ lassen sich Einsätze mit 65%/80%-Zoom überblicken."
                ),
            },
            {
                "step_order": 4,
                "title": "Live-Konflikte prüfen & Entwürfe bestätigen",
                "body": (
                    "Die Aktionsleiste prüft Urlaub, Krankheit, Doppelbelegung, Qualifikation und "
                    "Wegezeit vor dem Speichern. Danach mit „Entwürfe bestätigen“ fest buchen."
                ),
                "route": "/planer",
                "target_selectors": [
                    "[data-testid='planer-aktionsleiste']",
                    "[data-testid='planer-entwuerfe-bestaetigen']",
                ],
                "action_type": "click",
                "action_payload": None,
                "arrow_placement": "bottom",
                "mobile_hint": None,
            },
        ],
    },
    {
        "slug": "planer-phasenplanung",
        "title": "Planer 2.0: Projektphase mit Meilenstein anlegen",
        "category": "planer",
        "role_scope": ["admin", "disponent", "projektleiter", "kolonnenführer"],
        "module_flag": None,
        "description": (
            "Mehrwöchige Bauphasen mit vorbelegten Kolonnen, Start-/Enddatum, "
            "Phasennotiz und Meilenstein-Fahne anlegen."
        ),
        "estimated_sec": 150,
        "sort_order": 20,
        "steps": [
            {
                "step_order": 1,
                "title": "Dialog „+ Projektphase planen“ öffnen",
                "body": (
                    "Klicken Sie in den Schnellaktionen auf „+ Projektphase planen“. "
                    "Kolonnen werden dabei automatisch als Standard-Ressourcen vorausgewählt."
                ),
                "route": "/planer",
                "target_selectors": ["[data-testid='planer-phase-oeffnen']"],
                "action_type": "click",
                "action_payload": None,
                "arrow_placement": "bottom",
                "mobile_hint": "Auf dem Smartphone finden Sie die Schnellaktionen direkt über der Tafel.",
            },
            {
                "step_order": 2,
                "title": "Auftrag, Zeitraum & Meilenstein definieren",
                "body": (
                    "Hinterlegen Sie im Dialog den Auftrag, Start-/Enddatum, Phasennamen sowie "
                    "optional ein Meilensteindatum mit Beschriftung und übernehmen Sie das Muster."
                ),
                "route": "/planer",
                "target_selectors": [
                    "[data-testid='serien-dialog']",
                    "[data-testid='planer-phase-oeffnen']",
                ],
                "action_type": "fill",
                "action_payload": {"dialogTrigger": "[data-testid='planer-phase-oeffnen']"},
                "arrow_placement": "left",
                "mobile_hint": None,
            },
            {
                "step_order": 3,
                "title": "Phasen-Einsätze prüfen & in der Tafel bestätigen",
                "body": (
                    "Nach der Übernahme erscheinen alle Tage als Vorschau in der Aktionsleiste. "
                    "Prüfen Sie Konflikte und bestätigen Sie die Projektphase."
                ),
                "route": "/planer",
                "target_selectors": [
                    "[data-testid='planer-aktionsleiste']",
                    "[data-testid='planer-tafel']",
                ],
                "action_type": "observe",
                "action_payload": None,
                "arrow_placement": "top",
                "mobile_hint": None,
            },
        ],
    },
    {
        "slug": "planer-serientermine",
        "title": "Planer 2.0: Serientermine & Feiertagsregeln",
        "category": "planer",
        "role_scope": ["admin", "disponent", "projektleiter", "kolonnenführer"],
        "module_flag": None,
        "description": (
            "Wiederkehrende Einsätze über mehrere Wochen mit Wochentagsmuster, "
            "Ausnahmetagen und Feiertagsautomatik planen."
        ),
        "estimated_sec": 140,
        "sort_order": 30,
        "steps": [
            {
                "step_order": 1,
                "title": "Serientermin-Assistent starten",
                "body": (
                    "Öffnen Sie „+ Einsatz / Serientermin“, um denselben Auftrag direkt für "
                    "mehrere Wochen und ausgewählte Wochentage vorzubereiten."
                ),
                "route": "/planer",
                "target_selectors": ["[data-testid='planer-serie-oeffnen']"],
                "action_type": "click",
                "action_payload": None,
                "arrow_placement": "bottom",
                "mobile_hint": "Bei aktiviertem Kompakt-Fokus zuerst die Werkzeugleiste einblenden.",
            },
            {
                "step_order": 2,
                "title": "Wochentage, Ausnahmen & Feiertage festlegen",
                "body": (
                    "Wählen Sie Ressourcen, Wochentage (z. B. Mo–Fr), Ausnahmetage sowie das "
                    "Verhalten an Feiertagen (auslassen, nächster Werktag oder trotzdem planen)."
                ),
                "route": "/planer",
                "target_selectors": [
                    "[data-testid='serien-dialog']",
                    "[data-testid='planer-serie-oeffnen']",
                ],
                "action_type": "fill",
                "action_payload": {"dialogTrigger": "[data-testid='planer-serie-oeffnen']"},
                "arrow_placement": "left",
                "mobile_hint": None,
            },
            {
                "step_order": 3,
                "title": "Entwürfe gesammelt freigeben",
                "body": (
                    "Übernehmen Sie die Serie in die Tafel und geben Sie alle geplanten Tage "
                    "über „Entwürfe bestätigen“ frei."
                ),
                "route": "/planer",
                "target_selectors": [
                    "[data-testid='planer-entwuerfe-bestaetigen']",
                    "[data-testid='planer-aktionsleiste']",
                ],
                "action_type": "click",
                "action_payload": None,
                "arrow_placement": "bottom",
                "mobile_hint": None,
            },
        ],
    },
    {
        "slug": "planer-ressourcenplaner",
        "title": "Planer 2.0: Ressourcenplaner (Personal, Fahrzeuge & Maschinen)",
        "category": "planer",
        "role_scope": ["admin", "disponent", "projektleiter", "kolonnenführer"],
        "module_flag": None,
        "description": (
            "Spurfilter für Mitarbeiter, Kolonnen, Fahrzeuge und Maschinen nutzen, "
            "Fehlzeiten abgleichen und Ressourcen-Qualifikationen pflegen."
        ),
        "estimated_sec": 130,
        "sort_order": 40,
        "steps": [
            {
                "step_order": 1,
                "title": "Ressourcentyp-Filter umschalten",
                "body": (
                    "Filtern Sie die Tafel gezielt nach Alle, Mitarbeiter, Kolonnen, Fahrzeuge "
                    "oder Maschinen, um Engpässe pro Ressourcentyp sofort zu erkennen."
                ),
                "route": "/planer",
                "target_selectors": ["[data-testid='planer-ressourcentyp']"],
                "action_type": "click",
                "action_payload": None,
                "arrow_placement": "bottom",
                "mobile_hint": "Auf Smartphones werden die Filter kompakt als eindeutige Symbole dargestellt.",
            },
            {
                "step_order": 2,
                "title": "Team-Fehlzeiten direkt über der Tafel einblenden",
                "body": (
                    "Über das Kalendersymbol öffnen Sie die Fehlzeiten-Zeitachse (Urlaub & Krankheit) "
                    "passend zum eingestellten Zeitraum, ohne die Planungstafel zu verlassen."
                ),
                "route": "/planer",
                "target_selectors": [
                    "[data-testid='planer-fehlzeiten-oeffnen']",
                    "[data-testid='planer-tafel']",
                ],
                "action_type": "click",
                "action_payload": None,
                "arrow_placement": "bottom",
                "mobile_hint": None,
            },
            {
                "step_order": 3,
                "title": "Ressourcen-Stammdaten, Qualifikationen & Sperrzeiten",
                "body": (
                    "Unter /planer/ressourcen verwalten Sie Führerscheine, Ablaufdaten, "
                    "Geräte-Pflichtqualifikationen, Sätze und Wartungs-Sperrzeiten."
                ),
                "route": "/planer/ressourcen",
                "target_selectors": ["main h1", "main"],
                "action_type": "navigate",
                "action_payload": None,
                "arrow_placement": "bottom",
                "mobile_hint": None,
            },
        ],
    },
    {
        "slug": "planer-auftragsplaner",
        "title": "Planer 2.0: Auftragsplaner & Auslastungsmonitor",
        "category": "planer",
        "role_scope": ["admin", "disponent", "projektleiter", "kolonnenführer"],
        "module_flag": "auftragsbuchung",
        "description": (
            "Dieselbe Planung nach Baustellen/Aufträgen gruppiert ansehen und "
            "Auslastung sowie Arbeitspläne pro Auftrag steuern."
        ),
        "estimated_sec": 110,
        "sort_order": 50,
        "steps": [
            {
                "step_order": 1,
                "title": "Auf die Sicht „Auftragsplaner“ umschalten",
                "body": (
                    "Der Reiter „Auftragsplaner“ zeigt je Auftrag/Baustelle alle eingeplanten "
                    "Mitarbeiter, Fahrzeuge und Maschinen sowie die aufsummierten Planstunden."
                ),
                "route": "/planer",
                "target_selectors": ["[data-testid='planer-mode-auftraege']"],
                "action_type": "click",
                "action_payload": None,
                "arrow_placement": "bottom",
                "mobile_hint": "Alle vier Planer-Reiter stehen direkt im oberen Kopfstreifen.",
            },
            {
                "step_order": 2,
                "title": "Auslastungsmonitor prüfen",
                "body": (
                    "Im Reiter „Auslastungsmonitor“ vergleichen Sie geplante Stunden gegen "
                    "verfügbare Netto-Kapazität je Mitarbeiter und erkennen Überlastungen."
                ),
                "route": "/planer",
                "target_selectors": ["[data-testid='planer-mode-auslastung']"],
                "action_type": "click",
                "action_payload": None,
                "arrow_placement": "bottom",
                "mobile_hint": None,
            },
            {
                "step_order": 3,
                "title": "Tafel oder Arbeitspläne direkt weiter nutzen",
                "body": (
                    "Wechseln Sie jederzeit zurück auf die Planungstafel oder ordnen Sie unter "
                    "„Arbeitspläne“ detaillierte Vorgänge und Phasen zu."
                ),
                "route": "/planer",
                "target_selectors": [
                    "[data-testid='planer-mode-board']",
                    "[data-testid='planer-mode-arbeitsplaene']",
                ],
                "action_type": "observe",
                "action_payload": None,
                "arrow_placement": "bottom",
                "mobile_hint": None,
            },
        ],
    },
    {
        "slug": "mitarbeiter-stempeln",
        "title": "Mitarbeiter: Einstempeln, Pause, Dienstgang & Feierabend",
        "category": "zeiterfassung",
        "role_scope": ["mitarbeiter", "kolonnenführer"],
        "module_flag": "stempeluhr",
        "description": (
            "Arbeitszeit sauber über die große Stempeluhr oder das ★-Schnellwahl-Rad "
            "erfassen inklusive Zeitzonenschutz und Tagesverlauf."
        ),
        "estimated_sec": 90,
        "sort_order": 60,
        "steps": [
            {
                "step_order": 1,
                "title": "Zugewiesenen Erfassungsmodus prüfen",
                "body": (
                    "Das Banner oben zeigt Ihren aktiven Modus (Kommen/Gehen, Auftragsbezogen "
                    "oder Kolonne). So bleibt jede Buchung eindeutig getrennt."
                ),
                "route": "/dashboard",
                "target_selectors": [
                    "[data-testid='assigned-erfassungsmodus-banner']",
                    "[data-tour='stamp-panel']",
                ],
                "action_type": "observe",
                "action_payload": None,
                "arrow_placement": "bottom",
                "mobile_hint": None,
            },
            {
                "step_order": 2,
                "title": "Kommen, Pause, Dienstgang & Feierabend buchen",
                "body": (
                    "Tippen Sie auf „Arbeit starten (Kommen)“. Während der Schicht stehen "
                    "„Pause starten“, „Dienstgang“ und „Feierabend (Gehen)“ bereit."
                ),
                "route": "/dashboard",
                "target_selectors": [
                    "[data-tour='stamp-panel']",
                    "[data-testid='stamp-btn-kommen']",
                    "[data-testid='stamp-btn-pause-start']",
                ],
                "action_type": "click",
                "action_payload": None,
                "arrow_placement": "top",
                "mobile_hint": "Alle Schaltflächen bieten mindestens 44×44 px Tippfläche für den Baustellen-Einsatz.",
            },
            {
                "step_order": 3,
                "title": "Schnellwahl-Sternchen (★) für unterwegs",
                "body": (
                    "Über das schwebende ★-Symbol unten rechts erreichen Sie Ihre wichtigsten "
                    "Stempel-Aktionen auf jeder Seite in Daumenreichweite."
                ),
                "route": "/dashboard",
                "target_selectors": [
                    "[data-testid='quick-stamp-dial-trigger']",
                    "[data-testid='quick-stamp-dial']",
                ],
                "action_type": "observe",
                "action_payload": None,
                "arrow_placement": "left",
                "mobile_hint": "Das ★-Rad sitzt direkt über der unteren Smartphone-Navigationsleiste.",
            },
            {
                "step_order": 4,
                "title": "Zeiterfassung & GoBD-Historie prüfen",
                "body": (
                    "In der Zeiterfassung kontrollieren Sie Ihre Tagesbuchungen, ergänzen Notizen "
                    "oder stornieren Fehlbuchungen GoBD-konform mit Begründung."
                ),
                "route": "/time-tracking",
                "target_selectors": ["[data-tour='stamp-panel']", "main"],
                "action_type": "navigate",
                "action_payload": None,
                "arrow_placement": "bottom",
                "mobile_hint": None,
            },
        ],
    },
    {
        "slug": "datev-monatsabschluss",
        "title": "Lohn & Admin: 3-Stufen-Monatsabschluss & DATEV-Übergabe",
        "category": "lohn_datev",
        "role_scope": ["admin", "sachbearbeiter_lohn", "pruefer_readonly"],
        "module_flag": None,
        "description": (
            "Periode wählen, R8-Abschlussblocker klären, Festgehalt-Schutz prüfen, "
            "DATEV LODAS/LuG exportieren und das GoBD Z1/Z2/Z3-Prüfpaket laden."
        ),
        "estimated_sec": 160,
        "sort_order": 70,
        "steps": [
            {
                "step_order": 1,
                "title": "Monat & Jahr für den Abschluss wählen",
                "body": (
                    "Wählen Sie rechts oben den Abrechnungsmonat und das Jahr. Alle Ampeln, "
                    "Blocker und Exportläufe beziehen sich exakt auf diese Periode."
                ),
                "route": "/monatsabschluss",
                "target_selectors": ["#monat-select", "#jahr-input"],
                "action_type": "observe",
                "action_payload": None,
                "arrow_placement": "bottom",
                "mobile_hint": None,
            },
            {
                "step_order": 2,
                "title": "3-Stufen-Freigabe & Abschluss-Gate prüfen",
                "body": (
                    "Der D6-Stepper zeigt Offen/Freigabe, Vorgesetzt geprüft und GoBD festgeschrieben. "
                    "Offene Auto-Pausen oder Nachbearbeitungen verlinken direkt in die Inbox."
                ),
                "route": "/monatsabschluss",
                "target_selectors": [
                    "[data-testid='d6-stepper']",
                    "[data-testid='d6-export-gate']",
                ],
                "action_type": "observe",
                "action_payload": None,
                "arrow_placement": "top",
                "mobile_hint": "Tippen Sie bei Blockern direkt auf den verlinkten Korrektur-Einstieg.",
            },
            {
                "step_order": 3,
                "title": "Festgehalt-Doppelzahlungsschutz kontrollieren",
                "body": (
                    "Das Info-Banner bestätigt, dass bei Festgehalt-Mitarbeitern keine regulären "
                    "Monatsstunden doppelt über Lohnart 1000 abgerechnet werden."
                ),
                "route": "/monatsabschluss",
                "target_selectors": ["[data-testid='d6-festgehalt-banner']"],
                "action_type": "observe",
                "action_payload": None,
                "arrow_placement": "bottom",
                "mobile_hint": None,
            },
            {
                "step_order": 4,
                "title": "DATEV-Vorschau, Lohnexport & GoBD Z1/Z2/Z3 Archiv",
                "body": (
                    "Prüfen Sie die DATEV-Vorschau vor dem Download von LODAS/LuG und sichern Sie "
                    "für Betriebsprüfungen jederzeit das signierte GoBD Z1/Z2/Z3 ZIP-Paket."
                ),
                "route": "/monatsabschluss",
                "target_selectors": ["[data-testid='d6-gobd-zip-btn']"],
                "action_type": "click",
                "action_payload": None,
                "arrow_placement": "top",
                "mobile_hint": None,
            },
        ],
    },
    *EXTRA_BUILTIN_HELP_SCENARIOS,
]


def _sql_str(value: Optional[str]) -> str:
    if value is None:
        return "NULL"
    return "'" + value.replace("'", "''") + "'"


def _sql_jsonb(value: Any) -> str:
    if value is None:
        return "NULL"
    raw = json.dumps(value, ensure_ascii=False)
    return "'" + raw.replace("'", "''") + "'::jsonb"


def build_seed_upgrade_statements() -> List[str]:
    """Erzeugt deterministische, idempotente Einzel-SQL-Statements fuer Alembic."""
    statements: List[str] = []
    for scenario in BUILTIN_HELP_SCENARIOS:
        slug = scenario["slug"]
        sid = str(builtin_scenario_uuid(slug))
        statements.append(
            "INSERT INTO help_scenarios "
            "(id, slug, tenant_id, title, category, role_scope, module_flag, "
            "description, estimated_sec, sort_order, is_active, version) "
            f"VALUES ('{sid}'::uuid, {_sql_str(slug)}, NULL, {_sql_str(scenario['title'])}, "
            f"{_sql_str(scenario['category'])}, {_sql_jsonb(scenario['role_scope'])}, "
            f"{_sql_str(scenario['module_flag'])}, {_sql_str(scenario['description'])}, "
            f"{int(scenario['estimated_sec'])}, {int(scenario['sort_order'])}, true, 1) "
            "ON CONFLICT (slug) DO NOTHING;"
        )
        for step in scenario["steps"]:
            step_id = str(builtin_step_uuid(slug, int(step["step_order"])))
            statements.append(
                "INSERT INTO help_wizard_steps "
                "(id, scenario_id, step_order, title, body, route, target_selectors, "
                "action_type, action_payload, arrow_placement, mobile_hint) "
                f"SELECT '{step_id}'::uuid, s.id, {int(step['step_order'])}, "
                f"{_sql_str(step['title'])}, {_sql_str(step['body'])}, {_sql_str(step['route'])}, "
                f"{_sql_jsonb(step['target_selectors'])}, {_sql_str(step['action_type'])}, "
                f"{_sql_jsonb(step['action_payload'])}, {_sql_str(step['arrow_placement'])}, "
                f"{_sql_str(step['mobile_hint'])} "
                f"FROM help_scenarios s WHERE s.slug = {_sql_str(slug)} "
                "ON CONFLICT (scenario_id, step_order) DO NOTHING;"
            )
    return statements


async def ensure_builtin_help_scenarios(db: AsyncSession) -> int:
    """Idempotenter ORM-Seed fuer Tests/Frischinstallationen ohne vorherigen Alembic-Seed."""
    existing_slugs = set(
        (
            await db.execute(
                select(HelpScenario.slug).where(
                    HelpScenario.slug.in_([s["slug"] for s in BUILTIN_HELP_SCENARIOS])
                )
            )
        )
        .scalars()
        .all()
    )
    created = 0
    for item in BUILTIN_HELP_SCENARIOS:
        if item["slug"] in existing_slugs:
            continue
        sid = builtin_scenario_uuid(item["slug"])
        scenario = HelpScenario(
            id=sid,
            slug=item["slug"],
            tenant_id=None,
            title=item["title"],
            category=item["category"],
            role_scope=list(item["role_scope"]),
            module_flag=item["module_flag"],
            description=item["description"],
            estimated_sec=int(item["estimated_sec"]),
            sort_order=int(item["sort_order"]),
            is_active=True,
            version=1,
        )
        for st in item["steps"]:
            scenario.steps.append(
                HelpWizardStep(
                    id=builtin_step_uuid(item["slug"], int(st["step_order"])),
                    scenario_id=sid,
                    step_order=int(st["step_order"]),
                    title=st["title"],
                    body=st["body"],
                    route=st["route"],
                    target_selectors=list(st["target_selectors"]),
                    action_type=st["action_type"],
                    action_payload=st["action_payload"],
                    arrow_placement=st["arrow_placement"],
                    mobile_hint=st["mobile_hint"],
                )
            )
        db.add(scenario)
        created += 1
    if created:
        await db.flush()
    return created
