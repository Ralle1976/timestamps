"""Comparison and exit rules of the sandbox parity sweep (scripts/check_sandbox_parity.py)."""
import pytest

from sandbox_poc import WasiRuntimeProbe, probe_wasi_runtime

from scripts import check_sandbox_parity as parity

requires_wasmtime = pytest.mark.skipif(not probe_wasi_runtime().available, reason="requires wasmtime")

EDGES = {-1, -30, -10_000, -(2**31), 100_000, 2**31 - 1}


def test_inputs_cover_minutes_and_edges():
    dauer, pause = parity.inputs(720, 180)

    # the swept range plus the first value beyond it, then values far outside the domain
    assert dauer[:722] == list(range(722))
    assert pause[:182] == list(range(182))
    assert set(dauer[722:]) == set(pause[182:]) == EDGES


def test_missing_wasmtime_gives_a_hint(capsys, monkeypatch):
    # requirements.txt does not install wasmtime, so bare installs reach this path.
    monkeypatch.setattr(
        parity,
        "probe_wasi_runtime",
        lambda: WasiRuntimeProbe(
            available=False, package_version=None, supports_fuel=False, supports_wasi=False
        ),
    )

    assert parity.main([]) == 1

    assert "pip install wasmtime" in capsys.readouterr().out


@requires_wasmtime
def test_sweep_agrees_with_calc_engine():
    # 0, 1 and the six edges for both inputs, times four minor flags.
    sweep = parity.run(0, 0)

    assert (sweep.cases, sweep.mismatches, sweep.examples) == (256, 0, [])


@requires_wasmtime
def test_sweep_reports_a_broken_oracle(monkeypatch):
    # A sweep that cannot turn red would prove nothing.
    monkeypatch.setattr(parity, "_statutory_required_break_min", lambda net_min, is_minor: 0)

    sweep = parity.run(0, 0)

    assert sweep.mismatches > 0
    assert all("arbzg_pflichtpause_min" in line for line in sweep.examples)


@requires_wasmtime
def test_main_exit_code_follows_the_sweep(capsys):
    assert parity.main(["check_sandbox_parity.py", "0", "0"]) == 0

    out = capsys.readouterr().out
    assert "cases=256" in out
    assert "mismatches=0" in out


def test_main_exits_1_on_mismatch(capsys, monkeypatch):
    # Both the probe and the sweep are faked, so this runs without wasmtime.
    available = WasiRuntimeProbe(
        available=True, package_version="0.0.0", supports_fuel=True, supports_wasi=True
    )
    monkeypatch.setattr(parity, "probe_wasi_runtime", lambda: available)
    monkeypatch.setattr(
        parity, "run", lambda max_dauer, max_pause: parity.Sweep(cases=4, mismatches=1, examples=["x"])
    )

    assert parity.main(["check_sandbox_parity.py", "0", "0"]) == 1

    out = capsys.readouterr().out
    assert "mismatches=1" in out
    assert "  x" in out
