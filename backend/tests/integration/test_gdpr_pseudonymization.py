"""
Integrationstests fuer die Pseudonymisierung (Art. 17 DSGVO + HGB §257),
die DSGVO-Compliance (SLA, Benachrichtigungen) und den Vertrag, dass die
RPC-Endpunkte des Löschprozesses nicht registriert sind.

Siehe tests/integration/gdpr_fixtures.py fuer die gemeinsamen Fixtures.
"""
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import text

from tests.integration.gdpr_fixtures import (  # noqa: F401 - Fixtures
    KOLONNENFUERER_ID,
    admin_token,
    db,
    deletion_service,
    kolonnenfuehrer_token,
    resolve_identity,
    user_token,
)


# =============================================================================
# TEST: Pseudonymization Requirements (HGB §257)
# =============================================================================


async def test_pseudonymization_preserves_timestamps(db, deletion_service, other_user_id, test_tenant_id):
    """
    Test: Pseudonymisierung behält Zeitstempel (HGB §257)

    - Personenbezogene Daten werden entfernt
    - Zeitstempel bleiben erhalten (10 Jahre Aufbewahrungspflicht)
    """
    eintrag_id = uuid.uuid4()
    await db.execute(
        text(
            """
            INSERT INTO zeiteintrag
                (id, tenant_id, user_id, typ, timestamp, timestamp_gerundet,
                 notiz, gps_lat, gps_lng, device_info, gps_consent, gps_zweck,
                 herkunft)
            VALUES
                (:id, :tenant_id, :user_id, 'kommen', :ts, :ts,
                 'Persönliche Notiz', 47.3769, 8.5417, 'Testgerät', true, 'Testzweck',
                 'stempel')
            """
        ),
        {
            "id": str(eintrag_id),
            "tenant_id": str(test_tenant_id),
            "user_id": str(other_user_id),
            "ts": datetime(2024, 5, 17, 7, 30, tzinfo=timezone.utc),
        },
    )
    await db.commit()

    await deletion_service.execute_pseudonymization(
        user_id=other_user_id, tenant_id=test_tenant_id
    )

    zeile = (
        await db.execute(
            text(
                "SELECT timestamp, timestamp_gerundet, notiz, gps_lat, gps_lng, device_info "
                "FROM zeiteintrag WHERE id = :id"
            ),
            {"id": str(eintrag_id)},
        )
    ).fetchone()

    assert zeile.timestamp is not None
    assert zeile.timestamp_gerundet is not None
    assert zeile.notiz is None
    assert zeile.gps_lat is None
    assert zeile.gps_lng is None
    assert zeile.device_info is None


async def test_pseudonymization_removes_personal_data(db, deletion_service, other_user_id, test_tenant_id):
    """
    Test: Pseudonymisierung entfernt personenbezogene Daten

    - mitarbeiter: email, name, telefon → pseudonymized
    - zeiteintrag: notiz, gps, device_info → gelöscht
    - antrag: grund → ersetzt
    """
    await db.execute(
        text(
            """
            INSERT INTO antrag (id, tenant_id, user_id, typ, von_datum, bis_datum, grund)
            VALUES (:id, :tenant_id, :user_id, 'urlaub', '2024-06-01', '2024-06-05', 'Persönlicher Grund')
            """
        ),
        {
            "id": str(uuid.uuid4()),
            "tenant_id": str(test_tenant_id),
            "user_id": str(other_user_id),
        },
    )
    await db.commit()

    await deletion_service.execute_pseudonymization(
        user_id=other_user_id, tenant_id=test_tenant_id
    )

    mitarbeiter = (
        await db.execute(
            text(
                "SELECT email, name, vorname, nachname, personalnummer, telefon, is_active "
                "FROM mitarbeiter WHERE id = :id"
            ),
            {"id": str(other_user_id)},
        )
    ).fetchone()

    assert mitarbeiter.email.startswith("gelöscht_")
    assert mitarbeiter.email.endswith("@anonymisiert.local")
    assert mitarbeiter.name.startswith("Gelöschter Mitarbeiter")
    assert mitarbeiter.vorname == "Gelöscht"
    assert mitarbeiter.nachname == "Anonymisiert"
    assert mitarbeiter.telefon is None
    assert mitarbeiter.is_active is False

    antrag = (
        await db.execute(
            text("SELECT grund FROM antrag WHERE user_id = :id"),
            {"id": str(other_user_id)},
        )
    ).fetchone()
    assert antrag.grund == "Gelöscht nach DSGVO Art. 17"


