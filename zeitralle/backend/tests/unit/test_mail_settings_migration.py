"""The mail settings migration adds six columns and one constraint to
tenant_settings and takes exactly those back."""
import importlib.util
from pathlib import Path

import pytest

MIGRATION = next((Path(__file__).resolve().parents[2] / "migrations" / "versions").glob("d4e5f6a7b8c9_*.py"))
SPALTEN = ["smtp_host", "smtp_port", "smtp_user", "smtp_password_enc", "smtp_from", "smtp_security"]


@pytest.fixture(scope="module")
def migration():
    spec = importlib.util.spec_from_file_location("mail_settings_migration", MIGRATION)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_upgrade(migration):
    statements = migration.upgrade_statements()

    assert [s.split("ADD COLUMN IF NOT EXISTS ")[1].split(" ")[0] for s in statements[:6]] == SPALTEN
    assert all(s.startswith("ALTER TABLE tenant_settings") for s in statements)
    assert "DROP CONSTRAINT IF EXISTS check_smtp_security_values" in statements[6]
    assert "smtp_security IN ('starttls', 'ssl', 'none')" in statements[7]
    # the password column is text, nullable, without a default
    assert "smtp_password_enc TEXT" in statements[3] and "NOT NULL" not in statements[3]


def test_downgrade(migration, monkeypatch):
    ausgefuehrt = []
    monkeypatch.setattr(migration.op, "execute", ausgefuehrt.append)

    migration.downgrade()

    assert ausgefuehrt[0].startswith("ALTER TABLE tenant_settings DROP CONSTRAINT IF EXISTS check_smtp_security_values")
    assert [s.split()[-1].rstrip(";") for s in ausgefuehrt[1:]] == SPALTEN[::-1]


def test_second_run_is_harmless(migration):
    # the rehearsal applies the migration to a copy that may already carry parts of it
    statements = migration.upgrade_statements()
    assert all("IF NOT EXISTS" in s or "IF EXISTS" in s or s.startswith("ALTER TABLE tenant_settings ADD CONSTRAINT")
               for s in statements)
