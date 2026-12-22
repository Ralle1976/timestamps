"""Integrationstests fuer #104 (Vorzeichen- und Saldoprüfung auf Kontobewegungen)."""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import jwt
import pytest

from app.core.config import settings
from app.core.limiter import limiter
from tests.integration.db_support import ADMIN_ID, TENANT_ID, USER_ID

pytestmark = pytest.mark.integration

JAHR = 2032


@pytest.fixture(autouse=True)
def _reset_limiter():
    limiter.reset()


def _admin_headers():
    now = datetime.now(timezone.utc)
    token = jwt.encode(
        {
            "sub": str(ADMIN_ID),
            "tenant_id": str(TENANT_ID),
            "aud": "authenticated",
            "role": "authenticated",
            "exp": int((now + timedelta(hours=1)).timestamp()),
            "iat": int(now.timestamp()),
        },
        settings.JWT_SECRET,
        algorithm=settings.JWT_ALGORITHM,
    )
    return {"Authorization": f"Bearer {token}"}


def test_ueberstunden_und_urlaub_plausibilitaet_gegen_postgres(client):
    admin = _admin_headers()

    # 1. Ueberstundenkonto: Auszahlung +500 -> 422, Auszahlung -1000 bei 0 Saldo -> 422
    r_sign = client.post(
        "/api/v1/arbeitszeitkonto/bewegungen",
        headers=admin,
        json={
            "user_id": str(USER_ID),
            "vorgangsart": "auszahlung",
            "betrag": "500.00",
            "gueltig_am": f"{JAHR}-06-01",
            "grund": "Falsches Vorzeichen",
        },
    )
    assert r_sign.status_code == 422

    r_over = client.post(
        "/api/v1/arbeitszeitkonto/bewegungen",
        headers=admin,
        json={
            "user_id": str(USER_ID),
            "vorgangsart": "auszahlung",
            "betrag": "-1000.00",
            "gueltig_am": f"{JAHR}-06-01",
            "grund": "Ueberziehung",
        },
    )
    assert r_over.status_code == 422
    assert "überschreitet" in r_over.json()["detail"]

    # Gutschrift +10 h, dann Auszahlung -6 h -> 201, weitere -5 h -> 422
    assert client.post(
        "/api/v1/arbeitszeitkonto/bewegungen",
        headers=admin,
        json={
            "user_id": str(USER_ID),
            "vorgangsart": "korrektur",
            "betrag": "10.00",
            "gueltig_am": f"{JAHR}-06-01",
            "grund": "Startsaldo Test",
        },
    ).status_code == 201

    assert client.post(
        "/api/v1/arbeitszeitkonto/bewegungen",
        headers=admin,
        json={
            "user_id": str(USER_ID),
            "vorgangsart": "auszahlung",
            "betrag": "-6.00",
            "gueltig_am": f"{JAHR}-06-02",
            "grund": "Teilauszahlung",
        },
    ).status_code == 201

    r_over2 = client.post(
        "/api/v1/arbeitszeitkonto/bewegungen",
        headers=admin,
        json={
            "user_id": str(USER_ID),
            "vorgangsart": "auszahlung",
            "betrag": "-5.00",
            "gueltig_am": f"{JAHR}-06-03",
            "grund": "Zu viel",
        },
    )
    assert r_over2.status_code == 422

    # 2. Urlaubskonto: Auszahlung +3, Verfall +2, Uebertrag -2 -> alle 422
    for art, betrag in (("auszahlung", "3.00"), ("verfall", "2.00"), ("uebertrag", "-2.00")):
        resp = client.post(
            "/api/v1/urlaubskonten/bewegungen",
            headers=admin,
            json={
                "user_id": str(USER_ID),
                "vorgangsart": art,
                "betrag": betrag,
                "gueltig_am": f"{JAHR}-06-01",
                "grund": f"Ungueltig {art}",
            },
        )
        assert resp.status_code == 422, (art, betrag, resp.text)

    # Ohne Guthaben: Auszahlung -1 Tag -> 422
    r_url_over = client.post(
        "/api/v1/urlaubskonten/bewegungen",
        headers=admin,
        json={
            "user_id": str(USER_ID),
            "vorgangsart": "auszahlung",
            "betrag": "-1.00",
            "gueltig_am": f"{JAHR}-06-01",
            "grund": "Auszahlung ohne Konto",
        },
    )
    assert r_url_over.status_code == 422

    # Konto anlegen (10 Tage) -> Auszahlung -4 Tage -> 201, Verfall -1 Tag -> 201, Uebertrag +2 -> 201
    assert client.post(
        "/api/v1/urlaubskonten",
        headers=admin,
        json={"user_id": str(USER_ID), "jahr": JAHR, "jahresanspruch_tage": 10},
    ).status_code == 201

    for art, betrag in (("auszahlung", "-4.00"), ("verfall", "-1.00"), ("uebertrag", "2.00")):
        ok = client.post(
            "/api/v1/urlaubskonten/bewegungen",
            headers=admin,
            json={
                "user_id": str(USER_ID),
                "vorgangsart": art,
                "betrag": betrag,
                "gueltig_am": f"{JAHR}-06-05",
                "grund": f"Gueltig {art}",
            },
        )
        assert ok.status_code == 201, (art, betrag, ok.text)


