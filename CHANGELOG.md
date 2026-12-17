# Changelog

Alle wesentlichen Änderungen an **TimeStamps** werden in dieser Datei dokumentiert.

## [1.4.0] — 2026-12-17

### Sicherheit & Compliance-Härtung (Benannte & geschlossene Befunde)
- **NTP DNS-SSRF & DNS-Rebinding-Schutz (`#52`):** `zeitserver_service.py` löst NTP-Hostnamen vor jedem UDP-Versand per DNS auf, lehnt nicht-öffentliche sowie Multicast-Adressen (`127.0.0.1.nip.io`, RFC1918-`nip.io`-Ziele, `localtest.me`) ab und sendet ausschließlich an die geprüfte Ziel-IP.
- **SNTP-Protokoll- & Zeitstempel-Validierung (`#48`, `#49`):** Ablehnung von Kiss-o'-Death (Stratum 0), Stratum > 15, Leap Indicator 3, Nicht-Server-Modus (`mode != 4`), abweichendem Originate-Timestamp und unautorisiertem Absender; `server_utc` wird erst nach dem NTP-Abgleich (mit RTT/2-Kompensation) erfasst.
- **JWT- & Abhängigkeits-Updates (Dependabot `#12–#15`, `#18–#19`, `#21–#22`):** Migration von `python-jose` / `ecdsa` auf `PyJWT[crypto] >= 2.15.1`, `pydantic-settings >= 2.14.2` sowie npm-Overrides für `minimatch` (`^11.0.8`) und `glob` (`^14.0.6`).
- **ArbZG-§5-Ruhezeit- & Modul-Flag-Durchsetzung (`#38`, `#42`, `#43`):** Ruhezeit-Sperre greift auch bei `pause_ende` nach einer Pause sowie mit automatischer Ablauf-Entsperrung; bei deaktivierter Stempeluhr entfernt der Header die Stempelleiste und `POST /api/v1/zeiterfassung/clockin` antwortet strikt mit `403 MODUL_STEMPELUHR_AUS`.
- **Einstellungen-, Kalender- & Navigationsschutz (`#24`, `#27`, `#31`, `#39–#41`, `#45–#51`, `#53`):** Kein stiller Mandanten-Reset bei `GET /api/v1/settings/zeitquelle`-Fehler; NTP-Cache-Invalidierung und Live-Clock-Reload nach Modus-/Zeitzonenwechsel; NTP-Fallback-Warnzustand; WCAG-1.4.4-Header-Wrapping bis 200 % Schriftgröße; getrennter Mitarbeiter-Portal-Zurücklink am Admin-Host; konsistente Geräte-Navigation für `/stundenzettel` und `404`-Rückweg.
- **Wave 3/4-Konsolidierung (`Wave 3/4 (#56–#72)` — Final-Sync vorbehalten):** Platzhalter für die abschließenden Wave-3/4-Fixes (`#56–#72`), die nach dem finalen Private→Public-Sync ergänzt werden.

### Wave 2, Wave 3 & Wave 10A: SüdWerk-2Y-Demo, Enterprise Analytics, Prüfprotokolle, Mobile-Wrapper & Video-Pipeline
- **PostgreSQL-Migrationen `b9c0d1e2f3a4`, `c0d1e2f3a4b5` & `a8b9c0d1e2f3` (Head `c0d1e2f3a4b5`, 54 Migrationen):** Mandanten-Zeitquelle (`tenant_zeitquelle`), persistente DB-Hilfe-Szenarien (`help_scenarios`, `help_wizard_steps`) und Fahrzeug-/Maschinen-Hauptressourcen im Planer.
- **SüdWerk 2-Jahres-Simulation (105 Mitarbeitende):** Vollständiger Planer-2.0- und Schichtplan-Seed (`scripts/seed_suedwerk.py`), schneller PostgreSQL-Sandbox-Klon (`clone_sandbox_from_template`) und 730-Tage-Export in `api-showcase/`.
- **Enterprise Analytics & Digitale Prüfprotokolle (`/auftraege`, `/api/v1/pruefprotokolle/*`):** Neue Analytics-Tabs für *Feldzeit*, *Betriebsstatistik*, *DSGVO-Audit*, *Leistungsnachweis* sowie *Arbeitsnachweis* inkl. `EFZG > 42 Tage`-Hinweis; typisierte Handwerker-Prüfprotokolle (`TRBS 2121`, `Brandschutz/Heißarbeiten`, `BGB/VOB-Abnahme`, `DGUV V3`) mit Sperrvermerk-Automatik und PDF-Export.
- **Capacitor Mobile-Wrapper (`mobile-wrapper/`):** Optionale iOS-/Android-Shell mit Biometrie-Sperre, Keychain/Keystore-Persistenz, Foreground-Only-GPS und doppelt redigiertem Crash-Reporting (`POST /api/v1/client-errors`).
- **Wave 10A Hell/Dunkel-Konsistenz, Fullscreen Canvas & Video-Pipeline (`scripts/video_pipeline/`):** Einheitliche Theme-Rangfolge (`timestamps_color_mode` → `prefers-color-scheme` → `light`), Pre-Paint-`theme-color`, `ResizableMaximizeCanvas`, `logikAudit.ts`, 13 geführte Hilfe-Wizards sowie automatisierte 1080p→720p-Fokus-Zoom-Video-Pipeline (Videos `16–17` für Planer 2.0).

