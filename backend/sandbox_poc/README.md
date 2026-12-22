# ADR-001 Pillar 1 — WebAssembly / WASI Sandbox PoC

Architecture decision & overall pillar status: [ADR-001](../../../docs/adr/ADR-001-isolation-architecture.md).

Isolated Proof of Concept for executing deterministic time-calculation kernels inside a capability-denied WebAssembly / WASI sandbox (`wasmtime`).

## Scope & Ownership

- `sandbox_poc/wasm_builder.py` — Pure-Python deterministic WASM 1.0 MVP binary encoder and probe generators.
- `sandbox_poc/wasm_inspect.py` — Static binary inspector (`inspect_wasm_binary`, `WasmMemoryLimit`): imports, exports, and all defined/imported memory limits decoded before anything is compiled.
- `sandbox_poc/reference.py` — Pure-Python reference implementations (`ref_netto_minuten`, `ref_arbzg_pflichtpause_min`, `ref_arbzg_netto_mit_autopause`) mirroring `calc_poc.wasm`.
- `sandbox_poc/calc_poc.wasm` — Reproducible calculation kernel (`netto_minuten`, `arbzg_pflichtpause_min`, `arbzg_netto_mit_autopause`, `abi_version`).
- `sandbox_poc/loop_trap.wasm` — Adversarial trap module (`loop_trap`, `memory_grow_trap`, `oob_write_trap`).
- `sandbox_poc/wasi_host.py` — Deny-by-default `WasiHost` bridge, `WasiSandboxPolicy`, closed `WasiSandboxError` hierarchy, `probe_wasi_runtime()`, and cold/warm latency benchmark helper.
- `scripts/check_sandbox_parity.py` — Exhaustive WASM-vs-`calc_engine` sweep over every minute of a working day (manual run, needs `wasmtime`).
- `tests/unit/test_wasi_sandbox_poc.py` — Static binary, capability contract, `calc_engine/breaks.py` (`evaluate_day_breaks`) parity, isolation, and latency tests.
- `tests/unit/test_wasi_host_errors.py` — Error contract of `WasiHost` and `WasiSandboxPolicy`: traps, `proc_exit`, runtime rejections, policy bounds/types, stack ceiling, and call boundary.
- `tests/unit/test_wasi_sandbox_isolation.py` — Static multi-/imported-memory gate (`#288`), real OS-level stdio isolation (`fd_write`/`fd_read`), and single-import WASI behavioral probes (`#291`).
- `tests/unit/test_sandbox_parity_check.py` — Input space, exit code, and red-ability of the parity sweep.

## Guest ABI (`calc_poc.wasm`)

All functions use a pure 32-bit integer (`i32`) ABI with zero host imports and bounded linear memory (1 initial page = 64 KiB, max 16 pages = 1 MiB). `WasiHost.call` only invokes exports with this shape (see *Call boundary* below).

| Export | Signature | Semantics |
|---|---|---|
| `abi_version` | `() -> i32` | Returns `1` |
| `netto_minuten` | `(dauer_min: i32, pause_min: i32) -> i32` | Clamps negative inputs to `0`, returns `max(0, dauer_min - pause_min)` without signed underflow |
| `arbzg_pflichtpause_min` | `(netto_vor_auto_min: i32, ist_minderjaehrig: i32) -> i32` | Statutory minimum break (`breaks.py::_statutory_required_break_min`) |
| `arbzg_netto_mit_autopause` | `(dauer_min: i32, pause_min: i32, ist_minderjaehrig: i32) -> i32` | Net minutes after ArbZG Einschleifregelung auto-break (`breaks.py::_einschleif_auto_deduction`) |

## Deny-by-Default Capability Policy (`WasiSandboxPolicy`)

Every invocation runs in a fresh `wasmtime.Store` with strict isolation:

