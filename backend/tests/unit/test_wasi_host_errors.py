"""Error contract of ``WasiHost.call``: no raw ``wasmtime`` exception reaches the caller."""
from __future__ import annotations

import ctypes
import pytest

from sandbox_poc import (
    CALC_WASM_PATH,
    MAX_INSTANCES,
    MAX_TABLE_ELEMENTS,
    MAX_TABLES,
    MAX_WASM_STACK_BYTES,
    CapabilityViolationError,
    SandboxTrapError,
    WasiHost,
    WasiSandboxError,
    WasiSandboxPolicy,
    WasmtimeUnavailableError,
    inspect_wasm_binary,
    probe_wasi_runtime,
)
from sandbox_poc.wasi_host import _build_engine

_RUNTIME = probe_wasi_runtime()
requires_wasmtime = pytest.mark.skipif(not _RUNTIME.available, reason="requires wasmtime")

# Minimal module whose start function is an infinite loop: type () -> (), one
# function of that type, one memory page, start = function 0, body loop { br 0 }.
TRAPPING_START_WASM = (
    b"\x00asm\x01\x00\x00\x00"
    b"\x01\x04\x01\x60\x00\x00"
    b"\x03\x02\x01\x00"
    b"\x05\x03\x01\x00\x01"
    b"\x08\x01\x00"
    b"\x0a\x09\x01\x07\x00\x03\x40\x0c\x00\x0b\x0b"
)


@requires_wasmtime
def test_start_trap_raises_sandbox_trap_error() -> None:
    budget = 50_000
    # The module is statically allowed; the start function runs during instantiation.
    WasiSandboxPolicy().validate_module_info(inspect_wasm_binary(TRAPPING_START_WASM))

    with pytest.raises(SandboxTrapError) as exc_info:
        WasiHost(WasiSandboxPolicy(fuel_budget=budget)).call(TRAPPING_START_WASM, "probe")

    assert exc_info.value.trap_code == "OUT_OF_FUEL"
    assert exc_info.value.fuel_consumed == budget


# Modules importing wasi_snapshot_preview1.proc_exit. The static gate allows the
# import because it is not a sock_* import, so the guest can end its own run.
PROC_EXIT_IN_EXPORT_WASM = (
    b"\x00asm\x01\x00\x00\x00"
    b"\x01\x09\x02\x60\x01\x7f\x00\x60\x00\x01\x7f"  # (i32) -> () and () -> i32
    b"\x02\x24\x01\x16wasi_snapshot_preview1\x09proc_exit\x00\x00"
    b"\x03\x02\x01\x01"
    b"\x05\x03\x01\x00\x01"  # one memory page
    b"\x07\x15\x02\x08exit_now\x00\x01\x06memory\x02\x00"
    b"\x0a\x0a\x01\x08\x00\x41\x00\x10\x00\x41\x00\x0b"  # i32.const 0; call 0
)
PROC_EXIT_IN_START_WASM = (
    b"\x00asm\x01\x00\x00\x00"
    b"\x01\x08\x02\x60\x01\x7f\x00\x60\x00\x00"
    b"\x02\x24\x01\x16wasi_snapshot_preview1\x09proc_exit\x00\x00"
    b"\x03\x02\x01\x01"
    b"\x05\x03\x01\x00\x01"
    b"\x07\x0a\x01\x06memory\x02\x00"
    b"\x08\x01\x01"  # start = function 1
    b"\x0a\x08\x01\x06\x00\x41\x00\x10\x00\x0b"
)
# The export variant without the memory export: WASI refuses to run it.
PROC_EXIT_WITHOUT_MEMORY_WASM = (
    b"\x00asm\x01\x00\x00\x00"
    b"\x01\x09\x02\x60\x01\x7f\x00\x60\x00\x01\x7f"
    b"\x02\x24\x01\x16wasi_snapshot_preview1\x09proc_exit\x00\x00"
    b"\x03\x02\x01\x01"
    b"\x07\x0c\x01\x08exit_now\x00\x01"
    b"\x0a\x0a\x01\x08\x00\x41\x00\x10\x00\x41\x00\x0b"
)


