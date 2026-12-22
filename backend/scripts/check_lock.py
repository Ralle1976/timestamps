"""requirements.lock must be an installable snapshot of requirements.txt.

The lock alone must resolve and pin everything pip installs with it.
(#98: the Dependabot sync of 2026-12-17 raised anyio, cryptography and black
and left the floors they raise behind - ResolutionImpossible - and eleven
transitive packages were not pinned at all. Nothing noticed, because no
build installs the lock.)

And the lock must say the same as requirements.txt: no package missing that
requirements.txt declares, no pin that nothing reaches.
(#257: eight declared packages were missing, uvicorn sat at 0.38.0 where
requirements.txt pins uvicorn[standard]==0.32.0, and aiohttp, pandas and
numpy stayed pinned after their removal. The gate passed: it only compared
the lock with itself.)

Build and CI install requirements.txt. The lock is the reproducible second
way to install - it is only worth something while the two agree. The gate
checks that the lock fits requirements.txt, not that it is the newest fit:
a floor in requirements.txt may well have newer versions than the lock pins.

Needs network, installs nothing:
    python scripts/check_lock.py [requirements.lock]   -> report, exit 1 on gaps
    python scripts/check_lock.py --write               -> rewrites the pins of
                                                         requirements.lock from
                                                         what requirements.txt
                                                         resolves to here
                                                         (scripts/lock_write.py)
"""

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

LOCK = Path(__file__).resolve().parents[1] / "requirements.lock"
# the pins as --write last resolved them; the unit tests hold the lock against it
LOCK_PINS = LOCK.parent / "tests" / "fixtures" / "lock_pins.txt"
PINS_START = "# ---- pins ----"
NAME = r"[A-Za-z0-9_.-]+"
PIN = re.compile(rf"(?m)^[ \t]*({NAME})(?:\[[^\]]*\])?==([^;\s#]+)(?:;([^#]+))?")
# a requirement may name a package without a version; options (-r, --index-url)
# and bare URLs (git+https://) are not packages
REQUIREMENT = re.compile(rf"(?m)^[ \t]*(?!-)({NAME})(\[[^\]]*\])?(?:(==)([^\s#]+)|[<>=~!^][^\s#]*)?(?=\s|#|$)")


def canonical(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def parse_pins(text: str) -> dict[str, str]:
    """canonical name -> version of every `name[extras]==version` line."""
    return {canonical(name): version for name, version, _ in PIN.findall(text)}


def pins_block(text: str) -> str:
    """a lock file from its pins line on - the part --write writes, into the lock
    and into the copy alike."""
    _, start, pins = text.partition(PINS_START)
    return (start + pins).strip()


def parse_requirements(text: str) -> dict[str, str | None]:
    """canonical name -> exact version of every requirement line; None where
    requirements.txt sets a floor only or no version."""
    return {canonical(name): version or None for name, _, _, version in REQUIREMENT.findall(text)}


def extras_of(text: str) -> dict[str, list[str]]:
    """canonical name -> the extras requirements.txt asks for. Only requirements.txt
    can ask for extras: pip ignores extras written in a package's metadata."""
    return {
        canonical(name): [extra.strip().lower() for extra in brackets.strip("[]").split(",")]
        for name, brackets, _, _ in REQUIREMENT.findall(text)
        if brackets
    }


def pip_dry_run(*args: str) -> tuple[int, dict[str, dict], str]:
    """(pip exit code, metadata by canonical name, pip's output) of one dry run."""
    with tempfile.TemporaryDirectory() as tmp:
        report = Path(tmp) / "report.json"
        run = subprocess.run(
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                "--disable-pip-version-check",
                "--dry-run",
                "--ignore-installed",
                "--report",
                str(report),
                *args,
            ],
            capture_output=True,
            check=False,
            encoding="utf-8",
            errors="replace",
        )
        output = run.stdout + run.stderr
        if not report.exists():
            return 1, {}, output
        resolved = {
            canonical(item["metadata"]["name"]): item["metadata"]
            for item in json.loads(report.read_text(encoding="utf-8"))["install"]
        }
    return run.returncode, resolved, output


def tail(output: str) -> str:
    """pip names the conflicting requirements at the end of its output."""
    return "\n".join(output.splitlines()[-12:])


