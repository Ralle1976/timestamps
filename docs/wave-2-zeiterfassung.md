# Wave 2 — Zeiterfassung: PR-Readiness & Handover

Stand: 2026-12-09 · Branch: `fleet/job-mxfx3wr6-74d89c` · Ziel: `main`

## 1. Wave-2-Etappen & Branch-Kette

| Etappe | Branch | Inhalt |
|---|---|---|
| Plan & Implement | `fleet/job-mxfnvwmh-55470f` | MS11-Kette aufgebaut, Demo-Seed v3 |
| Verify & Visual-Proof | `fleet/job-mxfruh7h-d4b72f` | MS15 Feature + Fixes, 71 Visual-Proofs |
| **Konsolidierung (dieser Lauf)** | `fleet/job-mxfx3wr6-74d89c` | Verifikation, STATUS.md-Sync, Handover |

Alle früheren Etappen sind vollständig in `fleet/job-mxfx3wr6-74d89c`
enthalten (Ancestor-Check bestätigt) — kein Parallel-Stand, keine
Duplikat-Implementierung.

## 2. Was Wave 2 produktiv bringt (Endnutzer-Funktionen)

- **MS 11** (`bf0f7b7`): Strenge Admin-Trennung (Verwaltungsrollen können nie
  stempeln — DB-CHECK + serverseitiges Gate + Frontend-Route-Sperren),
  Live-KPI-Cockpit `GET /cockpit/kpi`, 6-Gruppen-Sidebar, IST-Kalender mit
  Tag-Ansicht + Team-Start, Demo-Seed v3 (Qualifikationen, Vier-Augen,
  Audit-Chain).
- **MS 12** (`d3b6e60`): Abwesenheitskatalog, Urlaubskonten, 3-stufiger
  Monatsabschluss mit Export-Sperre, Feiertagskalender (16 Bundesländer +
  AT/CH).
- **MS 13** (`05f3a3b`): Branchen-Presets, Stundenzettel (Wochenbogen mit
  Freigabe-Workflow), Kiosk-Terminal (PIN/Badge), Hinweise (Mahnwesen),
  Zertifikate, Pausenautomatik.
- **MS 15** (`3e034b8`): Arbeitsunfall-Dokumentation nach SGB VII §193 —
  Rechtspflicht-Modul (immer aktiv): fortlaufende Nummer `AU-YYYY-NNN`,
  serverseitige Meldepflicht/Frist, BG-Meldung, deterministisches Melde-PDF
  als GoBD-Beleg (bytea + SHA-256), Storno statt Löschung.
- **Fixes**: Duplikat-Nummern-Schutz (Unique-Index + SAVEPOINT-Retry,
  `b6cf3cc`), Module-Flags fail-open (`5f7dfef`), rollenkorrekte
  Visual-Proof-Fixtures (`fa6991e`).

## 3. Verifikation (ehrlich, lokal ohne Docker)

| Gate | Ergebnis |
|---|---|
| Backend `pytest` (Unit, ohne Integration) | **1759 passed / 69 skipped / 0 failed** |
| Frontend `npm run build` | OK, `check-css: OK` (PWA generiert) |
| Frontend `npm run lint` | clean (`--max-warnings 0`) |
| Frontend `npx tsc --noEmit` | clean |
| Frontend Unit-Tests (`test:run`) | **171/171 passed** |
| Zero-Leak-Scan über gesamten Wave-Diff | clean (7 Kategorien: Secrets, Token-Patterns, absolute Pfade, private IPs, AI-Artefakte, Commit-Msgs, E-Mail/PII) |
| Migrationskette | linear, Single Head `n1a2b3c4d5e6` (Wächter-Test grün) |
| Router-Registrierung | MS15-Router gemountet, Writes `require_admin`, durchgängiges Tenant-Scoping |
| E2E-/Integration-Tests (Postgres), Playwright-Suite gegen Live | **nicht gelaufen** — braucht Docker/Postgres bzw. Live-System (siehe §5) |

