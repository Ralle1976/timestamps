"""Skip budget of tests/integration - the guard of the Entskippung (#257, #258).

pytest does not collect these files in the unit run (pytest.ini leaves
tests/integration out), so the budget reads them as source: every skip,
skipif and xfail marker on a decorator or in a pytestmark line, and every call
of pytest.skip, pytest.xfail or pytest.importorskip. A marker on a class
counts once per test below it.

A marker is counted where it acts. Written anywhere else - kept in a variable,
returned by a helper, put into a list of parameters - it is refused: it would
skip tests through a name the budget cannot resolve. Refused for the same
reason: pytest under a name given by assignment (an import may alias: `pt`),
a pytestmark line over a bare name, unittest's TestCase and skips, and a skip
at module level. A call in a fixture or helper counts once, whatever number of
tests it takes out at run time. The budget reads source; it is no match for
code that hides a skip on purpose.

The count of a file must equal its budget. A new skip is red until a test is
repaired or the slice decides it; a repaired test is red until its budget goes
down in the same commit.

Beyond the number (SPEC_WALL.md, rules of the Entskippung): every skip and
skipif names a reason; xfail only as @pytest.mark.xfail(strict=True,
reason="#<issue>"), the issue as a literal, so that it can be found again; no
skip at module level; no test that runs without a body. A skipped test with a
`pass` body is the budget's to count, not a second complaint: it is what the
Entskippung repairs, test by test.
"""

import ast
import re
from pathlib import Path

INTEGRATION = Path(__file__).resolve().parents[1] / "integration"
MARKERS = ("skip", "skipif", "xfail")
ISSUE = re.compile(r"#\d+")
Function = ast.FunctionDef | ast.AsyncFunctionDef

XFAIL_RULE = 'xfail only as @pytest.mark.xfail(strict=True, reason="#<issue>")'
UNPLACED = "skip marker outside a decorator or pytestmark: the budget cannot follow it"
ALIAS_RULE = "pytest under another name is not counted: import it as the name you want"
BLIND_PYTESTMARK = "pytestmark over a name: the budget cannot see what it holds"
MODULE_SKIP = "skip at module level is not allowed"
UNITTEST_RULE = "unittest TestCase and skips are not allowed here: the budget counts pytest's forms"
UNITTEST = ("TestCase", "SkipTest", "expectedFailure", "skip", "skipIf", "skipUnless")
ALIASES = ("pytest", "pytest.mark", "pytest.skip", "pytest.xfail", "pytest.importorskip")

# Hits per file where S-Waechter starts. Lower an entry in the commit that
# repairs a test; a higher one needs a decision in LANE_STATE.json.
BUDGET = {
    "conftest.py": 2,
    "test_audit_verify.py": 3,
    "test_migration_audit_view.py": 2,
    "test_zeiterfassung_rundung.py": 1,
    "test_zeitstempel_utc_236.py": 2,
}


def import_names(tree: ast.AST) -> dict[str, str]:
    """What the local names stand for: `pt` for pytest, `s` for pytest.skip.
    Other modules keep their own name, so unittest.skip is not taken for pytest's."""
    names = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root = alias.name.split(".")[0]
                names[alias.asname or root] = alias.name if alias.asname else root
        elif isinstance(node, ast.ImportFrom) and node.module:
            for alias in node.names:
                names[alias.asname or alias.name] = f"{node.module}.{alias.name}"
    return names


def stands_for(node: ast.AST, names: dict[str, str]) -> str:
    """The dotted name of an expression: pytest.skip, pytest.mark.skipif, or ""."""
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if not isinstance(node, ast.Name):
        return ""
    return ".".join([names.get(node.id, node.id), *reversed(parts)])


def kind_of(dotted: str) -> str | None:
    """skip, skipif, xfail or importorskip for pytest's names, None for the rest.
    A bare skip() that no import explains counts too: it is hardly anything else."""
    tail = dotted.rsplit(".", 1)[-1]
    known = dotted.startswith("pytest.") or dotted in ("skip", "xfail")
    return tail if known and tail in (*MARKERS, "importorskip") else None


def is_unittest(dotted: str) -> bool:
    """unittest's TestCase and skips: pytest runs them, the budget does not count them."""
    return dotted.startswith("unittest.") and dotted.rsplit(".", 1)[-1] in UNITTEST


def reason_of(call: ast.Call, first_arg: bool = False) -> tuple[bool, str | None]:
    """(given, text) of the reason: by keyword, or as the first positional argument
    where pytest takes it. The text is None for anything that is not a literal."""
    node = next((keyword.value for keyword in call.keywords if keyword.arg == "reason"), None)
    if node is None and first_arg and call.args:
        node = call.args[0]
    if node is None:
        return False, None
    literal = node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None
    return True, literal


def reason_missing(call: ast.Call, first_arg: bool = False) -> bool:
    """True without the argument, or with a literal that says nothing."""
    given, text = reason_of(call, first_arg)
    return not given or (text is not None and not text.strip())


def marker_problems(call: ast.Call, kind: str) -> list[tuple[int, str]]:
    if kind != "xfail":
        return [] if not reason_missing(call) else [(call.lineno, f"pytest.mark.{kind} without a reason")]
    strict = [keyword.value for keyword in call.keywords if keyword.arg == "strict"]
    strict_enough = len(strict) == 1 and isinstance(strict[0], ast.Constant) and strict[0].value is True
    given, text = reason_of(call)
    return [] if strict_enough and given and ISSUE.search(text or "") else [(call.lineno, XFAIL_RULE)]


