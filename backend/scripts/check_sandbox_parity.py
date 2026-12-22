"""Sandbox WASM kernels must agree with calc_engine on every minute of a working day.

Why: tests/unit/test_wasi_sandbox_poc.py proves parity on hand-picked cases.
The ArbZG bands in app/domain/calc_engine/breaks.py meet at 270, 360 and 540
minutes and the auto-break deduction forks again on the pause length, so an
off-by-one can sit between two of those cases. This check walks every minute
instead, plus negatives and the i32 limits where a signed subtraction wraps.

Needs wasmtime, which requirements.txt does not install:
    PYTHONPATH=. python scripts/check_sandbox_parity.py [dauer_max] [pause_max]
                                                        -> report, exit 1 on mismatch

The compiled kernel is instantiated once and its store reused: isolation
limits are the unit suite's subject, this check only compares results.
"""
from __future__ import annotations

import sys
import time
from dataclasses import dataclass, field

from app.domain.calc_engine.breaks import _einschleif_auto_deduction, _statutory_required_break_min
from sandbox_poc import CALC_WASM_PATH, WasiHost, probe_wasi_runtime

# Negative inputs, a day far past the last band, and the i32 limits, where a
# signed subtraction could wrap.
EXTREMES = (-1, -30, -10_000, -(2**31), 100_000, 2**31 - 1)
# calc_engine treats every non-zero value as "minor".
MINOR_FLAGS = (0, 1, 2, -1)
MAX_EXAMPLES = 20


@dataclass
class Sweep:
    """Outcome of one sweep: case count, mismatch count and the first examples."""

    cases: int = 0
    mismatches: int = 0
    examples: list[str] = field(default_factory=list)


def inputs(max_dauer: int, max_pause: int) -> tuple[list[int], list[int]]:
    """Every minute from 0 to max, the first value beyond it, then ``EXTREMES``."""
    return list(range(max_dauer + 2)) + list(EXTREMES), list(range(max_pause + 2)) + list(EXTREMES)


def run(max_dauer: int = 720, max_pause: int = 180) -> Sweep:
    """Compare the three calc kernels with calc_engine on the cross product of ``inputs()``."""
    from wasmtime import Linker, Store

    host = WasiHost()
    compiled = host.compile_module(CALC_WASM_PATH.read_bytes())
    store = Store(compiled.engine)
    store.set_fuel(2**60)
    linker = Linker(compiled.engine)
    linker.define_wasi()
    exports = linker.instantiate(store, compiled.module).exports(store)
    netto = exports["netto_minuten"]
    pflichtpause = exports["arbzg_pflichtpause_min"]
    auto = exports["arbzg_netto_mit_autopause"]

    sweep = Sweep()
    dauer_values, pause_values = inputs(max_dauer, max_pause)
    for dauer in dauer_values:
        for pause in pause_values:
            for minor in MINOR_FLAGS:
                sweep.cases += 1
                # calc_engine takes the net minutes as input, not duration and pause.
                net = max(0, max(0, dauer) - max(0, pause))
                _, engine_auto = _einschleif_auto_deduction(net, max(0, pause), minor != 0)
                checks = (
                    ("netto_minuten", netto(store, dauer, pause), net),
                    (
                        "arbzg_pflichtpause_min",
                        pflichtpause(store, net, minor),
                        _statutory_required_break_min(net, minor != 0),
                    ),
                    (
                        "arbzg_netto_mit_autopause",
                        auto(store, dauer, pause, minor),
                        max(0, net - engine_auto),
                    ),
                )
                for name, got, expected in checks:
                    if got != expected:
                        sweep.mismatches += 1
                        if len(sweep.examples) < MAX_EXAMPLES:
                            sweep.examples.append(
                                f"dauer={dauer} pause={pause} minor={minor} "
                                f"{name}: wasm={got} calc_engine={expected}"
                            )
    return sweep


def main(argv: list[str]) -> int:
    max_dauer = int(argv[1]) if len(argv) > 1 else 720
    max_pause = int(argv[2]) if len(argv) > 2 else 180
    probe = probe_wasi_runtime()
    if not probe.available:
        # requirements.txt does not install wasmtime, so bare installs hit this path.
        print(f"wasmtime is not installed ({probe.reason}); python -m pip install wasmtime")
        return 1
    started = time.perf_counter()
    sweep = run(max_dauer, max_pause)
    print(
        f"sandbox parity: dauer 0..{max_dauer}, pause 0..{max_pause}, plus {len(EXTREMES)} edges each, "
        f"ist_minderjaehrig {MINOR_FLAGS}, wasmtime {probe.package_version}"
    )
    print(
        f"cases={sweep.cases} wasm_calls={sweep.cases * 3} mismatches={sweep.mismatches} "
        f"elapsed={time.perf_counter() - started:.1f}s"
    )
    for line in sweep.examples:
        print(f"  {line}")
    return 1 if sweep.mismatches else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
