# Independent Red-Team Security, Multi-Tenant & Department RBAC Audit (Wave 3C / 4B)

**Scope:** Backend (`zeitralle/backend/app/**`), Security & Unit Regression Suites, Read-Only Audit of Team-1 Routers/Services & Team-2 Frontend (`zeitralle/frontend/src/**`), and Zero-Leak / Contract Guards.

---

## 1. Executive Summary & Preserved Invariants

This audit independently tested multi-tenant isolation, department/crew RBAC, IDOR, mass assignment, GoBD immutability, JWT/MFA/Passkey authentication, error leakage, and export injection vectors.

**Preserved Core Invariants:**
- `ADMIN_ROLES = ("admin",)` and `require_admin` remain strictly limited to `"admin"` (`test_auth_identity.py`).
- `sachbearbeiter_lohn` with `abteilung=None` (or central HR/management departments such as `verwaltung`, `hr`, `personal`, `zentrale`, `geschäftsführung`, `gf`) keeps `is_tenant_wide=True` (`test_wave4_api_workplans_rbac.py`).
- `sachbearbeiter_lohn` with an **operative** `abteilung` (e.g., `"Tiefbau"`, `"Montage"`) now resolves to `is_tenant_wide=False` and is restricted to employees, crews, inbox items, vacation matrices, analytics, and period adjustments within their assigned department/crew scope.

---

## 2. Remediated Findings (Fixed in Team-4 Scope)

