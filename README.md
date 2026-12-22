# TimeStamps

**Self-hosted, mandantenfähige Zeiterfassungs-, Auftrags- und Einsatzplanungs-Software** mit GoBD-konformer Protokollierung (unveränderliche Hash-Chain & Storno-Prinzip), serverseitigem ArbZG-/JArbSchG-/MiLoG-Schutz, DATEV-/Betriebsprüfungs-Exporten, Urlaubs- & Feiertagsrechner, Schichtplanung, Kiosk-Terminal, GPS-Geofencing, Bauakte und Offline-PWA.

---

## Architektur & Entwicklungsstand

- **Vollständig Self-Hosted:** 100 % **PostgreSQL 16** (`SQLAlchemy asyncpg` + `Alembic`), **Redis 7** (Rate-Limiting), **FastAPI (Python 3.12)** und **React 18 + TypeScript + Vite + Tailwind CSS**. Eigenes JWT-Auth-System (`bcrypt`, HS256, Refresh-Rotation, WebAuthn Passkeys, TOTP) ohne externe Cloud-BaaS-Abhängigkeiten.
- **Lizenz:** Elastic License 2.0 ([`LICENSE`](LICENSE)) — kostenfrei für den eigenen internen Betrieb; kein Weiterverkauf als gehosteter SaaS-Dienst für Dritte ohne gesonderte Vereinbarung.

## Ehrlicher Test- & Reifegrad-Hinweis

> **Kostenloses Open-Source-Projekt — gemeinsam prüfen, testen & melden:**
> TimeStamps ist ein ernsthaft entwickeltes, kostenfreies Open-Source-Projekt, das bisher **ausschließlich codeseitig und automatisiert** in Entwicklungs- und isolierten Demo-Umgebungen geprüft wurde (Unit-, Security- und Compatibility-Tests, statische Router/Service/Repo-Contract-Checks, Alembic-Datenbankmigrationsproben, Headless-Playwright-Tests sowie Demo-Smoke-Tests).
>
> Es hat **noch kein Langzeit-Praxiseinsatz in einem realen Produktivbetrieb** mit laufenden monatlichen Lohn- und Stempelabrechnungen stattgefunden — wie bei jeder jungen Software braucht es dafür viele Augen aus der Praxis. Wenn du TimeStamps einsetzen möchtest: **prüfe den Code eigenständig, teste zunächst im begleiteten Pilot- bzw. Parallelbetrieb** (inkl. eigener rechtlicher, datenschutzrechtlicher und steuerlicher GoBD-/ArbZG-Prüfung) und **melde Auffälligkeiten oder Fehler bitte direkt als GitHub-Issue**, damit sie zeitnah behoben werden können.

---

## Kernfunktionen (`v1.5.0`)

