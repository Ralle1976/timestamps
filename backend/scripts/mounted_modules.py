"""Which modules of the app are reachable from the mounted API.

Routers that app/api/v1/api.py does not include (archive, muschutz, sync,
metrics, ...) are legacy: they are not served, so static checks must not
report them and deploy gates must not demand their database objects.
"""
import ast
from pathlib import Path

APP_DIR = Path(__file__).resolve().parents[1] / "app"
API_MODULE = "app.api.v1.api"


def parse_app(app_dir: Path = APP_DIR) -> tuple:
    """(module -> syntax tree, package modules) for every module below app_dir.

    Dotted names start with the directory name itself ('app')."""
    root = app_dir.name
    trees: dict = {}
    packages: set = set()
    for path in sorted(app_dir.rglob("*.py")):
        parts = list(path.relative_to(app_dir).with_suffix("").parts)
        if parts[-1] == "__init__":
            parts.pop()
            packages.add(f"{root}." + ".".join(parts))
        trees[f"{root}." + ".".join(parts)] = ast.parse(
            path.read_text(encoding="utf-8"), filename=str(path)
        )
    return trees, packages


def import_base(node: ast.ImportFrom, package: str) -> str:
    """Dotted module of an import statement: an absolute import as written,
    a relative one with (level - 1) components removed from the package."""
    parts = package.split(".")
    prefix = parts[: len(parts) - (node.level - 1)] if node.level else []
    return ".".join(prefix + ([node.module] if node.module else []))


def mounted_modules(app_dir: Path = APP_DIR, root: str = API_MODULE) -> set:
    """Every module an import of `root` loads, transitively - imports inside
    function bodies included, parent packages too (their __init__ runs)."""
    trees, packages = parse_app(app_dir)
    seen: set = set()
    queue = [root]
    while queue:
        module = queue.pop()
        if module in seen or module not in trees:
            continue
        seen.add(module)
        package = module if module in packages else module.rpartition(".")[0]
        for node in ast.walk(trees[module]):
            if isinstance(node, ast.ImportFrom):
                base = import_base(node, package)
                queue.append(base)
                queue.extend(f"{base}.{alias.name}" for alias in node.names)
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    parts = alias.name.split(".")
                    queue.extend(".".join(parts[: i + 1]) for i in range(len(parts)))

    for module in list(seen):
        parts = module.split(".")
        seen.update(".".join(parts[:i]) for i in range(1, len(parts)))
    return seen & set(trees)