Die 69 Backend-Skips sind vorhandene, ehrlich begründete Skips (Integration
ohne Postgres-Instanz, Async-Mock-Refactoring offen) — keine neuen
Ausfälle.

## 4. Merge-Pfad nach `main`

- `main..HEAD` = 6 Commits, `HEAD..main` = 0 → **sauberes Fast-Forward**
  möglich, kein Merge-Commit nötig.
- **Merge deployed NICHT automatisch**: `deploy.yml` ist
  `workflow_dispatch`-only. Nach dem Merge bleibt Produktion unverändert,
  bis bewusst deployed wird (über Control Tower / `release.sh` nach
  `zeitralle/docs/deployment/RELEASE.md`).
- Dependabot-PR #17 (cross-spawn 7.0.6→7.1.2) ist **redundant**: derselbe
  Bump ist als `bb86f2f` im Branch enthalten. Nach Merge schließen.
- **Release-Regeln beachten**: Production-Deploy braucht echten
  `commit_sha` (kein Branch-Name), vorher `sync_project` + `build_project`
  im Control Tower, Generalprobe auf DB-Kopie (`release.sh`-Phasen),
  Smoke-Läufe ≥ 60 s auseinander (Login-Rate-Limit), Alembic-Head
  `n1a2b3c4d5e6` in der Generalprobe prüfen.

## 5. Konkrete Restlücken → Wave 3

1. **Prod-Rehearsal & Live-Deploy** (Pflicht-Meilenstein, `waiting_go`):
   Generalprobe auf DB-Kopie inkl. der drei neuen Migrationen
   (l→m→n-Kette), dann Deploy nach Freigabe. Der Rehearsal-Smoke muss die
   neuen Routen (cockpit, arbeitsunfaelle, stundenzettel, kiosk, monatsabschluss)
   abdecken; neue ehrliche 501-Stellen in `e2e_routes.py` eintragen.
2. **Integration-Tests mit Postgres nachziehen**: die 69 Skips (u. a.
   `tests/integration/`, Security-Timestamp-Tests) brauchen eine echte
   Postgres-Instanz (`scripts/bootstrap_test_db.py`). Auf einer Maschine
   mit Docker ausführen — auf dem Konsolidierungs-Node nicht verfügbar.
3. **MS15-Nummernkreis Randfall**: `_naechste_nummer` zählt `year(created_at)`
   (UTC-Spalte) gegen das UTC-Jahr — am Jahreswechsel (Silvester UTC vs.
   1. Januar Berlin) kann die Nummern-Epoche bis zu 1 h „spät“ umspringen.
   Rein kosmetisch (Eindeutigkeit bleibt durch den Unique-Index garantiert);
   ggf. auf Europe/Berlin-Jahr umstellen.
4. **Playwright-Suite + Visual-Proofs gegen Live** nach dem Deploy
   (Release-Gate laut Projekt-Skill; 71 Proofs sind lokal, der letzte
   Live-Abgleich steht nach dem Deploy aus).
5. **Dependabot-Bestand prüfen**: nach Merge von PR #17-Äquivalent (bereits
   im Branch) offene Dependabot-PRs sichten und einordnen.
6. **Demo-Modus-Sichtprüfung**: Demo-Seed v3 ist implementiert; die
   Demo-Instanz einmal komplett mit Seed durchlaufen lassen (Kiosk ohne
   Login, Cockpit-Zahlen, Unfall-Doku) bevor die Demo verlinkt wird.

## 6. Artefakte

- Visual-Proofs: `zeitralle/frontend/visual-proof/*.png` (71 Dateien,
  MS11/MS13/MS15 inkl. Mobile-Varianten).
- Skill-Konventionen eingehalten: deterministisches PDF nach
  `regiebericht_pdf.py`-Muster, Migrationen als additive
  `IF NOT EXISTS`-DDL aus dem ORM, Hilfe-Guides für alle Nav-Module
  (Kern + MS13-Split-Dateien `helpContentMs13A/B/C.ts` + MS15), ehrliche
  Fehlermeldungen via `getErrorMessage`.