- **Zeiterfassung & Kiosk-Terminal:** Kommen/Gehen/Pausen mit serverseitigem Zeitstempel, konfigurierbarer Rundung, GoBD-Storno statt Löschung, Nachkorrektur-Workflow sowie stationärem Wandterminal (`/kiosk`, PIN/RFID-Badge mit sichtbarem Mandanten-Hinweis).
- **Baustellen-Offline-PWA:** Lokale IndexedDB-Outbox (`timestamps-offline`) puffert Stempelungen, Notizen, Stornos und Auftragsbuchungen bei Funklöchern und synchronisiert streng chronologisch (FIFO).
- **Mitarbeiter-Stammdaten, Flexible Merkmale & Lebenszyklus-Historie:** Voraussetzungsprüfung vor Neuanlage (`/voraussetzungen`), private Kontakte (nur Admin/Lohn), dynamische Text-/Ja-Nein-/Auswahl-Merkmale für Mitarbeitende und Aufträge (`/merkmale`) inkl. Tabellenspalten & Filter sowie lückenlose Historie (`/mitarbeiter/{id}/historie`) inklusive Ausscheiden und Wiedereintritt.
- **Granulare Berechtigungen, Konten-Ledger (+/-) & Zeitmodelle:** 12 einzeln schaltbare Rechte plus Abteilungs-/Kolonnen-Sichtbarkeit je Person, GoBD-festes Soll-/Haben-Konten-Ledger für Überstunden und Urlaub (`auszahlung`, `korrektur`, `uebertrag`, `verfall`, Storno), 5 Zeitmodell-Typen (Woche/Monat/Jahr/Saison/Gleitzeit) inkl. Arbeitstagen, Befristung bestehender Zuweisungen und 10-Phasen-Regelsimulator.
- **Aufträge, 4-Quadranten-Leistungen, GPS-Geofencing, Kolonnen & Bauakte:** 4-Quadranten-Leistungen (`ist_produktiv × ist_bezahlt`), Multi-Pin-OSM-Standorte mit Grün/Gelb/Rot-Toleranzschwellen, Route-Timeline-Viewer, Auftrags-Leistungsnachweis, BMF-Auslandspauschalen (2026), GAEB-LV-Import, Regieberichte sowie Bauakte mit Mehrfach-Upload, Ordnerstruktur, GoBD-Storno-Transparenz und Audit-Verlauf.
- **Planer 2.0, Schichtplanung & Urlaubs-/Feiertagsrechner:** Überarbeiteter Dispositions-Arbeitsplatz (`/planer`) mit Horizont-Umschalter (*Woche / 2 Wochen / Monat*, ISO-KW), einklappbarem Auftrags-Dock, Ressourcen-Spuren (*Mitarbeiter / Kolonne / Fahrzeug / Maschine*), Bestätigen-vor-Speichern-Aktionsleiste, 1-Klick-Ersatz-Assistent, Woche-kopieren-Vorschau, Vortags-Ruhezeit- & Wegezeitprüfung, abkoppelbarem Zweitmonitor (`/planer/monitor`), Schichtzyklen (`/schichtplan`), Urlaubskonten sowie Feiertagskalender für alle 16 deutschen Bundesländer.
- **VR / AR Admin-Schaltzentrale (`/cockpit/vr`):** WebXR-fähige Backoffice-Steuerzentrale mit Live-KPIs, Ressourcenradar, klickbaren 3D-Schnellportalen und eigens generierten Sculta-GLB-Modellen (`immersive-vr`, `immersive-ar` Passthrough und Desktop-3D-Orbit).
- **Audit-Forensik, Wunschbericht-Builder & Enterprise Analytics (`/audit`, `/auswertung`):** Zeitstempel-korrelierte Forensik-Zeitachse mit 8 deterministischen Anomalie-Markern, typisierter Wunschbericht-Builder (0 Roh-SQL, max. 366 Tage, CSV/XLSX/PDF), sowie Tabs für *Feldzeit*, *Betriebsstatistik*, *DSGVO-Audit*, *Leistungsnachweis* (inkl. stichtagsversionierter BMF-Reisepauschalen-Registry) und *Arbeitsnachweis* (`EFZG > 42 Tage`).
- **Digitale Handwerker-Prüfprotokolle (`/auftraege`, `/api/v1/pruefprotokolle/*`):** Vorlagen für `TRBS 2121` (Gerüstbau), Baustellen-Brandschutz/Heißarbeiten, `BGB/VOB`-Abnahmeprotokoll und `DGUV V3` mit automatischem Sperrvermerk und PDF-Export.
- **Compliance, Rechtskompass, Exporte & REST-API (`X-API-Key`):** ArbZG §§ 3/4/5/6/9-11, JArbSchG inkl. Feiertage, VMA 3-Monats-Frist (28-Tage-Reset), MiLoG-Aktualitätsprüfung (`13,90 EUR` / `14,60 EUR`), öffentlicher EU/DACH-Rechtskompass (`/rechtskompass`) mit transparenter Abgrenzung offener Rechtsfragen (u. a. `BAG 5 AZR 51/24`), GoBD-Verfahrensdokumentation (`GET /audit/verfahrensdokumentation`), DATEV-Export (LODAS/LuG), SOKA-BAU-/Winterbau- & Bautagebuch-Services sowie eigenständiger Docker-**API-Sandbox-Container** (`api-showcase/`, `docker-compose.api-showcase.yml`).
- **Sicherheit & Rollenmodell (RBAC):** 7 Rollen (`mitarbeiter`, `kolonnenführer`, `disponent`, `projektleiter`, `sachbearbeiter_lohn`, `pruefer_readonly`, `admin`) mit strikter Admin-/Prüfer-Trennung, sauber getrenntem Original-Login vs. Demo-Schnellstart (`/landing`, `/login`), Abteilungs-/Team-RBAC, WebAuthn-Passkeys, TOTP-2FA, Vier-Augen-Prinzip, `PyJWT`-Auth, NTP-DNS-SSRF-/SNTP-Validierung und Redis-Rate-Limiting.
- **Schulung, Hilfe-Hub, Mobile-Wrapper & Design:** 2-stufige modulare Hilfe (`/hilfe`, 13 interaktive Hilfe-Wizards), 19 Praxis-Walkthrough-Videos in der App (`01–19` unter [`frontend/public/videos/`](frontend/public/videos), davon `01, 13, 16–19` frisch im Standard-Design *Modernes Glas-Studio + Büro-Smaragd* mit UI-Stand-Auszeichnung; `01–15` direkt im **[GitHub-Pages-Player](https://ralle1976.github.io/timestamps/)**), optionale Capacitor-Mobile-Shell (`mobile-wrapper/`), 4 Standard-UI-Varianten plus Opt-in-Prototyp `brushed_graphite` × 5 Theme-Presets mit OS-folgendem `Hell/Dunkel`-Schalter (`DESIGN.md`) sowie 5 Branchen-Profilen.

---

## 5-Minuten-Self-Hosting

Die vollständige Schritt-für-Schritt-Anleitung für Docker-Server steht in [`SELF_HOSTING.md`](SELF_HOSTING.md):

```sh
git clone https://github.com/Ralle1976/timestamps.git timestamps
cd timestamps
chmod +x scripts/init-env.sh scripts/test-backup-restore.sh
./scripts/init-env.sh
docker compose -f docker-compose.selfhost.yml up -d --build
```

Für einen isolierten Demo-Betrieb mit Beispieldaten (`DEMO_MODE=true`) stehen [`docker-compose.demo.yml`](docker-compose.demo.yml) und `scripts/seed_demo.py --reset` bereit.

---

## Lokale Entwicklung & Tests

```sh
# Backend Contract-Check & Tests (aus backend/)
cd backend
cp .env.test.example .env
python -m tests.contract_check
pytest tests/unit/ tests/compatibility/ tests/security/ -o addopts= -p no:cacheprovider -q

# Zero-Leak-Prüfung (aus Repository-Root)
python scripts/check_zero_leak.py --mode tree --fail-on-findings

# Frontend Lint, Type-Check, Unit-Tests & Build (aus frontend/)
cd frontend
npm ci
npm run lint
npx tsc --noEmit
npm run test:run
npm run build
```

---

## Dokumentation & Handbuch

Das vollständige, bebilderte Benutzer-, Rollen-, Admin- und API-Handbuch liegt im **[GitHub Wiki](https://github.com/Ralle1976/timestamps/wiki)**.

| Thema | Dokument |
|---|---|
| Vollständiges Handbuch & Durchläufe | [GitHub Wiki](https://github.com/Ralle1976/timestamps/wiki) |
| Walkthrough-Videos (`01–19` App / `01–15` Player) | [GitHub Pages Video-Player](https://ralle1976.github.io/timestamps/) |
| Produkt-Roadmap (`v1.5.0` & Ausblick) | [`ROADMAP.md`](ROADMAP.md) |
| EU/DACH-Rechtsgrundlagen & offene Grenzen | [`docs/compliance/LEGAL_BASIS_AND_LIMITATIONS.md`](docs/compliance/LEGAL_BASIS_AND_LIMITATIONS.md) |
| Planer 2.0 Arbeitsplatz-Spezifikation | [`docs/features/planer-2-arbeitsplatz-spec.md`](docs/features/planer-2-arbeitsplatz-spec.md) |
| Digitale Prüfprotokolle & Checklisten | [`docs/features/PRUEFPROTOKOLLE_CHECKLISTEN_SPEC.md`](docs/features/PRUEFPROTOKOLLE_CHECKLISTEN_SPEC.md) |
| Bautagebuch & SOKA-BAU/Winterbau Spec | [`docs/features/BAUTAGEBUCH_UND_SOKABAU.md`](docs/features/BAUTAGEBUCH_UND_SOKABAU.md) |
| DSGVO / GDPR API-Endpunkte | [`docs/api/GDPR_ENDPOINTS.md`](docs/api/GDPR_ENDPOINTS.md) |
| Mobile-Wrapper (Capacitor iOS/Android) | [`mobile-wrapper/README.md`](mobile-wrapper/README.md) |
| DACH-Compliance-Benchmark & Urteile | [`docs/BENCHMARK_CREWMEISTER_DACH.md`](docs/BENCHMARK_CREWMEISTER_DACH.md) |
| Mobile-Architektur (Flutter/Capacitor vs. PWA) | [`docs/ARCHITECTURE_MOBILE_WRAPPER_FLUTTER_VS_PWA.md`](docs/ARCHITECTURE_MOBILE_WRAPPER_FLUTTER_VS_PWA.md) |
| Schulungskurs & bidirektionale REST-API | [`docs/SCHULUNGSKURS_CURRICULUM_UND_API.md`](docs/SCHULUNGSKURS_CURRICULUM_UND_API.md) |
| System-Checkliste & Abdeckungsmatrix | [`docs/SYSTEM_CHECKLIST_UND_ABDECKUNG.md`](docs/SYSTEM_CHECKLIST_UND_ABDECKUNG.md) |
| DACH-/EU-Future-Liste (Backlog) | [`docs/DACH_EU_FUTURE_LISTE.md`](docs/DACH_EU_FUTURE_LISTE.md) |
| 5-Minuten-Self-Hosting & Backup-Test | [`SELF_HOSTING.md`](SELF_HOSTING.md) |
| VPS-, Nginx-, Migrations- & Backup-Runbook | [`docs/DEPLOYMENT_RUNBOOK.md`](docs/DEPLOYMENT_RUNBOOK.md) |
| Aktive Rollen- & Berechtigungsmatrix | [`docs/ROLLEN_MATRIX.md`](docs/ROLLEN_MATRIX.md) |
| Enterprise-RBAC-Zielspezifikation | [`docs/RBAC_MATRIX.md`](docs/RBAC_MATRIX.md) |
| OpenAPI-Zielvertrag (Enterprise-API) | [`docs/OPENAPI_CONTRACT.md`](docs/OPENAPI_CONTRACT.md) |
| Datenmodell-Spezifikation | [`docs/DATA_MODEL.md`](docs/DATA_MODEL.md) |
| Design-Tokens & Theme-Vertrag | [`DESIGN.md`](DESIGN.md) |
| Änderungsprotokoll | [`CHANGELOG.md`](CHANGELOG.md) |
| Mitwirken (DCO & PR-Gates) | [`CONTRIBUTING.md`](CONTRIBUTING.md) |
| Sicherheitsrichtlinie | [`SECURITY.md`](SECURITY.md) |
