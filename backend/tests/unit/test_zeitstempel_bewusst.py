"""Timestamps must not depend on the local time of the app process (#236).

asyncpg takes a naive datetime as local time of the process, and
``datetime.utcnow()`` is a UTC wall clock without a zone. A process in UTC+1
stored every Python default an hour early, and the answer carried the naive
value without ``Z`` while the following GET answered from the row with
``Z``. Production only escaped because its process runs in UTC.

Two guards: every callable default has to match the zone of its column, and
app code must not use the naive UTC helpers of ``datetime``.
"""
import ast
from datetime import datetime

import app.models  # noqa: F401 - registers every table on Base.metadata
from sqlalchemy import DateTime
from sqlalchemy.sql.elements import ClauseElement

from app.db.database import Base
from scripts.mounted_modules import APP_DIR


def _falsche_zone():
    """Callable defaults whose datetime does not match the column's zone.

    Naive on a timezone-aware column is the #236 shift; aware on a column
    without zone is rejected by asyncpg on every INSERT."""
    fehler = []
    for table in Base.metadata.sorted_tables:
        for column in table.columns:
            if not isinstance(column.type, DateTime):
                continue
            for art, default in (("default", column.default), ("onupdate", column.onupdate)):
                if default is None or not default.is_callable or isinstance(default.arg, ClauseElement):
                    continue
                wert = default.arg(None)
                if isinstance(wert, datetime) and (wert.tzinfo is not None) != bool(column.type.timezone):
                    fehler.append(
                        f"{table.name}.{column.name}: {art} returns a "
                        f"{'naive' if wert.tzinfo is None else 'zone-aware'} datetime "
                        f"for a {'zone-aware' if column.type.timezone else 'naive'} column"
                    )
    return fehler


def test_defaults_match_column_zone():
    assert _falsche_zone() == []


def _naive_now_calls(source: str, label: str = "<snippet>") -> list[str]:
    """Return 'label:line' for every naive datetime.now() call without an explicit tz.

    Tracks per-module datetime imports so SQLAlchemy's ``func.now()`` and
    unrelated ``.now()`` methods do not trigger false positives while
    ``datetime.now()``, ``dt.now()``, ``datetime.datetime.now()``, bare
    ``now()``, and ``now(None)`` / ``now(tz=None)`` are all caught (#295).
    """
    tree = ast.parse(source)
    datetime_aliases: set[str] = set()
    module_aliases: set[str] = set()
    now_aliases: set[str] = set()

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "datetime":
                    module_aliases.add(alias.asname or "datetime")
        elif isinstance(node, ast.ImportFrom) and node.module == "datetime":
            for alias in node.names:
                if alias.name == "datetime":
                    datetime_aliases.add(alias.asname or "datetime")
                elif alias.name == "now":
                    now_aliases.add(alias.asname or "now")

    def _is_datetime_now(func: ast.expr) -> bool:
        if isinstance(func, ast.Name):
            return func.id in now_aliases
        if isinstance(func, ast.Attribute) and func.attr == "now":
            target = func.value
            if isinstance(target, ast.Name) and target.id in datetime_aliases:
                return True
            if (
                isinstance(target, ast.Attribute)
                and target.attr == "datetime"
                and isinstance(target.value, ast.Name)
                and target.value.id in module_aliases
            ):
                return True
        return False

    def _is_none_expr(expr: ast.expr) -> bool:
        return isinstance(expr, ast.Constant) and expr.value is None

    hits: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not _is_datetime_now(node.func):
            continue
        has_tz_arg = bool(node.args) and not _is_none_expr(node.args[0])
        has_tz_kw = any(
            kw.arg == "tz" and not _is_none_expr(kw.value) for kw in node.keywords
        )
        if not has_tz_arg and not has_tz_kw:
            hits.append(f"{label}:{node.lineno}")
    return hits


def test_app_code_does_not_use_naive_now():
    treffer = []
    module = sorted(APP_DIR.rglob("*.py"))
    for pfad in module:
        source = pfad.read_text(encoding="utf-8")
        treffer.extend(_naive_now_calls(source, str(pfad.relative_to(APP_DIR))))

    assert len(module) > 100, f"only {len(module)} modules found below {APP_DIR}"
    assert treffer == [], (
        "datetime.now() without an explicit timezone is naive and depends on the "
        "process TZ (#295). Use datetime.now(timezone.utc) or datetime.now(ZoneInfo(...)): "
        + ", ".join(treffer)
    )


def test_naive_now_guard_catches_bad_and_allows_good():
    bad = (
        "from datetime import datetime, timezone\n"
        "import datetime as dtmod\n"
        "from datetime import datetime as dt\n"
        "a = datetime.now()\n"
        "b = dt.now()\n"
        "c = dtmod.datetime.now()\n"
        "d = datetime.now(None)\n"
        "e = datetime.now(tz=None)\n"
    )
    assert len(_naive_now_calls(bad)) == 5

    good = (
        "from datetime import datetime, timezone\n"
        "from zoneinfo import ZoneInfo\n"
        "from sqlalchemy import func\n"
        "a = datetime.now(timezone.utc)\n"
        "b = datetime.now(tz=ZoneInfo('Europe/Berlin'))\n"
        "c = func.now()\n"
    )
    assert _naive_now_calls(good) == []


def test_app_code_does_not_use_naive_utc():
    treffer = []
    module = sorted(APP_DIR.rglob("*.py"))
    for pfad in module:
        for node in ast.walk(ast.parse(pfad.read_text(encoding="utf-8"))):
            # datetime.utcnow() and a bare utcnow() after "from datetime import"
            if isinstance(node, ast.Attribute):
                name = node.attr
            elif isinstance(node, ast.Name):
                name = node.id
            else:
                continue
            if name in ("utcnow", "utcfromtimestamp"):
                treffer.append(f"{pfad.relative_to(APP_DIR)}:{node.lineno}")

    # A scan over a wrong path would be green without looking at anything.
    assert len(module) > 100, f"only {len(module)} modules found below {APP_DIR}"
    assert treffer == [], (
        "datetime.utcnow() and datetime.utcfromtimestamp() are naive; asyncpg "
        "stores a naive value as local time of the process (#236). Use "
        "datetime.now(timezone.utc) or datetime.fromtimestamp(ts, timezone.utc): "
        + ", ".join(treffer)
    )
