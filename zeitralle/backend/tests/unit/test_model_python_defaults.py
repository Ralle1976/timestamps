"""A Python-side default that the column's type cannot bind makes every
INSERT of that row fail at runtime - and no unit test sees it, because they
never talk to the database. tenant_settings.pause_dauer carried
default="30 minutes" on an INTERVAL column; the first real insert (saving the
minimum wage) answered 500."""
import app.models  # noqa: F401 - registers every table on Base.metadata
from sqlalchemy.sql.elements import ClauseElement

from app.db.database import Base


def _unpassende_defaults():
    """Constant Python defaults whose value does not fit the column type.
    Functions (uuid4, utcnow) and SQL expressions are not judged."""
    fehler = []
    for table in Base.metadata.sorted_tables:
        for column in table.columns:
            default = column.default
            if default is None or default.is_callable or isinstance(default.arg, ClauseElement):
                continue
            try:
                erwartet = column.type.python_type
            except NotImplementedError:
                continue
            if not isinstance(default.arg, erwartet):
                fehler.append(f"{table.name}.{column.name}: default {default.arg!r} is not a {erwartet.__name__}")
    return fehler


def test_constant_defaults():
    assert _unpassende_defaults() == []