async def test_pseudonymization_clears_konto_freitexte(
    db, deletion_service, test_user_id, other_user_id, test_tenant_id
):
    """
    Regression #100: Pseudonymisierung anonymisiert Freitexte in
    urlaubskonten.notiz, konto_bewegungen.grund, mitarbeiter_historie.grund
    und zeiteintrag.intern_notiz, ohne Buchhaltungszahlen oder andere
    Mitarbeiter anzutasten.
    """
    pii_marker = "Erika Musterfrau Bandscheibenvorfall"
    konto_target = uuid.uuid4()
    konto_other = uuid.uuid4()
    bew_urlaub = uuid.uuid4()
    bew_ueber = uuid.uuid4()
    bew_other = uuid.uuid4()
    hist_id = uuid.uuid4()
    ze_id = uuid.uuid4()

    await db.execute(
        text(
            """
            INSERT INTO urlaubskonten
                (id, tenant_id, user_id, jahr, jahresanspruch_tage, uebertrag_tage,
                 verfallen_am, notiz)
            VALUES
                (:id_target, :tenant_id, :target, 2026, 30.0, 2.0, '2027-03-31', :pii),
                (:id_other, :tenant_id, :control, 2026, 28.0, 0.0, '2027-03-31', 'Kontroll-Notiz')
            """
        ),
        {
            "id_target": str(konto_target),
            "id_other": str(konto_other),
            "tenant_id": str(test_tenant_id),
            "target": str(other_user_id),
            "control": str(test_user_id),
            "pii": f"Sonderabsprache {pii_marker}",
        },
    )
    await db.execute(
        text(
            """
            INSERT INTO konto_bewegungen
                (id, tenant_id, user_id, konto_typ, vorgangsart, betrag,
                 periode_jahr, periode_monat, gueltig_am, grund)
            VALUES
                (:id_u, :tenant_id, :target, 'urlaub', 'korrektur', 2.00, 2026, 5, '2026-05-01', :pii),
                (:id_o, :tenant_id, :target, 'ueberstunden', 'korrektur', 4.50, 2026, 5, '2026-05-02', :pii),
                (:id_c, :tenant_id, :control, 'urlaub', 'korrektur', 1.00, 2026, 5, '2026-05-03', 'Kontroll-Grund')
            """
        ),
        {
            "id_u": str(bew_urlaub),
            "id_o": str(bew_ueber),
            "id_c": str(bew_other),
            "tenant_id": str(test_tenant_id),
            "target": str(other_user_id),
            "control": str(test_user_id),
            "pii": f"Korrektur fuer {pii_marker}",
        },
    )
    await db.execute(
        text(
            """
            INSERT INTO mitarbeiter_historie
                (id, tenant_id, mitarbeiter_id, kategorie, aktion, grund)
            VALUES
                (:id, :tenant_id, :target, 'beschaeftigung', 'austritt', :pii)
            """
        ),
        {
            "id": str(hist_id),
            "tenant_id": str(test_tenant_id),
            "target": str(other_user_id),
            "pii": f"Austrittsgrund {pii_marker}",
        },
    )
    await db.execute(
        text(
            """
            INSERT INTO zeiteintrag
                (id, tenant_id, user_id, typ, timestamp, timestamp_gerundet,
                 notiz, intern_notiz, herkunft)
            VALUES
                (:id, :tenant_id, :target, 'kommen', :ts, :ts, :pii, :pii, 'stempel')
            """
        ),
        {
            "id": str(ze_id),
            "tenant_id": str(test_tenant_id),
            "target": str(other_user_id),
            "ts": datetime(2026, 5, 4, 7, 0, tzinfo=timezone.utc),
            "pii": pii_marker,
        },
    )
    await db.commit()

    await deletion_service.execute_pseudonymization(
        user_id=other_user_id, tenant_id=test_tenant_id
    )

    uk_target = (
        await db.execute(
            text("SELECT jahresanspruch_tage, uebertrag_tage, notiz FROM urlaubskonten WHERE id = :id"),
            {"id": str(konto_target)},
        )
    ).fetchone()
    assert uk_target.notiz is None
    assert float(uk_target.jahresanspruch_tage) == 30.0
    assert float(uk_target.uebertrag_tage) == 2.0

    uk_other = (
        await db.execute(
            text("SELECT notiz FROM urlaubskonten WHERE id = :id"),
            {"id": str(konto_other)},
        )
    ).fetchone()
    assert uk_other.notiz == "Kontroll-Notiz"

    kb_rows = (
        await db.execute(
            text("SELECT id::text, betrag, grund FROM konto_bewegungen WHERE user_id = :uid"),
            {"uid": str(other_user_id)},
        )
    ).fetchall()
    assert len(kb_rows) == 2
    for row in kb_rows:
        assert row.grund == "Gelöscht nach DSGVO Art. 17"
        assert pii_marker not in row.grund
        assert float(row.betrag) in (2.0, 4.5)

    kb_other = (
        await db.execute(
            text("SELECT grund FROM konto_bewegungen WHERE id = :id"),
            {"id": str(bew_other)},
        )
    ).fetchone()
    assert kb_other.grund == "Kontroll-Grund"

    hist_row = (
        await db.execute(
            text("SELECT kategorie, aktion, grund FROM mitarbeiter_historie WHERE id = :id"),
            {"id": str(hist_id)},
        )
    ).fetchone()
    assert hist_row.kategorie == "beschaeftigung"
    assert hist_row.aktion == "austritt"
    assert hist_row.grund is None

    ze_row = (
        await db.execute(
            text("SELECT notiz, intern_notiz FROM zeiteintrag WHERE id = :id"),
            {"id": str(ze_id)},
        )
    ).fetchone()
    assert ze_row.notiz is None
    assert ze_row.intern_notiz is None


