"""Route level checks of the smoke test: the OpenAPI sweep, the audit read
model and the deploy gates. Called by e2e_smoke.py - the three scripts sit
next to each other (all are copied to /tmp)."""
import json
import subprocess
import sys
import urllib.error
import urllib.request
import uuid

import openapi_sweep

# routes that answer 501 on purpose (an honest "not implemented" instead of
# wrong data) - anything else answering 501 is a regression
HONEST_501 = {
    "GET /auftraege/{auftrag_id}/stats",
    "PATCH /export/jobs/{job_id}",
    "POST /export/templates",
    "GET /export/templates",
    "PATCH /export/templates/{template_id}",
    "POST /export/protokoll",
}
# routes the sweep leaves out on purpose (effect of their own / optional body)
SWEEP_SKIPS = {
    "DELETE /auth/demo-sandbox",
    "DELETE /settings/mail",
    "PATCH /abwesenheiten/katalog/{code} (optional body)",
    "PATCH /auftraege/{auftrag_id}/standorte/{standort_id} (optional body)",
    "PATCH /help/scenarios/{scenario_id} (optional body)",
    "PATCH /leistungen/{leistung_id} (optional body)",
    "PATCH /merkmale/definitionen/{definition_id} (optional body)",
    "PATCH /mitarbeiter/{mitarbeiter_id} (optional body)",
    "PATCH /planung/eintraege/{eintrag_id} (optional body)",
    "PATCH /planung/qualifikationen/{qualifikation_id} (optional body)",
    "PATCH /planung/ressourcen/{ressource_id} (optional body)",
    "PATCH /planung/serien/{serie_id} (optional body)",
    "PATCH /urlaubskonten/{konto_id} (optional body)",
    "PATCH /zeitbuchungen/{buchung_id}/beenden (optional body)",
    "PATCH /zeitmodelle/zuweisungen/{zuweisung_id} (optional body)",
    "PATCH /zertifikate/{zertifikat_id} (optional body)",
    "POST /arbeitsunfaelle/{unfall_id}/meldung (optional body)",
    "POST /antraege/{antrag_id}/gegenvorschlag-annehmen (optional body)",
    "POST /antraege/{antrag_id}/gegenvorschlag-ablehnen (optional body)",
    "POST /auth/admin/login",
    "POST /auth/demo-sandbox (optional body)",
    "POST /auth/demo-sandbox/reset (optional body)",
    "POST /auth/login",
    "POST /auth/logout",
    "POST /auth/mfa/setup",
    "POST /auth/passkeys/login/options",
    "POST /auth/passkeys/login/verify",
    "POST /auth/passkeys/mfa/options",
    "POST /auth/passkeys/mfa/verify",
    "POST /auth/passkeys/register/options",
    "POST /data-breach/{breach_id}/classify (optional body)",
    "POST /data-breach/{breach_id}/notify-authority (optional body)",
    "POST /data-breach/{breach_id}/notify-users (optional body)",
    "POST /gdpr/deletion-requests/{request_id}/approve (optional body)",
    "POST /inbox/nachbearbeitungen/{antrag_id}/approve (optional body)",
    "POST /inbox/nachbearbeitungen/{antrag_id}/reject (optional body)",
    "POST /korrekturen/{antrag_id}/freigeben (optional body)",
    "POST /korrekturen/{antrag_id}/gegenvorschlag-annehmen (optional body)",
    "POST /monatsabschluesse/{jahr}/{monat}/freigabe (optional body)",
    "POST /monatsabschluesse/{user_id}/{jahr}/{monat}/pruefung (optional body)",
    "PUT /notifications/preferences (optional body)",
    "POST /pausen-automatik/ausfuehren (optional body)",
    "POST /pausen-automatik/vorschau (optional body)",
    "POST /planungstafel/monitor/token",
    "POST /settings/zeitquelle/test (optional body)",
    "POST /stundenzettel/{bogen_id}/abgeben (optional body)",
    "POST /stundenzettel/{bogen_id}/freigeben (optional body)",
    "POST /zeitbuchungen (optional body)",
    "PUT /arbeitsunfaelle/{unfall_id} (optional body)",
    "PUT /aussendienst/buchungen/{zeitbuchung_id} (optional body)",
    "PUT /aussendienst/regieberichte/{bericht_id} (optional body)",
    "PUT /lohn-export/mappings (optional body)",
    "PUT /merkmale/werte/{ziel_typ}/{entitaet_id} (optional body)",
    "PUT /mitarbeiter/{mitarbeiter_id}/berechtigungen (optional body)",
    "PUT /saetze/qualifikationen/{qualifikation_id} (optional body)",
    "PUT /settings/clock-drift (optional body)",
    "PUT /settings/mfa-policy (optional body)",
    "PUT /settings/mindestlohn (optional body)",
    "PUT /settings/zeitquelle (optional body)",
    "PUT /zeitmodelle/{modell_id} (optional body)",
}
# scripts that ship with the image and must exit 0 against the live schema
GATES = (
    ("ORM columns match the database", "/app/scripts/check_schema_drift.py"),
    ("raw SQL objects exist in the database", "/app/scripts/check_sql_objects.py"),
)


