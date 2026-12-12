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
    "smtp_from": "zeitralle@example.com",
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


def run(check, call, token, email):
    status, body, _ = call("GET", "/settings/mail", token=token)
    check(
        "GET /settings/mail -> 200, no password in the answer",
        status == 200 and isinstance(body, dict)
        and not {"smtp_password", "smtp_password_enc"} & set(body),
        f"status={status} {str(body)[:120]}",
    )

    invalid = {"smtp_host": "hat leerzeichen", "smtp_port": 587, "smtp_user": "nr@example.com",
               "smtp_from": "zeitralle@example.com", "smtp_security": "starttls"}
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
