"""Settings API (admin): the mail settings round trip, and - with
E2E_MAIL_SINK=<container of an SMTP sink on the compose network> - the real
mail path: test mail and a password reset mail through the stored settings.
Called by e2e_smoke.py. Leaves no settings behind."""
import json
import os
import time
import urllib.request

SINK = os.environ.get("E2E_MAIL_SINK", "")
# The sink part stores a mail server and deletes it at the end: only against
# the rehearsal copy, never against production (a real configuration would be
# lost - its password cannot be read back to restore it).
NUR_PROBE = os.environ.get("E2E_REHEARSAL", "") == "1"
SINK_API = f"http://{SINK}:8025/api/v2/messages"
# sink on the compose network: no TLS, MailHog accepts any credentials
SINK_WERTE = {
    "smtp_host": SINK,
    "smtp_port": 1025,
    "smtp_user": "e2e@example.com",
    "smtp_password": "sink-passwort-geheim",
    "smtp_from": "timestamps@example.com",
    "smtp_security": "none",
}


def _sink_leeren():
    """Empties the sink, so every run starts from zero."""
    try:
        with urllib.request.urlopen(urllib.request.Request(SINK_API.replace("/v2/", "/v1/"), method="DELETE"), timeout=10) as response:
            response.read()
    except OSError as exc:
        print(f"   sink nicht erreichbar: {exc}")


def _sink_stand():
    """(number of mails, newest mail as text, all mails as text); None when unreachable."""
    try:
        with urllib.request.urlopen(SINK_API, timeout=10) as response:
            data = json.load(response)
    except (OSError, ValueError) as exc:
        print(f"   sink nicht erreichbar: {exc}")
        return None, "", ""
    items = data.get("items", [])
    return data.get("total"), json.dumps(items[0]) if items else "", json.dumps(data)


def _warte_auf_sink(erwartet, timeout=15.0):
    """Mails are delivered in a background task after the response - poll
    until the expected number has arrived."""
    deadline = time.monotonic() + timeout
    while True:
        anzahl, neueste, alles = _sink_stand()
        if anzahl is not None and anzahl >= erwartet:
            return anzahl, neueste, alles
        if time.monotonic() > deadline:
            return anzahl, neueste, alles
        time.sleep(0.5)


def _check_branding(check, call, token):
    status, body, _ = call("GET", "/branding", token=token)
    check(
        "GET /branding -> 200 with presets",
        status == 200 and isinstance(body, dict)
        and isinstance(body.get("presets"), list) and len(body["presets"]) == 5
        and (body.get("contrast_on_white") or 0) >= 4.5,
        f"status={status} {str(body)[:120]}",
    )

    status, body, _ = call("GET", "/settings/branding", token=token)
    vorher = {
        "theme_preset": body.get("theme_preset", "bau_orange") if isinstance(body, dict) else "bau_orange",
        "brand_accent_hex": body.get("brand_accent_hex") if isinstance(body, dict) else None,
        "brand_name_override": body.get("brand_name_override") if isinstance(body, dict) else None,
    }
    check("GET /settings/branding -> 200", status == 200 and isinstance(body, dict), f"status={status}")
    if status != 200:
        return

    st_low, _, _ = call(
        "PUT",
        "/settings/branding",
        {"theme_preset": "industrie_blau", "brand_accent_hex": "#FFFF00"},
        token=token,
    )
    check("PUT /settings/branding with low-contrast hex -> 422", st_low == 422, f"status={st_low}")

    st_bad, _, _ = call(
        "PUT",
        "/settings/branding",
        {"theme_preset": "industrie_blau", "brand_accent_hex": "not-a-hex"},
        token=token,
    )
    check("PUT /settings/branding with invalid hex -> 422", st_bad == 422, f"status={st_bad}")

    st_put, put_body, _ = call(
        "PUT",
        "/settings/branding",
        {
            "theme_preset": "buero_smaragd",
            "brand_accent_hex": "#0f766e",
            "brand_name_override": "E2E Smoke Bau",
        },
        token=token,
    )
    check(
        "PUT /settings/branding -> 200 normalized",
        st_put == 200 and isinstance(put_body, dict)
        and put_body.get("theme_preset") == "buero_smaragd"
        and put_body.get("effective_accent_hex") == "#0F766E"
        and put_body.get("effective_brand_name") == "E2E Smoke Bau"
        and (put_body.get("contrast_on_white") or 0) >= 4.5,
        f"status={st_put} {str(put_body)[:140]}",
    )

    st_read, read_body, _ = call("GET", "/branding", token=token)
    check(
        "GET /branding reflects updated tenant branding",
        st_read == 200 and isinstance(read_body, dict)
        and read_body.get("theme_preset") == "buero_smaragd"
        and read_body.get("effective_accent_hex") == "#0F766E"
        and read_body.get("effective_brand_name") == "E2E Smoke Bau",
        f"status={st_read} {str(read_body)[:140]}",
    )

    st_rest, rest_body, _ = call("PUT", "/settings/branding", vorher, token=token)
    check(
        "branding restored",
        st_rest == 200 and isinstance(rest_body, dict)
        and rest_body.get("theme_preset") == vorher["theme_preset"]
        and rest_body.get("brand_accent_hex") == vorher["brand_accent_hex"]
        and rest_body.get("brand_name_override") == vorher["brand_name_override"],
        f"status={st_rest} {str(rest_body)[:140]}",
    )


