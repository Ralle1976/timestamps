# Changelog

Alle wesentlichen Änderungen an **TimeStamps** werden in dieser Datei dokumentiert.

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
