"""Deny-by-default WASI / WebAssembly host bridge for ADR-001 Pillar 1 PoC.

See ``docs/adr/ADR-001-isolation-architecture.md``. Enforces capability-based
isolation (no inherited host environment, zero preopened directories, no network
sockets, strict fuel metering, and bounded linear memory) using ``wasmtime``
when installed, with clean degradation via ``probe_wasi_runtime()`` and
``WasmtimeUnavailableError`` when absent.
"""
from __future__ import annotations

import ctypes
from dataclasses import dataclass
from importlib import metadata as importlib_metadata
import statistics
import time
from typing import Any, Dict, Optional, Sequence, Tuple, Union

from sandbox_poc.reference import (
    ref_arbzg_netto_mit_autopause as ref_arbzg_netto_mit_autopause,
    ref_arbzg_pflichtpause_min as ref_arbzg_pflichtpause_min,
    ref_netto_minuten as ref_netto_minuten,
)
from sandbox_poc.wasm_inspect import WasmBinaryInfo, WasmMemoryLimit, inspect_wasm_binary

# Prefix, not a name list: the gate must hold for every sock_* import a
# runtime defines, including ones added after this policy was written.
FORBIDDEN_WASI_NETWORK_IMPORT_PREFIX = "sock_"

ALLOWED_WASI_MODULE = "wasi_snapshot_preview1"

# Wasmtime defaults async_stack_size to 2 MiB; exceeding it causes a native C
# engine creation failure (NULL pointer / access violation on Windows x64).
MAX_WASM_STACK_BYTES = 2 * 1024 * 1024
MAX_TABLES = 16
MAX_INSTANCES = 16
MAX_TABLE_ELEMENTS = 65_536


class WasiSandboxError(RuntimeError):
    """Base error class for all sandbox policy, runtime, and guest trap failures."""


class WasmtimeUnavailableError(WasiSandboxError):
    """Raised when ``wasmtime`` is required for binary execution but not installed."""


class CapabilityViolationError(WasiSandboxError):
    """Raised when a sandbox policy or WASM module violates deny-by-default rules."""


class SandboxTrapError(WasiSandboxError):
    """Raised when WASM execution traps (e.g., fuel exhaustion or OOB memory)."""

    def __init__(
        self,
        message: str,
        *,
        trap_code: Optional[str] = None,
        fuel_consumed: Optional[int] = None,
        fuel_budget: int = 0,
    ) -> None:
        super().__init__(message)
        self.trap_code = trap_code
        self.fuel_consumed = fuel_consumed
        self.fuel_budget = fuel_budget


@dataclass(frozen=True)
class WasiRuntimeProbe:
    """Result of probing the local Python environment for WASI/wasmtime support."""

    available: bool
    package_version: Optional[str]
    supports_fuel: bool
    supports_wasi: bool
    reason: Optional[str] = None


def probe_wasi_runtime() -> WasiRuntimeProbe:
    """Detect whether ``wasmtime`` is importable and exposes fuel + WASI APIs."""
    try:
        import wasmtime  # type: ignore[import-not-found]
    except Exception as exc:  # pragma: no cover - exercised when wasmtime absent
        return WasiRuntimeProbe(
            available=False,
            package_version=None,
            supports_fuel=False,
            supports_wasi=False,
            reason=f"{type(exc).__name__}: {exc}",
        )

    try:
        version = importlib_metadata.version("wasmtime")
    except Exception:
        version = getattr(wasmtime, "__version__", None)

    cfg = wasmtime.Config()
    try:
        cfg.consume_fuel = True
        supports_fuel = hasattr(wasmtime.Store, "set_fuel")
    except Exception:
        supports_fuel = False
    supports_wasi = hasattr(wasmtime, "WasiConfig") and hasattr(wasmtime, "Linker")
    return WasiRuntimeProbe(
        available=True,
        package_version=version,
        supports_fuel=supports_fuel,
        supports_wasi=supports_wasi,
        reason=None,
    )


def _require_wasmtime() -> Any:
    """Import ``wasmtime`` or raise ``WasmtimeUnavailableError``."""
    try:
        import wasmtime  # type: ignore[import-not-found]
        return wasmtime
    except Exception as exc:  # pragma: no cover - exercised when wasmtime absent
        raise WasmtimeUnavailableError(
            "wasmtime runtime is not installed in this Python environment"
        ) from exc


