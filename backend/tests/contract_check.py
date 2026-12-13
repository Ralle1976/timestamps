"""Static contract check between routers, services and repositories.

Why: GET /data-breach/list answered 500 in production because the router
called ``DataBreachService.list_breaches()``, a method that never existed.
Unit tests did not notice (routers are tested with fakes) and the attribute
is resolved at runtime only.

The check binds every name that is assigned from (or annotated with) a class
of this application - ``service = DataBreachService(db)``, ``self.repo =
DataBreachRepo(session)``, ``repo: AntragRepo`` - and verifies that every
attribute read through such a name exists on that class.
"""
import ast
from pathlib import Path

from scripts.mounted_modules import APP_DIR, import_base, parse_app


def _walk_in_order(node: ast.AST):
    """Pre-order traversal in source order (ast.walk is breadth first)."""
    yield node
    for child in ast.iter_child_nodes(node):
        yield from _walk_in_order(child)


def _constructed(value):
    """``Cls(...)`` -> Cls, any other expression -> the expression itself."""
    return value.func if isinstance(value, ast.Call) else value


def _self_targets(statement):
    if isinstance(statement, ast.Assign):
        return statement.targets, statement.value
    return [statement.target], getattr(statement, "value", None)


class ContractIndex:
    def __init__(self, app_dir: Path = APP_DIR) -> None:
        self.app_dir = app_dir
        self.trees: dict[str, ast.Module] = {}
        self.packets: set[str] = set()
        self.imports: dict[str, dict] = {}
        self.classes: dict = {}

    # -- indexing ---------------------------------------------------------
    def build(self) -> None:
        self.trees, self.packets = parse_app(self.app_dir)
        for module, tree in self.trees.items():
            self.imports[module] = self._aliases(tree, module)
        for module, tree in self.trees.items():
            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef):
                    self._index_class(module, node)

    def _aliases(self, tree: ast.AST, module: str) -> dict:
        """local name -> (module, original name | None for a module import)."""
        aliases: dict = {}
        package = module if module in self.packets else module.rpartition(".")[0]
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                for alias in node.names:
                    aliases[alias.asname or alias.name] = (import_base(node, package), alias.name)
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    aliases[alias.asname or alias.name] = (alias.name, None)
        return aliases

    def class_key(self, node, module: str):
        """(module, class) for a Name/Attribute reference, or None."""
        if node is None:
            return None
        aliases = self.imports[module]
        if isinstance(node, ast.Name):
            target = aliases.get(node.id)
            return target if target and target[1] and target[0] in self.trees else None
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            base, name = aliases.get(node.value.id, (None, None))
            if base is None:
                return None
            if name is None:
                return (base, node.attr) if base in self.trees else None
            if f"{base}.{name}" in self.trees:
                return (f"{base}.{name}", node.attr)
        return None

    def _index_class(self, module: str, node: ast.ClassDef) -> None:
        key = (module, node.name)
        info = self.classes.setdefault(key, {"attrs": set(), "bases": [], "collabs": {}})
        for stmt in node.body:
            if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                info["attrs"].add(stmt.name)
            elif isinstance(stmt, ast.Assign):
                info["attrs"].update(t.id for t in stmt.targets if isinstance(t, ast.Name))
            elif isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name):
                info["attrs"].add(stmt.target.id)
        info["bases"].extend(self.class_key(base, module) for base in node.bases)
        for sub in ast.walk(node):
            if not isinstance(sub, (ast.Assign, ast.AnnAssign)):
                continue
            targets, value = _self_targets(sub)
            for target in targets:
                if (
                    isinstance(target, ast.Attribute)
                    and isinstance(target.value, ast.Name)
                    and target.value.id == "self"
                ):
                    info["attrs"].add(target.attr)
                    class_key = self.class_key(_constructed(value), module) if value else None
                    if class_key:
                        info["collabs"].setdefault(target.attr, set()).add(class_key)

    def attributes(self, key, seen=()):
        """All attribute names of a class, or None when it cannot be verified
        (class outside app/ or an external base such as pydantic.BaseModel)."""
        if key is None or key not in self.classes:
            return None
        if key in seen:
            return set()
        info = self.classes[key]
        result = set(info["attrs"])
        for base in info["bases"]:
            inherited = self.attributes(base, seen + (key,))
            if inherited is None:
                return None
            result |= inherited
        return result

    # -- checking ---------------------------------------------------------
    def missing_attributes(self, module: str) -> list:
        """[(line, 'Class.attribute'), ...] for one module."""
        tree = self.trees[module]
        # functions at module level plus methods; nested functions are covered
        # by the body walk of their enclosing function
        scopes = [(None, tree)] + [
            ((module, node.name), node) for node in ast.walk(tree) if isinstance(node, ast.ClassDef)
        ]
        problems = []
        for owner_key, scope in scopes:
            for func in scope.body:
                if isinstance(func, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    problems += self._check_function(module, func, owner_key)
        return problems

    def _check_function(self, module: str, func, owner_key=None) -> list:
        bindings: dict[str, set] = {}
        args = func.args.posonlyargs + func.args.args + func.args.kwonlyargs
        for arg in args:
            key = self.class_key(arg.annotation, module)
            if key:
                bindings.setdefault(arg.arg, set()).add(key)
        for node in _walk_in_order(func):
            if isinstance(node, ast.Assign):
                key = self.class_key(_constructed(node.value), module)
                if key:
                    for target in node.targets:
                        if isinstance(target, ast.Name):
                            bindings.setdefault(target.id, set()).add(key)
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                key = self.class_key(node.annotation, module) or (
                    self.class_key(_constructed(node.value), module) if node.value else None
                )
                if key:
                    bindings.setdefault(node.target.id, set()).add(key)

        owner = self.classes.get(owner_key) if owner_key else None
        problems = []
        for node in _walk_in_order(func):
            if not (isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Load)):
                continue
            value = node.value
            if isinstance(value, ast.Name):
                candidates = bindings.get(value.id, set())
            elif isinstance(value, ast.Call):
                key = self.class_key(value.func, module)
                candidates = {key} if key else set()
            elif (
                isinstance(value, ast.Attribute)
                and isinstance(value.value, ast.Name)
                and value.value.id == "self"
                and owner
            ):
                candidates = owner["collabs"].get(value.attr, set())
            else:
                continue
            for key in candidates:
                attrs = self.attributes(key)
                if attrs is not None and node.attr not in attrs and not node.attr.startswith("__"):
                    problems.append((node.lineno, f"{key[1]}.{node.attr}"))
        return problems


if __name__ == "__main__":
    # Scope wie im Commit-Text: nur Module, die die gemountete API wirklich
    # laedt. Legacy-Router (archive, muschutz, sync, metrics) sind nicht
    # served und werden nicht gemeldet (siehe scripts/mounted_modules.py).
    from scripts.mounted_modules import mounted_modules

    index = ContractIndex()
    index.build()
    served = mounted_modules()
    total = 0
    for mod in sorted(served & set(index.trees)):
        for line, problem in index.missing_attributes(mod):
            print(f"{mod.replace('.', '/')}.py:{line}: {problem}")
            total += 1
    print(f"contract check: {len(served)} mounted modules, {total} problems")
    raise SystemExit(1 if total else 0)