## [1.3.1] — 2026-12-16

### Wave 9, Wave 10B, Wave 11, Planer 2.0 & Governance-Abgleich
- **Wave 9 — Opt-in Oberflächen-Variante `brushed_graphite` (Prototyp):** Schaltbare 5. UI-Variante unter *Einstellungen → Design & Kunden-Branding* (`frontend/src/theme/brushedGraphite.ts` + `.css`, Migration `c8d9e0f1a2b3` für den `ui_variant`-CHECK-Constraint, `DESIGN.md`).
- **Wave 10B — BMF-Reisepauschalen-Registry & Export-Prüfung:** Stichtagsversionierte Registry für Verpflegungs- und Übernachtungspauschalen (`backend/app/routers/vma.py`: `GET /vma/aktualitaet`, `POST /vma/sync`, `POST /vma/aktualitaet/bestaetigen`; `GET /aussendienst/vma-pauschalen`; Migration `d9e0f1a2b3c4`), Admin-Jahresbestätigung (`BmfPauschalenCard.tsx`) und automatischer Hinweis im Leistungsnachweis und vor Exporten.
- **Wave 11 — Audit-Forensik & Wunschbericht-Builder:**
  - **Audit-Forensik (`/audit`, `GET /api/v1/audit/forensik`):** Zeitstempel-korrelierte Zeitachse über Buchungen, Stornos, Korrekturen, 4-Augen-Freigaben, Sätze, Zeitmodelle, Stammdaten, Konten und Abschlüsse inkl. 8 deterministischer Anomalie-Marker für `admin` und `pruefer_readonly`.
  - **Wunschbericht-Builder (`/auswertung`, `/api/v1/analytics/wunschbericht/*`):** Vollständig typisierter Berichts-Builder mit whitelisted Spalten, Filtern und Gruppierungen (max. 366 Tage, 0 Roh-SQL, strikte `tenant_id`-Isolation) sowie CSV-/XLSX-/PDF-Export mit GoBD-Hinweiskopf.
- **Planer 2.0 (`/planer` — Dispositions-Arbeitsplatz & Assistent):** Einheitliche Tafel mit Horizont-Umschalter (*Woche / 2 Wochen / Monat*, ISO-KW, Sa/So & Feiertage), einklappbarem Auftrags-Dock, Ressourcen-Spuren (*Mitarbeiter / Kolonne / Fahrzeug / Maschine*), Bestätigen-vor-Speichern-Aktionsleiste, 1-Klick-Ersatz-Assistent, Woche-kopieren-Dialog, atomarem Batch `POST /api/v1/planungstafel/zuweisung`, 11h-Ruhezeitprüfung inkl. Vortag und weicher Wegezeit-Warnung (`< 30 min`).
- **AI-PR-Gate & Wiki-Abgleich:** `.github/workflows/ai-pr-gate.yml` (`needs-ai-audit`) und 11-Seiten-Wiki mit 34 Screenshots.

## [1.3.0] — 2026-12-14