def _validate_policy_int(name: str, value: Any, low: int, high: int) -> None:
    """Enforce exact ``int`` type (no bool/float/subclass) and inclusive bounds."""
    if type(value) is not int:
        raise CapabilityViolationError(
            f"{name} must be an int in [{low}, {high}], got {type(value).__name__}"
        )
    if not (low <= value <= high):
        label = str(value) if abs(value) <= 10**18 else f"int({value.bit_length()} bits)"
        raise CapabilityViolationError(f"{name} out of bounds [{low}, {high}]: {label}")


@dataclass(frozen=True)
class WasiSandboxPolicy:
    """Strict deny-by-default capability policy for WASM/WASI guest execution."""

    inherit_env: bool = False
    preopen_dirs: Tuple[str, ...] = ()
    allow_network: bool = False
    inherit_stdio: bool = False
    fuel_budget: int = 100_000
    max_memory_bytes: int = 64 * 1024 * 1024
    max_wasm_stack_bytes: int = 512 * 1024
    max_tables: int = 1
    max_instances: int = 1
    max_table_elements: int = 1024

    def validate(self) -> None:
        """Verify all deny-by-default invariants before any module compiles or runs."""
        if self.inherit_env is not False:
            raise CapabilityViolationError("inherit_env=True is forbidden by deny-by-default policy")
        if type(self.preopen_dirs) is not tuple or len(self.preopen_dirs) != 0:
            raise CapabilityViolationError("preopen_dirs must be empty (0 filesystem mounts)")
        if self.allow_network is not False:
            raise CapabilityViolationError("allow_network=True is forbidden by deny-by-default policy")
        if self.inherit_stdio is not False:
            raise CapabilityViolationError("inherit_stdio=True is forbidden by deny-by-default policy")
        _validate_policy_int("fuel_budget", self.fuel_budget, 1, 10_000_000)
        _validate_policy_int("max_memory_bytes", self.max_memory_bytes, 65_536, 256 * 1024 * 1024)
        _validate_policy_int(
            "max_wasm_stack_bytes", self.max_wasm_stack_bytes, 16_384, MAX_WASM_STACK_BYTES
        )
        _validate_policy_int("max_tables", self.max_tables, 0, MAX_TABLES)
        _validate_policy_int("max_instances", self.max_instances, 1, MAX_INSTANCES)
        _validate_policy_int("max_table_elements", self.max_table_elements, 0, MAX_TABLE_ELEMENTS)

    def validate_module_info(self, info: WasmBinaryInfo) -> None:
        """Statically verify binary imports and all declared/imported memories fit policy."""
        self.validate()
        memories = info.memories
        if not memories and info.initial_memory_pages > 0:
            memories = (
                WasmMemoryLimit(
                    initial_pages=info.initial_memory_pages,
                    max_pages=info.max_memory_pages,
                    imported=False,
                ),
            )
        if len(memories) > 1:
            raise CapabilityViolationError(
                f"Module declares {len(memories)} linear memories (defined or imported); "
                "maximum allowed is 1"
            )
        for index, mem in enumerate(memories):
            initial_bytes = mem.initial_pages * 65_536
            if initial_bytes > self.max_memory_bytes:
                origin = "imported" if mem.imported else "defined"
                raise CapabilityViolationError(
                    f"Module {origin} memory #{index} initial size {initial_bytes} bytes "
                    f"exceeds cap {self.max_memory_bytes}"
                )
        for mod_name, field_name in info.imports:
            if mod_name != ALLOWED_WASI_MODULE:
                raise CapabilityViolationError(
                    f"Unauthorized import module '{mod_name}.{field_name}' rejected"
                )
            if field_name.startswith(FORBIDDEN_WASI_NETWORK_IMPORT_PREFIX):
                raise CapabilityViolationError(
                    f"Network WASI import '{mod_name}.{field_name}' rejected"
                )


@dataclass(frozen=True)
class SandboxCallResult:
    """Result and telemetry of a single sandboxed WASM function invocation."""

    value: int
    fuel_budget: int
    fuel_consumed: int
    fuel_remaining: int
    compile_ms: float
    instantiate_ms: float
    exec_ms: float
    total_ms: float
    warm: bool


@dataclass
class CompiledSandboxModule:
    """Pre-compiled WASM module bound to a fuel-metered engine for warm calls."""

    engine: Any
    module: Any
    binary_info: WasmBinaryInfo
    compile_ms: float


