"""Regression guard: no mounted router may instantiate a Pydantic response model
missing required fields (e.g. created_at/updated_at from TimestampSchema).

Prevents live 500 ValidationErrors like GET /api/v1/urlaubskonten?jahr=2026
and GET /api/v1/monatsabschluesse/* when real seeded rows exist in PostgreSQL.
"""
import ast
import importlib
import inspect
import sys
import typing
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

from pydantic import BaseModel

from app.api.v1.api import api_router
from app.routers.monatsabschluesse import _abschluss_response
from app.routers.urlaubskonten import _konto_response


def _mounted_router_modules() -> list[str]:
    mods: set[str] = set()
    for route in api_router.routes:
        endpoint = getattr(route, "endpoint", None)
        if endpoint is None:
            continue
        fn = inspect.unwrap(endpoint)
        if fn.__module__.startswith("app.routers."):
            mods.add(fn.__module__)
    return sorted(mods)


def test_all_mounted_routers_pass_required_pydantic_fields():
    """AST guard across every mounted router module: direct Pydantic
    constructor calls must provide all required fields."""
    violations = []
    for modname in _mounted_router_modules():
        mod = importlib.import_module(modname)
        src_path = Path(inspect.getsourcefile(mod))
        tree = ast.parse(src_path.read_text(encoding="utf-8"), filename=str(src_path))
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)):
                continue
            cls = getattr(mod, node.func.id, None)
            if not (inspect.isclass(cls) and issubclass(cls, BaseModel) and cls is not BaseModel):
                continue
            if node.args or any(kw.arg is None for kw in node.keywords):
                continue
            provided = {kw.arg for kw in node.keywords if kw.arg is not None}
            missing = [
                fname
                for fname, finfo in cls.model_fields.items()
                if finfo.is_required()
                and fname not in provided
                and not (finfo.alias and finfo.alias in provided)
            ]
            if missing:
                violations.append(f"{src_path.name}:{node.lineno} {cls.__name__} missing {missing}")
    assert not violations, "Missing required Pydantic fields in routers:\n" + "\n".join(violations)


def test_all_mounted_dict_returns_match_response_model():
    """Routes returning plain dicts must include every required response_model field."""
    violations = []
    for route in api_router.routes:
        rm = getattr(route, "response_model", None)
        if rm is None:
            continue
        origin = typing.get_origin(rm)
        target = typing.get_args(rm)[0] if origin in (list, typing.List) else rm
        if not (inspect.isclass(target) and issubclass(target, BaseModel)):
            continue
        fn = inspect.unwrap(route.endpoint)
        try:
            tree = ast.parse(inspect.getsource(fn))
        except Exception:
            continue
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Return) and isinstance(node.value, ast.Dict)):
                continue
            if any(k is None for k in node.value.keys):
                continue
            keys = {
                k.value for k in node.value.keys if isinstance(k, ast.Constant) and isinstance(k.value, str)
            }
            missing = [
                fname
                for fname, fi in target.model_fields.items()
                if fi.is_required()
                and fname not in keys
                and not (fi.alias and fi.alias in keys)
            ]
            if missing:
                violations.append(f"{route.path} ({fn.__name__}) -> {target.__name__} missing {missing}")
    assert not violations, "Dict returns missing required response_model fields:\n" + "\n".join(violations)


def test_urlaubskonto_response_includes_timestamps():
    """Regression: GET /urlaubskonten?jahr=2026 threw 500 due to missing created_at/updated_at."""
    now = datetime(2026, 12, 11, 9, 0, tzinfo=timezone.utc)
    fake = SimpleNamespace(
        id=uuid.uuid4(),
        tenant_id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        vertreter_id=None,
        jahr=2026,
        jahresanspruch_tage=Decimal("30.0"),
        uebertrag_tage=Decimal("2.5"),
        eintrittsdatum=None,
        austrittsdatum=None,
        verfallen_am=date(2027, 3, 31),
        verreichte_tage_snapshot=Decimal("5.0"),
        notiz="Demo",
        created_at=now,
        updated_at=now,
    )
    resp = _konto_response(fake, mitarbeiter_name="Lukas Becker", personalnummer="1003")
    assert resp.created_at == now
    assert resp.updated_at == now
    assert resp.mitarbeiter_name == "Lukas Becker"
    assert resp.personalnummer == "1003"


def test_monatsabschluss_response_includes_timestamps():
    """Regression: MonatsabschlussResponse also inherits TimestampSchema."""
    now = datetime(2026, 12, 11, 9, 0, tzinfo=timezone.utc)
    fake = SimpleNamespace(
        id=uuid.uuid4(),
        tenant_id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        jahr=2026,
        monat=12,
        stufe="mitarbeiter",
        freigabe_am=now,
        freigabe_kommentar="Geprüft",
        geprueft_am=None,
        geprueft_von=None,
        blocker_snapshot=None,
        arbzg_verstoesse_bestaetigt=False,
        festgeschrieben_am=None,
        festgeschrieben_von=None,
        created_at=now,
        updated_at=now,
    )
    resp = _abschluss_response(fake)
    assert resp.created_at == now
    assert resp.updated_at == now


def test_openapi_sweep_generates_valid_year_and_month():
    """OpenAPI sweep must send current year (not 1) for jahr query params."""
    scripts_dir = str(Path(__file__).resolve().parents[3] / "scripts")
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    import openapi_sweep  # noqa: E402

    assert openapi_sweep._value(
        {"name": "jahr", "schema": {"type": "integer", "minimum": 2000}}, "2026-12-11"
    ) == 2026
    assert openapi_sweep._value(
        {"name": "monat", "schema": {"type": "integer", "minimum": 1}}, "2026-12-11"
    ) == 12
    assert openapi_sweep._value(
        {"name": "monat", "schema": {"type": "string"}}, "2026-12-11"
    ) == "2026-12"