def _difference(actual, expected) -> str:
    return f"unexpected={sorted(set(actual) - set(expected))} missing={sorted(set(expected) - set(actual))}"


def _load_openapi_spec(api: str) -> dict:
    """Load OpenAPI schema via HTTP, or in-process via app.openapi() when
    production hides /openapi.json (404)."""
    try:
        with urllib.request.urlopen(api + "/openapi.json", timeout=15) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as err:
        if err.code != 404:
            raise
    if "/app" not in sys.path:
        sys.path.insert(0, "/app")
    from app.main import app  # noqa: PLC0415

    return app.openapi()


def sweep(check, call, token, today, real, api):
    # Derived from /openapi.json (or in-process app.openapi() in production).
    # The hand written list before covered 18 of 80 routes and missed three
    # that answered 500 in production.
    spec = _load_openapi_spec(api)
    # /, /health, /ready and /api/health are mounted outside the API prefix
    base = api.rsplit("/api/v1", 1)[0]

    def call_root(method, path, body=None, token=None):
        return call(method, path, body, token=token, base=base)

    result = openapi_sweep.run(call, spec, token, today, real, call_root=call_root)
    statuses = list(result["statuses"].items())
    for start in range(0, len(statuses), 5):
        print("        " + "   ".join(f"{label} {status}" for label, status in statuses[start:start + 5]))

    gets = sum(1 for label in result["statuses"] if label.startswith("GET "))
    get_crashes = [item for item in result["crashed"] if item.startswith("GET ")]
    write_crashes = [item for item in result["crashed"] if not item.startswith("GET ")]
    check(f"OpenAPI sweep: all {gets} GET routes answer without a server error", not get_crashes, "; ".join(get_crashes))
    check("OpenAPI sweep: no route was held back by a rate limit", not result["limited"], ", ".join(result["limited"]))
    check("OpenAPI sweep: write routes reject an empty request (no 5xx)", not write_crashes, "; ".join(write_crashes))
    check("OpenAPI sweep: no write route accepts an empty request", not result["accepted"], "; ".join(result["accepted"]))
    check("OpenAPI sweep: only the deliberate routes are left out",
          set(result["skipped"]) == SWEEP_SKIPS, _difference(result["skipped"], SWEEP_SKIPS))
    check("OpenAPI sweep: 501 only from the known honest stubs",
          set(result["not_implemented"]) == HONEST_501, _difference(result["not_implemented"], HONEST_501))


