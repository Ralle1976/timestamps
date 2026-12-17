# Zeiterfassung (`TimeStamps`) — Zero-Bug Dissection & Regie Master Blueprint

**Datum:** 2026-12-16  
**Basis-Commit (`origin/main`):** `3725c26` (Live-Prod `a635ee2` — **STRIKT KEIN AUTO-PROD-DEPLOY (`customerProject: true`)**, Freigabe erst nach Owner-Go)

---

## 1. Sofort-Konsolidierung & Clean-Git-Regel (gegen Verwirrung & Commit-Inflation)

| Branch / Ziel | Stand vs `origin/main` | Diagnose & Maßnahme |
|---|---|---|
| `origin/fleet/job-mxq9xdky-fca7c5` (Planer 2.0 Slice 2) | `+4 / -3` | `merge-tree` 100 % konfliktfrei. Enthält `planungstafel_assistent.py` (`POST /woche-kopieren`, `GET /ersatzvorschlag`, `GET /hinweise`), `WochenKlonenDialog.tsx`, `ErsatzAssistent.tsx`, `KonfliktBanner.tsx`, `TafelBadge.tsx`. **Sofort FF/Merge auf `main`**, veraltetes Duplikat `origin/fleet/job-mxpz8x75-57a7f2` löschen. |
| `origin/fleet/job-mxol5x8c-ac4fdb` (Wave 10A Theme Unification) | `+2 / -19` | Text-clean, aber **Catch vor Merge**: `api-showcase/static/index.html` referenziert `./theme.css`, `./controls.css`, `./theme.js`, die in `api-showcase/app.py` noch nicht als `@app.get(...)` gemountet sind → 404 unter `/api-sandbox/`. In `app.py` fixen, Mobile-Header (`ThemeModeToggle` + `ServerLiveClock`) per Screenshot prüfen, dann auf `main` mergen. |
| `origin/fleet/job-mxpher5u-1245d6` (SüdWerk 2y Simulator) | `+2 / -33` | Rebasen (`frontend/package-lock.json` Konflikt lösen) → bringt `seed_suedwerk.py` + `demo_seed_suedwerk/*` (`105` MA, `6` Abteilungen, `2025–2026`, `3` echte `>42d` EFZG-Fälle) auf `main`. Danach um Planer-2.0-/Schicht-/Multikolonnen-Daten erweitern (siehe Säule 3). |
| `origin/fleet/job-mxpg9n30-604e8b` (MS14 Vehicle/Machine) | `+5 / -31` | 4 von 5 Commits bereits auf `main`. **Nur** Commit `661539d` (`PrintDokumente.tsx`, `printDokumente.test.tsx`, `PrintPage.tsx`) cherry-picken; alten Branch + `job-mxpvnmvc-5bcea7` schließen. |
| `Windows-Test-Node` Test-Env | `py 3.14` Default | Alle Backend-Jobs nutzen zwingend Python 3.12 (`py -3.12` / lokale Python-3.12-Installation). |

**Clean-Git-Disziplin (gegen 50 Einzel-Reparaturen pro Fehler):**
- Jeder Fix-Job durchläuft **vor dem ersten Code-Patch** Gate S (Querschnitt: Geschwister-Routen, Filter, Auth/RBAC, Mobile + Desktop, Dark + Light).
- Kein Direct-Push halbfertiger Zwischenstände auf `main`; Feature-/Fix-Worktrees werden auf maximal 1–2 saubere, squash-/rebase-fähige Commits konsolidiert und erst nach grünem Backend-, Frontend-, Release-Guard- und Visual-Proof-Gate nach `main` gemergt (`STATUS.md` wird laufend synchronisiert).

---

## 2. Säule 1: Crew-Trennung & Lückenlose Modul-für-Modul-Zerlegung

### Zweistufige Trennung (Umsetzer ≠ Prüfer)
- **Crew 1 (QA / Chaos / Multimodale Fehlerjäger):** Testet systematisch **ohne Code zu patchen** End-to-End (Desktop 1280×720, Smartphone 390×844, Light + Dark, Echtbetrieb + Demo). Jeder bestätigte Fehler wird mit Root Cause, Repro-Schritten und Screenshot als GitHub-Issue (`qa-audit`) eingetragen.
- **Crew 2 (Fix + UX/UI-Entschlackung):** Nimmt GitHub-Issues, behebt Ursachen inkl. Geschwister-Routen, entschlackt überfrachtete Ansichten (Progressives Disclosure, klare Primäraktionen statt Wand aus Buttons), liefert Tests + Visual-Proof (OmniParser V2 + `read_file` Check).
- **Re-Verify:** Nach jedem Merge auf `main` löst `qa-issue-loop` automatisch einen Post-Fix Cross-Audit über den Gesamt-Workflow aus.