def has_body(func: Function) -> bool:
    """False for a test that is only a docstring, `pass` or `...`."""
    statements = [s for s in func.body if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant))]
    return bool(statements) and not (len(statements) == 1 and isinstance(statements[0], ast.Pass))


def is_pytestmark(node: ast.AST) -> bool:
    return isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "pytestmark" for t in node.targets)


def scan(source: str) -> tuple[int, list[tuple[int, str]]]:
    """The skip count of one test file and (line, problem) for each broken rule."""
    tree = ast.parse(source)
    names = import_names(tree)
    count = 0
    broken: list[tuple[int, str]] = []

    def target(expr: ast.AST) -> str:
        """pytest name an expression calls or names, "" if it is not a dotted name."""
        return stands_for(expr.func if isinstance(expr, ast.Call) else expr, names)

    def is_marker(expr: ast.AST) -> bool:
        return target(expr).startswith("pytest.mark.") and kind_of(target(expr)) is not None

    def markers_in(value: ast.AST) -> int:
        """Markers on the right side of a pytestmark line."""
        return sum(map(is_marker, getattr(value, "elts", [value])))

    def pytestmark_markers(statements: list[ast.stmt]) -> int:
        """Markers in the pytestmark lines of a class body."""
        return sum(markers_in(s.value) for s in statements if is_pytestmark(s))

    # where a marker acts, and is counted: on a decorator, in a pytestmark line
    placed = set()
    for node in ast.walk(tree):
        if isinstance(node, (Function, ast.ClassDef)):
            for decorator in node.decorator_list:
                placed.update(map(id, ast.walk(decorator)))
        elif is_pytestmark(node):
            placed.update(map(id, ast.walk(node.value)))
            # a marker call or a dotted name is seen; a bare name could hold anything
            if any(not (isinstance(e, ast.Call) or "." in target(e)) for e in getattr(node.value, "elts", [node.value])):
                broken.append((node.lineno, BLIND_PYTESTMARK))

    module_skips = [s for s in tree.body if is_pytestmark(s) and markers_in(s.value)]
    class_skipped: set[int] = set()
    called = {id(call.func) for call in ast.walk(tree) if isinstance(call, ast.Call)}
    for node in ast.walk(tree):
        if isinstance(node, (ast.Attribute, ast.Name)) and id(node) in called:
            continue  # the call is visited on its own
        dotted = target(node) if isinstance(node, (ast.Call, ast.Attribute, ast.Name)) else ""
        if is_unittest(dotted):
            count += 1
            broken.append((node.lineno, UNITTEST_RULE))
        elif isinstance(node, ast.Call):
            kind = kind_of(dotted)
            if kind is None:
                continue
            count += 1
            if dotted.startswith("pytest.mark."):
                # in its place a marker needs a reason; out of it, it is refused
                broken += [(node.lineno, UNPLACED)] if id(node) not in placed else marker_problems(node, kind)
            elif kind == "xfail":
                broken.append((node.lineno, XFAIL_RULE))
            elif kind == "skip":
                if reason_missing(node, first_arg=True):
                    broken.append((node.lineno, f"{dotted} without a reason"))
                allowed = [keyword.value for keyword in node.keywords if keyword.arg == "allow_module_level"]
                if allowed and not (isinstance(allowed[0], ast.Constant) and allowed[0].value is False):
                    broken.append((node.lineno, f"{MODULE_SKIP} (pytest.skip allow_module_level=True)"))
        elif isinstance(node, (ast.Attribute, ast.Name)) and is_marker(node):
            # @pytest.mark.skip without its parentheses, or a name that stands for it
            count += 1
            rule = f"pytest.mark.{kind_of(dotted)} used without arguments" if id(node) in placed else UNPLACED
            broken.append((node.lineno, rule))
        elif isinstance(node, ast.Assign):
            value = node.value
            if isinstance(value, (ast.Name, ast.Attribute)) and not is_pytestmark(node) and target(value) in ALIASES:
                broken.append((node.lineno, ALIAS_RULE))
        elif isinstance(node, ast.ClassDef):
            # a marker on a class skips every test in it
            wide = sum(map(is_marker, node.decorator_list)) + pytestmark_markers(node.body)
            tests = [s for s in node.body if isinstance(s, Function) and s.name.startswith("test")]
            count += wide * max(len(tests) - 1, 0)
            if wide:
                class_skipped.update(map(id, tests))
        elif isinstance(node, Function):
            # a skipped test with a placeholder body is the budget's to count
            skipped = any(map(is_marker, node.decorator_list))
            taken_out = skipped or class_skipped or module_skips
            if node.name.startswith("test") and not taken_out and not has_body(node):
                broken.append((node.lineno, f"{node.name} has no body"))
    broken += [(s.lineno, f"{MODULE_SKIP} (pytestmark)") for s in module_skips]
    return count, broken


def problems(source: str, name: str, budget: int | None) -> list[str]:
    """One line per broken rule, then the budget line where count and budget differ."""
    count, broken = scan(source)
    found = [f"{name}:{line}: {what}" for line, what in sorted(broken)]
    if budget is None:
        if count:
            found.append(f"{name}: {count} skips and no budget for this file")
    elif count != budget:
        found.append(f"{name}: {count} skips, budget is {budget}")
    return found
