# TimeStamps — Anwendungs-Dokumentation

Übersicht über die im Verzeichnis `zeitralle/` enthaltene Codebasis (Backend, Frontend, Compose-Stacks, Nginx-Vorlagen und Betriebs-Skripte). Eine vollständige Projektbeschreibung inklusive Projektgeschichte, Test-/Reifegrad-Hinweis und Quickstart findet sich im Haupt-[`README.md`](../README.md).

## Kernfunktionen

- **Zeiterfassung:** Kommen/Gehen/Pausen, serverseitiger Timestamp, dauer-basierte Rundung (pro Mandant konfigurierbar), History mit Filter + Korrektur (Storno statt Löschung, GoBD).
- **Ist-Abgleich:** Tages-Aggregat (`arbeitstag`) aus Stempel-Paarung (Nachtschichten, Mehrfach-Paare, Anomalien), Soll aus Arbeitszeitkalender (16 Bundesländer), Monats-Saldo.
- **Anträge:** Urlaub mit Genehmigung; Krankmeldung als Anzeige (§5 EFZG, Status `angezeigt`).
- **Kolonnen & Aufträge:** Teams mit Mitgliedschaften, Auftrag↔Kolonne-Zuordnung, Bauakte, Regieberichte, GAEB-Import, Kolonnenführer-Rolle.
- **Exporte (Betriebsprüfung & Lohn):** SV-Prüfung (DRV), Lohnsteuer (Finanzamt), FKS/Zoll mit SHA-256-Prüfsumme sowie CSV-, PDF- und DATEV-Lohnartenexport.
- **Compliance:** ArbZG §3/§4/§5 im Schreibpfad, JArbSchG, MiLoG, Audit-Hash-Chain, DSGVO-Art.-15-Export, Vier-Augen-Freigabe.
- **PWA & Kiosk-Terminal:** Installierbare Offline-PWA mit IndexedDB-Outbox sowie stationäres Kiosk-Terminal (`/kiosk`) mit PIN/QR-Badge.
- **Branchen-Presets & Projekt-Stundenzettel:** Fünf Branchen-Profile (`bau_handwerk`, `buero_agentur`, `einzelbetrieb`, `industrie_schicht`, `gastro_pflege`) und Wochenmatrix Auftrag × Mo–So inkl. Kundennachweis-PDF.

## Architektur

| Schicht | Technologie |
|---|---|
| Frontend | React 18 + Vite + TypeScript + Tailwind + Zustand |
| Backend | FastAPI (Python 3.12), SQLAlchemy 2.0 async + asyncpg, Alembic |
| Datenbank & Cache | PostgreSQL 16, Redis 7 |
| Auth | Eigenes `/auth`-System (bcrypt, JWT HS256, Refresh-Rotation, `token_version`, WebAuthn, TOTP) |
| Hosting | Docker Compose (`docker-compose.selfhost.yml` / `docker-compose.server.yml`) + Reverse Proxy (TLS) |

## Isolierte Live-Demo (`DEMO_MODE=true`)

- Template: [`docker-compose.demo.yml`](docker-compose.demo.yml) (separater Port `5175`/`8002`, eigene Demo-DB)
- Seed/Reset: `python scripts/seed_demo.py --reset` (fiktive „Mustermann Bau GmbH“)

## Entwicklung & Tests

```sh
# Backend Contract-Check & Unit-Tests (aus zeitralle/backend)
python -m tests.contract_check
pytest tests/unit/ tests/compatibility/ -o addopts= -p no:cacheprovider

# Frontend (aus zeitralle/frontend)
npm ci && npm run lint && npx tsc --noEmit && npm run test:run && npm run build
```

Weiterführende Dokumente:
- [`SELF_HOSTING.md`](SELF_HOSTING.md) — 5-Minuten-Self-Hosting
- [`../docs/HANDBUCH_KOMPLETT.md`](../docs/HANDBUCH_KOMPLETT.md) — Benutzer-, Admin- & API-Handbuch
- [`../docs/ROLLEN_MATRIX.md`](../docs/ROLLEN_MATRIX.md) & [`../docs/RBAC_MATRIX.md`](../docs/RBAC_MATRIX.md) — Rollen & Berechtigungen