### Modul-Zerlegungs-Reihenfolge
1. **Offene Bugs sofort abräumen (`#24, #26–#32, #37–#44`):**
   - Landing/Auth/Redirect-Matrix (`#24, #26–#32`): Echter/Demo-Mandant, `/admin/login` ↔ Mitarbeiter-Login-Wechsel, Startroute ohne Stempelrecht, `/videos`-Links im Echtbetrieb, `404`-Rückweg, Open-Redirect-Guard.
   - Time/ArbZG/NTP/Header (`#37–#44`): `Clock-Drift`-Warnung anzeigen, `NTP`-Cache bei Moduswechsel invalidieren, §5 ArbZG Ruhezeit auch bei aktiver Pause/Vortag korrekt prüfen (`ruhezeit_fallback`), Header `Stempeluhr`-Flag & `Abmelden` bei `>= 640px`, `/stundenzettel`-Nav für Mitarbeiter.
2. **Planer 2.0 Vollausbau + Mobile-Kombi:**
   - Wochenplaner, Ressourcenplaner (Mitarbeiter, Fahrzeuge, Maschinen), Auftragsplaner, Auslastungsmonitor, Arbeitspläne/Phasenplanung, Serientermine, Wochen-Klonen, Ersatzassistent, Feiertage/Konflikte.
   - **Mobile-Planer (`< 768px`):** `MobilePlanerHinweis` („Desktop/Tablet empfohlen“ + „Nicht mehr anzeigen“ + „Trotzdem öffnen“) + in `Volle Tafel (Quer)`: Zoom-Stufen (`65 % / 80 % / 100 %`), `pinch/pan`, Sticky-Spurkopf (`128 px`) & Kompakt-Fokus-Modus (blendet Werkzeugleiste/Dock auf 1 Klick aus).
3. **Stempeln, Multikolonne, Anträge, Korrekturen, Kiosk & Arbeitsschutz:**
   - Sammelstempeln, Leistungsbuchung, Außendienst/VMA-3-Monatsfrist, Bauakte, Regieberichte, Urlaubs-/Arbeitszeitkonten, Pausenautomatik.
4. **Exporte, DATEV, Audit & Berechtigungen (RBAC/Abteilungs-Abschottung):**
   - Export-Sperren/Delta-Festschreibung, GoBD-Verfahrensdoku, SHA-256 Auditkette, DSGVO-Export/Löschung, API-Integrationen (`X-API-Key`).

---

## 3. Säule 2: Realistische Jahres-Firmensimulation (`DEMO_MODE`) & `/api-sandbox/`

Aufbauend auf `demo_seed_suedwerk` (`105 MA`, `6 Abteilungen`, `2025–2026`, `3` echte `>42d` Langzeitkrankheits-Fälle) werden folgende Lücken geschlossen:
1. **Volle Planer-2.0- & Schichtdaten:** `Ressource` (Fahrzeuge + Maschinen mit Sculta-3D-Typen), `PlanSerie` (wöchentliche/2-wöchentliche Serientermine + Phasen-Meilensteine), `Einsatz`-Zuweisungen über 2025–2026 inkl. bewusster Konflikt-/Ersatzfälle, sowie `SchichtZyklus` + `SchichtGruppe` + `SchichtZuordnung` für die 24/7-Abteilung.
2. **Montagetypen & Multikolonne:** Fernmontage (inkl. Übernachtung/VMA), Regionalmontage, AT/CH-Auslandseinsatz, Notdienst/SFN-Zuschläge und echte Multikolonnen-Buchungen (`Zeitbuchung` + `AussendienstBuchung` + `Regiebericht`).
3. **`/api-sandbox/` Durchgängigkeit:**
   - `auth.py` und `demo_sandbox_service.py` nutzen konfigurierbares `settings.DEMO_DEFAULT_TENANT_SLUG` statt hardcoded `"mustermann-bau"`.
   - `clone_sandbox_from_template` klont zusätzlich `Ressource`, `PlanSerie`, `PlanEintrag`, `PlanEintragRessource` und alle `Einsatz`-Zeilen inkl. Fahrzeug-/Maschinen-Ressourcen (performant per Bulk-SQL statt langsamer Einzel-ORM-Schleifen).
   - `api-showcase/app.py` erlaubt `days <= 730` + Datumsbereichs-Presets (`2025`, `2026`, `Aktuelle Woche`), damit Auswertungen direkt gegen echte Jahresdaten testbar sind.

