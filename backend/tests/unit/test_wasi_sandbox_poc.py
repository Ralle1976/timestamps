"""Unit, capability, parity, trap, and latency tests for ADR-001 Pillar 1 WASI PoC.

See ``docs/adr/ADR-001-isolation-architecture.md``.
"""
from __future__ import annotations

import builtins
from datetime import date, datetime, timedelta, timezone
import importlib.util
import pytest

from app.domain.calc_engine.breaks import (
    _einschleif_auto_deduction,
    _statutory_required_break_min,
    evaluate_day_breaks,
)
from app.domain.calc_engine.models import RuleSnapshot
from sandbox_poc import (
    CALC_WASM_PATH,
    LOOP_TRAP_WASM_PATH,
    CapabilityViolationError,
    SandboxTrapError,
    WasiHost,
    WasiSandboxPolicy,
    WasmtimeUnavailableError,
    benchmark_cold_warm,
    build_calc_wasm,
    build_loop_trap_wasm,
    build_unauthorized_import_wasm,
    build_wasi_env_probe_wasm,
    build_wasi_fs_probe_wasm,
    inspect_wasm_binary,
    probe_wasi_runtime,
    ref_arbzg_netto_mit_autopause,
    ref_arbzg_pflichtpause_min,
    ref_netto_minuten,
)

_RUNTIME = probe_wasi_runtime()
requires_wasmtime = pytest.mark.skipif(not _RUNTIME.available, reason="requires wasmtime")

PARITY_CASES = (
    (0, 0, 0),
    (270, 0, 0),
    (360, 0, 0),
    (361, 0, 0),
    (365, 0, 0),
    (480, 0, 0),
    (480, 30, 0),
    (540, 15, 0),
    (545, 0, 0),
    (545, 30, 0),
    (600, 15, 0),
    (600, 45, 0),
    (20, 45, 0),
    (-10, 5, 0),
    (480, -15, 0),
    (-30, -15, 0),
    (270, 0, 1),
    (271, 0, 1),
    (360, 15, 1),
    (361, 0, 1),
    (380, 30, 1),
    (480, 60, 1),
)


# ---------------------------------------------------------------------------
# 1. Pure binary header & deterministic reproducibility (no wasmtime required)
# ---------------------------------------------------------------------------


def test_poc_wasm_artifacts_are_reproducible_and_valid() -> None:
    assert CALC_WASM_PATH.is_file()
    assert LOOP_TRAP_WASM_PATH.is_file()

    calc_disk = CALC_WASM_PATH.read_bytes()
    trap_disk = LOOP_TRAP_WASM_PATH.read_bytes()

    assert calc_disk == build_calc_wasm()
    assert trap_disk == build_loop_trap_wasm()

    calc_info = inspect_wasm_binary(calc_disk)
    assert calc_info.version == 1
    assert calc_info.imports == ()
    assert calc_info.initial_memory_pages == 1
    assert calc_info.max_memory_pages == 16
    assert set(calc_info.exports) == {
        "memory",
        "abi_version",
        "netto_minuten",
        "arbzg_pflichtpause_min",
        "arbzg_netto_mit_autopause",
    }

    trap_info = inspect_wasm_binary(trap_disk)
    assert trap_info.version == 1
    assert trap_info.imports == ()
    assert set(trap_info.exports) == {
        "memory",
        "loop_trap",
        "memory_grow_trap",
        "oob_write_trap",
    }


@pytest.mark.parametrize(
    "bad_bytes",
    [
        b"",
        b"\x00asm",
        b"NOTW\x01\x00\x00\x00",
        b"\x00asm\x02\x00\x00\x00",
        b"\x00asm\x01\x00\x00\x00\x01\x7f",
        # Import section truncated in the middle of an entry
        b"\x00asm\x01\x00\x00\x00\x02\x03\x01\x00\x00",
        # Memory section: count 1, then only the limits flags byte
        b"\x00asm\x01\x00\x00\x00\x05\x01\x01",
        # Unknown section id 99
        b"\x00asm\x01\x00\x00\x00\x63\x00",
    ],
)
def test_inspect_wasm_binary_rejects_malformed_inputs(bad_bytes: bytes) -> None:
    with pytest.raises(ValueError):
        inspect_wasm_binary(bad_bytes)


# ---------------------------------------------------------------------------
# 2. Deny-by-default capability & runtime probe checks (no wasmtime required)
# ---------------------------------------------------------------------------


def test_default_policy_is_deny_by_default() -> None:
    policy = WasiSandboxPolicy()
    policy.validate()
    assert policy.inherit_env is False
    assert policy.preopen_dirs == ()
    assert policy.allow_network is False
    assert policy.inherit_stdio is False
    assert policy.fuel_budget > 0
    assert policy.max_memory_bytes >= 65_536


