"""
Szenario-Manifest-Loader & DB-Seed-Sync-Pruefung fuer die Video-Regie-Pipeline.

Single Source of Truth ist `scenarios_manifest.json`, das synchron zu den
eingebauten `help_scenarios` aus `backend/app/services/help_scenarios_seed.py`
gepflegt wird.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

PIPELINE_DIR = Path(__file__).resolve().parent
REPO_ROOT = PIPELINE_DIR.parent.parent.parent
MANIFEST_PATH = PIPELINE_DIR / "scenarios_manifest.json"
SEED_PATH = REPO_ROOT / "timestamps" / "backend" / "app" / "services" / "help_scenarios_seed.py"


def load_manifest(path: Path = MANIFEST_PATH) -> Dict[str, Any]:
    """Laedt das Video-Szenario-Manifest als validiertes Dictionary."""
    with path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data.get("scenarios"), list) or not data["scenarios"]:
        raise ValueError(f"Manifest {path} enthaelt keine Szenarien.")
    return data


def list_scenarios(path: Path = MANIFEST_PATH) -> List[Dict[str, Any]]:
    """Gibt alle definierten Szenarien aus dem Manifest zurueck."""
    return list(load_manifest(path)["scenarios"])


def get_scenario(scenario_id: str, path: Path = MANIFEST_PATH) -> Dict[str, Any]:
    """Findet ein Szenario anhand seiner ID oder seines DB-Slugs."""
    for sc in list_scenarios(path):
        if sc.get("id") == scenario_id or scenario_id in (sc.get("dbSeedSlugs") or []):
            return sc
    available = [s.get("id") for s in list_scenarios(path)]
    raise KeyError(f"Unbekanntes Szenario '{scenario_id}'. Verfuegbar: {available}")


def _eval_seed_list(expr: Any, extra_lists: Dict[str, List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    import ast

    items: List[Dict[str, Any]] = []
    if isinstance(expr, ast.List):
        for elt in expr.elts:
            if isinstance(elt, ast.Starred) and isinstance(elt.value, ast.Name):
                items.extend(extra_lists.get(elt.value.id, []))
            else:
                items.append(ast.literal_eval(elt))
        return items
    evaluated = ast.literal_eval(expr)
    return list(evaluated)


def _extract_builtin_seed_slugs(seed_path: Path = SEED_PATH) -> Dict[str, Dict[str, Any]]:
    """Liest `BUILTIN_HELP_SCENARIOS` ohne SQLAlchemy-Laufzeitabhaengigkeit per AST."""
    import ast

    extra_lists: Dict[str, List[Dict[str, Any]]] = {}
    extra_path = seed_path.with_name("help_scenarios_seed_extra.py")
    if extra_path.exists():
        extra_tree = ast.parse(extra_path.read_text(encoding="utf-8"), filename=str(extra_path))
        for node in extra_tree.body:
            if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.value is not None:
                extra_lists[node.target.id] = ast.literal_eval(node.value)
            elif isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        extra_lists[target.id] = ast.literal_eval(node.value)

    source = seed_path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(seed_path))
    for node in tree.body:
        if isinstance(node, ast.AnnAssign) and getattr(node.target, "id", None) == "BUILTIN_HELP_SCENARIOS":
            scenarios = _eval_seed_list(node.value, extra_lists)
            return {item["slug"]: item for item in scenarios}
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if getattr(target, "id", None) == "BUILTIN_HELP_SCENARIOS":
                    scenarios = _eval_seed_list(node.value, extra_lists)
                    return {item["slug"]: item for item in scenarios}
    raise RuntimeError(f"BUILTIN_HELP_SCENARIOS in {seed_path} nicht gefunden.")


def verify_seed_sync(
    manifest_path: Path = MANIFEST_PATH,
    seed_path: Path = SEED_PATH,
) -> Dict[str, Any]:
    """
    Prueft, dass alle `dbSeedSlugs` im Manifest im Backend-Seed existieren und
    jedes Video-Szenario konkrete Kamera-Selektoren, Pfeil-Ziele und Sprechertexte traegt.
    """
    manifest = load_manifest(manifest_path)
    seed_by_slug = _extract_builtin_seed_slugs(seed_path) if seed_path.exists() else {}

    errors: List[str] = []
    checked_slugs: List[str] = []
    for sc in manifest["scenarios"]:
        sid = sc.get("id", "<missing>")
        for slug in sc.get("dbSeedSlugs") or []:
            checked_slugs.append(slug)
            if seed_by_slug and slug not in seed_by_slug:
                errors.append(f"Szenario '{sid}' referenziert fehlenden DB-Seed-Slug '{slug}'.")
        steps = sc.get("steps") or []
        if not steps:
            errors.append(f"Szenario '{sid}' hat keine Schritte.")
            continue
        for step in steps:
            for required_key in ("bboxSelector", "arrowTargetSelector", "narration", "route"):
                val = step.get(required_key)
                if not isinstance(val, str) or not val.strip():
                    errors.append(f"Szenario '{sid}' Schritt {step.get('stepOrder')}: '{required_key}' fehlt/leer.")
    return {
        "ok": len(errors) == 0,
        "scenarioCount": len(manifest["scenarios"]),
        "checkedDbSlugs": sorted(set(checked_slugs)),
        "availableDbSlugs": sorted(seed_by_slug.keys()),
        "errors": errors,
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Video-Szenario-Manifest pruefen & auflisten.")
    parser.add_argument("--list", action="store_true", help="Alle Szenarien als JSON ausgeben.")
    parser.add_argument("--scenario", type=str, help="Einzelnes Szenario ausgeben.")
    parser.add_argument("--verify-sync", action="store_true", help="Sync zum help_scenarios DB-Seed pruefen.")
    args = parser.parse_args(argv)

    if args.verify_sync:
        report = verify_seed_sync()
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if report["ok"] else 1
    if args.scenario:
        print(json.dumps(get_scenario(args.scenario), ensure_ascii=False, indent=2))
        return 0
    if args.list:
        summary = [
            {
                "id": sc["id"],
                "title": sc["title"],
                "dbSeedSlugs": sc.get("dbSeedSlugs", []),
                "steps": len(sc.get("steps", [])),
                "outputFile": sc["outputFile"],
            }
            for sc in list_scenarios()
        ]
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0

    print(json.dumps(verify_seed_sync(), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