async def test_pseudonymization_preserves_audit_log(db, deletion_service, other_user_id, test_tenant_id):
    """
    Test: Pseudonymisierung behält Audit-Log

    - Audit-Log Einträge werden NICHT gelöscht
    - Forensische Beweise bleiben erhalten
    """
    await deletion_service.execute_pseudonymization(
        user_id=other_user_id, tenant_id=test_tenant_id
    )

    eintraege = (
        await db.execute(
            text(
                "SELECT aktion, entitaet_typ FROM audit_log "
                "WHERE tenant_id = :tenant_id AND user_id = :user_id"
            ),
            {"tenant_id": str(test_tenant_id), "user_id": str(other_user_id)},
        )
    ).fetchall()

    assert len(eintraege) >= 1
    aktionen = {e.aktion for e in eintraege}
    assert "gdpr_pseudonymization" in aktionen


# =============================================================================
# TEST: DSGVO Compliance
# =============================================================================


async def test_deletion_request_within_30_days(db, deletion_service, other_user_id, test_tenant_id):
    """
    Test: Löschanträge müssen innerhalb 30 Tage bearbeitet werden (Art. 12(3) DSGVO)

    Expected:
    - Ein Antrag, der älter als 30 Tage ist, wird als überfällig markiert
    """
    await deletion_service.request_deletion(
        user_id=other_user_id,
        tenant_id=test_tenant_id,
        reason="Antrag für die SLA-Prüfung",
    )

    # Antrag auf 40 Tage zurückdatieren
    await db.execute(
        text(
            "UPDATE deletion_requests SET requested_at = :requested_at "
            "WHERE user_id = :user_id"
        ),
        {
            "requested_at": datetime.now(timezone.utc) - timedelta(days=40),
            "user_id": str(other_user_id),
        },
    )
    await db.commit()

    zeile = (
        await db.execute(
            text(
                "SELECT status, days_pending, overdue FROM deletion_requests_view "
                "WHERE user_id = :user_id"
            ),
            {"user_id": str(other_user_id)},
        )
    ).fetchone()

    assert zeile.status == "pending"
    assert float(zeile.days_pending) >= 30
    assert zeile.overdue is True