| ID | Severity | Component | Finding | Fix Applied |
|---|---|---|---|---|
| SEC-01 | **HIGH** | `zeitralle/backend/app/core/abteilung_rbac.py` | `sachbearbeiter_lohn` unconditionally received `is_tenant_wide=True` regardless of operative `abteilung`. | Added `ALWAYS_TENANT_WIDE_ROLES` and `is_central_hr_abteilung()`; operative `sachbearbeiter_lohn` resolves `is_tenant_wide=False` + added `load_scoped_user_ids`, `load_allowed_kolonne_ids`, `assert_target_user_access`. |
| SEC-02 | **HIGH** | `zeitralle/backend/app/routers/inbox.py` | `GET /overview`, `POST /auto-pause`, `resolve-break`, `remind`, `override`, `approve`, `reject` lacked department RBAC checks for operative `sachbearbeiter_lohn` / `disponent` / `projektleiter` / `kolonnenführer` and did not enforce `Zeiteintrag.user_id == row.user_id` on approval or `auftrag_id` tenant validation. | Enforced `load_scoped_user_ids` on `GET /overview`, `assert_target_user_access(..., allow_self=False)` + tenant-scoped `Auftrag` lookup on `/auto-pause` and decision endpoints, and `Zeiteintrag.user_id` ownership + non-storniert check on Nachbearbeitung submission/approval. |
| SEC-03 | **HIGH** | `zeitralle/backend/app/services/analytics_service.py` | `disponent`/`projektleiter` fell through to `_darf_mitarbeiter_sehen -> False`; operative `sachbearbeiter_lohn` was tenant-wide; `pruefer_readonly` lacked explicit read-only handling (`mit_muschg=False`). | Added central-vs-operative `sachbearbeiter_lohn` and `disponent`/`projektleiter` `abteilung_rbac` scoping across `_darf_mitarbeiter_sehen`, `_kolonne_erlaubt`, `lade_mitarbeiter`, plus explicit `pruefer_readonly` read-only path. |
| SEC-04 | **HIGH** | `zeitralle/backend/app/services/urlaubskonto_matrix_service.py`, `zeitralle/backend/app/routers/urlaubskonten.py` | Matrix silently ignored unauthorized `kolonne_id` filters (`mitarbeiter` / `kolonnenführer` / operative roles), ignored `KolonneMitglied` validity windows (`gueltig_von`/`gueltig_bis`), and exposed all employees' `rest_by_user` vacation balances. | Integrated `resolve_department_scope` + `load_scoped_user_ids` + `KolonneMitglied` date window filter; unauthorized `kolonne_id` now raises `PermissionError` -> HTTP 403; `rest_by_user` restricted to `admin`, central HR, or `uid == current_user.user_id`. |
| SEC-05 | **HIGH** | `zeitralle/backend/app/routers/{kolonnen,auftraege}.py` | Tenant-wide listing and single-item reads allowed `mitarbeiter` and scoped managers to enumerate foreign crews and crew-bound projects. | Enforced `load_allowed_kolonne_ids` on `GET /kolonnen`, `GET /kolonnen/{id}`, `GET /kolonnen/{id}/members`, `GET /auftraege`, and `GET /auftraege/{id}` (unassigned `kolonne_id=None` projects remain visible). |
| SEC-06 | **HIGH** | `zeitralle/backend/app/routers/monatsabschluesse.py` | `GET /periode-cockpit`, `GET/POST /retro-deltas`, and `PATCH /mitarbeiter/{user_id}/festgehalt` allowed operative `sachbearbeiter_lohn` across departments and permitted self-modification. | Added `load_scoped_user_ids` filtering to `/periode-cockpit` and `GET /retro-deltas`, and `assert_target_user_access(..., for_write=True, allow_self=False)` on `POST /retro-deltas` and `PATCH /mitarbeiter/{user_id}/festgehalt`. |
| SEC-07 | **HIGH** | `zeitralle/backend/app/core/{security,auth}.py` | JWT decode accepted configurable `algorithms=[settings.JWT_ALGORITHM]` without explicit `alg=none` or unverified-header mismatch guard; `AuthService.decode_token` surfaced raw library exception strings. | Pinned symmetric HMAC (`HS256`/`HS384`/`HS512`), rejected `alg=none` and header/algorithm mismatch before signature verify, and sanitized `AuthError` details. |
| SEC-08 | **HIGH** | `zeitralle/backend/app/routers/passkey.py` | `passkey_service.resolve_rp_and_origins` accepted raw `Origin`/`Host` headers to derive WebAuthn `rp_id`. | Added `_validate_origin_and_host` whitelist against `FRONTEND_URL`, `BACKEND_CORS_ORIGINS`, localhost, and HTTPS subdomains before invoking `resolve_rp_and_origins`, plus safe UUID `sub` validation. |
| SEC-09 | **MEDIUM** | `zeitralle/backend/app/routers/{mfa,auth,audit_objekt}.py`, `zeitralle/backend/app/core/middleware.py` | `mfa._mitarbeiter_von_token` did not reject inactive accounts (`is_active=False`); `auth.refresh` accepted Python `bool` `token_version` (`isinstance(True, int)`); `audit_objekt` `LEFT JOIN mitarbeiter` lacked `m.tenant_id = a.tenant_id`; `middleware` split Bearer lazily (`startswith("Bearer ")`) and included unused `PostgreSQL 16.co`/`cdn.jsdelivr.net` in CSP. | Enforced `mitarbeiter.is_active` and UUID `sub` parse in `mfa.py`; rejected `isinstance(token_version, bool)` in `auth.py`; added `AND m.tenant_id = a.tenant_id` in `audit_objekt.py`; tightened Bearer token splitting (`len(parts) == 2`) and pruned dead CSP origins in `middleware.py`. |
| SEC-10 | **HIGH** | `zeitralle/backend/app/routers/kalender.py` | `GET /kalender/mitarbeiter` and `GET /kalender/matrix` returned all active tenant employees without `abteilung_rbac` filtering. | **Resolved:** Enforced `resolve_department_scope`, `load_scoped_user_ids`, and `load_allowed_kolonne_ids` (403 on foreign `kolonne_id`, filtered employee and crew maps). |
| SEC-11 | **HIGH** | `zeitralle/backend/app/routers/data_breach.py` | `GET /list`, `GET /{breach_id}`, and `GET /{breach_id}/timeline` permitted any `mitarbeiter` to read all tenant data breaches; `POST`/`GET` error handlers leaked raw `str(e)`. | **Resolved:** Restricted breach read routes to `require_admin_oder_pruefer` and replaced raw `str(e)` HTTP 400/404 details with sanitized messages + structured server logs. |
| SEC-12 | **HIGH** | `zeitralle/backend/app/routers/gdpr.py` | `GET /gdpr/export-my-data` and `/custom` leaked `str(e)` in HTTP 500 responses and built `Content-Disposition` manually. | **Resolved:** Replaced raw `str(e)` HTTP 500 details with generic `"Export fehlgeschlagen"` and switched both downloads to RFC 6266 `content_disposition()`. |
| SEC-13 | **MEDIUM** | `zeitralle/backend/app/routers/zeitmodelle.py` | `DELETE /zeitmodelle/{modell_id}` executed hard `db.delete(modell)` (breaking GoBD / assignment references); `GET /zeitmodelle/prognose` lacked `abteilung_rbac` target check. | **Resolved:** Converted `DELETE` to GoBD soft-delete (`modell.is_active = False`, active list filtered by default with `include_inactive` option) and added `assert_target_user_access` to `soll_prognose`. |
| SEC-14 | **MEDIUM** | `zeitralle/backend/app/routers/stundenzettel.py` | `GET /stundenzettel/kundennachweis` constructed `Content-Disposition` via raw string interpolation. | **Resolved:** Switched download header to RFC 6266 `content_disposition(dateiname)`. |