| Capability / Limit | Default | Enforcement |
|---|---|---|
| Host environment (`inherit_env`) | `False` | Never inherited; `environ_sizes_get` observes `0` vars |
| Filesystem (`preopen_dirs`) | `()` (0 mounts) | No directory preopens; `fd_prestat_get(3, ...)` returns `EBADF` (`8`) |
| Network (`allow_network`) | `False` | Static pre-link gate rejects every `sock_*` WASI import by prefix, without `wasmtime` |
| Standard I/O (`inherit_stdio`) | `False` | Never attached to host stdin/stdout/stderr; verified with real WASI `fd_write(1/2)` and `fd_read(0/3)` probes against host streams and piped stdin |
| Non-WASI host imports | Forbidden | Static pre-link gate rejects any module outside `wasi_snapshot_preview1` |
| Malformed binary | Rejected | `inspect_wasm_binary` raises `ValueError` for what it cannot decode (non-`bytes`, unknown section id, unsupported memory flags, truncated input) instead of an `IndexError`. It does not validate the whole binary; wasmtime rejects the rest at compile time with `CapabilityViolationError` |
| Policy bounds & types | Enforced | `WasiSandboxPolicy.validate()` enforces exact `int` types (`type(x) is int`, rejecting `bool`/`float`/`int` subclasses) and inclusive bounds: `fuel_budget` `1..10_000_000`, `max_memory_bytes` `64 KiB..256 MiB`, `max_wasm_stack_bytes` `16 KiB..2 MiB` (wasmtime safe ceiling, avoiding > 2 MiB native C engine failures), `max_tables` `0..16`, `max_instances` `1..16`, `max_table_elements` `0..65_536`. Violations raise `CapabilityViolationError` (subclass of `WasiSandboxError`) |
| CPU / Instruction budget (`consume_fuel`) | `100_000` | Infinite loops trap deterministically with `TrapCode.OUT_OF_FUEL` |
| Guest traps | Surfaced | Fuel exhaustion and out-of-bounds access raise `SandboxTrapError` (subclass of `WasiSandboxError`) with `trap_code`, `fuel_consumed`, `fuel_budget`; so does a module whose start function traps. A guest calling `proc_exit` raises `SandboxTrapError` with `trap_code="EXIT"`. Never a raw `wasmtime.Trap` |
| Runtime rejections | Surfaced | Anything wasmtime refuses while configuring the engine/store, linking, or running — such as an unknown import, a WASI module without a memory export, or an engine rejection — raises `CapabilityViolationError`. Never a raw `wasmtime.WasmtimeError`, `OSError`, or `ctypes.ArgumentError` |
| Call boundary | Enforced | Only an `i32` function with all-`i32` parameters and one `i32` result is callable. A non-`str` export name, wrong argument count, or argument that is not a plain `int` within the signed 32-bit range raises `ValueError` (`bool` and `int` subclasses included; rejected values are formatted via `type(arg).__name__`, never `repr(arg)`). An export that is not such a function raises `CapabilityViolationError`. The requested function is not invoked |
| Linear memory (`max_memory_bytes`) | `64 MiB` (configurable `64 KiB`–`256 MiB`, max `1` memory) | Static pre-compile gate decodes **all** defined and imported memories, rejecting any module with `> 1` linear memory (defined or imported) or any defined/imported memory whose initial size exceeds `max_memory_bytes` with `CapabilityViolationError` before `compile_module`. At runtime `store.set_limits(..., memories=1, memory_size=max_memory_bytes)` caps `memory.grow` (returns `-1`); OOB access traps with `MEMORY_OUT_OF_BOUNDS` |
| Threads (`wasm_threads`) | `False` | Disabled in `wasmtime.Config` |

The call boundary matters because `wasmtime` keeps only the low 32 bits of an `i32` argument: without the check, `netto_minuten(-(2**31) - 1, 0)` returns `2147483647` instead of failing.

## Runtime Detection & Graceful Degradation

`probe_wasi_runtime()` detects `wasmtime` availability, fuel metering, and WASI support at runtime:

- When `wasmtime` is installed, `WasiHost` compiles and executes real WASM binaries.
- When `wasmtime` is absent, `WasiHost.compile_module()` / `call()` raise `WasmtimeUnavailableError`, while static header inspection (`inspect_wasm_binary`), policy validation (`WasiSandboxPolicy`), and reference parity (`ref_*`) remain executable without native bindings.

`wasmtime` is not part of `requirements.txt`. Without it the suite still passes, skipping every test that executes a module (5 in `test_wasi_sandbox_poc.py`, 8 in `test_wasi_host_errors.py`, 3 in `test_wasi_sandbox_isolation.py`, 3 in `test_sandbox_parity_check.py` = 19 skipped). This is the behavior on a bare `requirements.txt` install; GitHub Actions is currently disabled repo-wide (`#140`), so all PoC checks are run manually.

## Measured Latency (Windows x64, `wasmtime 51.0.0`) — Baseline

Measured via `benchmark_cold_warm(CALC_WASM_PATH.read_bytes(), "netto_minuten", (480, 30), iterations=100)`:

- **Cold call (compile + instantiate + exec):** `78.602 ms` total (`68.623 ms` Cranelift compile)
- **Warm call (pre-compiled `Module`, fresh isolated `Store` per call):**
  - Median: `1.539 ms`
  - Mean: `3.336 ms`
  - p95: `8.136 ms`
  - Min: `0.263 ms`
- **Fuel consumed per `netto_minuten` call:** `23` units

## Measured Latency (Linux x64, `wasmtime 51.0.0`)

Same call, same `wasmtime` version, recorded on 2026-12-18 on CPython 3.12.3, Linux 6.17 x86_64, Intel Core i7-4702MQ (4 cores / 8 threads), load average below 1, host code at commit `eb2d523a`. One fresh Python process per run, five runs; each Linux cell is the median with the min–max range of the five runs in parentheses.

| Metric | Linux x64 (5 fresh processes) | Windows x64 (baseline) | Windows / Linux |
|---|---|---|---|
| Cold call, total | `3.004 ms` (2.982–3.342) | `78.602 ms` | 26× |
| — Cranelift compile | `2.366 ms` (2.313–2.658) | `68.623 ms` | 29× |
| Warm call, median | `0.275 ms` (0.269–0.283) | `1.539 ms` | 5.6× |
| Warm call, mean | `0.287 ms` (0.282–0.293) | `3.336 ms` | 11.6× |
| Warm call, p95 | `0.320 ms` (0.320–0.337) | `8.136 ms` | 25× |
| Warm call, min | `0.265 ms` (0.263–0.271) | `0.263 ms` | 0.99× |
| Warm call, max | `0.368 ms` (0.349–0.401) | not recorded | — |
| Fuel consumed per call | `23` | `23` | 1× |

Repeating the five runs inside one already warmed process (after a discarded warm-up run) leaves the warm numbers where they are (median `0.283 ms`, p95 `0.315 ms`) and lowers the cold figure to `1.890 ms` total (1.828–2.155), of which `1.495 ms` compile: the first compile in a process also pays the one-time engine and allocator setup.

What the numbers say, and what they do not:

- Fuel is identical on both systems (`23`), so the guest executes exactly the same instructions; only host-side timing differs.
- The Windows minimum (`0.263 ms`) sits at the Linux median (`0.275 ms`). The Windows mean and p95 are 13× and 31× the Windows minimum, while on Linux they are 1.08× and 1.21×. That spread comes from the Windows host, not from the sandbox.
- The call-boundary check costs about `0.03 ms` per call: before it existed, the Linux warm median was `0.250 ms` (`ee1de824`).
- These are two different machines, and the hardware behind the Windows baseline was not recorded. Each column is one recorded measurement, not a forecast for other hardware.

## Measured Latency (Windows x64, `wasmtime 51.0.0`) — 2026-12-19 Re-Measurement

Same call (`benchmark_cold_warm(CALC_WASM_PATH.read_bytes(), "netto_minuten", (480, 30), iterations=100)`), recorded on 2026-12-19 on CPython 3.12.10, Windows 11 x64, Intel Core Ultra 9 185H (16 cores / 22 logical processors), `wasmtime 51.0.0`, after the `#288`–`#291` hardening. One fresh Python process per run, five runs (median with min–max range in parentheses):

