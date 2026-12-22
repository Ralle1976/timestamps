"""Every relation and function the mounted code addresses in raw SQL must
exist in the database.

Why: three production endpoints answered 500 because their SQL named objects
that no migration ever created (find_first_tampered_entry, audit_log_chain_view)
- definitions that stood in a legacy script after the point where it stopped.
check_schema_drift.py cannot see this (it compares ORM models with table
columns) and a route sweep only covers the calls it makes.

Runs inside the backend container with the app's DATABASE_URL (read only):
    python scripts/check_sql_objects.py          -> report, exit 1 on gaps
    python scripts/check_sql_objects.py --json
"""
import ast
import asyncio
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.mounted_modules import API_MODULE, APP_DIR, mounted_modules, parse_app  # noqa: E402

# a literal is SQL when it starts with a statement keyword - docstrings and
# log lines ("Update auftrag status", "row deleted from ...") are not
STATEMENT = re.compile(r"^\s*(select|insert|update|delete|with|merge)\b", re.IGNORECASE)
RELATION = re.compile(r"\b(?:from|join|into|update|table)\s+([a-z_][a-z0-9_.]*)", re.IGNORECASE)
CTE = re.compile(r"\b([a-z_][a-z0-9_]*)\s*(?:\([^()]*\))?\s+as\s*\(", re.IGNORECASE)
CALL = re.compile(r"\b([a-z_][a-z0-9_]*)\s*\(", re.IGNORECASE)
# words that may follow FROM/JOIN/INTO/UPDATE/TABLE without naming a relation
NOT_A_RELATION = {
    "select", "only", "lateral", "values", "dual", "set", "from", "where",
    "unnest", "generate_series",
}
# words directly followed by '(' that are grammar or a type, not a function call
NOT_A_FUNCTION = {
    "in", "not", "and", "or", "on", "as", "by", "where", "then", "else", "case", "when",
    "distinct", "all", "any", "some", "from", "returning", "check", "default", "primary",
    "unique", "constraint", "index", "limit", "offset", "having", "group", "order", "asc",
    "desc", "nulls", "using", "window", "partition", "exclude", "references", "collate",
    "between", "is", "like", "ilike", "similar", "array", "row", "isnull", "notnull", "end",
    "for", "with", "union", "except", "intersect", "lateral", "tablesample", "filter", "over",
    "exists", "select", "values", "interval", "timestamp", "date", "time", "integer", "int",
    "bigint", "smallint", "text", "boolean", "numeric", "decimal", "uuid", "jsonb", "json",
    "char", "varchar", "real", "double", "bytea", "cast",
}

CATALOG = """
SELECT 'relation:' || c.relname
FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'public' AND c.relkind IN ('r', 'v', 'm', 'p', 'f')
UNION ALL
SELECT 'function:' || p.proname FROM pg_proc p
"""


def _sql_literals(tree: ast.AST):
    docstrings = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                docstrings.add(id(first.value))
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docstrings:
            if STATEMENT.match(node.value):
                yield node


def references(trees: dict, modules: set) -> dict:
    """name -> (kind, module, line) for relations and functions addressed in
    SQL string literals of the given modules."""
    found: dict = {}

    def add(name, kind, module, line):
        found.setdefault(name.lower(), (kind, module, line))

    for module in sorted(modules):
        for node in _sql_literals(trees[module]):
            literal = node.value
            ctes = {match.group(1).lower() for match in CTE.finditer(literal)}
            for match in RELATION.finditer(literal):
                name = match.group(1).rsplit(".", 1)[-1]
                if name.lower() not in ctes | NOT_A_RELATION:
                    add(name, "relation", module, node.lineno)
            for match in CALL.finditer(literal):
                name = match.group(1)
                if name.lower() not in ctes | NOT_A_FUNCTION:
                    add(name, "function", module, node.lineno)
    return found


def missing_in(referenced: dict, live: set) -> list:
    gaps = []
    for name, (kind, module, line) in sorted(referenced.items()):
        if kind == "function":
            exists = f"function:{name}" in live
        else:
            # a set-returning function may legitimately stand after FROM
            exists = bool({f"relation:{name}", f"function:{name}"} & live)
        if not exists:
            gaps.append({"name": name, "kind": kind, "module": module, "line": line})
    return gaps


async def collect(app_dir: Path = APP_DIR, root: str = API_MODULE) -> dict:
    trees, _ = parse_app(app_dir)
    used = references(trees, mounted_modules(app_dir, root))

    from sqlalchemy import text

    from app.db.database import close_db, get_engine, init_db

    await init_db()
    try:
        async with get_engine().connect() as conn:
            live = {row[0] for row in await conn.execute(text(CATALOG))}
    finally:
        await close_db()
    return {"referenced": len(used), "missing": missing_in(used, live)}


def main() -> int:
    report = asyncio.run(collect())
    if "--json" in sys.argv:
        print(json.dumps(report, ensure_ascii=False, indent=1))
    else:
        for gap in report["missing"]:
            print(f"OBJEKT FEHLT IN DER DB: {gap['kind']} {gap['name']}   ({gap['module']}:{gap['line']})")
        print(f"{report['referenced']} Relationen/Funktionen aus Roh-SQL geprueft")
        print("ERGEBNIS:", "LUECKE" if report["missing"] else "OK")
    return 1 if report["missing"] else 0


if __name__ == "__main__":
    sys.exit(main())
