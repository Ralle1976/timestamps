"""Contract of the /urlaubskonten router family, pinned before the #228 split.

The split moves the self-service handlers into their own module. What the
client sees must not change: per operation the handler, the module it lives
in, the RBAC dependency chain, the status code, the response model, the rate
limit bucket, tags and security. Everything is read from the real app, so a
router dropped from app/api/v1/api.py fails here as well.
"""
import ast
import inspect
import typing
from pathlib import Path

from app.core.config import settings
from app.main import app
from tests.route_contexts import operations

PREFIX = f"{settings.API_V1_PREFIX}/urlaubskonten"
SELBST, ADMIN, LEDGER = "get_current_user", "require_admin", "_require_urlaub_bewegung_schreiber"
KONTO = "KontoMitStandResponse"
TAGS = ("Urlaubskonten (MS 12)", "Urlaubskonten")
SPLIT = {"urlaubskonten_abfragen", "urlaubskonten"}

# (method, path under the prefix) -> handler, router module, status, response model, guard
VERTRAG = {
    ("GET", "/me"): ("get_mein_konto", "urlaubskonten_abfragen", 200, KONTO, SELBST),
    ("GET", "/kollisionen"): (
        "get_kollisionen", "urlaubskonten_abfragen", 200, "list[KollisionResponse]", SELBST,
    ),
    ("GET", "/matrix"): (
        "get_abwesenheits_matrix", "urlaubskonten_abfragen", 200, "AbwesenheitsMatrixResponse", SELBST,
    ),
    ("GET", ""): ("get_konten", "urlaubskonten", 200, f"list[{KONTO}]", ADMIN),
    ("POST", ""): ("create_konto", "urlaubskonten", 201, KONTO, ADMIN),
    ("PATCH", "/{konto_id}"): ("update_konto", "urlaubskonten", 200, KONTO, ADMIN),
    ("GET", "/stand"): (
        "get_urlaubskonto_stand", "urlaubskonten_bewegungen", 200, "KontoStandDetails", SELBST,
    ),
    ("GET", "/bewegungen"): (
        "list_urlaub_bewegungen", "urlaubskonten_bewegungen", 200, "list[KontoBewegungResponse]", SELBST,
    ),
    ("POST", "/bewegungen"): (
        "create_urlaub_bewegung", "urlaubskonten_bewegungen", 201, "KontoBewegungResponse", LEDGER,
    ),
    ("POST", "/bewegungen/{bewegung_id}/storno"): (
        "storno_urlaub_bewegung", "urlaubskonten_bewegungen", 201, "KontoBewegungResponse", LEDGER,
    ),
}

# Key of the @limiter.limit(RATE_LIMITS[...]) decorator above the handler. The
# limit string behind the key is app-wide (app/core/rate_limits.py), not read here
LIMIT = {
    ("GET", "/me"): "history",
    ("GET", "/kollisionen"): "history",
    ("GET", "/matrix"): "history",
    ("GET", ""): "history",
    ("POST", ""): "create",
    ("PATCH", "/{konto_id}"): "update",
    ("GET", "/stand"): "history",
    ("GET", "/bewegungen"): "history",
    ("POST", "/bewegungen"): "create",
    ("POST", "/bewegungen/{bewegung_id}/storno"): "create",
}

# Line ceilings at the measured size of the split (may only sink). The ledger
# module urlaubskonten_bewegungen.py is not part of the split and stays free.
ZEILEN_DECKEL = {
    "urlaubskonten_common.py": 114,
    "urlaubskonten_abfragen.py": 147,
    "urlaubskonten.py": 268,
}


def _familie(target=app):
    """(method, path) -> Operation, for this family only (not /urlaubskonten_something)."""
    prefix = f"{settings.API_V1_PREFIX}/urlaubskonten"
    return {
        (op.method, op.path): op
        for op in operations(target)
        if op.path == prefix or op.path.startswith(prefix + "/")
    }


def _modell(response_model):
    if typing.get_origin(response_model) is list:
        return f"list[{typing.get_args(response_model)[0].__name__}]"
    return response_model.__name__


def _limit_bucket(endpoint):
    tree = ast.parse(inspect.getsource(inspect.unwrap(endpoint)))
    for deko in tree.body[0].decorator_list:
        if (
            isinstance(deko, ast.Call)
            and isinstance(deko.func, ast.Attribute)
            and deko.func.attr == "limit"
            and isinstance(deko.args[0], ast.Subscript)
        ):
            return deko.args[0].slice.value
    return None


def test_vertrag_je_operation():
    familie = _familie()
    assert set(familie) == {(m, PREFIX + p) for m, p in VERTRAG}, "Operationen gekommen oder verloren"
    for (method, suffix), (handler, modul, status, modell, waechter) in VERTRAG.items():
        op = familie[(method, PREFIX + suffix)]
        ist = (
            op.name,
            op.endpoint.__module__.rsplit(".", 1)[-1],
            op.status_code,
            _modell(op.response_model),
            op.guards,
        )
        assert ist == (handler, modul, status, modell, (waechter, "get_current_tenant_id", "get_db")), (
            f"{method} {PREFIX + suffix}"
        )
        assert op.tags == TAGS, f"{method} {PREFIX + suffix}"


def test_jede_operation_verlangt_ein_bearer_token():
    schema = app.openapi()
    for method, suffix in VERTRAG:
        assert schema["paths"][PREFIX + suffix][method.lower()]["security"] == [{"HTTPBearer": []}]


def test_limit_bucket_je_operation():
    familie = _familie()
    assert set(LIMIT) == set(VERTRAG)
    for method, suffix in VERTRAG:
        assert _limit_bucket(familie[(method, PREFIX + suffix)].endpoint) == LIMIT[(method, suffix)], (
            f"{method} {PREFIX + suffix}"
        )


def test_eine_rbac_klasse_je_split_modul():
    """Rule for new routes: one RBAC class per module of the split. The ledger is not
    part of the split; it reads for everyone signed in and writes for ledger writers."""
    je_modul = {}
    for op in _familie().values():
        modul = op.endpoint.__module__.rsplit(".", 1)[-1]
        if modul in SPLIT:
            je_modul.setdefault(modul, set()).add(op.guards[0])
    verstoss = {m: sorted(k) for m, k in je_modul.items() if len(k) > 1}
    assert not verstoss, f"Modul des Splits mit mehreren RBAC-Klassen: {verstoss}"


def test_zeilendeckel_der_familie():
    routers = Path(__file__).resolve().parents[2] / "app" / "routers"
    assert set(ZEILEN_DECKEL) <= {p.name for p in routers.glob("urlaubskonten*.py")}
    zeilen = {
        name: len((routers / name).read_text(encoding="utf-8").splitlines())
        for name in ZEILEN_DECKEL
        if (routers / name).exists()
    }
    zu_gross = {n: z for n, z in zeilen.items() if z > ZEILEN_DECKEL[n]}
    assert not zu_gross, f"ueber dem Deckel (darf nur sinken): {zu_gross}"


def test_harness_dient_jede_operation():
    """The HTTP harness serves what the app serves, with the same handlers. A router
    the harness forgets turns its tests into 404 checks that pass for the wrong
    reason."""
    from tests.unit.urlaubskonten_fixtures import baue_app

    harness = _familie(baue_app())
    assert set(harness) == set(_familie()), "Operationen im Harness gekommen oder verloren"
    for schluessel, op in _familie().items():
        assert harness[schluessel].endpoint is op.endpoint, schluessel
