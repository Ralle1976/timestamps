"""requirements.lock must resolve, on this interpreter, to exactly the pinned set.

Why: the Dependabot sync of 2026-12-17 raised anyio (4.16.0), cryptography
(50.0.2) and black (26.10.1) in requirements.lock and left the packages whose
floors they raise behind: typing-extensions (>=4.16.0), cffi (>=2.0.0) and
pathspec (>=1.0.0). From then
on `pip install -r requirements.lock` failed with ResolutionImpossible (#98),
and nothing noticed because no build installs the lock file. Eleven transitive
packages were not pinned at all and took whatever the index served that day.

Needs network, installs nothing - pip resolves against an empty environment:
    python scripts/check_lock.py [requirements.lock]   -> report, exit 1 on gaps
"""

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

LOCK = Path(__file__).resolve().parents[1] / "requirements.lock"
PIN = re.compile(r"(?m)^([A-Za-z0-9_.-]+)==([^\s#]+)")


def canonical(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def parse_pins(text: str) -> dict[str, str]:
    """canonical name -> version of every `name==version` line."""
    return {canonical(name): version for name, version in PIN.findall(text)}


def problems(pins: dict[str, str], resolved: dict[str, str]) -> list[str]:
    """Everything pip installs that the lock does not pin. Pins this platform or
    Python version does not install (markers: colorama on Windows, async-timeout
    below 3.11) are fine."""
    return [
        f"{name}=={version} is installed but not pinned"
        for name, version in sorted(resolved.items())
        if name not in pins
    ]


def resolve(lock: Path) -> tuple[int, dict[str, str], str]:
    """(pip exit code, what pip would install, pip's output)."""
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
                "-r",
                str(lock),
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
            canonical(item["metadata"]["name"]): item["metadata"]["version"]
            for item in json.loads(report.read_text(encoding="utf-8"))["install"]
        }
    return run.returncode, resolved, output


def main(argv: list[str]) -> int:
    lock = Path(argv[1]) if len(argv) > 1 else LOCK
    pins = parse_pins(lock.read_text(encoding="utf-8"))
    code, resolved, output = resolve(lock)
    found = problems(pins, resolved)
    print(
        f"{lock.name}: {len(pins)} pins, pip would install {len(resolved)} packages "
        f"on Python {sys.version.split()[0]}"
    )
    for line in found:
        print("  " + line)
    if code:
        if sys.version_info[:2] != (3, 12):
            # pins such as deprecated==3.0.1 have no distribution below 3.12
            print("note: requirements.lock targets Python 3.12 (python:3.12-slim)")
        # pip names the conflicting requirements at the end of its output
        print("\n".join(output.splitlines()[-12:]))
    elif not found:
        print("OK: pip installs exactly the pinned set")
    return 1 if code or found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