def _build_engine(wasmtime_mod: Any, policy: WasiSandboxPolicy) -> Any:
    cfg = wasmtime_mod.Config()
    cfg.consume_fuel = True
    cfg.wasm_threads = False
    cfg.epoch_interruption = False
    try:
        cfg.max_wasm_stack = policy.max_wasm_stack_bytes
        engine = wasmtime_mod.Engine(cfg)
    except (wasmtime_mod.WasmtimeError, ctypes.ArgumentError, OSError, TypeError, ValueError) as exc:
        raise CapabilityViolationError(f"Sandbox engine rejected policy: {exc}") from exc
    if hasattr(engine, "_ptr") and not bool(engine._ptr):
        # Clear NULL handle before GC so Managed.__del__ never calls wasm_engine_delete(NULL).
        try:
            engine._ptr = None
        except Exception:
            pass
        raise CapabilityViolationError(
            f"Sandbox engine rejected configuration (max_wasm_stack_bytes={policy.max_wasm_stack_bytes})"
        )
    return engine


def _extract_trap_code(exc: Any) -> str:
    code = getattr(exc, "trap_code", None)
    if code is None:
        return "UNKNOWN_TRAP"
    return getattr(code, "name", None) or str(code)


def _guest_error(
    wt: Any, exc: Any, *, stage: str, label: str, fuel_budget: int, fuel_left: int
) -> Exception:
    """Map a wasmtime error raised while the guest runs onto the host's error types.

    ``ExitTrap`` (the guest called ``proc_exit``) is a ``WasmtimeError``, not a
    ``Trap``, and carries an exit status instead of a trap message.
    """
    if isinstance(exc, wt.Trap):
        return SandboxTrapError(
            f"WASM trap in {label}: {exc.message}",
            trap_code=_extract_trap_code(exc),
            fuel_consumed=fuel_budget - fuel_left,
            fuel_budget=fuel_budget,
        )
    if isinstance(exc, wt.ExitTrap):
        return SandboxTrapError(
            f"WASM exited in {label} with status {exc.code}",
            trap_code="EXIT",
            fuel_consumed=fuel_budget - fuel_left,
            fuel_budget=fuel_budget,
        )
    return CapabilityViolationError(f"Sandbox rejected {stage}: {exc}")


def _check_i32_call(wt: Any, fn: Any, store: Any, func_name: str, args: Sequence[int]) -> None:
    """Reject an export outside the i32 ABI, a wrong argument count, and arguments that would wrap.

    wasmtime keeps only the low 32 bits of an ``i32`` argument, so ``-(2**31) - 1``
    reaches the guest as ``2147483647`` and comes back as a result, not as an error.
    """
    if not isinstance(fn, wt.Func):
        raise CapabilityViolationError(f"Export '{func_name}' is not a function")
    func_type = fn.type(store)
    i32 = wt.ValType.i32()
    if any(param != i32 for param in func_type.params) or func_type.results != [i32]:
        raise CapabilityViolationError(f"Export '{func_name}' does not use the i32 ABI")
    if len(args) != len(func_type.params):
        raise ValueError(f"'{func_name}' expects {len(func_type.params)} arguments, got {len(args)}")
    for index, arg in enumerate(args):
        # type(), not isinstance(): bool and int subclasses that override their
        # comparisons would otherwise get past the range check. Never call repr(arg).
        if type(arg) is not int:
            raise ValueError(
                f"Argument {index} for '{func_name}' is not a signed 32-bit integer "
                f"(got {type(arg).__name__})"
            )
        if not (-(2**31) <= arg <= 2**31 - 1):
            raise ValueError(
                f"Argument {index} for '{func_name}' is not a signed 32-bit integer "
                "(out of i32 range)"
            )


