#!/usr/bin/env python3
"""End-to-end smoke test for a DEPLOYED TimeStamps backend.

Runs inside the backend container (it has the DB url, psql and network access
to its own API on localhost):

    docker cp e2e_smoke.py zeiterfassung-backend:/tmp/e2e_smoke.py
    docker exec zeiterfassung-backend python /tmp/e2e_smoke.py

Credentials come from /app/data/initial-admin.txt (line 1 email, line 2
password) unless E2E_EMAIL / E2E_PASSWORD are set. The test books one short
shift (kommen / pause_start / pause_ende / gehen) and stornos all four
entries again, so nothing stays open for the account (the rows remain,
GoBD: no delete).
Exit code 0 only if every check passes.

e2e_routes.py, openapi_sweep.py and e2e_settings.py have to sit next to this
file (all four are copied to /tmp).
"""
import datetime as dt
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from zoneinfo import ZoneInfo

import e2e_routes
import e2e_settings

BASE = os.environ.get("E2E_BASE", "http://localhost:8000")
API = BASE + "/api/v1"
CREDS_FILE = os.environ.get("E2E_CREDS", "/app/data/initial-admin.txt")
ALEMBIC_HEAD = "f3a4b5c6d7e8"
# response bodies end up in check details - a token never does
TOKEN = re.compile(r"((?:access|refresh)_token': )[^,}]+")

RESULTS = []


