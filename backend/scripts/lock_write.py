"""Rewrites the pins of requirements.lock: `python scripts/check_lock.py --write`.

pip is the only resolver: the pins are what `pip install --dry-run --report`
gives for requirements.txt, on the Python and the platform this runs on. Meant
for the target image (python:3.12-slim): the pin of the other platform (colorama
under Linux) cannot be resolved there and is taken over from the old lock as it
is. The header of the lock is kept.

The same pins go to tests/fixtures/lock_pins.txt. That copy is the offline half
of the gate for a repo whose CI does not run: the unit tests compare the lock
with it, so a lock edited by hand - a pin struck, added, re-versioned or given
a marker - turns them red until --write resolves it again.
"""

from pathlib import Path

from scripts.check_lock import (
    LOCK_PINS,
    PIN,
    PINS_START,
    REQUIREMENT,
    canonical,
    extras_of,
    pip_dry_run,
    tail,
)

try:
    from packaging.requirements import Requirement
except ImportError:  # only pip is installed here, as in the target image
    from pip._vendor.packaging.requirements import Requirement

COPY_HEADER = (
    "# The pins of requirements.lock as scripts/check_lock.py --write resolved them.\n"
    "# Do not edit: tests/unit/test_lock_gate.py fails while the lock differs from this\n"
    "# copy - the lock is written from pip's resolution, never by hand.\n"
)


def requirers(resolved: dict[str, dict], extras: dict[str, list[str]]) -> dict[str, list[str]]:
    """canonical name -> the packages of the resolution that require it here.
    The markers in their metadata are evaluated for this platform, with the
    extras requirements.txt asks for."""
    found = {name: set() for name in resolved}
    for name, metadata in resolved.items():
        for spec in metadata.get("requires_dist") or []:
            requirement = Requirement(spec)
            target = canonical(requirement.name)
            if target in found and (
                requirement.marker is None
                or any(requirement.marker.evaluate({"extra": extra}) for extra in ["", *extras.get(name, [])])
            ):
                found[target].add(name)
    return {name: sorted(names) for name, names in found.items()}


def pin_lines(resolved: dict[str, dict], old: str, requirements: str) -> tuple[list[str], list[str]]:
    """The pins of the lock for what pip resolved, as (the packages
    requirements.txt declares, in its order; the rest alphabetically, each with
    a comment naming the packages that require it). Platform pins keep their
    marker: one this platform installs gets the new version; one it does not
    install cannot be resolved here and is taken over from the old lock as it is."""
    required_by = requirers(resolved, extras_of(requirements))
    declared = [canonical(name) for name, _, _, _ in REQUIREMENT.findall(requirements)]
    pins, markers = {}, {}
    for line in old.splitlines():
        match = PIN.match(line)
        if match and match[3]:
            name = canonical(match[1])
            markers[name] = match[3].strip()
            if name not in resolved:
                pins[name] = line.strip()
    for name, metadata in resolved.items():
        pins[name] = f"{name}=={metadata['version']}"
        if name in markers:
            pins[name] += f"; {markers[name]}"
        if name not in declared and required_by[name]:
            pins[name] += f"  # {', '.join(required_by[name])}"
    roots = [pins.pop(name) for name in dict.fromkeys(declared) if name in pins]
    return roots, [pins[name] for name in sorted(pins)]


def write(lock: Path) -> int:
    """Replaces the pins of the lock, header kept, and writes the same pins to the copy."""
    requirements = lock.with_name("requirements.txt")
    code, resolved, output = pip_dry_run("-r", str(requirements))
    if code:
        print(tail(output))
        return 1
    old = lock.read_text(encoding="utf-8")
    head, start, _ = old.partition(PINS_START)
    if not start:
        print(f"{lock.name}: no line '{PINS_START}' to write the pins below")
        return 1
    roots, rest = pin_lines(resolved, old, requirements.read_text(encoding="utf-8"))
    pins = (
        f"{start}\n# declared in requirements.txt, in its order\n" + "\n".join(roots)
        + "\n# pulled in by the packages above\n" + "\n".join(rest) + "\n"
    )
    lock.write_text(head + pins, encoding="utf-8", newline="\n")
    LOCK_PINS.parent.mkdir(parents=True, exist_ok=True)
    LOCK_PINS.write_text(COPY_HEADER + pins, encoding="utf-8", newline="\n")
    print(f"{lock.name}: {len(roots) + len(rest)} pins written, copy in {LOCK_PINS.name}")
    return 0
