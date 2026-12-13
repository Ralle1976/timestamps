# Changelog

Alle wesentlichen Änderungen an **TimeStamps** werden in dieser Datei dokumentiert.

## [1.0.0] — 2026-12-13

### Architektur & Hygiene (Zero-Supabase & Zero-Leak)
- **100 % PostgreSQL 16 + Redis 7 + eigene Auth:** Verbliebene Supabase-Altlasten (`SUPABASE_*`-Konfigurationsfelder, Setup-Skripte, Verzeichnis `zeitralle/supabase/`, veraltete Compose-Konfigurationen) vollständig entfernt und auf Docker-Compose mit PostgreSQL 16 und Redis 7 konsolidiert.
- **Konsequentes TimeStamps-Branding:** Alle Produkttexte, UI-Ansichten, Startseiten-Metadaten und Dokumentationen einheitlich auf **TimeStamps** umgestellt.
- **Zero-Leak-Scanner gehärtet (`zeitralle/scripts/check_zero_leak.py`):** Erweiterte Erkennung öffentlicher/interner Server-IPs, Supabase-Projekt-Referenzen, JWT-Tokens, absoluter lokaler Dateipfade sowie KI-/Agenten-Artefakte mit Unit-Test-Absicherung.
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
- Vollständige **OpenAPI-/API-Referenz** (74 Router-Module / 405 Endpunkte), bereinigte **Self-Hosting-Anleitung**, aktualisierter **Test- & Qualitätsstand** sowie 3 bebilderte Schritt-für-Schritt-Handbücher im Wiki.
- Verifiziert per Backend-Unit-/Compatibility-/Security-Suite (`2003 passed, 74 skipped`), `contract_check` (`370 mounted modules, 0 problems`), Frontend-Check (`tsc`, `eslint --max-warnings 0`, `39` Vitest-Dateien / `224` Tests, `vite build` + `check-css`), Rehearsal-DB (`downgrade -> upgrade`, Drift/SQL-Checks, MailHog-Smoke `83/83`), Live-Prod-Smoke (`77/77`) und Live-Playwright-E2E (`19/19`).
