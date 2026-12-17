# Public Sync Staging & Zero-Leak Audit Report (`staging/zeiterfassung-sync-prep`)

**Status:** Staging preparation only — nothing pushed to `origin/main`, no production deployment.

---

## 1. Layout Mapping (Private Monorepo → Public Flat Layout)

| Private Source Path | Public Target Path | Sync Policy |
|---|---|---|
| `<private-app>/backend/` | `backend/` | Synced (excluding `__pycache__/`, `.pytest_cache/`, `var/`, `.env*`) |
| `<private-app>/frontend/` | `frontend/` | Synced (excluding `node_modules/`, `dist/`, `test-results/`, `playwright-report/`) |
| `<private-app>/scripts/` | `scripts/` | Synced, **preserving** public `scripts/check_zero_leak.py` (includes legacy brand rule) |
| `<private-app>/nginx/` | `nginx/` | Synced |
| `<private-app>/api-showcase/` | `api-showcase/` | Synced |
| `<private-app>/docker-compose*.yml`, `Caddyfile.selfhost`, `cli.py`, `SELF_HOSTING.md`, `.env.example` | Repository Root (`./`) | Synced |
| `docs/` | `docs/` | Synced **without** internal QA runner dumps (`docs/qa/landing-auth/`, `docs/qa/server-live-clock/`, `docs/qa/KAEUFER_VETO_*.md`, `docs/qa/MS6_HANDOVER.md`, `docs/qa/UX_BENCHMARK_*`) |
| `security/` | `security/` | Synced |
| `README.md`, `CONTRIBUTING.md`, `SECURITY.md`, `LICENSE`, `CHANGELOG.md`, `.github/CODEOWNERS`, `.github/ISSUE_TEMPLATE/*`, `.github/PULL_REQUEST_TEMPLATE.md` | Repository Root / `.github/` | **Preserved** on public repo (manual/explicit review only) |
| `.github/workflows/zero-leak.yml`, `unit-tests.yml`, `security-tests.yml`, `dependency-scan.yml` | `.github/workflows/` | **Preserved** with flat `backend/` & `frontend/` paths; `ai-pr-gate.yml` must rewrite `<private-app>/*` paths before porting |
| Root internal planning docs (`GOAL.md`, `STATUS.md`, `*_PLAN.md`, `*_SUMMARY.md`, `QUICK_START.md`) | *Not synced* | Excluded from public repository |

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

## 3. Wiki Sync Audit (`timestamps.wiki` vs `Zeiterfassung.wiki`)

- Both wikis contain the exact same 11 documentation pages + `_Sidebar.md` + `images/`.
- `Zeiterfassung.wiki` (`52995b2`) is ahead of `timestamps.wiki` (`ebfffcf`) in 4 files: `Home.md`, `Ressourcenplaner-und-Kolonnen.md`, `Self-Hosting-und-Installation.md`, `Test-und-Qualitaetsstand.md`.
- **Zero-Leak Blocker on Blind Wiki Mirror:** Running `scripts/check_zero_leak.py` against `Zeiterfassung.wiki` reports **13 `legacy_brand_leak` hits** (`Home.md` lines 66/83/102, `Self-Hosting-und-Installation.md` line 20, `Test-und-Qualitaetsstand.md` line 53). Those occurrences must be scrubbed to `timestamps` / `TimeStamps` before pushing to `timestamps.wiki`.

---

## 4. Zero-Leak Scan Result on Public Staging Tree

- `python scripts/check_zero_leak.py --mode tree --fail-on-findings` on `staging/zeiterfassung-sync-prep`: **0 findings** (clean).
- `python scripts/check_zero_leak.py --mode all --max-commits 15` across all 15 commits in `timestamps`: **39 historical findings** exclusively in older commits (`0beacfcee8a2`, `ab3dc6156bb7`, `3562bf23f637`: 4× historical domain reference in `index.html`, 35× legacy brand string already removed in `HEAD`). CI (`zero-leak.yml`) runs `--mode tree --fail-on-findings` and passes on `HEAD`.