def versions(resolved: dict[str, dict]) -> dict[str, str]:
    return {name: metadata["version"] for name, metadata in resolved.items()}


def resolve(lock: Path) -> tuple[int, dict[str, str], str]:
    """The lock alone."""
    code, resolved, output = pip_dry_run("-r", str(lock))
    return code, versions(resolved), output


def resolve_requirements(lock: Path, requirements: Path) -> tuple[int, dict[str, str], str]:
    """requirements.txt under the lock's pins as constraints: a pin outside a
    requirement's range ends as ResolutionImpossible."""
    code, resolved, output = pip_dry_run("-r", str(requirements), "-c", str(lock))
    return code, versions(resolved), output


def problems(pins: dict[str, str], resolved: dict[str, str]) -> list[str]:
    """Everything pip installs that the lock does not pin. Pins this platform or
    Python version does not install (markers: uvloop under Windows, colorama
    elsewhere) are fine."""
    return [
        f"{name}=={version} is installed but not pinned"
        for name, version in sorted(resolved.items())
        if name not in pins
    ]


def static_problems(requirements: str, lock: str) -> list[str]:
    """Reading both files is enough to see: a package requirements.txt declares
    that the lock does not pin, and an exact requirement pinned at another
    version. Floors and transitive packages need pip (see drift)."""
    declared, pins = parse_requirements(requirements), parse_pins(lock)
    found = []
    for name, version in sorted(declared.items()):
        if name not in pins:
            found.append(f"requirements.txt declares {name}, requirements.lock has no pin")
        elif version and pins[name] != version:
            found.append(f"requirements.txt pins {name}=={version}, requirements.lock has {name}=={pins[name]}")
    return found


def drift(pins: dict[str, str], from_requirements: dict[str, str], from_lock: dict[str, str], declared) -> list[str]:
    """pip's view of the lock against requirements.txt, by name: the constraints
    make the versions equal wherever both install a package.
    - transitive packages requirements.txt pulls in that the lock neither pins
      nor installs by itself (those problems named already)
    - a pin that requirements.txt installs here but the lock alone does not: a
      platform marker on a package this platform needs (httptools with
      `sys_platform == "win32"`) leaves every install from the lock without it
    - pins nothing reaches
    Roots missing from the lock are named by static_problems already.
    A pin this platform does not install is left alone, as in problems."""
    return [
        f"{name}=={version} is required by requirements.txt but not pinned"
        for name, version in sorted(from_requirements.items())
        if name not in pins and name not in declared and name not in from_lock
    ] + [
        f"{name}=={pins[name]} is installed for requirements.txt but not from the lock alone"
        for name in sorted(from_requirements)
        if name in pins and name not in from_lock
    ] + [
        f"{name}=={pins[name]} is pinned but not reachable from requirements.txt"
        for name in sorted(pins)
        if name in from_lock and name not in from_requirements
    ]


def main(argv: list[str]) -> int:
    if argv[1:] == ["--write"]:
        # run as a script, the backend root is not on sys.path
        sys.path.insert(0, str(LOCK.parent))
        from scripts.lock_write import write

        return write(LOCK)

    lock = Path(argv[1]) if len(argv) > 1 else LOCK
    requirements = lock.with_name("requirements.txt")
    lock_text = lock.read_text(encoding="utf-8")
    requirements_text = requirements.read_text(encoding="utf-8")
    pins = parse_pins(lock_text)
    code, from_lock, output = resolve(lock)
    found = static_problems(requirements_text, lock_text) + problems(pins, from_lock)
    print(
        f"{lock.name}: {len(pins)} pins, pip would install {len(from_lock)} packages "
        f"on Python {sys.version.split()[0]}"
    )
    if not code:
        req_code, from_requirements, req_output = resolve_requirements(lock, requirements)
        if req_code:
            code, output = req_code, req_output
        else:
            found += drift(pins, from_requirements, from_lock, parse_requirements(requirements_text))
    for line in found:
        print("  " + line)
    if code:
        if sys.version_info[:2] != (3, 12):
            # pins such as deprecated==3.0.1 have no distribution below 3.12
            print("note: requirements.lock targets Python 3.12 (python:3.12-slim)")
        print(tail(output))
    elif not found:
        print("OK: pip installs exactly the pinned set, and that set is what requirements.txt installs")
    return 1 if code or found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