def _azk_buchen(client, admin, vorgangsart, betrag, gueltig_am):
    return client.post(
        "/api/v1/arbeitszeitkonto/bewegungen",
        headers=admin,
        json={
            "user_id": str(USER_ID),
            "vorgangsart": vorgangsart,
            "betrag": betrag,
            "gueltig_am": gueltig_am,
            "grund": "Nachtest #104",
        },
    )


def _urlaub_buchen(client, admin, vorgangsart, betrag, gueltig_am):
    return client.post(
        "/api/v1/urlaubskonten/bewegungen",
        headers=admin,
        json={
            "user_id": str(USER_ID),
            "vorgangsart": vorgangsart,
            "betrag": betrag,
            "gueltig_am": gueltig_am,
            "grund": "Nachtest #104",
        },
    )


def _urlaub_konto_anlegen(client, admin, jahr, **zusatz):
    resp = client.post(
        "/api/v1/urlaubskonten",
        headers=admin,
        json={"user_id": str(USER_ID), "jahr": jahr, "jahresanspruch_tage": 10, **zusatz},
    )
    assert resp.status_code == 201, resp.text


def _azk_saldo(client, admin, jahr):
    resp = client.get(
        "/api/v1/arbeitszeitkonto/uebersicht",
        headers=admin,
        params={"user_id": str(USER_ID), "jahr": jahr},
    )
    assert resp.status_code == 200, resp.text
    return Decimal(resp.json()["aktueller_saldo_stunden"])


def test_auf_null_gerundeter_betrag_wird_abgelehnt(client):
    """0,004 besteht die Pruefung 'betrag != 0', waere im Ledger aber eine Nullbuchung (CHECK)."""
    admin = _admin_headers()
    assert _azk_buchen(client, admin, "korrektur", "10.00", f"{JAHR}-01-05").status_code == 201
    _urlaub_konto_anlegen(client, admin, JAHR)

    for buchen, art, betrag in (
        (_azk_buchen, "auszahlung", "-0.001"),
        (_azk_buchen, "korrektur", "0.004"),
        (_azk_buchen, "korrektur", "0.005"),
        (_urlaub_buchen, "uebertrag", "0.004"),
        (_urlaub_buchen, "verfall", "-0.001"),
    ):
        resp = buchen(client, admin, art, betrag, f"{JAHR}-01-06")
        assert resp.status_code == 422, (art, betrag, resp.status_code, resp.text[:200])

    # uebrig bleiben nur die +10 h: keine der abgelehnten Buchungen ist im Ledger
    for pfad, erwartet in (("arbeitszeitkonto", 1), ("urlaubskonten", 0)):
        liste = client.get(
            f"/api/v1/{pfad}/bewegungen", headers=admin, params={"user_id": str(USER_ID)}
        )
        assert len(liste.json()) == erwartet, (pfad, liste.text[:200])


