"""Guards for the optical UI variants: enum, service catalogue, CHECK constraint and
migration must know the same values. Pydantic only validates the enum - a value the
database does not know fails on the first INSERT with an IntegrityError (500)."""
import importlib.util
import re
from pathlib import Path

from app.models.tenant import TenantSettings
from app.schemas.settings import UiVariant
from app.services.branding_service import DEFAULT_UI_VARIANT, UI_VARIANTS

VERSIONS = Path(__file__).resolve().parents[2] / "migrations" / "versions"
NEW_VARIANT = "brushed_graphite"
CHECK_NAME = "check_ui_variant_values"


def _constraint_values(name: str) -> set[str]:
    constraint = next(
        c for c in TenantSettings.__table__.constraints if getattr(c, "name", None) == name
    )
    return set(re.findall(r"'(\w+)'", str(constraint.sqltext)))


def _load_migration(revision: str):
    path = next(VERSIONS.glob(f"{revision}_*.py"))
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_enum_matches_check_constraint():
    assert {v.value for v in UiVariant} == _constraint_values(CHECK_NAME)


def test_enum_matches_catalogue():
    assert {v.value for v in UiVariant} == set(UI_VARIANTS)


def test_default_is_werkbank_klar():
    assert DEFAULT_UI_VARIANT is UiVariant.WERKBANK_KLAR


def test_migration_statements():
    """String guard only: the SQL itself runs in the e2e smoke against a real database."""
    migration = _load_migration("c8d9e0f1a2b3")

    assert migration.down_revision == "b7c8d9e0f1a2"
    assert any(
        f"'{NEW_VARIANT}'" in stmt and f"ADD CONSTRAINT {CHECK_NAME}" in stmt
        for stmt in migration._UPGRADE_STATEMENTS
    )

    # The old constraint is narrower: rows carrying the new value must be reset first.
    reset, *remaining = migration._DOWNGRADE_STATEMENTS
    assert reset == (
        f"UPDATE tenant_settings SET ui_variant = 'werkbank_klar' WHERE ui_variant = '{NEW_VARIANT}';"
    )
    assert all(f"'{NEW_VARIANT}'" not in stmt for stmt in remaining)