@pytest.mark.parametrize(
    "kwargs",
    [
        {"inherit_env": True},
        {"preopen_dirs": ("/etc",)},
        {"allow_network": True},
        {"inherit_stdio": True},
        {"fuel_budget": 0},
        {"fuel_budget": 50_000_000},
        {"max_memory_bytes": 1024},
        {"max_wasm_stack_bytes": 1024},
    ],
)
def test_policy_rejects_capability_escalation(kwargs: dict) -> None:
    policy = WasiSandboxPolicy(**kwargs)
    with pytest.raises(CapabilityViolationError):
        policy.validate()


def test_static_module_gate_rejects_unauthorized_and_network_imports() -> None:
    policy = WasiSandboxPolicy(max_memory_bytes=65_536)

    bad_host = inspect_wasm_binary(build_unauthorized_import_wasm("host_secret", "read_db_url"))
    with pytest.raises(CapabilityViolationError, match="Unauthorized import module"):
        policy.validate_module_info(bad_host)

    bad_net = inspect_wasm_binary(
        build_unauthorized_import_wasm("wasi_snapshot_preview1", "sock_accept")
    )
    with pytest.raises(CapabilityViolationError, match="Network WASI import"):
        policy.validate_module_info(bad_net)

    env_probe = inspect_wasm_binary(build_wasi_env_probe_wasm())
    policy.validate_module_info(env_probe)


@pytest.mark.parametrize(
    "field_name",
    [
        "sock_accept",
        "sock_recv",
        "sock_send",
        "sock_shutdown",
        "sock_open",
        "sock_bind",
        "sock_connect",
        "sock_listen",
        "sock_recv_from",
        "sock_send_to",
    ],
)
def test_static_gate_rejects_all_sock_imports(field_name: str) -> None:
    # The gate must not depend on which sock_* names the installed runtime defines.
    wasm = build_unauthorized_import_wasm("wasi_snapshot_preview1", field_name)

    with pytest.raises(CapabilityViolationError, match="Network WASI import"):
        WasiSandboxPolicy().validate_module_info(inspect_wasm_binary(wasm))

    with pytest.raises(CapabilityViolationError, match="Network WASI import"):
        WasiHost().compile_module(wasm)


def test_runtime_probe_and_missing_wasmtime_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    expected_installed = importlib.util.find_spec("wasmtime") is not None
    probe = probe_wasi_runtime()
    assert probe.available is expected_installed
    if expected_installed:
        assert isinstance(probe.package_version, str) and len(probe.package_version) > 0
        assert probe.supports_fuel is True
        assert probe.supports_wasi is True
        assert probe.reason is None
    else:
        assert probe.package_version is None
        assert probe.supports_fuel is False
        assert probe.supports_wasi is False
        assert isinstance(probe.reason, str) and len(probe.reason) > 0

    real_import = builtins.__import__

    def _block_wasmtime(name: str, *args, **kwargs):
        if name == "wasmtime":
            raise ImportError("simulated missing wasmtime")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", _block_wasmtime)
    missing_probe = probe_wasi_runtime()
    assert missing_probe.available is False
    assert missing_probe.package_version is None
    assert missing_probe.supports_fuel is False
    assert missing_probe.supports_wasi is False
    assert "simulated missing wasmtime" in (missing_probe.reason or "")

    host = WasiHost()
    with pytest.raises(WasmtimeUnavailableError):
        host.compile_module(build_calc_wasm())


# ---------------------------------------------------------------------------
# 3. Deterministic Python reference parity against breaks.py (no wasmtime)
# ---------------------------------------------------------------------------

_PARITY_WORK_DATE = date(2026, 6, 1)
_PARITY_START_UTC = datetime(2026, 6, 1, 8, 0, tzinfo=timezone.utc)
_SNAP_NO_AUTO = RuleSnapshot(
    rule_model_id="wasi-poc-parity",
    rule_snapshot_version=1,
    effective_from=date(2026, 1, 1),
    auto_break_enabled=False,
    allow_short_break_credit=True,
)
_SNAP_WITH_AUTO = RuleSnapshot(
    rule_model_id="wasi-poc-parity",
    rule_snapshot_version=1,
    effective_from=date(2026, 1, 1),
    auto_break_enabled=True,
    allow_short_break_credit=True,
)