def test_azk_rueckdatierte_auszahlung_muss_in_jedes_spaetere_jahresende_passen(client):
    """Eine rueckdatierte Auszahlung darf keinen spaeteren Jahresstand unter null druecken."""
    admin = _admin_headers()
    vorjahr, folge, ueberfolgend = JAHR - 1, JAHR + 1, JAHR + 2
    for art, betrag, jahr in (
        ("korrektur", "100.00", vorjahr),
        ("auszahlung", "-85.00", JAHR),
        ("korrektur", "50.00", ueberfolgend),
    ):
        assert _azk_buchen(client, admin, art, betrag, f"{jahr}-06-01").status_code == 201
    # Jahresenden: vorjahr +100, JAHR +15, folge +15, ueberfolgend +65
    assert _azk_saldo(client, admin, vorjahr) == Decimal("100.00")
    assert _azk_saldo(client, admin, folge) == Decimal("15.00")

    # passt in jedes spaetere Jahresende: rueckdatiert bleibt erlaubt
    assert _azk_buchen(client, admin, "auszahlung", "-5.00", f"{vorjahr}-07-01").status_code == 201
    assert _azk_saldo(client, admin, folge) == Decimal("10.00")

    # der Tab fuer vorjahr zeigt +95 h, Ende JAHR ginge aber auf -10 h
    resp = _azk_buchen(client, admin, "auszahlung", "-20.00", f"{vorjahr}-07-02")
    assert resp.status_code == 422, resp.text
    assert (
        f"(10,00 Std, Stand Ende {JAHR})" in resp.json()["detail"]
    ), resp.json()["detail"]
    assert _azk_saldo(client, admin, folge) == Decimal("10.00")


def test_urlaub_rueckdatierte_auszahlung_weckt_verfallenen_uebertrag_nicht(client):
    """Ein Gueltigkeitsdatum vor dem Verfallstag darf den Uebertrag nicht wieder verfuegbar machen."""
    admin = _admin_headers()
    jahr = date.today().year - 1
    _urlaub_konto_anlegen(
        client, admin, jahr, uebertrag_tage=5, verfallen_am=f"{jahr}-12-30"
    )
    stand = client.get(
        "/api/v1/urlaubskonten/stand",
        headers=admin,
        params={"user_id": str(USER_ID), "jahr": jahr},
    ).json()
    assert stand["uebertrag_verfallen"] is True
    verbleibend = Decimal(str(stand["verbleibend_tage"]))

    resp = _urlaub_buchen(
        client, admin, "auszahlung", str(-(verbleibend + 5)), f"{jahr}-12-29"
    )
    assert resp.status_code == 422, resp.text
    assert "überschreitet den verfügbaren Urlaubs-Saldo" in resp.json()["detail"]


def test_urlaub_verfall_begrenzt_auf_verfuegbaren_saldo(client):
    admin = _admin_headers()
    _urlaub_konto_anlegen(client, admin, JAHR)

    for betrag, erwartet in (
        ("-11.00", 422),
        ("-4.00", 201),
        ("-7.00", 422),
        ("-6.00", 201),
        ("-1.00", 422),
    ):
        resp = _urlaub_buchen(client, admin, "verfall", betrag, f"{JAHR}-03-31")
        assert resp.status_code == erwartet, (betrag, resp.status_code, resp.text)
        if erwartet == 422:
            assert "Verfall von" in resp.json()["detail"]
            assert "überschreitet den verfügbaren Urlaubs-Saldo" in resp.json()["detail"]