### Wave 8A & 8B: Rechtskompass, Ressourcenplaner Pro, VR/AR-Cockpit, API-Sandbox & Bau-Services
- **Backend-Compliance & DSGVO (0 DB-Migrationen):** JArbSchG-Sonn-/Feiertagsprüfung mit Bundesland-Feiertagen (`feiertagskalender.py`), VMA 3-Monats-Frist inkl. 28-Tage-Unterbrechungsreset (`GET /api/v1/aussendienst/dreimonatsfrist`), MiLoG 2026/2027 Aktualitätsprüfung (`GET /api/v1/milog/aktualitaet`), Live-GoBD-/BetrVG-Verfahrensdokumentation (`GET /api/v1/audit/verfahrensdokumentation?format=json|markdown`) sowie DSGVO-Sofortlöschung (`DELETE /api/v1/auth/demo-sandbox`).
- **Ehrlicher EU/DACH-Rechtskompass (`/rechtskompass`, `/hilfe`, `docs/compliance/LEGAL_BASIS_AND_LIMITATIONS.md`):** Klare Trennung zwischen im Code validierten Regeln und offenen rechtlichen Fragen (inkl. `§ 16 Abs. 2 ArbZG-RefE`, `BAG 5 AZR 51/24` vom 12.02.2025 zu automatischem Pausenabzug, `BetrVG § 87 Abs. 1 Nr. 6`) mit expliziter Open-Source-Mitarbeitseinladung.
- **Ressourcenplaner Pro (`/planer`) & 100 % eigene Sculta-Assets:** Eigene SVG-Ressourcenicons (`WorkerIcon`, `CrewIcon`, `VehicleIcon`, `MachineIcon`, `OrderSiteIcon`, `VrHeadsetIcon`), Auftragsplaner-Matrix, grafischer Auslastungsmonitor inkl. Soll/Tag-Regler und `Grob (Quartal)`-Zoomstufe.
- **VR / AR Admin-Schaltzentrale (`/cockpit/vr`):** Lazy-geladene WebXR-/Three.js-Kommandozentrale mit Live-KPIs, Ressourcenradar, klickbaren 3D-Portalen, VR-/AR-Passthrough-Steuerung und 5 eigenen Sculta-`.glb`-Modellen.
- **Strukturierte Produkt-Landingpage (`/landing`), getrennter Original-Login (`/login`) & Standalone REST-API-Sandbox (`api-showcase/`):** Saubere Trennung zwischen authentischem Login, Demo-Schnellstart mit eingeklappter Admin-Vorschau, eigenständigem API-Sandbox-Container (Push/Idempotenz/Pull/PII-Schutz/DSGVO-Löschung) und Videos `14–15`.
- **Wave 8B Bau-Rechenkerne (ohne DB-DDL):** Strukturierter Bautagebuch-Domain-Service (`bautagebuch_service.py`) inkl. VOB/B-Behinderungshinweis sowie SOKA-BAU-/Winterbau-Rechenkern (`soka_bau_service.py`) gemäß §§ 101, 102, 354 SGB III mit expliziter Ausweisung des lokalen, nicht SOKA-zertifizierten Status.

## [1.2.0] — 2026-12-14