| Metric | Windows x64 (2026-12-19, 5 fresh processes) | Linux x64 (2026-12-18, 5 fresh processes) | Windows x64 (initial baseline) |
|---|---|---|---|
| Cold call, total | `11.154 ms` (10.174–17.712) | `3.004 ms` (2.982–3.342) | `78.602 ms` |
| — Cranelift compile | `8.975 ms` (8.365–15.861) | `2.366 ms` (2.313–2.658) | `68.623 ms` |
| Warm call, median | `0.456 ms` (0.399–0.509) | `0.275 ms` (0.269–0.283) | `1.539 ms` |
| Warm call, mean | `0.532 ms` (0.487–0.646) | `0.287 ms` (0.282–0.293) | `3.336 ms` |
| Warm call, p95 | `0.742 ms` (0.538–0.925) | `0.320 ms` (0.320–0.337) | `8.136 ms` |
| Warm call, min | `0.366 ms` (0.253–0.449) | `0.265 ms` (0.263–0.271) | `0.263 ms` |
| Warm call, max | `2.661 ms` (1.026–18.780) | `0.368 ms` (0.349–0.401) | not recorded |
| Fuel consumed per call | `23` | `23` | `23` |

## Linux Verification Record (2026-12-18)

Run manually on the rebased branch (`eb2d523a` / `3ca69db2`) with `wasmtime 51.0.0` installed in the backend virtualenv, commands from `backend` unless noted:

| Gate | Command | Result |
|---|---|---|
| WASI suite | `python -m pytest tests/unit/test_wasi_sandbox_poc.py -o addopts= -q` | 57 passed, 0 skipped |
| WASI suite with error contract | `python -m pytest tests/unit/test_wasi_sandbox_poc.py tests/unit/test_wasi_host_errors.py tests/unit/test_sandbox_parity_check.py -o addopts= -q` | 69 passed, 0 skipped |
| Same without `wasmtime` | same, with `wasmtime` made unimportable | 55 passed, 14 skipped |
| Full backend unit + compatibility suite (manual run; GitHub Actions disabled per `#140`) | `pytest tests/unit/ tests/compatibility/ -o addopts= -p no:cacheprovider -q` | 2943 passed, 31 skipped (2929 passed, 45 skipped without `wasmtime`) |
| Parity sweep | `PYTHONPATH=. python scripts/check_sandbox_parity.py` | 547,456 cases, 1,642,368 WASM calls, 0 mismatches (duration not recorded on Linux; 488 s recorded on Windows x64 in audit `job-mxtvohks-f26465`) |
| Contract gate | `python -m tests.contract_check` | 451 modules mounted, 0 problems |
| Zero-leak tree scan | `python scripts/check_zero_leak.py --mode tree --fail-on-findings` (repo root) | 0 findings |
| Zero-leak scanner tests | `pytest tests/unit/test_zero_leak_scanner.py -o addopts= -p no:cacheprovider -q` | 10 passed |
| Lint | `ruff check app/` and `ruff check` on `sandbox_poc/`, `scripts/check_sandbox_parity.py` and the three test files | clean |

What changed against the first revision (`f467dea7`, rebased on `main`), each with a regression test:

