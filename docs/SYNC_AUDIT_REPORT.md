# Public Sync Staging & Zero-Leak Audit Report (`staging/zeiterfassung-sync-prep`)

**Status:** Staging preparation only — nothing pushed to `origin/main`, no production deployment.

---

## 1. Layout Mapping (Private Monorepo → Public Flat Layout)

| Private Source Path | Public Target Path | Sync Policy |
|---|---|---|
| `<private-app>/backend/` | `backend/` | Synced + scrubbed (`--scrub-public`, excluding `__pycache__/`, `.pytest_cache/`, `var/`, `.env*`) |
| `<private-app>/frontend/` | `frontend/` | Synced + scrubbed (excluding `node_modules/`, `dist/`, `test-results/`, `playwright-report/`) |
| `<private-app>/scripts/` | `scripts/` | Synced + scrubbed, **preserving** public `scripts/check_zero_leak.py`, `scripts/sync_from_private.py`, `scripts/test_sync_from_private.py`; excludes `README_CRONJOB_SETUP.md` |
| `<private-app>/nginx/` | `nginx/` | Synced + scrubbed |
| `<private-app>/api-showcase/` | `api-showcase/` | Synced + scrubbed |
| `<private-app>/docker-compose*.yml`, `Caddyfile.selfhost`, `cli.py`, `SELF_HOSTING.md`, `.env.example` | Repository Root (`./`) | Synced + scrubbed |
| `.github/workflows/ai-pr-gate.yml` | `.github/workflows/ai-pr-gate.yml` | Synced with `--scrub-public` path rewrite (`<private-app>/backend` → `backend`, `<private-app>/frontend` → `frontend`, `<private-app>/scripts/check_zero_leak.py` → `scripts/check_zero_leak.py`) |
| `docs/` | `docs/` | Synced **without** internal QA runner dumps (`docs/qa/*` except `docs/qa/screenshots/`) and **without** internal audit/readiness/planning docs (`PUBLIC_REPO_READINESS.md`, `GAP_AUDIT.md`, `REDTEAM_SECURITY_AUDIT_WAVE3C.md`, `DESIGN_AUDIT_PROPOSALS.md`, `BLUEPRINT_EGM_VETO.md`, `HANDBUCH_KOMPLETT.md`, `SPEC_WALL.md`, etc.) |
| `security/` | `security/` | Synced + scrubbed |
| `README.md`, `CONTRIBUTING.md`, `SECURITY.md`, `LICENSE`, `CHANGELOG.md`, `.github/CODEOWNERS`, `.github/ISSUE_TEMPLATE/*`, `.github/PULL_REQUEST_TEMPLATE.md`, `.github/workflows/{zero-leak,unit-tests,security-tests,dependency-scan}.yml`, `backend/tests/unit/test_zero_leak_scanner.py` | Repository Root / `.github/` | **Preserved** on public repo |
| Root internal planning docs (`GOAL.md`, `STATUS.md`, `*_PLAN.md`, `*_SUMMARY.md`, `QUICK_START.md`) | *Not synced* | Excluded from public repository |

### Deterministische `--scrub-public`-Transformation (`scripts/sync_from_private.py`)

1. **Pfad-Umschreibung:** `<private-app>/{backend,frontend,scripts,nginx,api-showcase,docs,security}` und Root-Compose/Config-Dateien werden auf das flache Public-Layout umgeschrieben (inkl. `.github/workflows/ai-pr-gate.yml` und Migrations-Dateinamen wie `f9a8b7c6d5e4_*_v2_rollen_modell.py`).
2. **RFC1918-IP-Neutralisierung (`backend/app/core/limiter.py`):** Hartcodiertes `_TRUSTED_PROXY_NETS`-Tupel (3 private RFC1918-Netze) wird über `TRUSTED_PROXY_CIDRS`-Umgebungsvariable + Python-Stdlib `ip_obj.is_private or ip_obj.is_loopback` ersetzt (`0` IP-Literale, identisches Laufzeitverhalten).
3. **E-Mail- & Domain-Neutralisierung:** `<user>@<legacy-brand>.de` → `<user>@example.com`, `demo.<legacy-brand>.local` → `demo.timestamps.local`.
4. **Marken-Normalisierung:** Case-erhaltende Ersetzung auf `TimeStamps` / `TIMESTAMPS` / `timestamps` (mit optionaler Schutzliste für explizite Kompatibilitäts-Identifier in `scrub_public_content(..., preserve_identifiers=...)`).

---

## 2. Dependabot Security Alerts Audit (`Ralle1976/timestamps`)

Open alerts queried via GitHub API (**8 open alerts**):

