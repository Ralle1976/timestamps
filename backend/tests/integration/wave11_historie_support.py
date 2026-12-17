"""Seltene Forensik-Quellen der Wave-11-Integrationstests: Vier-Augen, Stammdaten, Konten."""
from datetime import datetime, timedelta
from uuid import UUID

from psycopg2.extras import Json

from tests.integration.db_support import ADMIN_ID, TENANT_ID, USER_ID
from tests.integration.wave11_support import run


def vier_augen(*, ziel: UUID, tenant: UUID = TENANT_ID, angefordert_am: datetime) -> None:
    """Offene Vier-Augen-Anforderung (MFA-Reset) auf eine Person, gestellt am gegebenen Zeitpunkt."""
    run(
        """
        INSERT INTO vier_augen_freigaben (
            tenant_id, aktion, ziel_referenz, grund, angefordert_von, status,
            angefordert_am, ablauf_am
        ) VALUES (%s, 'mfa_reset', %s, 'Reset angeordnet', %s, 'offen', %s, %s)
        """,
        [
            (
                str(tenant),
                Json({"mitarbeiter_id": str(ziel)}),
                str(ADMIN_ID),
                angefordert_am,
                angefordert_am + timedelta(days=14),
            )
        ],
    )


def stammdaten(*, geaendert: datetime, user: UUID = USER_ID, tenant: UUID = TENANT_ID) -> None:
    """Abteilungswechsel ohne Altwert, erfasst am gegebenen Zeitpunkt."""
    run(
        """
        INSERT INTO mitarbeiter_historie (
            tenant_id, mitarbeiter_id, kategorie, aktion, neuer_wert, gueltig_ab, grund,
            actor_user_id, created_at
        ) VALUES (%s, %s, 'abteilung', 'wechsel', 'Tiefbau', '2026-03-01', 'Versetzung', %s, %s)
        """,
        [(str(tenant), str(user), str(user), geaendert)],
    )


def kontobewegung(*, erfasst: datetime, user: UUID = USER_ID, tenant: UUID = TENANT_ID) -> None:
    """Überstunden-Auszahlung, erfasst am gegebenen Zeitpunkt."""
    run(
        """
        INSERT INTO konto_bewegungen (
            tenant_id, user_id, konto_typ, vorgangsart, betrag, periode_jahr, periode_monat,
            gueltig_am, grund, actor_user_id, created_at
        ) VALUES (%s, %s, 'ueberstunden', 'auszahlung', -2.5, 2026, 3, '2026-03-31', 'Auszahlung', %s, %s)
        """,
        [(str(tenant), str(user), str(user), erfasst)],
    )