def check(name, ok, detail=""):
    detail = TOKEN.sub(r"\1'<redacted>'", detail)
    RESULTS.append((name, bool(ok), detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  -- {detail}" if detail else ""))


def call(method, path, body=None, token=None, extra_headers=None, base=None):
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    if extra_headers:
        headers.update(extra_headers)
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request((base or API) + path, data=data, headers=headers, method=method)
    try:
        resp = urllib.request.urlopen(req, timeout=25)
        raw = resp.read()
    except urllib.error.HTTPError as err:
        resp = err
        raw = err.read()
    try:
        parsed = json.loads(raw) if raw else None
    except ValueError:
        parsed = raw[:300].decode("utf-8", "replace")
    # keep the HTTPMessage (case-insensitive lookup): uvicorn sends header
    # names in lower case, a plain dict made "Retry-After" look missing
    return resp.status, parsed, resp.headers


def psql(sql):
    """Run SQL against the app database; returns (rc, stdout, stderr)."""
    url = os.environ["DATABASE_URL"].replace("postgresql+asyncpg://", "postgresql://")
    proc = subprocess.run(
        ["psql", url, "-q", "-At", "-v", "ON_ERROR_STOP=1", "-c", sql],
        capture_output=True, text=True, timeout=30,
    )
    return proc.returncode, proc.stdout.strip(), proc.stderr.strip()


def credentials():
    email = os.environ.get("E2E_EMAIL")
    password = os.environ.get("E2E_PASSWORD")
    if email and password:
        return email, password
    with open(CREDS_FILE, encoding="utf-8") as handle:
        lines = [line.strip() for line in handle if line.strip()]
    return lines[0], lines[1]


def main():
    today = dt.date.today().isoformat()
    month = today[:7]

    # --- availability -------------------------------------------------------
    try:
        with urllib.request.urlopen(BASE + "/health", timeout=10) as resp:
            health_status, health_body = resp.status, resp.read().decode()[:200]
    except urllib.error.HTTPError as err:
        health_status, health_body = err.code, err.read().decode()[:200]
    except Exception as err:  # noqa: BLE001 - report any transport failure
        health_status, health_body = 0, str(err)
    check("GET /health -> 200", health_status == 200, health_body)

    # --- auth ---------------------------------------------------------------
    email, password = credentials()
    status, body, _ = call("POST", "/auth/login", {"email": email, "password": password})
    detail = body.get("detail") if isinstance(body, dict) else None
    if status == 403 and isinstance(detail, dict) and detail.get("code") == "admin_portal_required":
        check("POST /auth/login blocks admin with 403 admin_portal_required", True)
        status, body, _ = call("POST", "/auth/admin/login", {"email": email, "password": password})
        check("POST /auth/admin/login -> 200", status == 200, f"status={status} {str(body)[:120]}")
    else:
        check("POST /auth/login -> 200", status == 200, f"status={status} {str(body)[:120]}")
    if status != 200:
        return finish()
    token = body["access_token"]
    user_id = body["user"]["id"]
    check("login returns refresh_token + user.role", bool(body.get("refresh_token")) and bool(body["user"].get("rolle")), f"role={body['user'].get('rolle')}")

    status, body, _ = call("GET", "/auth/me", token=token)
    check("GET /auth/me -> 200, same user", status == 200 and body.get("id") == user_id, f"status={status}")

    status, body, _ = call("POST", "/auth/refresh", {"refresh_token": "not-a-token"})
    check("POST /auth/refresh with garbage -> 4xx", 400 <= status < 500, f"status={status}")

    # --- strict admin separation (admin never stamps in admin account) -------
    status, body, _ = call("POST", "/zeiterfassung/clockin", {"typ": "kommen"}, token=token)
    check("admin POST /zeiterfassung/clockin -> 403 (strict separation)", status == 403, f"status={status} {str(body)[:120]}")
    status, body, _ = call("PUT", "/zeiterfassung/meine/einstellungen", {"erfasst_eigene_zeit": True}, token=token)
    check("admin PUT /zeiterfassung/meine/einstellungen -> 403", status == 403, f"status={status} {str(body)[:120]}")

    # --- employee stamping + GDPR export/auftrag locks (when employee creds provided) ---
    emp_email = os.environ.get("E2E_EMPLOYEE_EMAIL")
    emp_pw = os.environ.get("E2E_EMPLOYEE_PASSWORD")
    emp_token = None
    stamp_ids = {}
    if emp_email and emp_pw:
        status, emp_body, _ = call("POST", "/auth/login", {"email": emp_email, "password": emp_pw})
        check("employee POST /auth/login -> 200", status == 200, f"status={status} {str(emp_body)[:120]}")
        if status == 200:
            emp_token = emp_body["access_token"]
            for export_path in ("/analytics/export/csv", "/analytics/export/pdf", "/analytics/export/datev", "/lohn-export/profile", "/export/jobs"):
                st_ex, _, _ = call("GET", export_path, token=emp_token)
                check(f"GDPR lock: employee GET {export_path} -> 403", st_ex == 403, f"status={st_ex}")
            st_auf, _, _ = call("POST", "/auftraege", {"name": "Forbidden", "nummer": "FORB-1"}, token=emp_token)
            check("RBAC lock: employee POST /auftraege -> 403", st_auf == 403, f"status={st_auf}")

            st_brand_get, _, _ = call("GET", "/branding", token=emp_token)
            check("GET /branding (employee) -> 200", st_brand_get == 200, f"status={st_brand_get}")
            st_brand_adm_get, _, _ = call("GET", "/settings/branding", token=emp_token)
            check("RBAC lock: employee GET /settings/branding -> 403", st_brand_adm_get == 403, f"status={st_brand_adm_get}")
            st_brand_adm_put, _, _ = call("PUT", "/settings/branding", {"theme_preset": "industrie_blau"}, token=emp_token)
            check("RBAC lock: employee PUT /settings/branding -> 403", st_brand_adm_put == 403, f"status={st_brand_adm_put}")

            for typ in ("kommen", "pause_start", "pause_ende", "gehen"):
                status, body, _ = call("POST", "/zeiterfassung/clockin", {"typ": typ}, token=emp_token)
                check(f"employee POST /zeiterfassung/clockin {typ} -> 200", status == 200, f"status={status} {str(body)[:120]}")
                if status == 200:
                    stamp_ids[typ] = body["id"]

            status, history, _ = call("GET", "/zeiterfassung/history", token=emp_token)
            check("GET /zeiterfassung/history -> 200 list", status == 200 and isinstance(history, list), f"status={status}")
            history_ids = [e["id"] for e in history] if isinstance(history, list) else []
            check("history contains the new gehen entry", stamp_ids.get("gehen") in history_ids, f"entries={len(history_ids)}")
            local_today = dt.datetime.now(ZoneInfo("Europe/Berlin")).date().isoformat()
            status, body, _ = call("GET", f"/zeiterfassung/history?von_datum={local_today}&bis_datum={local_today}", token=emp_token)
            ids_today = {e["id"] for e in body} if isinstance(body, list) else set()
            check("history for the current local day contains the new entry", stamp_ids.get("kommen") in ids_today, f"status={status} entries={len(ids_today)}")
            if isinstance(history, list) and history:
                entry = history[0]
                required = ("user_id", "is_manual", "created_at", "timestamp_gerundet")
                check("history entry carries required response fields", all(k in entry for k in required), str(sorted(entry.keys()))[:160])

    # --- export (Betriebspruefung) while today's employee shift exists -------
    status, body, _ = call("POST", "/export/jobs", {"export_typ": "FKS_ZOLL", "zeitraum_von": f"{today}T00:00:00", "zeitraum_bis": f"{today}T23:59:59", "format": "CSV"}, token=token)
    if status == 409 and isinstance(body, dict) and isinstance(body.get("detail"), dict) and body["detail"].get("code") == "vier_augen_erforderlich":
        check("POST /export/jobs -> 409 vier_augen_erforderlich (already exported today)", True)
    else:
        check("POST /export/jobs -> 201", status == 201, f"status={status} {str(body)[:120]}")
        if status == 201:
            job_id = body["id"]
            status, body, _ = call("POST", f"/export/jobs/{job_id}/process", {}, token=token)
            check("POST /export/jobs/{id}/process -> 200 COMPLETED", status == 200 and isinstance(body, dict) and body.get("status") == "COMPLETED", f"status={status} {str(body)[:160]}")
            status, content, headers = call("GET", f"/export/jobs/{job_id}/download", token=token)
            text = content if isinstance(content, str) else json.dumps(content)[:300]
            if emp_token:
                check("GET /export/jobs/{id}/download -> 200 CSV", status == 200 and "mitarbeiter_id" in text, f"status={status} type={headers.get('Content-Type')}")
                check("Zoll export carries MiLoG columns", "stundenlohn_eur" in text and "milog_warnung" in text, text[:200])
            else:
                check("GET /export/jobs/{id}/download -> 200 CSV", status == 200 and "text/csv" in str(headers.get("Content-Type", "")), f"status={status} type={headers.get('Content-Type')}")

    # --- storno instead of delete (GoBD) ------------------------------------
    storno_token = emp_token or token
    if "gehen" in stamp_ids:
        status, body, _ = call("DELETE", f"/zeiterfassung/entries/{stamp_ids['gehen']}", token=storno_token)
        check("DELETE without grund -> 422 (reason is mandatory)", status == 422, f"status={status} {str(body)[:120]}")

        status, body, _ = call("DELETE", f"/zeiterfassung/entries/{stamp_ids['gehen']}?grund=x", token=storno_token)
        check("DELETE with grund shorter than 5 chars -> 422", status == 422, f"status={status}")

        status, body, _ = call("DELETE", f"/zeiterfassung/entries/{stamp_ids['gehen']}?grund=E2E-Smoke-Storno", token=storno_token)
        check("DELETE with valid grund -> 200 storno", status == 200 and isinstance(body, dict) and body.get("storniert") is True, f"status={status} {str(body)[:160]}")

        status, body, _ = call("DELETE", f"/zeiterfassung/entries/{stamp_ids['gehen']}?grund=E2E-Smoke-Storno", token=storno_token)
        check("DELETE on an already stornierte entry -> 409", status == 409, f"status={status}")

        status, body, _ = call("PATCH", f"/zeiterfassung/entries/{stamp_ids['gehen']}?notiz=versuch", token=storno_token)
        check("PATCH on a stornierte entry -> 409", status == 409, f"status={status}")

        status, history, _ = call("GET", "/zeiterfassung/history", token=storno_token)
        ids_now = [e["id"] for e in history] if isinstance(history, list) else []
        check("history excludes the stornierte entry", stamp_ids["gehen"] not in ids_now, f"status={status}")

    if "pause_ende" in stamp_ids:
        status, body, _ = call("DELETE", f"/zeiterfassung/entries/{stamp_ids['pause_ende']}?grund=E2E-Smoke-Storno-2", token=storno_token)
        check("second storno -> 200", status == 200, f"status={status}")

    for typ in ("pause_start", "kommen"):
        if typ in stamp_ids:
            status, body, _ = call("DELETE", f"/zeiterfassung/entries/{stamp_ids[typ]}?grund=E2E-Smoke-Testnachbereitung", token=storno_token)
            check(f"cleanup: storno {typ} -> 200", status == 200, f"status={status} {str(body)[:120]}")

    # --- tenant isolation on the storno path --------------------------------
    import uuid
    status, body, _ = call("DELETE", f"/zeiterfassung/entries/{uuid.uuid4()}?grund=E2E-Smoke-Storno", token=storno_token)
    check("DELETE on an unknown/foreign entry id -> 404", status == 404, f"status={status}")

    # --- ist-abgleich + ArbZG report ----------------------------------------
    status, body, _ = call("POST", "/arbeitszeitkonto/recalc", {"user_id": user_id, "von": today, "bis": today, "grund": "E2E-Smoke"}, token=token)
    check("POST /arbeitszeitkonto/recalc -> 200", status == 200, f"status={status} {str(body)[:160]}")
    check("recalc response exposes warnungen + hinweise (ArbZG report)", isinstance(body, dict) and "warnungen" in body and "hinweise" in body, str(body)[:200] if isinstance(body, dict) else "")

    status, body, _ = call("GET", f"/arbeitszeitkonto/monat?monat={month}", token=token)
    check("GET /arbeitszeitkonto/monat -> 200 with saldo", status == 200 and isinstance(body, dict) and "saldo_stunden" in body, f"status={status} {str(body)[:160]}")

    # --- MiLoG --------------------------------------------------------------
    status, body, _ = call("GET", f"/milog/status?von={today}&bis={today}", token=token)
    check("GET /milog/status -> 200", status == 200, f"status={status} {str(body)[:200]}")

    # The OpenAPI sweep further down calls every route; these two stay as
    # explicit status checks (they answered 500 after the phase-3 deploy).
    status, body, _ = call("GET", "/gdpr/export-my-data", token=token)
    check("GET /gdpr/export-my-data -> 200 (Art. 15)", status == 200, f"status={status}")
    status, body, _ = call("GET", "/audit/verify-integrity", token=token)
    check("GET /audit/verify-integrity -> 200", status == 200, f"status={status} {str(body)[:160]}")

    # --- kolonnen + auftraege: write paths (soft delete, audit) --------------
    run_id = dt.datetime.now().strftime("%H%M%S")
    status, body, _ = call("POST", "/kolonnen", {"name": f"E2E-Kolonne {run_id}", "beschreibung": "E2E-Smoke"}, token=token)
    check("POST /kolonnen -> 201", status == 201, f"status={status} {str(body)[:140]}")
    check("kolonne response exposes the umlaut schema field kolonnenführer_id", isinstance(body, dict) and "kolonnenführer_id" in body, str(body)[:170] if body else "")
    kolonne_id = body.get("id") if isinstance(body, dict) else None
    if kolonne_id:
        status, body, _ = call("GET", f"/kolonnen/{kolonne_id}", token=token)
        check("GET /kolonnen/{id} -> 200", status == 200, f"status={status}")
        status, body, _ = call("PATCH", f"/kolonnen/{kolonne_id}", {"name": f"E2E-Kolonne {run_id}", "beschreibung": "geaendert"}, token=token)
        check("PATCH /kolonnen/{id} -> 200", status == 200, f"status={status}")
        status, body, _ = call("GET", f"/kolonnen/{kolonne_id}/members", token=token)
        check("GET /kolonnen/{id}/members -> 200 list", status == 200 and isinstance(body, list), f"status={status}")
        status, body, _ = call("POST", f"/kolonnen/{kolonne_id}/members", {"user_id": user_id}, token=token)
        check("POST /kolonnen/{id}/members -> 201", status == 201, f"status={status} {str(body)[:120]}")
        status, body, _ = call("POST", f"/kolonnen/{kolonne_id}/members", {"user_id": user_id}, token=token)
        check("adding the same member twice -> 409", status == 409, f"status={status}")

    status, body, _ = call("POST", "/auftraege", {"name": f"E2E-Auftrag {run_id}", "nummer": f"E2E-{run_id}", "kolonne_id": kolonne_id}, token=token)
    check("POST /auftraege -> 201", status == 201, f"status={status} {str(body)[:140]}")
    auftrag_id = body.get("id") if isinstance(body, dict) else None
    if auftrag_id:
        status, body, _ = call("GET", f"/auftraege/{auftrag_id}", token=token)
        check("GET /auftraege/{id} -> 200 with kolonne_id", status == 200 and isinstance(body, dict) and body.get("kolonne_id") == kolonne_id, f"status={status}")
        status, body, _ = call("PATCH", f"/auftraege/{auftrag_id}", {"name": f"E2E-Auftrag {run_id}", "beschreibung": "geaendert"}, token=token)
        check("PATCH /auftraege/{id} -> 200", status == 200, f"status={status}")
        status, body, _ = call("PATCH", f"/auftraege/{auftrag_id}/status?new_status=pausiert", None, token=token)
        check("PATCH /auftraege/{id}/status -> 200", status == 200, f"status={status} {str(body)[:120]}")
        status, body, _ = call("DELETE", f"/auftraege/{auftrag_id}", token=token)
        check("DELETE /auftraege/{id} (soft) -> 204", status == 204, f"status={status}")
    if kolonne_id:
        status, body, _ = call("DELETE", f"/kolonnen/{kolonne_id}/members/{user_id}", token=token)
        check("DELETE /kolonnen/{id}/members/{user} -> 204", status == 204, f"status={status}")
        status, body, _ = call("DELETE", f"/kolonnen/{kolonne_id}", token=token)
        check("DELETE /kolonnen/{id} (soft) -> 204", status == 204, f"status={status}")

    # --- every route, audit read model, deploy gates ------------------------
    e2e_routes.run(check, call, token, today, real={"user_id": user_id, "kolonne_id": kolonne_id, "auftrag_id": auftrag_id}, api=API)
    e2e_settings.run(check, call, token, email)

    # --- export validation --------------------------------------------------
    status, body, _ = call("POST", "/export/jobs", {"export_typ": "HACK", "zeitraum_von": f"{today}T00:00:00", "zeitraum_bis": f"{today}T23:59:59", "format": "CSV"}, token=token)
    check("POST /export/jobs with unknown type -> 422", status == 422, f"status={status}")

    # --- password reset (generic answers, no user enumeration) --------------
    status_a, body_a, _ = call("POST", "/auth/password-reset-request", {"email": "definitely-unknown-e2e@example.com"})
    status_b, body_b, _ = call("POST", "/auth/password-reset-request", {"email": email})
    check("password-reset-request -> 202 for unknown AND known address", status_a == 202 and status_b == 202, f"unknown={status_a} known={status_b}")
    check("password-reset-request answer is identical (no enumeration)", body_a == body_b, str(body_a)[:120])

    # Demo mode refuses the confirm route before it looks at the token (403).
    status, body, _ = call("GET", "/auth/demo-status")
    demo = status == 200 and isinstance(body, dict) and body.get("demo_mode") is True
    refused = 403 if demo else 400

    status, body, _ = call("POST", "/auth/password-reset-confirm", {"token": "garbage", "new_password": "NeuesPasswort123"})
    check(f"password-reset-confirm with garbage token -> {refused}", status == refused, f"status={status}")

    status, body, _ = call("POST", "/auth/password-reset-confirm", {"token": token, "new_password": "NeuesPasswort123"})
    check(f"access token rejected as reset token (S7) -> {refused}", status == refused, f"status={status}")

    # --- rate limiting (Redis backed) ---------------------------------------
    # the forged-header probe needs the nginx in front: only it appends the
    # real address to a client supplied X-Forwarded-For
    e2e_routes.rate_limits(check, call, via_proxy=not BASE.startswith("http://localhost"))

    # --- audit chain (GoBD) --------------------------------------------------
    rc, out, err = psql("SELECT count(*), count(current_hash), count(*) FILTER (WHERE hash_version = 2) FROM audit_log")
    parts = out.split("|") if rc == 0 else []
    check("audit_log rows all carry a hash", rc == 0 and len(parts) == 3 and parts[0] == parts[1], f"rows/hashed/v2={out or err}")

    # the verify function is per tenant (the app always passes :tenant_id)
    rc, out, err = psql("SELECT count(*) FILTER (WHERE NOT v.is_valid), count(*) FROM tenants t CROSS JOIN LATERAL verify_audit_log_integrity(t.id) v")
    check("verify_audit_log_integrity: 0 invalid rows (UTC session)", rc == 0 and out.split("|")[0] == "0", f"invalid/total={out or err}")

    rc, out, err = psql("SET timezone='Europe/Berlin'; SELECT count(*) FROM audit_log WHERE hash_version = 2 AND current_hash <> calculate_audit_hash_v2(tenant_id, aktion, entitaet_typ, entitaet_id, user_id, alt_wert, neuer_wert, previous_hash, timestamp)")
    check("v2 hashes are timezone independent (Europe/Berlin session)", rc == 0 and out == "0", f"mismatching v2 rows={out or err}")

    rc, out, err = psql("SELECT count(*) FROM audit_log WHERE aktion = 'storno'")
    check("storno wrote audit entries", rc == 0 and int(out or 0) >= 2, f"storno audit rows={out or err}")

    rc, out, err = psql("SELECT count(*) FROM zeiteintrag WHERE is_storniert")
    check("stornierte entries still exist physically (no delete)", rc == 0 and int(out or 0) >= 2, f"stornierte rows={out or err}")

    # --- schema state --------------------------------------------------------
    rc, out, err = psql("SELECT version_num FROM alembic_version")
    check(f"alembic at head {ALEMBIC_HEAD}", rc == 0 and out == ALEMBIC_HEAD, f"version={out or err}")

    return finish()


def finish():
    failed = [name for name, ok, _ in RESULTS if not ok]
    print(f"\nSUMMARY: {len(RESULTS) - len(failed)} passed, {len(failed)} failed, {len(RESULTS)} total")
    for name in failed:
        print(f"  FAILED: {name}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