class WasiHost:
    """Executes WASM functions inside an isolated, fuel- and memory-capped WASI sandbox."""

    def __init__(self, policy: Optional[WasiSandboxPolicy] = None) -> None:
        self.policy = policy or WasiSandboxPolicy()
        self.policy.validate()

    def compile_module(self, wasm_bytes: bytes) -> CompiledSandboxModule:
        """Validate binary capabilities statically and compile for warm reuse."""
        info = inspect_wasm_binary(wasm_bytes)
        self.policy.validate_module_info(info)
        wt = _require_wasmtime()
        t0 = time.perf_counter()
        engine = _build_engine(wt, self.policy)
        try:
            module = wt.Module(engine, wasm_bytes)
        except wt.WasmtimeError as exc:
            raise CapabilityViolationError(f"WASM compilation failed: {exc}") from exc
        compile_ms = (time.perf_counter() - t0) * 1000.0
        return CompiledSandboxModule(
            engine=engine,
            module=module,
            binary_info=info,
            compile_ms=compile_ms,
        )

    def call(
        self,
        target: Union[bytes, CompiledSandboxModule],
        func_name: str,
        *args: int,
    ) -> SandboxCallResult:
        """Invoke an exported i32 function in a fresh, deny-by-default Store.

        A wrong argument count or an argument outside the signed 32-bit range
        raises ``ValueError``; an export outside the i32 ABI raises
        ``CapabilityViolationError``. Neither reaches the guest.
        """
        self.policy.validate()
        if type(func_name) is not str:
            raise ValueError(f"Export name must be str, got {type(func_name).__name__}")
        wt = _require_wasmtime()
        total_start = time.perf_counter()

        if isinstance(target, CompiledSandboxModule):
            compiled = target
            warm = True
            compile_ms = 0.0
            self.policy.validate_module_info(compiled.binary_info)
        else:
            compiled = self.compile_module(target)
            warm = False
            compile_ms = compiled.compile_ms

        store = wt.Store(compiled.engine)
        try:
            store.set_fuel(self.policy.fuel_budget)
            store.set_limits(
                memory_size=self.policy.max_memory_bytes,
                table_elements=self.policy.max_table_elements,
                instances=self.policy.max_instances,
                tables=self.policy.max_tables,
                memories=1,
            )
        except (wt.WasmtimeError, ctypes.ArgumentError, OSError, TypeError, ValueError) as exc:
            raise CapabilityViolationError(f"Sandbox store rejected policy limits: {exc}") from exc

        # Strict deny-by-default WASI config: no inherit_env, no preopen_dir, no stdio.
        wasi_cfg = wt.WasiConfig()
        store.set_wasi(wasi_cfg)

        linker = wt.Linker(compiled.engine)
        linker.define_wasi()

        inst_start = time.perf_counter()
        try:
            instance = linker.instantiate(store, compiled.module)
        except (wt.Trap, wt.WasmtimeError) as exc:
            # A start function runs here, so it can trap or exit before any export is called.
            raise _guest_error(
                wt,
                exc,
                stage="instantiation",
                label="the start function",
                fuel_budget=self.policy.fuel_budget,
                fuel_left=store.get_fuel(),
            ) from exc
        instantiate_ms = (time.perf_counter() - inst_start) * 1000.0

        exports = instance.exports(store)
        fn = exports.get(func_name)
        if fn is None:
            raise CapabilityViolationError(f"Exported function '{func_name}' not found in module")
        _check_i32_call(wt, fn, store, func_name, args)

        exec_start = time.perf_counter()
        try:
            raw_result = fn(store, *args)
        except (wt.Trap, wt.WasmtimeError) as exc:
            raise _guest_error(
                wt,
                exc,
                stage=f"the call of '{func_name}'",
                label=f"'{func_name}'",
                fuel_budget=self.policy.fuel_budget,
                fuel_left=store.get_fuel(),
            ) from exc
        exec_ms = (time.perf_counter() - exec_start) * 1000.0
        fuel_remaining = store.get_fuel()
        total_ms = (time.perf_counter() - total_start) * 1000.0

        return SandboxCallResult(
            value=int(raw_result),
            fuel_budget=self.policy.fuel_budget,
            fuel_consumed=self.policy.fuel_budget - fuel_remaining,
            fuel_remaining=fuel_remaining,
            compile_ms=compile_ms,
            instantiate_ms=instantiate_ms,
            exec_ms=exec_ms,
            total_ms=total_ms,
            warm=warm,
        )


def benchmark_cold_warm(
    wasm_bytes: bytes,
    func_name: str,
    args: Sequence[int],
    *,
    iterations: int = 30,
    policy: Optional[WasiSandboxPolicy] = None,
) -> Dict[str, float]:
    """Measure cold (compile+instantiate+call) vs warm (instantiate+call) latencies in ms."""
    host = WasiHost(policy=policy)
    cold = host.call(wasm_bytes, func_name, *args)
    compiled = host.compile_module(wasm_bytes)
    warm_samples = [host.call(compiled, func_name, *args).total_ms for _ in range(iterations)]
    warm_sorted = sorted(warm_samples)
    p95_idx = min(len(warm_sorted) - 1, max(0, int(len(warm_sorted) * 0.95) - 1))
    return {
        "cold_total_ms": round(cold.total_ms, 3),
        "cold_compile_ms": round(cold.compile_ms, 3),
        "warm_mean_ms": round(statistics.mean(warm_samples), 3),
        "warm_median_ms": round(statistics.median(warm_samples), 3),
        "warm_p95_ms": round(warm_sorted[p95_idx], 3),
        "warm_min_ms": round(min(warm_samples), 3),
        "warm_max_ms": round(max(warm_samples), 3),
        "fuel_consumed": float(cold.fuel_consumed),
    }
