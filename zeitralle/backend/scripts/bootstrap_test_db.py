"""Baut die Test-Datenbank des Backends reproduzierbar auf.

Warum es das braucht
--------------------
Die Modelle sprechen PostgreSQL (JSONB, INET, UUID, generierte Spalten),
SQLite ist fuer die Integrationstests damit keine Option. Bisher wurde die
Test-DB von Hand gebaut: Basisschema per SQL-Skript, Alembic-Kette obendrauf,
und die Tabellen, die nur das ORM kennt, per create_all. Folge: die
Integrationstests liefen mit "Database not initialized" und "relation does
not exist" gegen eine unvollstaendige DB, bis jemand sie von Hand
nachgezogen hat.

Dieses Skript baut dieselbe DB jedes Mal neu:

  1. Rolle + Datenbank (idempotent)
  2. handgeschriebenes Basisschema (das SQL von vor Alembic)
  3. Alembic-Kette bis head
  4. Base.metadata.create_all() fuer die Tabellen, die keine Migration kennt

Jeder Schritt wird in `_bootstrap_steps` vermerkt - ein zweiter Lauf macht
nur noch das Fehlende. `--reset` wirft die Datenbank weg und baut neu.

Aufruf (aus zeitralle/backend):
    python scripts/bootstrap_test_db.py
    python scripts/bootstrap_test_db.py --reset
    python scripts/bootstrap_test_db.py --url postgresql://user:pw@host:5432/db

Die Testsuite ruft denselben Code ueber tests/conftest.py - `pytest
tests/integration/` laeuft damit ohne Handarbeit.
"""
import argparse
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]

if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from scripts.testdb import bootstrap, default_url  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Baut die Test-Datenbank auf.")
    parser.add_argument(
        "--url",
        default=default_url(),
        help="Ziel-Datenbank (default: TEST_DATABASE_URL oder lokale Test-DB)",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Datenbank vorher verwerfen und komplett neu bauen",
    )
    args = parser.parse_args()

    bootstrap(args.url, reset=args.reset)


if __name__ == "__main__":
    main()
