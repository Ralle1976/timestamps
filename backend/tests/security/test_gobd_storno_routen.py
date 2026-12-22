"""GoBD: the immutable ledgers are never deleted, only stornoed with a reason.

Read from the app the way it serves it, this file proves for the DELETE
operations under the immutable prefixes:

* they are exactly the three storno routes;
* each demands a reason of at least five characters and an admin;
* in the handler source a storno service call carries the reason, nothing
  deletes or purges, and the audit entry stands before the first commit.

Not proven here: that the service behind the call keeps the row. That is
tested against the real database in
tests/integration/test_gobd_storno_erhaelt_die_zeile.py. Writing routes other
than DELETE under these prefixes are not ruled by this file.

The operations are read the way the app serves them. A walk over app.routes
with isinstance(route, APIRoute) only sees the top level since FastAPI 0.137;
it reported nothing while the storno routes existed.
"""
import ast
import inspect
import re

from app.core.config import settings
from app.main import app
from tests.route_contexts import operations

API = settings.API_V1_PREFIX
UNVERAENDERLICH = ("audit", "monatsabschluesse", "aussendienst", "zeitbuchungen", "arbeitsunfaelle")
# path -> (handler, audit action); the site reports are served under /aussendienst
STORNOS = {
    f"{API}/zeitbuchungen/{{buchung_id}}": ("storno_zeitbuchung", "storno_zeitbuchung"),
    f"{API}/aussendienst/regieberichte/{{bericht_id}}": ("storno_regiebericht", "regiebericht_storniert"),
    f"{API}/arbeitsunfaelle/{{unfall_id}}": ("storno_arbeitsunfall", "arbeitsunfall_storniert"),
}
_LOESCH_SQL = re.compile(r"\b(DELETE\s+FROM|TRUNCATE)\b", re.IGNORECASE)


def _unter_unveraenderlich(pfad):
    return any(pfad == f"{API}/{p}" or pfad.startswith(f"{API}/{p}/") for p in UNVERAENDERLICH)


def _loeschen():
    """DELETE operations under the immutable prefixes, in serving order."""
    return [op for op in operations(app) if op.method == "DELETE" and _unter_unveraenderlich(op.path)]


def _rumpf(endpoint):
    """Nodes of the handler body. The decorators are left out: @router.delete
    is the route, not a deletion."""
    tree = ast.parse(inspect.getsource(inspect.unwrap(endpoint)))
    return [node for anweisung in tree.body[0].body for node in ast.walk(anweisung)]


def _aufrufe(nodes, attr):
    """Calls written as ``<irgendwas>.attr(...)``."""
    return [
        node for node in nodes if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
        and node.func.attr == attr
    ]


def _konstanten(call, keyword):
    return {kw.value.value for kw in call.keywords if kw.arg == keyword and isinstance(kw.value, ast.Constant)}


def test_loeschen_gibt_es_nur_als_storno():
    """The set is pinned: a DELETE route under these prefixes has to be decided
    here, it cannot slip in."""
    gefunden = {op.path: op.name for op in _loeschen()}
    assert gefunden == {pfad: handler for pfad, (handler, _) in STORNOS.items()}


def test_storno_verlangt_grund_und_admin():
    schema = app.openapi()
    for op in _loeschen():
        parameter = {p["name"]: p for p in schema["paths"][op.path]["delete"]["parameters"]}
        grund = parameter.get("grund")
        assert grund and grund["in"] == "query" and grund["required"] is True, op.path
        assert grund["schema"]["minLength"] >= 5, op.path
        assert op.guards[0] == "require_admin", op.path


def test_storno_geht_durch_den_dienst():
    """The handler hands the row to exactly one storno call of a service, with
    the reason. A handler that removed the row itself has no such call."""
    for op in _loeschen():
        storno = [
            node
            for node in _rumpf(op.endpoint)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
            and node.func.attr.startswith("storn")
        ]
        assert len(storno) == 1, op.path
        assert any(kw.arg == "grund" for kw in storno[0].keywords), op.path


def test_storno_loescht_nichts_im_handler():
    """No delete, no purge and no DELETE statement in the handler itself."""
    for op in _loeschen():
        nodes = _rumpf(op.endpoint)
        aufgerufen = {node.func.attr for node in nodes if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)}
        assert not aufgerufen & {"delete", "purge"}, op.path
        texte = " ".join(
            node.value for node in nodes if isinstance(node, ast.Constant) and isinstance(node.value, str)
        )
        assert not _LOESCH_SQL.search(texte), op.path


def test_storno_schreibt_einen_audit_eintrag_vor_dem_commit():
    """In the handler source the audit entry stands before the first commit; a
    commit that came first would end the transaction without the entry."""
    for op in _loeschen():
        nodes = _rumpf(op.endpoint)
        logs = [
            node
            for node in _aufrufe(nodes, "log")
            if isinstance(node.func.value, ast.Call) and getattr(node.func.value.func, "id", None) == "AuditRepo"
        ]
        commits = _aufrufe(nodes, "commit")
        assert len(logs) == 1 and commits, op.path
        assert STORNOS[op.path][1] in _konstanten(logs[0], "aktion"), op.path
        assert logs[0].lineno < min(commit.lineno for commit in commits), op.path