@pytest.mark.parametrize("dauer,pause,is_minor", PARITY_CASES)
def test_reference_parity_with_calc_engine_breaks(dauer: int, pause: int, is_minor: int) -> None:
    presence = [(_PARITY_START_UTC, _PARITY_START_UTC + timedelta(minutes=dauer))] if dauer > 0 else []
    breaks = [(_PARITY_START_UTC, _PARITY_START_UTC + timedelta(minutes=pause))] if pause > 0 else []

    engine_net = evaluate_day_breaks(
        work_date=_PARITY_WORK_DATE,
        presence_windows=presence,
        recorded_breaks=breaks,
        paid_interruptions=[],
        snapshot=_SNAP_NO_AUTO,
        order_bookings=[],
        is_minor=bool(is_minor),
    )
    net_before = ref_netto_minuten(dauer, pause)
    assert net_before == engine_net.paid_net_min

    req = ref_arbzg_pflichtpause_min(net_before, is_minor)
    assert req == _statutory_required_break_min(net_before, bool(is_minor))

    engine_auto = evaluate_day_breaks(
        work_date=_PARITY_WORK_DATE,
        presence_windows=presence,
        recorded_breaks=breaks,
        paid_interruptions=[],
        snapshot=_SNAP_WITH_AUTO,
        order_bookings=[],
        is_minor=bool(is_minor),
    )
    _, auto_deduct = _einschleif_auto_deduction(net_before, max(0, pause), bool(is_minor))
    expected_paid_net = max(0, net_before - auto_deduct)
    assert engine_auto.paid_net_min == expected_paid_net
    assert ref_arbzg_netto_mit_autopause(dauer, pause, is_minor) == engine_auto.paid_net_min


# ---------------------------------------------------------------------------
# 4. Real Wasmtime execution, parity, traps, isolation & benchmarks
# ---------------------------------------------------------------------------


@requires_wasmtime
def test_wasm_calc_poc_parity_with_domain_engine() -> None:
    host = WasiHost()
    calc_bytes = CALC_WASM_PATH.read_bytes()

    cold = host.call(calc_bytes, "abi_version")
    assert cold.value == 1
    assert cold.warm is False
    assert cold.compile_ms > 0.0
    assert cold.fuel_consumed > 0

    compiled = host.compile_module(calc_bytes)
    for dauer, pause, is_minor in PARITY_CASES:
        net_res = host.call(compiled, "netto_minuten", dauer, pause)
        assert net_res.warm is True
        assert net_res.compile_ms == 0.0
        assert net_res.value == ref_netto_minuten(dauer, pause)

        net_before = net_res.value
        req_res = host.call(compiled, "arbzg_pflichtpause_min", net_before, is_minor)
        assert req_res.value == _statutory_required_break_min(net_before, bool(is_minor))

        auto_res = host.call(compiled, "arbzg_netto_mit_autopause", dauer, pause, is_minor)
        _, auto_deduct = _einschleif_auto_deduction(net_before, max(0, pause), bool(is_minor))
        assert auto_res.value == max(0, net_before - auto_deduct)


@requires_wasmtime
def test_wasm_loop_trap_exhausts_fuel_deterministically() -> None:
    budget = 50_000
    host = WasiHost(WasiSandboxPolicy(fuel_budget=budget))
    trap_bytes = LOOP_TRAP_WASM_PATH.read_bytes()

    with pytest.raises(SandboxTrapError) as exc_info:
        host.call(trap_bytes, "loop_trap")

    err = exc_info.value
    assert err.trap_code == "OUT_OF_FUEL"
    assert err.fuel_budget == budget
    assert err.fuel_consumed == budget


@requires_wasmtime
def test_wasm_memory_cap_and_oob_trap_enforced() -> None:
    host = WasiHost(WasiSandboxPolicy(max_memory_bytes=65_536))
    trap_bytes = LOOP_TRAP_WASM_PATH.read_bytes()

    grow_res = host.call(trap_bytes, "memory_grow_trap", 1)
    assert grow_res.value == -1

    with pytest.raises(SandboxTrapError) as exc_info:
        host.call(trap_bytes, "oob_write_trap", 65_536)
    assert exc_info.value.trap_code == "MEMORY_OUT_OF_BOUNDS"


@requires_wasmtime
def test_wasi_deny_by_default_blocks_env_fs_and_unknown_imports(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TIMESTAMPS_SENSITIVE_PROBE", "must_not_leak")
    host = WasiHost(WasiSandboxPolicy(max_memory_bytes=65_536))

    env_res = host.call(build_wasi_env_probe_wasm(), "probe_env_count")
    assert env_res.value == 0

    fs_res = host.call(build_wasi_fs_probe_wasm(), "probe_preopen_errno")
    assert fs_res.value == 8  # WASI EBADF (0 preopened directories)

    with pytest.raises(CapabilityViolationError):
        host.call(build_unauthorized_import_wasm("host_secret", "read_db_url"), "exfiltrate")

    with pytest.raises(CapabilityViolationError):
        host.call(
            build_unauthorized_import_wasm("wasi_snapshot_preview1", "sock_accept"),
            "exfiltrate",
        )


@requires_wasmtime
def test_wasm_cold_warm_latency_benchmark() -> None:
    stats = benchmark_cold_warm(
        CALC_WASM_PATH.read_bytes(),
        "netto_minuten",
        (480, 30),
        iterations=25,
    )
    assert stats["cold_total_ms"] > 0.0
    assert stats["warm_median_ms"] > 0.0
    assert stats["warm_p95_ms"] >= stats["warm_median_ms"]
    assert stats["fuel_consumed"] > 0