def audit_read_model(check, call, token):
    # GET /audit/chain, /audit/entry/{id} and /audit/verify-integrity answered
    # 500 in production: the view and the lookup function were never created
    status, body, _ = call("GET", "/audit/chain?limit=5", token=token)
    newest = body[0] if status == 200 and isinstance(body, list) and body else {}
    columns = ("id", "sequence_number", "previous_hash", "current_hash", "block_type", "user_name", "neuer_wert")
    check("GET /audit/chain -> 200 with hash chain columns",
          status == 200 and all(column in newest for column in columns), f"status={status} {str(body)[:160]}")
    check("audit chain view resolves the user name", bool(newest.get("user_name")), str(newest.get("user_name")))

    for parameter in ("limit=-1", "offset=-1"):
        status, body, _ = call("GET", f"/audit/chain?{parameter}", token=token)
        check(f"GET /audit/chain?{parameter} -> 422", status == 422, f"status={status}")

    if newest.get("id"):
        status, body, _ = call("GET", f"/audit/entry/{newest['id']}", token=token)
        entry = body if isinstance(body, dict) else {}
        check("GET /audit/entry/{id} -> 200", status == 200 and entry.get("id") == newest["id"], f"status={status}")
        check("audit entry carries neuer_wert as an object",
              entry.get("neuer_wert") is None or isinstance(entry.get("neuer_wert"), dict), str(entry.get("neuer_wert"))[:120])
    status, body, _ = call("GET", f"/audit/entry/{uuid.uuid4()}", token=token)
    check("GET /audit/entry/{unknown id} -> 404", status == 404, f"status={status}")

    status, body, _ = call("GET", "/audit/verify-integrity", token=token)
    report = body if isinstance(body, dict) else {}
    check("GET /audit/verify-integrity: valid chain, no tampered entry",
          status == 200 and report.get("first_tampered_entry") is None and report.get("invalid_entries") == 0,
          f"status={status} tampered={report.get('first_tampered_entry')} invalid={report.get('invalid_entries')}")

    status, body, _ = call("GET", "/data-breach/list", token=token)
    page = body if isinstance(body, dict) else {}
    check("GET /data-breach/list -> 200 page",
          status == 200 and all(key in page for key in ("items", "total", "open_breaches", "overdue_breaches")),
          f"status={status} {str(body)[:140]}")


def gates(check):
    for name, script in GATES:
        proc = subprocess.run([sys.executable, script], capture_output=True, text=True, timeout=180)
        findings = [line for line in proc.stdout.splitlines() if line.startswith(("ERGEBNIS", "SPALTE FEHLT", "OBJEKT FEHLT"))]
        check(f"deploy gate: {name}", proc.returncode == 0, " | ".join(findings)[:400] or proc.stderr[-400:])


def rate_limits(check, call, via_proxy):
    """Limits are backed by Redis. `via_proxy` adds the forged header probe:
    without the nginx in front nothing appends the real address."""
    seen = None
    for _ in range(7):
        status, body, headers = call("POST", "/auth/login", {"email": "rate-limit-e2e@example.invalid", "password": "wrong-password-xyz"})
        if status == 429:
            seen = headers
            break
    check("rate limit: repeated login attempts end in 429", seen is not None, f"last status={status}")
    check("429 carries Retry-After header", bool(seen and seen.get("Retry-After")), str(seen.get("Retry-After")) if seen else "no 429 seen")

    if via_proxy and seen is not None:
        status, body, _ = call("POST", "/auth/login", {"email": "rate-limit-e2e@example.invalid", "password": "wrong-password-xyz"}, extra_headers={"X-Forwarded-For": "198.51.100.1"})
        check("a forged X-Forwarded-For cannot leave the login lockout", status == 429, f"status={status}")

    seen = None
    for _ in range(5):
        status, body, headers = call("POST", "/auth/password-reset-request", {"email": "rate-limit-e2e@example.invalid"})
        if status == 429:
            seen = True
            break
    check("rate limit: reset requests capped (3/min) -> 429", seen is not None, f"last status={status}")


def run(check, call, token, today, real, api):
    sweep(check, call, token, today, real, api)
    audit_read_model(check, call, token)
    gates(check)