@pytest.mark.parametrize(
    ("wasm", "func_name", "where"),
    [
        (PROC_EXIT_IN_EXPORT_WASM, "exit_now", "'exit_now'"),
        (PROC_EXIT_IN_START_WASM, "probe", "the start function"),
    ],
)
@requires_wasmtime
def test_proc_exit_raises_sandbox_trap_error(wasm: bytes, func_name: str, where: str) -> None:
    with pytest.raises(SandboxTrapError) as exc_info:
        WasiHost().call(wasm, func_name)

    assert exc_info.value.trap_code == "EXIT"
    assert where in str(exc_info.value)


@requires_wasmtime
def test_wasi_call_without_memory_rejected() -> None:
    # WASI needs the exported guest memory, so proc_exit is never reached.
    with pytest.raises(CapabilityViolationError, match="'exit_now'"):
        WasiHost().call(PROC_EXIT_WITHOUT_MEMORY_WASM, "exit_now")


# Module exporting an (i64) -> i32 function "f" that returns 0. It is statically
# allowed, but outside the i32 ABI the host promises to call.
I64_ARGUMENT_WASM = (
    b"\x00asm\x01\x00\x00\x00"
    b"\x01\x06\x01\x60\x01\x7e\x01\x7f"
    b"\x03\x02\x01\x00"
    b"\x07\x05\x01\x01f\x00\x00"
    b"\x0a\x06\x01\x04\x00\x41\x00\x0b"
)


@requires_wasmtime
def test_call_rejects_args_outside_i32_range() -> None:
    # wasmtime keeps only the low 32 bits of an i32 argument: -(2**31) - 1
    # reaches the guest as 2147483647 and comes back as a result, not an error.
    host = WasiHost()
    compiled = host.compile_module(CALC_WASM_PATH.read_bytes())

    for dauer, pause in ((-(2**31) - 1, 0), (480 + 2**32, 0), (480, 2**31)):
        with pytest.raises(ValueError, match="signed 32-bit integer"):
            host.call(compiled, "netto_minuten", dauer, pause)

    # The bounds themselves are valid.
    assert host.call(compiled, "netto_minuten", 2**31 - 1, 0).value == 2**31 - 1
    assert host.call(compiled, "netto_minuten", -(2**31), 2**31 - 1).value == 0

    # bool and int subclasses are not i32 arguments: a subclass can override its
    # comparisons and slip past the range check.
    class Unbounded(int):
        def __ge__(self, other):
            return True

        def __le__(self, other):
            return True

    for bad in (True, Unbounded(2**40)):
        with pytest.raises(ValueError, match="signed 32-bit integer"):
            host.call(compiled, "netto_minuten", bad, 0)


@requires_wasmtime
def test_call_rejects_bad_arity_or_export() -> None:
    host = WasiHost()
    compiled = host.compile_module(CALC_WASM_PATH.read_bytes())

    with pytest.raises(ValueError, match="expects 2 arguments, got 1"):
        host.call(compiled, "netto_minuten", 480)
    with pytest.raises(ValueError, match="signed 32-bit integer"):
        host.call(compiled, "netto_minuten", 1.5, 0)

    # The kernel exports its linear memory next to its functions.
    with pytest.raises(CapabilityViolationError, match="'memory' is not a function"):
        host.call(compiled, "memory")

    with pytest.raises(CapabilityViolationError, match="'f' does not use the i32 ABI"):
        host.call(I64_ARGUMENT_WASM, "f", 1)


# ---------------------------------------------------------------------------
# Policy validation, stack ceiling, and hostile repr error-contract guards (#290)
# ---------------------------------------------------------------------------


class _ExplodingRepr:
    def __repr__(self) -> str:
        raise RuntimeError("boom in __repr__")


class _UnboundedInt(int):
    def __ge__(self, other: object) -> bool:
        return True

    def __le__(self, other: object) -> bool:
        return True