- The network gate matches `sock_*` by prefix instead of a fixed list of import names (`ee1de824`).
- `inspect_wasm_binary` raises `ValueError` instead of `IndexError` for input it cannot decode, rejects unknown section ids and unsupported memory flags, and decodes **all** defined and imported memories (`567febd9`, `#288`).
- `WasiSandboxPolicy.validate_module_info` statically rejects modules declaring `> 1` linear memory (defined or imported) or any defined/imported memory exceeding `max_memory_bytes` before `compile_module` (`#288`).
- `WasiSandboxPolicy.validate()` strictly bounds all policy limits with exact `int` checks (including `max_wasm_stack_bytes <= 2 MiB`, `max_tables`, `max_instances`, `max_table_elements`), engine/store limit errors map to `CapabilityViolationError` under a closed `WasiSandboxError` hierarchy, and the call boundary formats rejected arguments via `type(arg).__name__` instead of `repr` (`#290`).
- A module whose start function traps raises `SandboxTrapError`; it leaked a raw `wasmtime.Trap`. A guest calling `proc_exit` raises `SandboxTrapError` with `trap_code="EXIT"`; it leaked a raw `wasmtime.ExitTrap` (`eb2d523a`).
- Anything wasmtime refuses while linking or running raises `CapabilityViolationError`; a WASI module without a memory export leaked a raw `wasmtime.WasmtimeError` (`eb2d523a`).
- `WasiHost.call` validates the call boundary (see above); arguments outside the `i32` range were wrapped silently, and wrong arity, non-`int` arguments and non-function exports leaked raw `wasmtime` errors (`bbbef647`).
- `scripts/check_sandbox_parity.py` (`8974b0ea`), error-contract tests (`tests/unit/test_wasi_host_errors.py`), and static memory + real stdio/import isolation tests (`tests/unit/test_wasi_sandbox_isolation.py`, `#288`, `#291`) were added.

Windows x64 re-verification (2026-12-19, CPython 3.12.10, `wasmtime 51.0.0`, manual run): all 114 WASI PoC tests passed (0 skipped) with `wasmtime`, and 95 passed / 19 skipped without `wasmtime`.

## Known Limits

- The static gate currently uses a module + prefix denylist (`wasi_snapshot_preview1` without `sock_*`). A guest can therefore import `random_get` (reads host entropy — breaks determinism for an entropy-consuming guest), `clock_time_get` (reads host clock — breaks determinism for a time-dependent guest), `sched_yield`, `poll_oneoff`, and `proc_exit` (ends the guest and surfaces as `trap_code="EXIT"`). Replacing this with a **positive import allowlist** is the target before production adoption.
- The inspector decodes the section frame, imports, exports, and all defined/imported memory limits. It does not validate function bodies or an entry count that exceeds its section; wasmtime rejects those at compile time with `CapabilityViolationError`.
- The call boundary is checked after instantiation, so a module's start function has already run when bad arguments are refused.
- `Dockerfile` copies the whole backend (`COPY . .`), so the PoC ships inside the production image. Nothing in the production application imports it.

## Cross-OS Runner Verification Checklist

All commands below are run manually (GitHub Actions is disabled repo-wide per `#140`):

1. Install the backend dependencies, then `wasmtime` (`python -m pip install wasmtime`).
2. Verify the runtime probe reports `available=True`, `supports_fuel=True`, `supports_wasi=True`:
   ```bash
   python -c "from sandbox_poc import probe_wasi_runtime; print(probe_wasi_runtime())"
   ```
3. Run the test suite and the static contract gate from `backend`. With `wasmtime` installed every test must pass and none may be skipped:
   ```bash
   python -m pytest tests/unit/test_wasi_sandbox_poc.py tests/unit/test_wasi_host_errors.py tests/unit/test_wasi_sandbox_isolation.py tests/unit/test_sandbox_parity_check.py -o addopts= -q
   python -m tests.contract_check
   ```
4. Run the exhaustive parity sweep (`exit 1` on any mismatch or without `wasmtime`; wall time depends heavily on host OS/CPU — e.g. `488 s` recorded on Windows x64 in audit `job-mxtvohks-f26465` for all 547,456 cases / 1,642,368 WASM calls, faster on Linux x64; pass smaller bounds such as `60 30` for a quick smoke check):
   ```bash
   PYTHONPATH=. python scripts/check_sandbox_parity.py
   ```
5. Run the zero-leak gate from the repository root:
   ```bash
   python scripts/check_zero_leak.py --mode tree --fail-on-findings
   ```
6. Record `benchmark_cold_warm` for the host as one fresh process per run, next to the tables above.
