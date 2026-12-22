#!/usr/bin/env python3
"""Seeded-DB OpenAPI GET Sweep gegen echte Demo-/Rehearsal-Daten.

Loggt sich als Admin (via /auth/admin/login), Kolonnenfuehrer und Mitarbeiter
ein, sammelt echte IDs aus der geseedeten DB und ruft JEDEN gemounteten
GET-Endpunkt aus /api/v1/openapi.json (oder SWEEP_OPENAPI_PATH) mit gueltigen Parametern auf (jahr=aktuelles Jahr,
von/bis=laufender Monat/Woche, echte user_id/kolonne_id/auftrag_id/etc.).

Exit-Code != 0 sobald auch nur ein einziger Endpunkt HTTP >= 500 liefert.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from datetime import date, timedelta
from urllib.parse import urlencode

BASE = os.environ.get("SWEEP_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
OPENAPI_PATH = "/" + os.environ.get("SWEEP_OPENAPI_PATH", "/api/v1/openapi.json").lstrip("/")
DEMO_PW = os.environ.get("DEMO_SEED_PASSWORD", "")
ADMIN_EMAIL = os.environ.get("SWEEP_ADMIN_EMAIL", "admin@demo.timestamps.local")
FUEHRER_EMAIL = os.environ.get("SWEEP_FUEHRER_EMAIL", "kolonnenfuehrer@demo.timestamps.local")
MA_EMAIL = os.environ.get("SWEEP_MA_EMAIL", "mitarbeiter@demo.timestamps.local")


def http_call(method: str, path: str, body=None, token: str | None = None):
    url = f"{BASE}{path}"
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = resp.read()
            try:
                parsed = json.loads(raw.decode("utf-8"))
            except Exception:
                parsed = raw[:120].decode("utf-8", errors="replace")
            return resp.status, parsed
    except urllib.error.HTTPError as exc:
        raw = exc.read()
        try:
            parsed = json.loads(raw.decode("utf-8"))
        except Exception:
            parsed = raw[:160].decode("utf-8", errors="replace")
        return exc.code, parsed


def login(email: str, password: str, *, admin: bool = False) -> str:
    endpoint = "/api/v1/auth/admin/login" if admin else "/api/v1/auth/login"
    status, parsed = http_call("POST", endpoint, {"email": email, "password": password})
    if status != 200 or not isinstance(parsed, dict) or not parsed.get("access_token"):
        raise RuntimeError(f"Login fehlgeschlagen ({endpoint} {email}): {status} {parsed}")
    return parsed["access_token"]


def param_value(param: dict, today: date, real: dict[str, str]):
    name = param["name"]
    schema = param.get("schema") or {}
    if name in real:
        return real[name]
    if schema.get("enum"):
        return schema["enum"][0]
    if name == "jahr":
        return today.year
    if name == "monat":
        return today.month if schema.get("type") == "integer" else today.strftime("%Y-%m")
    if name in ("von", "date_from", "von_datum"):
        return (today - timedelta(days=today.weekday())).isoformat()
    if name in ("bis", "date_to", "bis_datum"):
        return (today - timedelta(days=today.weekday()) + timedelta(days=13)).isoformat()
    if name == "stichtag" or name == "datum" or schema.get("format") == "date":
        return today.isoformat()
    if name == "zeitraum":
        return "monat"
    if name.endswith("_id"):
        return real.get("user_id", "00000000-0000-0000-0000-000000000001")
    if schema.get("type") == "integer":
        minimum = schema.get("minimum")
        return max(1, int(minimum)) if minimum is not None else 1
    if schema.get("type") == "boolean":
        return True
    return "demo"


def collect_real_ids(admin_token: str, today: date) -> dict[str, str]:
    real: dict[str, str] = {}
    st, kols = http_call("GET", "/api/v1/kolonnen", token=admin_token)
    if st == 200 and isinstance(kols, list) and kols:
        real["kolonne_id"] = str(kols[0]["id"])
    st, auftr = http_call("GET", "/api/v1/auftraege", token=admin_token)
    if st == 200 and isinstance(auftr, list) and auftr:
        real["auftrag_id"] = str(auftr[0]["id"])
    st, konten = http_call("GET", f"/api/v1/urlaubskonten?jahr={today.year}", token=admin_token)
    if st == 200 and isinstance(konten, list) and konten:
        real["user_id"] = str(konten[0]["konto"]["user_id"])
        real["konto_id"] = str(konten[0]["konto"]["id"])
    st, jobs = http_call("GET", "/api/v1/export/jobs", token=admin_token)
    if st == 200 and isinstance(jobs, list) and jobs:
        real["job_id"] = str(jobs[0]["id"])
    return real


def sweep_role(role_label: str, token: str, spec: dict, today: date, real: dict[str, str]):
    crashes: list[str] = []
    checked = 0
    ok_2xx = 0
    for path, ops in sorted(spec["paths"].items()):
        if "get" not in ops:
            continue
        op = ops["get"]
        params = ops.get("parameters", []) + op.get("parameters", [])
        url = path
        for p in params:
            if p["in"] == "path":
                url = url.replace("{" + p["name"] + "}", str(param_value(p, today, real)))
        query = {}
        for p in params:
            if p["in"] == "query" and p.get("required"):
                query[p["name"]] = param_value(p, today, real)
        # Auch bei optionalem jahr auf urlaubskonten/me echtes Jahr testen
        if path in ("/api/v1/urlaubskonten/me", "/api/v1/abwesenheiten"):
            query["jahr"] = today.year
        if query:
            url += "?" + urlencode(query)

        status, parsed = http_call("GET", url, token=token)
        checked += 1
        if 200 <= status < 300:
            ok_2xx += 1
        if status >= 500:
            crashes.append(f"[{role_label}] GET {url} -> {status} {str(parsed)[:160]}")
    print(f"  {role_label}: {checked} GET-Routen geprueft, {ok_2xx}x 2xx, {len(crashes)}x 5xx")
    return crashes


def main() -> int:
    if not DEMO_PW:
        print("FEHLER: DEMO_SEED_PASSWORD nicht gesetzt.", file=sys.stderr)
        return 2
    today = date.today()
    st, spec = http_call("GET", OPENAPI_PATH)
    if st != 200 or "paths" not in spec:
        print(f"FEHLER: {OPENAPI_PATH} nicht erreichbar ({st})", file=sys.stderr)
        return 2

    admin_tok = login(ADMIN_EMAIL, DEMO_PW, admin=True)
    fuehrer_tok = login(FUEHRER_EMAIL, DEMO_PW, admin=False)
    ma_tok = login(MA_EMAIL, DEMO_PW, admin=False)

    real = collect_real_ids(admin_tok, today)
    print(f"Seeded-DB OpenAPI GET Sweep ({BASE}), real IDs: {sorted(real.keys())}")

    all_crashes: list[str] = []
    all_crashes.extend(sweep_role("admin", admin_tok, spec, today, real))
    all_crashes.extend(sweep_role("kolonnenfuehrer", fuehrer_tok, spec, today, real))
    all_crashes.extend(sweep_role("mitarbeiter", ma_tok, spec, today, real))

    # Explizite Kern-Checks fuer die neuen & gefixten Endpunkte
    explicit = [
        ("admin", admin_tok, f"/api/v1/urlaubskonten?jahr={today.year}"),
        ("admin", admin_tok, "/api/v1/urlaubskonten/matrix"),
        ("admin", admin_tok, "/api/v1/analytics/zeitkarte?zeitraum=monat"),
        ("admin", admin_tok, "/api/v1/analytics/zeitkarte?zeitraum=woche"),
        ("mitarbeiter", ma_tok, f"/api/v1/urlaubskonten/me?jahr={today.year}"),
        ("mitarbeiter", ma_tok, "/api/v1/urlaubskonten/matrix"),
        ("mitarbeiter", ma_tok, "/api/v1/analytics/zeitkarte?zeitraum=monat"),
    ]
    for label, tok, url in explicit:
        s, body = http_call("GET", url, token=tok)
        if s >= 500 or s != 200:
            all_crashes.append(f"[explicit {label}] GET {url} -> {s} {str(body)[:120]}")

    # RBAC-Gegentest: Mitarbeiter darf fremde Zeitkarte NICHT abrufen (403)
    if "user_id" in real:
        st_self, me_card = http_call("GET", "/api/v1/analytics/zeitkarte?zeitraum=monat", token=ma_tok)
        own_id = me_card.get("mitarbeiter", {}).get("user_id") if isinstance(me_card, dict) else None
        if own_id and real["user_id"] != own_id:
            st_forbid, _ = http_call(
                "GET", f"/api/v1/analytics/zeitkarte?zeitraum=monat&user_id={real['user_id']}", token=ma_tok
            )
            if st_forbid != 403:
                all_crashes.append(f"[RBAC] Mitarbeiter auf fremde Zeitkarte -> erwartet 403, bekam {st_forbid}")

    if all_crashes:
        print("FEHLER — 5xx/Contract-Verstoesse gefunden:")
        for c in all_crashes:
            print("  !", c)
        return 1
    print("SEEDED-DB OPENAPI GET SWEEP: 100% GRUEN (0x 5xx)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