---

## 4. Säule 3: Strukturiertes Backend-/Frontend-Logging & `LOG_LEVEL`

**Ist-Defizit:** `settings.LOG_LEVEL` (`core/config.py:90`) ist ungenutzt, `structlog.configure(...)` fehlt komplett (`request_id` aus `bind_contextvars` geht verloren), `calc_engine` hat null Trace-Ausgabe, und im Frontend fehlen `ErrorBoundary` + `X-Request-ID`-Korrelation.

**Ziel-Implementierung:**
1. **`app/core/logging.py`:** `configure_logging(log_level=settings.LOG_LEVEL, environment=settings.ENVIRONMENT)` verdrahtet `structlog` + stdlib/`uvicorn`-Logs mit `merge_contextvars`, ISO-UTC-Timestamp, `JSONRenderer` (Prod/Demo) bzw. `ConsoleRenderer` (Dev) und filtert dynamisch nach `LOG_LEVEL` (`DEBUG|INFO|WARNING|ERROR`).
2. **Middleware-Reihenfolge (`app/main.py`):** `ForwardedClientIpMiddleware` außen → `log_requests_middleware` → `tenant_context_middleware` (bindet `tenant_id`, `user_id`, `role` in `structlog.contextvars`) → `add_security_headers`. `global_exception_handler` loggt mit `exc_info=True` + `request_id`.
3. **Berechnungs-Trace (`calc_engine` + `ist_abgleich_bridge.py`):** `PipelineResult.steps` protokolliert jede der 10 Berechnungsphasen (Eingang, Rundung, Pausenregeln, ArbZG, SFN, Saldo); `ist_abgleich_bridge.py` loggt auf `DEBUG` (bzw. bei Warnung auf `INFO`) die komprimierte `trace_summary` mit `request_id`, `tenant_id`, `employee_id`. Optionaler Admin-Parameter `?include_trace=1` in `/regeln` / Simulator.
4. **Frontend-Telemetrie (`src/utils/telemetry.ts` + `App.tsx`):** Globaler React `ErrorBoundary`, PII-bereinigter 50-Schritt-Breadcrumb-Ringpuffer (Route, geklickte `data-testid`, API-Status + `X-Request-ID`), Versand an rate-limitiertes `POST /api/v1/telemetry/client-errors`.

---

## 5. Säule 4: Dynamische DB-Szenario-Steuerung & Interaktive Spotlight-Wizards

**Problem:** Nutzer sehen Module ohne kontextuelle Schritt-für-Schritt-Führung; statische Frontend-Texte erfordern Code-Deploys.

**Architektur:**
1. **Datenbank + API (`/api/v1/help/scenarios`):**
   - Tabelle `help_scenarios`: `id (UUID PK)`, `slug (UNIQUE)`, `tenant_id (NULLABLE = global default)`, `title`, `category`, `role_scope (JSONB)`, `module_flag`, `description`, `estimated_sec`, `sort_order`, `is_active`, `version`.
   - Tabelle `help_wizard_steps`: `id (UUID PK)`, `scenario_id (FK CASCADE)`, `step_order`, `title`, `body`, `route`, `target_selectors (JSONB)`, `action_type ('observe'|'click'|'fill'|'navigate')`, `action_payload (JSONB)`, `arrow_placement`, `mobile_hint`.
   - REST-Endpunkte: `GET /help/scenarios`, `GET /help/scenarios/{id}`, `POST/PATCH/PUT/DELETE` (`require_tenant_admin` + AuditLog). Pflege/Korrektur aller Texte direkt über DB-ID ohne Frontend-Neubau!
2. **Globaler Wizard (`HelpWizardOverlay.tsx`):**
   - Kontextueller **„Was möchten Sie tun? (Szenario-Assistent)“**-Button in Kopfzeile/Planer/Modulen (z. B. *Phasenplanung anlegen*, *Serientermin erstellen*, *Mitarbeiter im Ausfall ersetzen*, *DATEV-Monatsabschluss*).
   - Automatischer Router-Wechsel beim Schrittwechsel (`useNavigate`), `freilegen()`-Scroll trotz Sticky-Header, abgedunkelte Spotlight-Maske **plus animierter SVG-Richtungspfeil** auf das exakte Ziel-Element, und Deeplink `/hilfe?wizard=<scenarioId>`.