def run(check, call, token, email):
    _check_branding(check, call, token)

    status, body, _ = call("GET", "/settings/mail", token=token)
    check(
        "GET /settings/mail -> 200, no password in the answer",
        status == 200 and isinstance(body, dict)
        and not {"smtp_password", "smtp_password_enc"} & set(body),
        f"status={status} {str(body)[:120]}",
    )

    invalid = {"smtp_host": "hat leerzeichen", "smtp_port": 587, "smtp_user": "nr@example.com",
               "smtp_from": "timestamps@example.com", "smtp_security": "starttls"}
    status, body, _ = call("PUT", "/settings/mail", invalid, token=token)
    check("PUT /settings/mail with an invalid host -> 422", status == 422, f"status={status}")

    status, body, _ = call("GET", "/settings/mindestlohn", token=token)
    vorher = body.get("mindestlohn_eur") if isinstance(body, dict) else None
    check("GET /settings/mindestlohn -> 200", status == 200 and isinstance(body, dict), f"status={status}")
    status, body, _ = call("PUT", "/settings/mindestlohn", {"mindestlohn_eur": "14.60"}, token=token)
    check("PUT /settings/mindestlohn -> 200 mandant 14.60",
          status == 200 and body.get("quelle") == "mandant" and body.get("wirksam_eur") == "14.60",
          f"status={status} {str(body)[:120]}")
    status, body, _ = call("PUT", "/settings/mindestlohn", {"mindestlohn_eur": "0.50"}, token=token)
    check("PUT /settings/mindestlohn 0.50 -> 422", status == 422, f"status={status}")
    status, body, _ = call("PUT", "/settings/mindestlohn", {"mindestlohn_eur": vorher}, token=token)
    check("mindestlohn restored", status == 200 and body.get("mindestlohn_eur") == vorher,
          f"status={status} back to {body.get('mindestlohn_eur') if isinstance(body, dict) else body}")

    if SINK and not NUR_PROBE:
        check("SMTP sink part refused outside a rehearsal (E2E_REHEARSAL=1 missing)", False, "nothing was changed")
        return
    if not SINK:
        # nothing is changed in production: the test only probes the active mail server
        status, body, _ = call("POST", "/settings/mail/test", None, token=token)
        check("POST /settings/mail/test -> 200 or a clean 4xx/502/503 (never 500)",
              status in (200, 422, 502, 503), f"status={status} {str(body)[:120]}")
        return

    _sink_leeren()
    status, body, _ = call("PUT", "/settings/mail", SINK_WERTE, token=token)
    check(
        "PUT /settings/mail -> 200, the password only as 'gesetzt'",
        status == 200 and body.get("passwort_gesetzt") is True
        and SINK_WERTE["smtp_password"] not in json.dumps(body),
        f"status={status} {str(body)[:160]}",
    )

    status, body, _ = call("POST", "/settings/mail/test", None, token=token)
    check("test mail through the stored settings -> 200", status == 200, f"status={status} {str(body)[:160]}")
    anzahl, neueste, alles = _warte_auf_sink(1)
    check("the test mail reached the SMTP sink",
          anzahl == 1 and "Test-E-Mail" in neueste and email in neueste, f"total={anzahl}")

    # another server without a new password is refused: the stored one must not travel there
    fremder = {k: v for k, v in SINK_WERTE.items() if k != "smtp_password"}
    status, body, _ = call("PUT", "/settings/mail", {**fremder, "smtp_host": "elsewhere.example.com"}, token=token)
    check("PUT with another server and no new password -> 422 (password stays with its account)",
          status == 422 and "Passwort" in json.dumps(body), f"status={status} {str(body)[:160]}")

    status, body, _ = call("PUT", "/settings/mail", fremder, token=token)
    check("PUT without a password keeps the stored one",
          status == 200 and body.get("passwort_gesetzt") is True, f"status={status}")

    status, body, _ = call("POST", "/auth/password-reset-request", {"email": email})
    anzahl, neueste, alles = _warte_auf_sink(2)
    check("password reset mail went through the tenant's mail server",
          status == 202 and anzahl == 2 and "/passwort-reset" in neueste and email in neueste,
          f"status={status} total={anzahl}")

    status, body, _ = call("DELETE", "/settings/mail", token=token)
    status2, body, _ = call("GET", "/settings/mail", token=token)
    check("DELETE /settings/mail -> 204, back to the server defaults",
          status == 204 and status2 == 200 and body.get("quelle") == "server", f"delete={status} get={status2}")
