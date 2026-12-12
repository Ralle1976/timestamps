# TimeStamps

**Self-hosted, mandantenfähige Zeiterfassungs-, Auftrags- und Einsatzplanungs-Software** mit GoBD-konformer Protokollierung (unveränderliche Hash-Chain & Storno-Prinzip), serverseitigem ArbZG-/JArbSchG-/MiLoG-Schutz, DATEV-/Betriebsprüfungs-Exporten, Urlaubs- & Feiertagsrechner, Schichtplanung, Kiosk-Terminal und Offline-PWA.

---

## Projektgeschichte & Entwicklungsstand

- **Entwicklungszeitraum:** TimeStamps wird seit **November 2025** aktiv entwickelt (erster Commit am **17.11.2025**, **320 Commits** im ursprünglichen Entwicklungs-Repository bis zur Open-Source-Veröffentlichung im Dezember 2026 — über 12 Monate kontinuierliche Weiterentwicklung).
- **Clean-Room-Veröffentlichung:** Das öffentliche Repository `Ralle1976/timestamps` wurde aus Sicherheits- und Hygienegründen (Zero-Leak) als sauberer Clean-Room-Export mit frischer Git-Historie neu angelegt, sodass keine historischen Umgebungs-, Infrastruktur- oder Konfigurationsreste enthalten sind.

## Ehrlicher Test- & Reifegrad-Hinweis

> **Wichtig vor dem produktiven Einsatz:**
> TimeStamps wurde bisher **ausschließlich codeseitig und automatisiert** in Entwicklungs- und isolierten Demo-Umgebungen geprüft (Unit-, Security- und Compatibility-Tests, statische Router/Service/Repo-Contract-Checks, Alembic-Datenbankmigrationsproben, Headless-Playwright-Tests sowie Demo-Smoke-Tests).
>
> Es hat **noch kein Langzeit-Praxiseinsatz in einem realen Produktivbetrieb** mit laufenden monatlichen Lohn- und Stempelabrechnungen stattgefunden. Vor einem produktiven Rollout empfehlen wir ausdrücklich einen begleiteten Pilot- bzw. Parallelbetrieb sowie eine eigene rechtliche, datenschutzrechtliche und steuerliche (GoBD/ArbZG) Abnahme.

---

## Kernfunktionen (Stand Wave 3C / §12.4)

- **Zeiterfassung & Kiosk-Terminal:** Kommen/Gehen/Pausen mit serverseitigem Zeitstempel, konfigurierbarer Rundung, GoBD-Storno statt Löschung, Nachkorrektur-Workflow sowie stationärem Wandterminal (`/kiosk`) mit 4-stelliger PIN oder QR-Badge.
- **Baustellen-Offline-PWA:** Lokale IndexedDB-Outbox (`zeitralle-offline`) puffert Stempelungen, Notizen, Stornos und Auftragsbuchungen bei Funklöchern und synchronisiert streng chronologisch (FIFO).
- **Aufträge, Kolonnen & Bauakte:** Auftrags- und Leistungsbuchung, GAEB-LV-Import, Regieberichte, Bauakte, Kolonnenzuordnung und auftragsbezogene Nachkalkulation.
- **Schichtplanung, Urlaubs- & Feiertagsrechner:** Einsatz- und Kapazitätsplaner (`/planer`), Schichtzyklen (`/schichtplan`), Regel-Simulator, Urlaubskonten, Krankmeldung als Anzeige (§5 EFZG) sowie Feiertagskalender für alle 16 deutschen Bundesländer.
- **Compliance & Exporte:** ArbZG §§ 3/4/5/6/9-11, JArbSchG, MiLoG-Mindestlohnprüfung, 3-stufiger Monatsabschluss mit Retro-Deltas, unveränderlicher Audit-Log mit SHA-256-Hash-Chain, DSGVO-Art.-15-Export, DATEV-Lohnartenexport sowie CSV-/PDF-Betriebsprüfungsexporte (DRV, Finanzamt, FKS/Zoll).
- **Sicherheit & Rollenmodell (RBAC):** 7 Rollen (`mitarbeiter`, `kolonnenführer`, `disponent`, `projektleiter`, `sachbearbeiter_lohn`, `pruefer_readonly`, `admin`) mit strikter Admin-/Prüfer-Trennung, Abteilungs-/Team-RBAC, WebAuthn-Passkeys, optionaler TOTP-2FA-Pflicht, Vier-Augen-Prinzip bei sensiblen Änderungen und Redis-gestütztem Rate-Limiting.
- **Branchen-Presets:** Vorkonfigurierte Profile (`bau_handwerk`, `buero_agentur`, `einzelbetrieb`, `industrie_schicht`, `gastro_pflege`) zur Steuerung sichtbarer Module.

---

## Architektur

| Schicht | Technologie |
|---|---|
| **Frontend** | React 18, TypeScript, Vite, Tailwind CSS, Zustand, PWA |
| **Backend** | FastAPI (Python 3.12), SQLAlchemy 2.0 async (`asyncpg`), Alembic |
| **Datenbank & Cache** | PostgreSQL 16, Redis 7 (Rate-Limiting) |
| **Auth** | Eigenes `/auth`-System (bcrypt, JWT HS256, Refresh-Rotation, `token_version`, WebAuthn Passkeys, TOTP) |
| **Deployment** | Docker Compose (`docker-compose.selfhost.yml`) + Caddy/Nginx Reverse Proxy (HTTPS) |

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
| Vollständiges Benutzer-, Admin- & API-Handbuch | [`docs/HANDBUCH_KOMPLETT.md`](docs/HANDBUCH_KOMPLETT.md) |
| 5-Minuten-Self-Hosting & Backup-Test | [`zeitralle/SELF_HOSTING.md`](zeitralle/SELF_HOSTING.md) |
| OpenAPI-Vertrag (Enterprise-API) | [`docs/OPENAPI_CONTRACT.md`](docs/OPENAPI_CONTRACT.md) |
| RBAC-Matrix & Freigabeketten | [`docs/RBAC_MATRIX.md`](docs/RBAC_MATRIX.md) |
| Rollen- & Berechtigungsmatrix | [`docs/ROLLEN_MATRIX.md`](docs/ROLLEN_MATRIX.md) |
| Sicherheitsrichtlinie & Meldeweg | [`SECURITY.md`](SECURITY.md) |
| Mitwirken & Pull Requests (DCO) | [`CONTRIBUTING.md`](CONTRIBUTING.md) |

---

## Lizenz

Veröffentlicht unter der **Elastic License 2.0 (ELv2)** — siehe [`LICENSE`](LICENSE). Kostenfrei für den internen Eigenbetrieb und selbstgehostete Nutzung; ein Weiterverkauf als gehosteter SaaS-Dienst für Dritte bedarf einer gesonderten Lizenzvereinbarung.