---

## 6. Säule 5: Automatisierte „Regie“-Video-Fabrik (Fokus-Zoom + Pfeile + TTS + Prüf-KI)

1. **Einheitliches Manifest:** Die Regie liest direkt aus `GET /api/v1/help/scenarios/{id}` (oder synchronisierten JSON-Manifesten unter `frontend/regie/manifests/`).
2. **Deutsche Sprachvertonung (`voice-music-studio` `vm_gemini_tts`):** Generiert je Schritt saubere deutsche Sprechertexte (24 kHz WAV → `-16 LUFS` loudnorm), misst exakte Dauer `D_i` via `ffprobe` und berechnet die exakte Schritt-Timeline vor dem Dreh.
3. **Playwright 1080p-Dreh + Echter Fokus-Zoom + SVG-Pfeile (`regie/record_scenario.mjs`):**
   - Browser läuft in `1920×1080`, führt reale Eingaben aus, blendet nicht-blockierendes SVG-Callout + dynamischen Zeigepfeil exakt auf `(bbox.centerX, bbox.centerY)` ein und schreibt `{ t_sec, bbox, zoom_scale }` Keyframes.
   - Deterministischer `ffmpeg`-Post-Pass schneidet verlustfrei und gestochen scharf auf den aktiven Klick-/Datenbereich (`1920×1080 → 1280×720` mit sanftem Pan/Zoom auf `bbox` innerhalb Viewport-Grenzen) und muxt VP9 + Opus nach `frontend/public/videos/`.
4. **Multimodale Endabnahme (Pflicht-Gate vor Publikation):**
   - Extrahiert je Schritt Start- und End-Frame (`ende - 0.35s`) und prüft über OmniParser V2 + Vision (`subq_snap` / Gemini Vision):
     - Zeigt der Pfeil / Zoom tatsächlich auf das richtige UI-Feld und die echten Daten?
     - Ist die deutsche Beschriftung unbeschnitten lesbar?
     - Entspricht der Endzustand dem erwarteten Ergebnis ohne Konsole-/API-Fehler?
   - Besteht ein Schritt nicht → Video wird **blockiert** und gezielt nachgedreht; erst nach grünem Audit wird der nächste Szenario-Flow gestartet.

---

## 7. Aktive Arbeitswellen (Execution Queue)

- **Wave 1 (läuft jetzt — alle 5 Flotten-Nodes exklusiv auf Zeiterfassung):**
  - `Planer 2.0 Slice 2` & `Wave 10A` (+ `/api-sandbox/` CSS/JS Mount-Fix) sauber auf `main`; `PrintDokumente` cherry-picken; SüdWerk-Branch rebasen.
  - Offene Issues `#24–#32` (Landing/Auth/Redirects) und `#37–#44` (Time/ArbZG/Header) beheben (`py -3.12` auf `Windows-Test-Node`).
- **Wave 2 (Fundament: Logging + DB-Szenario-Wizards + SüdWerk-Planerdaten):**
  - `app/core/logging.py` + Middleware-Order + `calc_engine` Trace + Frontend `ErrorBoundary`/Breadcrumbs.
  - Alembic-Migration + API `/api/v1/help/scenarios` + `HelpWizardOverlay` mit Fokus-Spotlight & SVG-Pfeilen + `seed_suedwerk` Erweiterung (`Einsatz`/`PlanSerie`/`Ressource`/`Schichtplan`/Montagetypen) + Mobile Planer-Zoom/Fokus-Modus.
- **Wave 3 (Volle Modul-Zerlegung + Regie-Video-Fabrik):**
  - Crew 1 & Crew 2 sweep über alle verbleibenden Module (`Stempeln`, `Kolonnen`, `Korrekturen`, `Anträge`, `Konten`, `Exporte/DATEV`, `Kiosk`, `Audit`, `Integrationen`).
  - Automatisierte Regie generiert & prüft Szenario-Videos für **Planer 2.0** (Wochen-, Ressourcen-, Auftrags-, Phasen-, Serienplaner) sowie aktualisierte Kernmodule `01–15`.