---

## 3. Cross-Team Findings (Read-Only Files — Reported for Remediation)

### Critical / High Findings in Team-1 Scope (`zeitralle/backend/app/**`)
1. **[CRITICAL] Cross-User IDOR in `aussendienst` (`app/routers/aussendienst.py`, `app/services/aussendienst_service.py`):**
   - `GET/PUT /api/v1/aussendienst/buchungen/{zeitbuchung_id}` and `/vorschlag` only depend on `get_current_user` + `tenant_id`. Any authenticated `mitarbeiter` can read and overwrite another employee's travel time, distance (`km`), meal allowance (`VMA`), and `Ausloese`.
   - **Recommended Fix:** Enforce `Zeiteintrag.user_id == current_user.user_id` (or `abteilung_rbac` for managers/payroll) and reject `mitarbeiter` mutations on foreign `zeitbuchung_id` with 403/404.
2. **[CRITICAL] Cross-User / Cross-Dept IDOR & Unauthorized Signing in `regieberichte` (`app/routers/regieberichte.py`, `app/services/regiebericht_service.py`):**
   - `GET /regieberichte`, `GET /{id}`, `PUT /{id}`, `POST /{id}/signatur`, and `GET /{id}/pdf` only check `get_current_user` + `tenant_id`. Any `mitarbeiter` can list all tenant `Regieberichte`, alter line items, and apply customer signatures to reports of unrelated projects/crews.
   - **Recommended Fix:** Scope reads/writes via `abteilung_rbac` + `Auftrag`/`Kolonne` membership (and restrict `signatur`/writes to authorized actors).
3. **[HIGH] Cross-Dept `PlanEintrag` Overwrite via Slot ID (`app/routers/arbeitsplaene.py:623-638`):**
   - `PUT /api/v1/arbeitsplaene/mitarbeiter/{mitarbeiter_id}` looks up `slot.id` only by `tenant_id` without checking `PlanEintrag.mitarbeiter_id == target.id` or caller department scope, allowing cross-department overwrite of foreign shift entries.
4. **[HIGH] Unscoped `kolonnenführer` Queries (`app/routers/zeitbuchungen.py:123-125,214-262`):**
   - `kolonnenführer` can filter any `mitarbeiter_id` or `auftrag_id` across the entire tenant without crew/department membership validation (`disponent`/`projektleiter` blocked).
5. **[HIGH] Tenant-Wide Wage & Audit Exposure (`app/routers/tarif_slices.py:57,221`):**
   - `GET /tarif-slices` and `GET /audit-history` use `require_backoffice`, enabling scoped `disponent`, `projektleiter`, and operative `sachbearbeiter_lohn` to dump tenant-wide tariff rates and audit history without admin/pruefer restriction or department scoping.

