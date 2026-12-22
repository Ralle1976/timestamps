"""Szenario und Helfer der Kolonnenkreis-Tests (GitHub #216).

Das Szenario des Tickets in echtem PostgreSQL: Kolonne Sued kennt ihre Leute
nur ueber kolonne_mitglied, die Alt-Spalte der Stammsaetze bleibt leer
(Anlage mit ist_haupt=false). Die Tests stehen in
test_urlaubskonten_kolonnenkreis.py.
"""
from datetime import UTC, datetime, timedelta
from uuid import UUID

import jwt

from app.core.config import settings
from tests.integration.db_support import TENANT_ID, USER_ID
from tests.integration.wave11_support import person_anlegen, run

SUED_ID = UUID("dddddddd-0000-4000-8000-000000000001")
NORD_ID = UUID("dddddddd-0000-4000-8000-000000000002")
KOLLEGE_A_ID = UUID("dddddddd-0000-4000-8000-000000000011")
KOLLEGE_B_ID = UUID("dddddddd-0000-4000-8000-000000000012")
VERTRETERIN_ID = UUID("dddddddd-0000-4000-8000-000000000013")
NEBEN_ID = UUID("dddddddd-0000-4000-8000-000000000014")
FRUEHER_ID = UUID("dddddddd-0000-4000-8000-000000000015")
ALT_1_ID = UUID("dddddddd-0000-4000-8000-000000000021")
ALT_2_ID = UUID("dddddddd-0000-4000-8000-000000000022")
FUEHRER_ID = UUID("dddddddd-0000-4000-8000-000000000023")
HANS_ID = UUID("dddddddd-0000-4000-8000-000000000024")
ANTRAG_ID = UUID("dddddddd-0000-4000-8000-000000000031")
ZEITRAUM = "?von=2026-12-14&bis=2026-12-18"
MATRIX = f"/api/v1/urlaubskonten/matrix{ZEITRAUM}"
PRUEFUNG = f"/api/v1/urlaubskonten/kollisionen{ZEITRAUM}"

SUED_LEUTE = {"Testperson", "Anton Abwesend", "Berta Beurlaubt", "Vera Vertretung"}


def urlaub(nummer: int, user_id: UUID, von: str, bis: str, status: str = "genehmigt") -> UUID:
    antrag_id = UUID(int=ANTRAG_ID.int + nummer)
    run(
        "INSERT INTO antrag (id, tenant_id, user_id, typ, status, von_datum, bis_datum)"
        " VALUES (%s, %s, %s, 'urlaub', %s, %s, %s)",
        [(str(antrag_id), str(TENANT_ID), str(user_id), status, von, bis)],
    )
    return antrag_id


def person(user_id: UUID, name: str) -> str:
    email = f"test.{name.split()[0].lower()}@testbetrieb.de"
    person_anlegen(user_id, tenant=TENANT_ID, email=email, name=name)
    return email


def headers(user_id: UUID, email: str) -> dict:
    """Token einer Person; Rolle und Mandant liest die API aus der mitarbeiter-Zeile."""
    now = datetime.now(UTC)
    token = jwt.encode(
        {
            "sub": str(user_id),
            "tenant_id": str(TENANT_ID),
            "email": email,
            "role": "authenticated",
            "aud": "authenticated",
            "exp": int((now + timedelta(hours=1)).timestamp()),
            "iat": int(now.timestamp()),
        },
        settings.JWT_SECRET,
        algorithm=settings.JWT_ALGORITHM,
    )
    return {"Authorization": f"Bearer {token}"}


def szenario_anlegen() -> None:
    """Das Szenario des Tickets: Kolonne Sued kennt ihre Leute nur ueber
    kolonne_mitglied, die Alt-Spalte der Stammsaetze bleibt leer (Anlage mit
    ist_haupt=false). Zwei Personen haben Urlaub 15.-16. bzw. 14.-15.12.2026,
    die Vertreterin der pruefenden Person 16.-18.12.2026."""
    for kolonne_id, name in ((SUED_ID, "Kolonne Sued"), (NORD_ID, "Kolonne Nord")):
        run(
            "INSERT INTO kolonnen (id, tenant_id, name) VALUES (%s, %s, %s)",
            [(str(kolonne_id), str(TENANT_ID), name)],
        )
    for user_id, name in (
        (KOLLEGE_A_ID, "Anton Abwesend"),
        (KOLLEGE_B_ID, "Berta Beurlaubt"),
        (VERTRETERIN_ID, "Vera Vertretung"),
    ):
        person(user_id, name)
    run(
        "INSERT INTO kolonne_mitglied (tenant_id, kolonne_id, user_id) VALUES (%s, %s, %s)",
        [
            (str(TENANT_ID), str(SUED_ID), str(user))
            for user in (USER_ID, KOLLEGE_A_ID, KOLLEGE_B_ID, VERTRETERIN_ID)
        ],
    )
    urlaub(1, KOLLEGE_A_ID, "2026-12-15", "2026-12-16")
    urlaub(2, KOLLEGE_B_ID, "2026-12-14", "2026-12-15")
    urlaub(3, VERTRETERIN_ID, "2026-12-16", "2026-12-18")
    run(
        "INSERT INTO urlaubskonten"
        " (tenant_id, user_id, jahr, jahresanspruch_tage, verfallen_am, vertreter_id)"
        " VALUES (%s, %s, 2026, 30, '2027-03-31', %s)",
        [(str(TENANT_ID), str(USER_ID), str(VERTRETERIN_ID))],
    )


def kollisionen(daten: dict) -> list:
    return [
        (k["datum"], k["kolonne_name"], sorted(k["mitarbeiter_namen"])) for k in daten["kollisionen"]
    ]


def zeilennamen(daten: dict) -> set:
    return {zeile["name"] for zeile in daten["zeilen"]}


def namen(eintraege: list) -> list:
    return [eintrag["name"] for eintrag in eintraege]
