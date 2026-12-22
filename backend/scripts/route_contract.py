"""Route contract of the app: one JSON line per operation, then the OpenAPI hash.

Run before a refactor and keep the file. Check against it afterwards:

    python scripts/route_contract.py --helpers app.routers.urlaubskonten > before.jsonl
    python scripts/route_contract.py --helpers app.routers.urlaubskonten --check before.jsonl

What the client sees must not change. The check passes only for a pure move
inside the module family: the module of a moved handler and the ``globals``
bindings of the helpers that moved with it may differ, nothing else. Every
other difference is printed and exits with 1. ``globals`` lists the names the
handler resolves at call time and what they are bound to: an identical
function body does not prove that it still calls the same objects.
"""
import argparse
import builtins
import hashlib
import importlib
import inspect
import json
import pkgutil
import sys
import typing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app.routers  # noqa: E402
from tests.route_contexts import operations  # noqa: E402

_ROUTERS = Path(next(iter(app.routers.__path__)))
EINFACH = (bool, int, float, str, tuple)


def _ident(obj):
    modul = getattr(obj, "__module__", None)
    name = getattr(obj, "__qualname__", None)
    if modul and name:
        return f"{modul}.{name}"
    if isinstance(obj, EINFACH) or obj is None:
        return repr(obj)
    klasse = type(obj)
    return f"{klasse.__module__}.{klasse.__qualname__}"


def _modell(response_model):
    if typing.get_origin(response_model) is list:
        return f"list[{typing.get_args(response_model)[0].__name__}]"
    return None if response_model is None else response_model.__name__


def _globals(fn):
    """Global and builtin names a function uses, with their binding."""
    fn = inspect.unwrap(fn)
    gebunden = {**vars(builtins), **fn.__globals__}
    return {name: _ident(gebunden[name]) for name in sorted(set(fn.__code__.co_names)) if name in gebunden}


def _helfer(prefix):
    """Globals of the functions defined in every router module under ``prefix``."""
    out = {}
    for info in pkgutil.iter_modules([str(_ROUTERS)]):
        name = f"app.routers.{info.name}"
        if not name.startswith(prefix):
            continue
        for attr, obj in vars(importlib.import_module(name)).items():
            if inspect.isfunction(obj) and obj.__module__ == name:
                out[f"{name}.{attr}"] = _globals(obj)
    return out


def _erfassen(helpers=None):
    """(operations, helpers of the family, metadata) of the app in this process."""
    from app.main import app

    ops = list(operations(app))
    schema = app.openapi()
    dok = json.dumps(schema, ensure_ascii=False, sort_keys=False).encode("utf-8")
    saetze = []
    for nr, op in enumerate(ops):
        satz = op._asdict()
        satz["nr"] = nr
        satz["endpoint"] = f"{op.endpoint.__module__}.{op.endpoint.__qualname__}"
        satz["response_model"] = _modell(op.response_model)
        satz["security"] = schema["paths"].get(op.path, {}).get(op.method.lower(), {}).get("security", [])
        satz["globals"] = _globals(op.endpoint)
        saetze.append(satz)
    meta = {
        "operationen": len(ops),
        "pfade": len(schema["paths"]),
        "openapi_bytes": len(dok),
        "openapi_sha256": hashlib.sha256(dok).hexdigest(),
    }
    return saetze, _helfer(helpers) if helpers else None, meta


def _laden(pfad):
    """(operations, helpers, metadata) of a saved dump."""
    ops, helfer, meta = [], None, None
    for zeile in Path(pfad).read_text(encoding="utf-8").splitlines():
        satz = json.loads(zeile)
        if "helfer" in satz:
            helfer = satz["helfer"]
        elif "openapi_sha256" in satz:
            meta = satz
        else:
            # JSON serialisiert Tuples als Listen; wir brauchen Tuples, damit
            # der Vergleich mit den frisch erfassten Operationen (Tuple vs
            # Liste) nicht künstlich scheitert.
            if isinstance(satz.get("guards"), list):
                satz["guards"] = tuple(satz["guards"])
            if isinstance(satz.get("tags"), list):
                satz["tags"] = tuple(satz["tags"])
            ops.append(satz)
    return ops, helfer, meta


