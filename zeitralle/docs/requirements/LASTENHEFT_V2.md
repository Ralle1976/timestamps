# TimeStamps v2 — Lastenheft (Meilenstein 1)

> Kompakte Anforderungsdefinition für die v2-Rollen- und Betriebstrennung.
> Basis: Auftrag MS 1 (Rollen-Trennung, Einzelmodus, 3-2-1-1-0 Offsite-Backup).

## 1. Ziele

- **Strikte Trennung Stempel vs. Verwaltung**: Verwaltungs-Rollen arbeiten im
  Cockpit (ohne Stempel-Zwang), Stempel-Zugang ist ein Flag, keine Rolle.
- **Einzelmodus**: Stempeln ohne Kolonnen-Zwang; Kolonnen-Auswahl nur bei
  echtem Bedarf (Kolonnenführer, Multikolonne).
- **Offsite-Backup-Fundament**: verschlüsselte, geprüfte Offsite-Kopie mit
  Audit-Chain-Verifikation (3-2-1-1-0).

## 2. Rollen-Modell

| Rolle | Typ | Stempel-Flag Default | Startroute |
|---|---|---|---|
| `admin` | Backoffice | false | `/cockpit` |
| `projektleiter` | Backoffice | false | `/cockpit` |
| `sachbearbeiter_lohn` | Backoffice | false | `/cockpit` |
| `pruefer_readonly` | Backoffice | false | `/cockpit` |
| `kolonnenführer` | Stempel | true | `/dashboard` |
| `mitarbeiter` | Stempel | true | `/dashboard` |

- Migration `f9a8b7c6d5e4` (Basis `e1f2a3b4c5d6`): ENUM/CHECK-Erweiterung,
  Spalte `mitarbeiter.erfasst_eigene_zeit` (default false, backfill nur
  Stempel-Rollen via `IS DISTINCT FROM true`).
- Das Flag ist administrativ setzbar: ein Backoffice-Konto mit
  `erfasst_eigene_zeit=true` erhält zusätzlich den Stempel-Zugang.

## 3. Stempel-Gate

- `POST /api/v1/zeiterfassung/clockin` verlangt `erfasst_eigene_zeit=true`
  (Dependency `require_stempel_berechtigung`), sonst **403
  `clockin_blocked_no_flag`**.
- `GET /auth/me`, Login- und Refresh-Response liefern `erfasst_eigene_zeit`
  und `kolonnen` (Haupt-Kolonne + ORG-014-Mitgliedschaften).

## 4. Frontend

- Startroute nach Login rollenbasiert (`startrouteFor`): Backoffice →
  `/cockpit`, Stempel-Rollen → `/dashboard` ("Meine Zeit").
- **CockpitPage** (`/cockpit`): aufgeräumte Verwaltungskacheln (Auswertung,
  Anträge, Kolonnen, Einstellungen, Hilfe) — ohne ClockIn-Button, ohne
  Kolonnen-Zwang. "Meine Zeit"-Link nur mit Flag, sonst gesperrt-Hinweis.
- Navigation: "Meine Zeit" und "Zeiterfassung" nur mit Stempel-Flag;
  Cockpit nur für Backoffice-Rollen.
- Dashboard ("Meine Zeit"): Kolonnen-Selector nur bei Kolonnenführer oder
  Multikolonne (`kolonnen.length > 1`); Einzelmodus ohne Zwangs-Auswahl.

## 5. Offsite-Backup (3-2-1-1-0)

Skripte unter `scripts/` (kein Secret im Repo, Encrypt-First-Gate):

- **`offsite_backup.sh`**: restic-Push des neuesten Dumps + passender
  chain_anchor in bis zu zwei verschlüsselte Repos — `sftp:` (append-only
  SERVER-SEITIG via rest-server `--append-only` auf <BACKUP-HOST>) und optional
  `s3:` (Hetzner, Object-Lock COMPLIANCE als Bucket-Voraussetzung). Tags
  `zeiterfassung-dump` + `chain-anchor`; `--dry-run`-Zweig; forget/prune nur
  mit `OFFSITE_FORGET=1` (14/8/12). Ohne `RESTIC_PASSWORD(_FILE|_COMMAND)`
  wird der Push abgelehnt.
- **`offsite_restore_test.sh`**: Restore in Disposable Postgres 16 (lokal,
  Port 5439), Schema-Sanity-Check, **Full-Chain-Verifikation pro Mandant**
  via `verify_audit_log_integrity` (Migration `b2c1d0e5f4a3`, LATERAL-Join),
  Chain-Anchor-Vergleich (TRUNCATED/TAMPERED), optionale Row-Counts.
- Unit-Tests (`test_offsite_backup_scripts.py`) prüfen Syntax, Targets,
  Encrypt-First-Gate, Secret-Freiheit und die Verifikationsaufrufe statisch.

## 6. Akzeptanz

- Backend: 823 Tests grün; contract_check 0 Probleme; Migration-Kette und
  Modell-Defaults geprüft.
- Frontend: Build/Lint/tsc grün; Visual-Proof Desktop (Admin-Cockpit) und
  Mobile (Mitarbeiter-Stempel) je Screenshot geprüft.