| Alert # | Severity | Package | Manifest | Remediation (aligned with Private `feat/dependabot-zero-pyjwt`) |
|---|---|---|---|---|
| #12 | High | `ecdsa` | `backend/requirements.txt` | Remove `ecdsa` by migrating JWT signing/verification to `PyJWT[crypto]>=2.15.1` |
| #13 | Critical | `python-jose` | `backend/requirements.txt` | Replace `python-jose[cryptography]==3.5.0` with `PyJWT[crypto]>=2.15.1` + `app/core/auth.py` / `security.py` migration |
| #14 | Medium | `pydantic-settings` | `backend/requirements_updated.txt` | Bump `pydantic-settings` to `>=2.14.2` (also in `backend/requirements.txt`) |
| #15 | Critical | `python-jose` | `backend/requirements_updated.txt` | Replace `python-jose[cryptography]==3.5.0` with `PyJWT[crypto]>=2.15.1` |
| #18 | High | `minimatch` | `frontend/package-lock.json` | Add npm `overrides` (`minimatch@^9.0.0/^10.0.0/^11.0.0` -> `^11.0.8`) and regenerate lockfile |
| #19 | Medium | `minimatch` | `frontend/package-lock.json` | Covered by `minimatch` npm override `^11.0.8` |
| #21 | Medium | `minimatch` | `frontend/package-lock.json` | Covered by `minimatch` npm override `^11.0.8` |
| #22 | Medium | `glob` | `frontend/package-lock.json` | Add npm `overrides` (`glob` -> `^14.0.6`, `semver@^6/^7`) and regenerate lockfile |

---

## 3. Wiki Sync & Hygiene Audit (`timestamps.wiki` vs `Zeiterfassung.wiki`)

- Both wikis contain the exact same 11 documentation pages + `_Sidebar.md` + `images/`.
- `Zeiterfassung.wiki` (`52995b2`) is ahead of `timestamps.wiki` (`ebfffcf`) in 4 files: `Home.md`, `Ressourcenplaner-und-Kolonnen.md`, `Self-Hosting-und-Installation.md`, `Test-und-Qualitaetsstand.md`.
- **Exakte 13 `legacy_brand_leak`-Stellen in `Zeiterfassung.wiki` (vor Public-Wiki-Push zwingend bereinigen):**

| Wiki-Datei | Zeile | Treffer | Gefundene Stelle (Private-Referenz) & erforderliche Public-Bereinigung |
|---|---|---|---|
| `Home.md` | 66 | 2× | Link-Text & GitHub-Tree-URL auf `<private-app>/frontend/public/videos` → auf Public-Repo `Ralle1976/timestamps/tree/main/frontend/public/videos` umstellen |
| `Home.md` | 83 | 2× | Link-Text & GitHub-Tree-URL auf `<private-app>/docs/` in Tabelle (Video 13) → auf `Ralle1976/timestamps/tree/main/docs` umstellen |
| `Home.md` | 102 | 2× | Pfadangaben `<private-app>/docs/SYSTEM_CHECKLIST_UND_ABDECKUNG.md` & `<private-app>/docs/features/planer-2-arbeitsplatz-spec.md` → flache Pfade `docs/...` verwenden |
| `Self-Hosting-und-Installation.md` | 20 | 1× | `cd zeiterfassung/<private-app>` → `cd timestamps` |
| `Test-und-Qualitaetsstand.md` | 53 | 6× | 3 Link-Texte + 3 GitHub-Blob-URLs auf `Ralle1976/Zeiterfassung/blob/main/<private-app>/docs/{SYSTEM_CHECKLIST_UND_ABDECKUNG.md,features/planer-2-arbeitsplatz-spec.md,DACH_EU_FUTURE_LISTE.md}` → auf `Ralle1976/timestamps/blob/main/docs/...` umstellen |

---

## 4. Zero-Leak Scan & Staging Repositories Summary

### Staging Repositories (bereit, nichts auf `origin` gepusht)

| Zweck | Staging-Branch | Verifizierter Commit | Zero-Leak Tree-Scan |
|---|---|---|---|
| **Code, Docs, Workflows & Dependabot-Sync (`timestamps-sync-staging`)** | `staging/zeiterfassung-sync-prep` | siehe `git log -1` (Basis `3e74c5d`) | **0 finding(s)** (`exit 0`) |
| **Wiki-Sync (`timestamps-wiki-staging`)** | `staging/wiki-zero-leak` | `802d6e1` (Basis `ebfffcf`, 4 Seiten aus `52995b2` bereinigt) | **0 finding(s)** (`exit 0`) |

### Prüfergebnisse

- `python scripts/check_zero_leak.py --mode tree --fail-on-findings` auf `staging/zeiterfassung-sync-prep`: **0 findings** (`exit 0`).
- `python scripts/check_zero_leak.py --mode tree --fail-on-findings` auf `timestamps-wiki-staging` (`staging/wiki-zero-leak` @ `802d6e1`): **0 findings** (`exit 0`) — alle 13 Legacy-Referenzen in `Home.md`, `Self-Hosting-und-Installation.md` und `Test-und-Qualitaetsstand.md` auf `Ralle1976/timestamps` / `docs/...` / `cd timestamps` bereinigt; `Ressourcenplaner-und-Kolonnen.md` und `images/` vollständig synchron.
- `python scripts/sync_from_private.py --source <private-integrate> --scrub-public` + lokaler `--apply`-Testlauf in isolierter Staging-Kopie: **`0` Candidate-Preflight-Findings** und **`check_zero_leak.py --mode tree --fail-on-findings` = `0 findings` (`exit 0`)**.
- `pytest scripts/test_sync_from_private.py`: alle Unit- & `--apply`-Tests grün (`2 passed`).
- `python scripts/check_zero_leak.py --mode all --max-commits 15` (Althistorie des Public-Repos): **39 Althistorie-Treffer** in früheren Commits (`0beacfcee8a2`, `ab3dc6156bb7`, `3562bf23f637`), auf `HEAD` bereits bereinigt.