def _umgezogen(alt, neu, familie):
    """The same function, now in another module of the family."""
    return (
        isinstance(alt, str)
        and isinstance(neu, str)
        and alt.startswith(familie)
        and neu.startswith(familie)
        and alt.rsplit(".", 1)[-1] == neu.rsplit(".", 1)[-1]
    )


def _pruefen(vor, nach, familie):
    """Prints the moves; returns every difference that is not one."""
    b_ops, b_helfer, b_meta = vor
    a_ops, a_helfer, a_meta = nach
    fehler = [] if b_meta == a_meta else ["Metadaten weichen ab"]
    if [(o["method"], o["path"]) for o in b_ops] != [(o["method"], o["path"]) for o in a_ops]:
        return fehler + ["Operationen gekommen oder verloren"]
    for alt, neu in zip(b_ops, a_ops):
        op = f"{alt['method']} {alt['path']}"
        for feld, alt_wert in alt.items():
            neu_wert = neu[feld]
            if alt_wert == neu_wert:
                continue
            if feld == "endpoint" and _umgezogen(alt_wert, neu_wert, familie):
                print(f"verschoben  {op}: {alt_wert} -> {neu_wert}")
            elif feld == "globals":
                fehler += _globals_abweichungen(alt_wert, neu_wert, familie, op)
            else:
                fehler.append(f"{op}: {feld} {alt_wert} -> {neu_wert}")

    alt_helfer = {k.rsplit(".", 1)[-1]: (k, v) for k, v in (b_helfer or {}).items()}
    neu_helfer = {k.rsplit(".", 1)[-1]: (k, v) for k, v in (a_helfer or {}).items()}
    if set(alt_helfer) != set(neu_helfer):
        fehler.append(f"Helfer gekommen oder verloren: {sorted(set(alt_helfer) ^ set(neu_helfer))}")
        return fehler
    for kurz in sorted(alt_helfer):
        (alt_key, alt_satz), (neu_key, neu_satz) = alt_helfer[kurz], neu_helfer[kurz]
        if alt_key != neu_key:
            if _umgezogen(alt_key, neu_key, familie):
                print(f"helfer      {alt_key} -> {neu_key}")
            else:
                fehler.append(f"Helfer {alt_key} -> {neu_key}")
        fehler += _globals_abweichungen(alt_satz, neu_satz, familie, f"Helfer {kurz}")
    return fehler


def _globals_abweichungen(alt, neu, familie, wo):
    fehler = []
    for name in sorted(set(alt) | set(neu)):
        alt_wert, neu_wert = alt.get(name), neu.get(name)
        if alt_wert == neu_wert:
            continue
        if _umgezogen(alt_wert, neu_wert, familie):
            print(f"helfer      {wo}: {name} -> {neu_wert}")
        else:
            fehler.append(f"{wo}: global {name} {alt_wert} -> {neu_wert}")
    return fehler


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--helpers", default=None, help="module prefix whose functions get a globals dump")
    parser.add_argument("--check", default=None, metavar="BASELINE", help="saved dump the contract is compared with")
    args = parser.parse_args()
    if args.check and not args.helpers:
        parser.error("--check needs --helpers, the module family a handler may move inside")

    if args.check:
        fehler = _pruefen(_laden(args.check), _erfassen(args.helpers), args.helpers)
        if fehler:
            print("ABWEICHUNGEN:")
            for eintrag in fehler:
                print("  ", eintrag)
            return sys.exit(1)
        print("PARITAET OK: nur verschobene Handler und mitgezogene Helfer weichen ab")
        return None

    saetze, helfer, meta = _erfassen(args.helpers)
    for satz in saetze:
        print(json.dumps(satz, ensure_ascii=False, sort_keys=True))
    if helfer is not None:
        print(json.dumps({"helfer": helfer}, ensure_ascii=False, sort_keys=True))
    print(json.dumps(meta, sort_keys=True))


if __name__ == "__main__":
    main()
