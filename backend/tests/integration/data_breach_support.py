"""Hilfen der Datenpannen-Tests: melden, lesen, Zeit verschieben, Zustellung faken.

Die Tests belegen Persistenz durch ein zweites Lesen (API oder Datenbank) -
deshalb gehen die Hilfen beide Wege. Die Fixtures werden nach dem Vorbild von
gdpr_export_fixtures in die Testmodule importiert.
"""
from datetime import datetime, timedelta, timezone
from typing import Dict, List
from uuid import UUID

import jwt
import pytest

from app.core.config import settings
from app.core.limiter import limiter
from app.services import data_breach_delivery as zustellung
from app.services.email_service import EmailRecipientRefused
from tests.integration import wave11_support as hilfe
from tests.integration.db_support import OTHER_TENANT_ID, connect

API = "/api/v1/data-breach"
MELDUNG = "Laptop mit Kundendaten aus dem Dienstwagen entwendet"
NIL = UUID(int=0)
UNBEKANNT = "00000000-0000-0000-0000-000000000001"

FREMDER_ADMIN = UUID("55555555-7777-4777-8777-555555557777")
FREMDER_ADMIN_MAIL = "test.fremdadmin@testbetrieb.de"


@pytest.fixture(autouse=True)
def rate_limiter_zurueck():
    """Der Limiter zaehlt pro Endpunkt und IP - ohne Reset summierte die Datei."""
    limiter.reset()
    yield
    limiter.reset()


@pytest.fixture
def fremder_admin_headers() -> Dict[str, str]:
    """Admin eines anderen Mandanten - dieselben Rechte, anderer Register."""
    hilfe.person_anlegen(
        FREMDER_ADMIN,
        tenant=OTHER_TENANT_ID,
        email=FREMDER_ADMIN_MAIL,
        name="Fremdadmin",
        rolle="admin",
    )
    return {"Authorization": f"Bearer {_token(FREMDER_ADMIN, OTHER_TENANT_ID, FREMDER_ADMIN_MAIL)}"}


@pytest.fixture
def pruefer_headers() -> Dict[str, str]:
    hilfe.pruefer_anlegen()
    return hilfe.pruefer_headers()


class Postkasten:
    """Zeichnet auf, was der Zustellweg bekommt; Adressen koennen einzeln abgelehnt werden."""

    def __init__(self) -> None:
        self.abgaenge: List[tuple] = []
        self.abgelehnt: set = set()

    async def sende(self, to, subject, html_body, text_body=None, *, smtp=None, sender=None) -> None:
        if to in self.abgelehnt:
            raise EmailRecipientRefused("SMTP sender or recipient refused")
        self.abgaenge.append((to, subject, text_body))


@pytest.fixture
def postkasten(monkeypatch) -> Postkasten:
    """Ein konfigurierter Mailserver, der nichts versendet, nur mitnotiert."""
    kasten = Postkasten()
    monkeypatch.setattr(settings, "SMTP_HOST", "mail.example.invalid")
    monkeypatch.setattr(zustellung, "send_email", kasten.sende)
    return kasten


@pytest.fixture
def kritische_panner(client, auth_headers_admin) -> str:
    """Gemeldet und als CRITICAL eingestuft - die Benachrichtigung nach Art. 34 wird faellig."""
    kennung = melden(client, auth_headers_admin, affected_data=["financial"])["id"]
    klassifizieren(client, auth_headers_admin, kennung)
    return kennung


def _token(sub: UUID, tenant_id: UUID, email: str) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(sub),
        "tenant_id": str(tenant_id),
        "email": email,
        "role": "authenticated",
        "aud": "authenticated",
        "exp": int((now + timedelta(hours=1)).timestamp()),
        "iat": int(now.timestamp()),
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def zeit(wert: str) -> datetime:
    return datetime.fromisoformat(wert.replace("Z", "+00:00"))


def melden(client, headers, **zusatz) -> dict:
    """Meldet eine Panne (Art. 33) und liefert die Antwort; die Kennung steht in ``id``."""
    antwort = client.post(
        f"{API}/report",
        headers=headers,
        json={"description": MELDUNG, "affected_data": ["email"], "detected_by": "audit", **zusatz},
    )
    assert antwort.status_code == 201, antwort.text
    return antwort.json()


def lesen(client, headers, kennung) -> dict:
    antwort = client.get(f"{API}/{kennung}", headers=headers)
    assert antwort.status_code == 200, antwort.text
    return antwort.json()


def klassifizieren(client, headers, kennung, **zusatz) -> dict:
    antwort = client.post(f"{API}/{kennung}/classify", headers=headers, json=zusatz)
    assert antwort.status_code == 200, antwort.text
    return antwort.json()


def behoerde_melden(client, headers, kennung, **zusatz) -> dict:
    antwort = client.post(f"{API}/{kennung}/notify-authority", headers=headers, json=zusatz)
    assert antwort.status_code == 200, antwort.text
    return antwort.json()


def zeile(kennung) -> dict:
    """Die Registerzeile direkt aus der Datenbank."""
    conn = connect()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT status, risk_level, risk_classification_rationale, "
                "approximate_data_subjects_count, authority_notified_at, "
                "notifications, remediation_logs, timeline "
                "FROM data_breaches WHERE id = %s",
                (str(kennung),),
            )
            namen = [spalte.name for spalte in cur.description]
            werte = cur.fetchone()
    finally:
        conn.close()
    return dict(zip(namen, werte))


def audit_aktionen(kennung) -> List[str]:
    conn = connect()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT aktion FROM audit_log WHERE entitaet_typ = 'data_breach' "
                "AND entitaet_id = %s ORDER BY timestamp",
                (str(kennung),),
            )
            return [eintrag[0] for eintrag in cur.fetchall()]
    finally:
        conn.close()


def frist_verstreichen_lassen(kennung) -> None:
    """Schiebt Meldung und Frist zurueck - die 72-Stunden-Frist ist um."""
    hilfe.run(
        "UPDATE data_breaches SET reported_at = now() - interval '73 hours', "
        "notification_deadline = now() - interval '1 hour' WHERE id = %s",
        [(str(kennung),)],
    )


def frist_naeher_ruecken(kennung, stunden: int) -> None:
    hilfe.run(
        "UPDATE data_breaches SET notification_deadline = now() + make_interval(hours => %s) "
        "WHERE id = %s",
        [(stunden, str(kennung))],
    )