### Wave 6 & Wave 7: Rechtssicherheit, Mitarbeiterfoto (DSGVO), 4 Optische UI-Varianten & Safari/SEO-Videos
- **PostgreSQL-Migrationen `a6b7c8d9e0f1` & `b7c8d9e0f1a2` (`upgrade` & `downgrade`):** Konfigurierbare ArbZG-Auswertungszeitzone (`arbzg_zeitzone`), Clock-Drift-Policy (`clock_drift_warn_sec`, `clock_drift_block_sec`), freiwilliges Mitarbeiter-Profilfoto (`mitarbeiter.foto_storage_key`, `foto_einwilligung_am`) sowie 4 optische UI-Stilvarianten (`tenant_settings.ui_variant`).
- **Optionales Mitarbeiter-Profilfoto (DSGVO Art. 6 Abs. 1 lit. a):** Geschützter Bild-Upload bei Anlage & im Detail-Drawer mit Magic-Byte-/SVG-Abwehr (`415`), automatischer EXIF-Bereinigung, 320×320 WebP-Skalierung, Auth-Blob-Auslieferung (`EmployeeAvatar`), Kiosk-Anzeige *nach* PIN-/Badge-Login sowie Art.-17-Löschsync.
- **4 Optische Stilvarianten × 5 Farbwelten × Hell/Dunkel:** `Werkbank Klar`, `Modernes SaaS-Studio`, `Leitstand Kompakt` und `Kontrast Plus (Baustelle)` unter `/einstellungen` sowie als Live-Testleiste auf der Demo-Startseite inklusive DACH-Rechtsmatrix (EuGH C-55/18, BAG 1 ABR 22/21, ArbZG, § 17 MiLoG, GoBD, DSGVO).
- **Offline-Outbox & Zeitzonen-Resilienz:** Browser-IndexedDB-Quota-Guard (`QuotaRecoveryBanner`) mit automatischer Recovery sowie Server-Drift-Absicherung bei manipulierter Geräteuhr.
- **Schulungs-Video 13 & GitHub-Pages-Kompatibilität:** Studio-vertonter Walkthrough `13` sowie Dual-Format-Videoplayer (`H.264/AAC MP4` + `WebM`, `preload="none"`, `posters/*.jpg`, `sitemap.xml`, `robots.txt`, JSON-LD).

## [1.1.0] — 2026-12-14

### Wave 5: Stammdaten, Flexible Merkmale, Konten-Ledger, API-Keys & Schulungs-Hub
- **PostgreSQL-Migration `z4d5e6f7a8b9` (`upgrade` & `downgrade`):** Neue Tabellen und Felder für `merkmal_definitionen`, `merkmal_werte`, `mitarbeiter_historie`, `konto_bewegungen`, `api_tokens` (`X-API-Key` SHA-256) sowie `ist_produktiv`/`ist_bezahlt` (4-Quadranten-Leistungen).
- **Mitarbeiter-Lebenszyklus, Private Kontakte & Merkmale:** Voraussetzungsprüfung (`/mitarbeiter/voraussetzungen`), geschützte Privatkontakte ausschließlich für Admin/Lohnbüro, freie Kunden-Merkmale (`text`, `boolean`, `select`) inkl. Tabellen-Spaltenfilter sowie lückenlose Historie inkl. Ausscheiden/Wiedereintritt.
- **Granulare Berechtigungen & Konten-Ledger (+/-):** 12 Einzelrechte je Mitarbeiter + Abteilungs-/Kolonnen-Sichtbarkeit (`Berechtigungen` Drawer mit Pro/Contra Datenschutz-Hinweis) sowie GoBD-feste Soll-/Haben-Kontenführung für Überstunden und Urlaub inkl. Korrekturspalte auf `/urlaubskonto` und Gegenbuchungs-Storno.
- **REST-API (`X-API-Key`) & Einmal-Anzeige (`/integrationen`):** Hash-gesicherte API-Schlüssel mit Scope (`read`, `read_write`, `admin`) für Einweg-Abruf und bidirektionale ERP-Auftrags-/Zeitintegration.
- **4-Quadranten-Leistungen, Zeitmodelle & Demo-/Hilfe-Schulung:** Saubere Unterscheidung produktiv/unproduktiv × bezahlt/unbezahlt, Gleitzeit-/Jahresarbeitszeit- und Befristungs-Fixes, 2-stufige modularer Hilfe auf `/hilfe` sowie 7 neue einheitlich vertonte `.webm`-Walkthroughs (`06–12`, gesamt `01–12`).
- **Berechnung & Lokalisierung:** Korrektur der Resturlaubs-Auswertung in `zeitkarte_layers.py` (`konto_stand()`), einheitliche deutsche Zahlen-/Datumsformatierung (`TT.MM.JJJJ`, Komma-Dezimalzahlen) sowie mobile Banner-/Karten-Verbesserungen.

## [1.0.0] — 2026-12-13