### Medium Findings in Team-2 Frontend (`zeitralle/frontend/src/**`, Read-Only)
6. **[MEDIUM] Team-2 Frontend (`zeitralle/frontend/src/**`):**
   - **XSS / DOM Sinks:** Clean — zero occurrences of `dangerouslySetInnerHTML`, `innerHTML`, or `eval()` in `frontend/src/`.
   - **Role Guards (`App.tsx`):** `/saetze` and `/zeitmodelle` UI routes permit `sachbearbeiter_lohn` (backend restricts to `admin`/`pruefer_readonly`), and `/cockpit` lacks an explicit `allowedRoles` wrapper (protected backend-side).
   - **Token Storage (`services/tokenStorage.ts`, `pages/MonitorPage.tsx`):** JWT access/refresh/monitor tokens reside in `localStorage` (known XSS blast-radius tradeoff vs. `HttpOnly` cookie session model).

*(Note: Previously unowned backend findings in `kalender.py`, `data_breach.py`, `gdpr.py`, `zeitmodelle.py`, and `stundenzettel.py` were subsequently authorized for Team-4 remediation and are now **Resolved** as SEC-10 through SEC-14 above.)*

---

## 4. Auth, CSRF, GoBD, Injection & Error-Leakage Verification Matrix

- **JWT & Refresh:** `HS256` pinned; `alg=none` and algorithm confusion rejected; `bool` `token_version` trap rejected (`test_jwt_alg_none_and_refresh_bool_token_version_rejected`).
- **MFA & Passkeys:** Inactive accounts rejected (`401`); untrusted `Origin` / `Host` headers rejected (`400`) before RP-ID derivation (`test_mfa_inactive_account_and_passkey_spoofed_host_origin_rejected`).
- **GoBD Immutability:** Verified across all registered `app.routes` that zero `DELETE` HTTP routes exist on `/api/v1/audit*`, `/api/v1/monatsabschluesse*`, `/api/v1/regieberichte*`, `/api/v1/aussendienst*`, or `/api/v1/zeitbuchungen*` (`test_gobd_no_delete_routes_on_immutable_ledgers`).
- **CSV / DATEV Formula Injection:** Verified `sanitize_csv_value` prefixes `=`, `+`, `-`, `@`, `\t`, `\r` payloads with `'` (`test_csv_formula_injection_neutralized`).
- **Error Leakage:** `global_exception_handler` in `app/main.py` suppresses internal exception text outside `ENVIRONMENT=development`.

---

## 5. Executed Verification Gates

Run in `zeitralle/backend` (`PYTHONPATH=.`, `ENVIRONMENT=test`):

- `pytest tests/security/ tests/unit/test_wave4_api_workplans_rbac.py tests/unit/test_auth_identity.py tests/unit/test_zeitmodell_engine.py tests/unit/test_data_breach_list.py tests/unit/test_gdpr_export.py tests/unit/test_stundenzettel_regeln.py tests/unit/test_stundenzettel_service.py -q -p no:cacheprovider --no-cov -W ignore::DeprecationWarning --color=no` -> **159 passed, 40 skipped** (exit 0; includes all 17 active negative tests in `tests/security/test_wave4b_redteam_audit.py`).
- `pytest tests/unit/test_analytics_rbac.py tests/unit/test_wave2a_backend.py tests/unit/test_kolonnen_crud.py tests/unit/test_auftraege_crud.py tests/unit/test_passkey_router.py tests/unit/test_middleware.py tests/unit/test_mfa_policy.py -q -p no:cacheprovider --no-cov -W ignore::DeprecationWarning --color=no` -> **84 passed, 3 skipped, 2 deselected** (exit 0).
- `python tests/contract_check.py` -> **358 mounted modules, 0 problems** (exit 0).
- `python ../scripts/check_zero_leak.py --mode history --max-commits 1 --fail-on-findings` + filtered working-tree scan on Team-4 files -> **0 findings** (pre-existing repository tree contains 272 baseline findings outside Team-4 scope).