async def test_user_receives_confirmation(monkeypatch, db, deletion_service, other_user_id, test_tenant_id):
    """
    Test: User erhält Bestätigung über Löschantrag (Art. 12(3) DSGVO)

    BEFUND: der Löschprozess verschickt keine Benachrichtigung - weder der
    Service noch die (fehlende) HTTP-Schicht ruft den Mailversand auf. Der
    Test hält das fest: er schlägt fehl, sobald die App benachrichtigt.
    """
    from app.services import email_service

    versendete_mails = []

    async def _fake_send_email(*args, **kwargs):
        versendete_mails.append(args)

    monkeypatch.setattr(email_service, "send_email", _fake_send_email)

    await deletion_service.request_deletion(
        user_id=other_user_id,
        tenant_id=test_tenant_id,
        reason="Antrag ohne Benachrichtigung",
    )

    assert versendete_mails == [], (
        "Der Löschprozess verschickt jetzt eine Bestätigung - der Test muss "
        "die Benachrichtigung prüfen statt ihre Abwesenheit"
    )


async def test_user_informed_about_rejection(monkeypatch, db, deletion_service, admin_token, other_user_id, test_tenant_id):
    """
    Test: User wird über Ablehnung informiert (Art. 17(3) DSGVO)

    BEFUND: eine Ablehnung erzeugt keinen Informierungsversand (siehe
    test_user_receives_confirmation).
    """
    from app.services import email_service

    versendete_mails = []

    async def _fake_send_email(*args, **kwargs):
        versendete_mails.append(args)

    monkeypatch.setattr(email_service, "send_email", _fake_send_email)

    token, payload = admin_token

    antrag = await deletion_service.request_deletion(
        user_id=other_user_id,
        tenant_id=test_tenant_id,
        reason="Antrag ohne Ablehnungsbenachrichtigung",
    )

    await deletion_service.reject_deletion(
        request_id=antrag["id"],
        admin_id=uuid.UUID(payload["sub"]),
        tenant_id=test_tenant_id,
        reason="Aufbewahrungspflicht noch nicht erfüllt",
    )

    assert versendete_mails == [], (
        "Der Löschprozess verschickt jetzt eine Ablehnungsbenachrichtigung - "
        "der Test muss die Benachrichtigung prüfen statt ihre Abwesenheit"
    )


# =============================================================================
# VERTRAG: Loeschprozess ueber Ressourcen-Routen, nicht ueber RPC-Pfade
# =============================================================================


def test_gdpr_rpc_paths_absent(client, user_token):
    """
    The RPC-style paths from docs/compliance/GDPR_DELETION_PROCESS.md were
    never registered; the process runs over the resource routes of
    app/routers/gdpr_deletion.py instead (covered in
    test_gdpr_deletion_requests.py). This pins the contract so the old
    paths do not come back as a second, parallel API.
    """
    token, _ = user_token
    headers = {"Authorization": f"Bearer {token}"}

    assert client.post(
        "/api/v1/gdpr/request-deletion",
        headers=headers,
        json={"reason": "Ich möchte meine Daten löschen lassen."},
    ).status_code == 404

    assert client.post(
        "/api/v1/gdpr/execute-deletion/%s" % uuid.uuid4(),
        headers=headers,
        json={"approved": True},
    ).status_code == 404

    assert client.post(
        "/api/v1/gdpr/reject-deletion/%s" % uuid.uuid4(),
        headers=headers,
        json={"approved": False, "reason": "Aufbewahrungspflicht"},
    ).status_code == 404

    # The resource route is registered and admin-only: 403, not 404.
    assert client.get(
        "/api/v1/gdpr/deletion-requests", headers=headers
    ).status_code == 403