### Architektur & Hygiene (Self-Hosted & Zero-Leak)
- **100 % PostgreSQL 16 + Redis 7 + eigene Auth:** Sämtliche externen Cloud-BaaS-Abhängigkeiten vollständig entfernt und auf Docker-Compose mit PostgreSQL 16 und Redis 7 konsolidiert.
- **Konsequentes TimeStamps-Branding & flache Repository-Struktur:** Klare Root-Struktur (`backend/`, `frontend/`, `nginx/`, `scripts/`, `docs/`, `docker-compose*.yml`, `SELF_HOSTING.md`) und einheitliche Benennung in Code, Konfiguration, Workflows und Dokumentation.
- **Zero-Leak-Scanner gehärtet (`scripts/check_zero_leak.py`):** Erweiterte Erkennung öffentlicher/interner Server-IPs, Cloud-BaaS-Referenzen, JWT-Tokens, absoluter lokaler Dateipfade sowie unbeabsichtigter Artefakte mit Unit-Test-Absicherung.
- **Container-Build-Hygiene:** `.dockerignore` für Backend & Frontend ergänzt sowie `extra = "ignore"` in `Settings` verankert, damit Host-Umgebungsdateien niemals ins Image gelangen.

### UI/UX, Dark Mode, GPS-Karte & Kolonnen
- **Warme semantische `--zr-*`-Tokens & Dark Mode:** Alle verbliebenen hartkodierten Hellfarben in Seiten, Listen und Dialogen (u. a. `AuftraegePage`, `TeamList`, `MonitorPage`, `PrintPage`, `AuftragAktePage`, Planer-/Abwesenheitsansichten) auf semantische Theme-Tokens mit WCAG-AA-Kontrast (`>= 4,5:1`) überführt.
- **Große Desktop-GPS-Karte & 1-Klick-Vollbild (`AuftragStandortePanel`, `OsmPinPickerModal`, `OsmRouteTimelineViewer`):** Desktop-Kartenhöhe auf `440 px` erweitert, 1-Klick-Vollbild-Modus mit Esc-Unterstützung und stabiler Leaflet-Container-Kapselung ergänzt sowie bearbeitbare **Grün / Gelb / Rot Schwellenwerte** und Status-Feedback für alle W3C-/GNSS-/Fused-Location-Codes integriert.
- **Kolonnen- & Zeitzonen-Feinschliff:** Kolonnenkarten lösen den Kolonnenführer-Namen direkt lesbar auf; doppelte Zeitzonen-Auswahl auf `/time-tracking` bereinigt; `authStore` setzt Ladezustand bei fehlgeschlagener Passwortanmeldung sauber zurück.

### Bauakte (Multi-Upload, Ordnerstruktur & GoBD-Storno)
- **PostgreSQL-Migration `z1a2b3c4d5e6` (`upgrade` & `downgrade`):** Neues Feld `ordner` (Default `Allgemein`) plus revisionssichere Storno-Felder (`storniert_am`, `storniert_von`, `storno_grund`) auf `auftrag_dokumente`.
- **Mehrfach-Upload & Gewerke-Ordner:** Drag-&-Drop-Zone (`multiple`) mit Einzeldatei-Fortschritt, automatischer EXIF-Bereinigung, Standard-/Wunschordnern (`Allgemein`, `Pläne & Statik`, `Aufmaß & Fotos`, `Regie & Protokolle`, `Abnahme` sowie eigene Baustellenordner) und nachträglichem Verschieben (`PATCH .../dokumente/{id}`).
- **GoBD-Transparenz & deduplizierter Audit-Verlauf:** Sichtbares Rollen-Rechte-Banner, Inline-Storno mit Pflichtbegründung, Umschalter für stornierte Belege sowie deduplizierter, unveränderlicher GoBD-Audit-Verlauf direkt in der Bauakte.

### Dokumentation & Verifikation
- Vollständige **OpenAPI-/API-Referenz** (74 Router-Module / 405 Endpunkte), bereinigte **Self-Hosting-Anleitung**, aktualisierter **Test- & Qualitätsstand** sowie 3 bebilderte Schritt-für-Schritt-Handbücher im GitHub-Wiki.
- Verifiziert per Backend-Unit-/Compatibility-/Security-Suite, `contract_check`, Frontend-Check (`tsc`, `eslint --max-warnings 0`, Vitest, `vite build` + `check-css`), Rehearsal-DB (`downgrade -> upgrade`, Drift/SQL-Checks, MailHog-Smoke), Prod-Smoke und Playwright-E2E.
