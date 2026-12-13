"""Prueft, ob die Test-DB vollstaendig und auf dem aktuellen Stand ist.

Getrennt vom Aufbau (schema.py), damit die Dateien klein bleiben und
die Pruefung auch ohne Aufbau benutzt werden kann.
"""
import os

# Nur Platzhalter: config.py verlangt JWT_SECRET, der Wert wird nie benutzt.
_PLACEHOLDER_SECRET = "bootstrap-placeholder-not-a-secret"


def schema_is_complete(url: str) -> bool:
    """True, wenn alle ORM-Tabellen da sind und Alembic einen Stand hat.

    Der Testlauf prueft das, bevor er loslegt: eine halb gebaute DB
    liefert sonst pro Test eine andere Fehlermeldung statt einer klaren.
    """
    import psycopg2

    try:
        conn = psycopg2.connect(
            url.replace("postgresql+asyncpg://", "postgresql://")
        )
    except Exception:
        return False
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema = 'public' AND table_type = 'BASE TABLE'"
            )
            present = {row[0] for row in cur.fetchall()}

            cur.execute("SELECT version_num FROM alembic_version")
            if cur.fetchone() is None:
                return False
    except Exception:
        return False
    finally:
        conn.close()

    return not missing_orm_tables(url, present)


def missing_orm_tables(url: str, present: set) -> list:
    """Die ORM-Tabellen, die der DB fehlen."""
    os.environ["DATABASE_URL"] = url
    os.environ.setdefault("JWT_SECRET", _PLACEHOLDER_SECRET)

    import app.models  # noqa: F401 — registriert alle Tabellen auf Base.metadata
    from app.db.database import Base

    return [name for name in Base.metadata.tables if name not in present]
