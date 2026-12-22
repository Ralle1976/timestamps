"""Extraction rules of the raw SQL object gate (scripts/check_sql_objects.py)."""
import ast

from scripts.check_sql_objects import missing_in, references
from scripts.mounted_modules import mounted_modules, parse_app

SOURCE = '''
"""Update auftrag status - describes an endpoint, is not SQL."""

async def handler(text, logger):
    rows = text("SELECT id FROM zeiteintrag z JOIN mitarbeiter m ON m.id = z.user_id")
    report = text("SELECT * FROM verify_audit_log_integrity(:tenant_id)")
    latest = text("""
        WITH newest AS (SELECT max(id) AS id FROM public.audit_log)
        SELECT count(*) AS n FROM newest WHERE typ IN (SELECT typ FROM zeiteintrag)
    """)
    logger.info("rows affected: DELETE FROM kolonnen (%s)", len(rows))
    return rows, report, latest
'''


def test_extracts_relations_and_functions():
    refs = references({"app.routers.demo": ast.parse(SOURCE)}, {"app.routers.demo"})

    assert {name: kind for name, (kind, _, _) in refs.items()} == {
        "zeiteintrag": "relation",
        "mitarbeiter": "relation",
        "verify_audit_log_integrity": "relation",
        "audit_log": "relation",
        "count": "function",
        "max": "function",
    }


def test_cast_is_grammar_not_a_function():
    source = ast.parse(
        'async def handler(text):\n'
        '    return text("UPDATE plan_serien SET ressourcen_ids = CAST(:rids AS jsonb) '
        'WHERE id = CAST(:sid AS uuid)")\n'
    )
    refs = references({"app.services.demo": source}, {"app.services.demo"})

    assert {name: kind for name, (kind, _, _) in refs.items()} == {"plan_serien": "relation"}


def test_gaps():
    live = {"relation:zeiteintrag", "function:verify_audit_log_integrity", "function:count"}
    referenced = {
        "zeiteintrag": ("relation", "app.routers.demo", 3),
        "verify_audit_log_integrity": ("relation", "app.routers.demo", 4),
        "count": ("function", "app.routers.demo", 5),
        "audit_log_chain_view": ("relation", "app.routers.audit", 220),
        "find_first_tampered_entry": ("function", "app.routers.audit", 131),
    }

    assert [gap["name"] for gap in missing_in(referenced, live)] == [
        "audit_log_chain_view",
        "find_first_tampered_entry",
    ]


def test_sees_mounted_sql_only():
    trees, _ = parse_app()
    names = set(references(trees, mounted_modules()))

    assert {"audit_log_chain_view", "find_first_tampered_entry", "verify_audit_log_integrity"} <= names
    # archive router is not mounted, its database objects are not required
    assert not {"archive_old_data", "verify_archive_integrity"} & names