def test_sandbox_error_hierarchy_is_closed() -> None:
    assert issubclass(WasiSandboxError, RuntimeError)
    assert issubclass(CapabilityViolationError, WasiSandboxError)
    assert issubclass(SandboxTrapError, WasiSandboxError)
    assert issubclass(WasmtimeUnavailableError, WasiSandboxError)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"max_wasm_stack_bytes": MAX_WASM_STACK_BYTES + 1},
        {"max_wasm_stack_bytes": 16_383},
        {"max_wasm_stack_bytes": 65_536.5},
        {"max_wasm_stack_bytes": True},
        {"max_table_elements": 1.5},
        {"max_table_elements": -1},
        {"max_table_elements": True},
        {"max_table_elements": MAX_TABLE_ELEMENTS + 1},
        {"max_table_elements": _UnboundedInt(2**40)},
        {"max_instances": 0},
        {"max_instances": -1},
        {"max_instances": 1.5},
        {"max_instances": True},
        {"max_instances": MAX_INSTANCES + 1},
        {"max_instances": 2**64},
        {"max_tables": -1},
        {"max_tables": 1.5},
        {"max_tables": True},
        {"max_tables": MAX_TABLES + 1},
        {"fuel_budget": True},
        {"fuel_budget": 100.5},
        {"max_memory_bytes": True},
        {"max_memory_bytes": 65_536.5},
        {"inherit_env": 1},
        {"allow_network": "yes"},
        {"inherit_stdio": 1},
        {"preopen_dirs": ["/etc"]},
        {"preopen_dirs": None},
        {"max_table_elements": _ExplodingRepr()},
        {"fuel_budget": _ExplodingRepr()},
    ],
)
def test_policy_rejects_invalid_types_and_bounds_with_capability_error(kwargs: dict) -> None:
    policy = WasiSandboxPolicy(**kwargs)
    with pytest.raises(CapabilityViolationError):
        policy.validate()
    with pytest.raises(CapabilityViolationError):
        WasiHost(policy)


def test_build_engine_maps_null_handle_and_oserror_to_capability_error() -> None:
    class _FakeWasmtimeError(Exception):
        pass

    class _FakeConfig:
        consume_fuel = False
        wasm_threads = True
        epoch_interruption = True
        max_wasm_stack = 0

    class _NullEngine:
        def __init__(self, _cfg: object) -> None:
            self._ptr = False

    class _FakeWtNull:
        WasmtimeError = _FakeWasmtimeError
        Config = _FakeConfig
        Engine = _NullEngine

    with pytest.raises(CapabilityViolationError, match="rejected configuration"):
        _build_engine(_FakeWtNull(), WasiSandboxPolicy())

    class _RaisingEngine:
        def __init__(self, _cfg: object) -> None:
            raise OSError("native access violation")

    class _FakeWtOsError:
        WasmtimeError = _FakeWasmtimeError
        Config = _FakeConfig
        Engine = _RaisingEngine

    with pytest.raises(CapabilityViolationError, match="rejected policy"):
        _build_engine(_FakeWtOsError(), WasiSandboxPolicy())

    class _ArgErrEngine:
        def __init__(self, _cfg: object) -> None:
            raise ctypes.ArgumentError("argument 3: TypeError: bad int")

    class _FakeWtArgErr:
        WasmtimeError = _FakeWasmtimeError
        Config = _FakeConfig
        Engine = _ArgErrEngine

    with pytest.raises(CapabilityViolationError, match="rejected policy"):
        _build_engine(_FakeWtArgErr(), WasiSandboxPolicy())


def test_inspect_rejects_non_bytes_input() -> None:
    with pytest.raises(ValueError, match="must be bytes"):
        inspect_wasm_binary(_ExplodingRepr())  # type: ignore[arg-type]


@requires_wasmtime
def test_max_wasm_stack_ceiling_and_zero_table_limits_execute_cleanly() -> None:
    policy = WasiSandboxPolicy(
        max_wasm_stack_bytes=MAX_WASM_STACK_BYTES,
        max_tables=0,
        max_table_elements=0,
        max_instances=1,
    )
    res = WasiHost(policy).call(CALC_WASM_PATH.read_bytes(), "netto_minuten", 480, 30)
    assert res.value == 450


@requires_wasmtime
def test_call_boundary_does_not_leak_hostile_repr_exception() -> None:
    host = WasiHost()
    compiled = host.compile_module(CALC_WASM_PATH.read_bytes())

    with pytest.raises(ValueError, match="_ExplodingRepr"):
        host.call(compiled, "netto_minuten", _ExplodingRepr(), 0)  # type: ignore[arg-type]

    with pytest.raises(ValueError, match="_ExplodingRepr"):
        host.call(compiled, _ExplodingRepr(), 480, 30)  # type: ignore[arg-type]



