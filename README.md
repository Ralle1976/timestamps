# TimeStamps

**Self-hosted, mandantenfähige Zeiterfassungs-, Auftrags- und Einsatzplanungs-Software** mit GoBD-konformer Protokollierung (unveränderliche Hash-Chain & Storno-Prinzip), serverseitigem ArbZG-/JArbSchG-/MiLoG-Schutz, DATEV-/Betriebsprüfungs-Exporten, Urlaubs- & Feiertagsrechner, Schichtplanung, Kiosk-Terminal, GPS-Geofencing, Bauakte und Offline-PWA.

---

## Architektur & Entwicklungsstand

- **Vollständig Self-Hosted:** 100 % **PostgreSQL 16** (`SQLAlchemy asyncpg` + `Alembic`), **Redis 7** (Rate-Limiting), **FastAPI (Python 3.12)** und **React 18 + TypeScript + Vite + Tailwind CSS**. Eigenes JWT-Auth-System (`bcrypt`, HS256, Refresh-Rotation, WebAuthn Passkeys, TOTP) ohne Cloud-BaaS-Abhängigkeiten.
- **Clean-Room-Veröffentlichung:** Das öffentliche Repository `Ralle1976/timestamps` wurde als sauberer Clean-Room-Stand aufgebaut.

## Ehrlicher Test- & Reifegrad-Hinweis

> **Wichtig vor dem produktiven Einsatz:**
> TimeStamps wurde bisher **überwiegend codeseitig und automatisiert** in Entwicklungs- und isolierten Demo-Umgebungen geprüft (Unit-, Security- und Compatibility-Tests, statische Router/Service/Repo-Contract-Checks, Alembic-Datenbankmigrationsproben, Headless-Playwright-Tests sowie Demo-Smoke-Tests).
>
> Es hat **noch kein Langzeit-Praxiseinsatz in einem realen Produktivbetrieb** mit laufenden monatlichen Lohn- und Stempelabrechnungen stattgefunden. Vor einem produktiven Rollout empfehlen wir ausdrücklich einen begleiteten Pilot- bzw. Parallelbetrieb sowie eine eigene rechtliche, datenschutzrechtliche und steuerliche (GoBD/ArbZG) Abnahme.

---

## Kernfunktionen (Stand `v1.0.0`)

- **Zeiterfassung & Kiosk-Terminal:** Kommen/Gehen/Pausen mit serverseitigem Zeitstempel, konfigurierbarer Rundung, GoBD-Storno statt Löschung, Nachkorrektur-Workflow sowie stationärem Wandterminal (`/kiosk`) mit PIN oder QR-Badge.
- **Baustellen-Offline-PWA:** Lokale IndexedDB-Outbox puffert Stempelungen, Notizen, Stornos und Auftragsbuchungen bei Funklöchern und synchronisiert streng chronologisch (FIFO).
- **Aufträge, GPS-Geofencing, Kolonnen & Bauakte:** Multi-Pin-OSM-Standorte mit Grün/Gelb/Rot-Toleranzschwellen, Route-Timeline-Viewer, Auftrags- und Leistungsbuchung, GAEB-LV-Import, Regieberichte sowie Bauakte mit Mehrfach-Upload, Ordnerstruktur, GoBD-Storno-Transparenz und Audit-Verlauf.
- **Schichtplanung, Urlaubs- & Feiertagsrechner:** Einsatz- und Kapazitätsplaner (`/planer`), Schichtzyklen (`/schichtplan`), Regel-Simulator, Urlaubskonten, Krankmeldung als Anzeige (§5 EFZG) sowie Feiertagskalender für alle 16 deutschen Bundesländer.
- **Compliance & Exporte:** ArbZG §§ 3/4/5/6/9-11, JArbSchG, MiLoG-Mindestlohnprüfung, 3-stufiger Monatsabschluss mit Retro-Deltas, unveränderlicher Audit-Log mit SHA-256-Hash-Chain, DSGVO-Art.-15-Export, DATEV-Lohnartenexport sowie CSV-/PDF-Betriebsprüfungsexporte (DRV, Finanzamt, FKS/Zoll).
- **Sicherheit & Rollenmodell (RBAC):** 7 Rollen (`mitarbeiter`, `kolonnenführer`, `disponent`, `projektleiter`, `sachbearbeiter_lohn`, `pruefer_readonly`, `admin`) mit strikter Admin-/Prüfer-Trennung, Abteilungs-/Team-RBAC, WebAuthn-Passkeys, optionaler TOTP-2FA-Pflicht, Vier-Augen-Prinzip und Redis-Rate-Limiting.
- **Design & Branchen-Presets:** Konfigurierbare Theme-Presets im Light- & Dark-Mode plus Branchen-Profile (`bau_handwerk`, `buero_agentur`, `einzelbetrieb`, `industrie_schicht`, `gastro_pflege`).

---

## 5-Minuten-Self-Hosting

Eine vollständige Schritt-für-Schritt-Anleitung für Docker-Server liegt in [`zeitralle/SELF_HOSTING.md`](zeitralle/SELF_HOSTING.md):

```sh
git clone https://github.com/Ralle1976/timestamps.git timestamps
cd timestamps/zeitralle
chmod +x scripts/init-env.sh scripts/test-backup-restore.sh
./scripts/init-env.sh
docker compose -f docker-compose.selfhost.yml up -d --build
```

Für einen isolierten Demo-Betrieb mit Beispieldaten (`DEMO_MODE=true`) steht [`zeitralle/docker-compose.demo.yml`](zeitralle/docker-compose.demo.yml) inklusive `zeitralle/scripts/seed_demo.py --reset` bereit.

---

## Lokale Entwicklung & Tests

```sh
# Backend Contract-Check & Unit-Tests (aus zeitralle/backend)
cp .env.test.example .env
python -m tests.contract_check
pytest tests/unit/ tests/compatibility/ -o addopts= -p no:cacheprovider

# Zero-Leak-Prüfung (aus Repository-Root)
python zeitralle/scripts/check_zero_leak.py --mode all --fail-on-findings

# Frontend Lint, Type-Check, Unit-Tests & Build (aus zeitralle/frontend)
npm ci
npm run lint
npx tsc --noEmit
npm run test:run
npm run build
```

---

## Dokumentation

| Thema | Dokument |
|---|---|
| Schnellstart (lokal & Docker) | [`QUICK_START.md`](QUICK_START.md) |
| Deployment-Leitfaden | [`DEPLOYMENT.md`](DEPLOYMENT.md) |
| 5-Minuten-Self-Hosting & Backup-Test | [`zeitralle/SELF_HOSTING.md`](zeitralle/SELF_HOSTING.md) |
| Vollständiges Benutzer-, Admin- & API-Handbuch | [`docs/HANDBUCH_KOMPLETT.md`](docs/HANDBUCH_KOMPLETT.md) |
| OpenAPI-Vertrag | [`docs/OPENAPI_CONTRACT.md`](docs/OPENAPI_CONTRACT.md) |
| RBAC-Matrix & Freigabeketten | [`docs/RBAC_MATRIX.md`](docs/RBAC_MATRIX.md) |
| Rollen- & Berechtigungsmatrix | [`docs/ROLLEN_MATRIX.md`](docs/ROLLEN_MATRIX.md) |
