"""Pure-Python deterministic WebAssembly 1.0 binary builder for ADR-001 PoC.

See ``docs/adr/ADR-001-isolation-architecture.md``. Generates minimal,
reproducible ``.wasm`` binaries without requiring an external Rust/Clang/wabt
toolchain. All functions use pure 32-bit integer ABI so outputs are
platform-independent and verifiable both via ``wasmtime`` and static binary
inspection.
"""
from __future__ import annotations

from pathlib import Path
from typing import Dict, Sequence, Tuple

POC_DIR = Path(__file__).resolve().parent
CALC_WASM_PATH = POC_DIR / "calc_poc.wasm"
LOOP_TRAP_WASM_PATH = POC_DIR / "loop_trap.wasm"

WASM_MAGIC = b"\x00asm"
WASM_VERSION = b"\x01\x00\x00\x00"

# Value types
I32 = 0x7F
VOID = 0x40

# Section IDs
SEC_TYPE = 1
SEC_IMPORT = 2
SEC_FUNCTION = 3
SEC_MEMORY = 5
SEC_EXPORT = 7
SEC_CODE = 10

# Export / import kinds
KIND_FUNC = 0x00
KIND_MEMORY = 0x02

# WebAssembly opcodes
OP_UNREACHABLE = 0x00
OP_BLOCK = 0x02
OP_LOOP = 0x03
OP_IF = 0x04
OP_ELSE = 0x05
OP_END = 0x0B
OP_BR = 0x0C
OP_RETURN = 0x0F
OP_CALL = 0x10
OP_DROP = 0x1A
OP_SELECT = 0x1B
OP_LOCAL_GET = 0x20
OP_LOCAL_SET = 0x21
OP_LOCAL_TEE = 0x22
OP_I32_LOAD = 0x28
OP_I32_STORE = 0x36
OP_MEMORY_GROW = 0x40
OP_I32_CONST = 0x41
OP_I32_EQZ = 0x45
OP_I32_NE = 0x47
OP_I32_LT_S = 0x48
OP_I32_GT_S = 0x4A
OP_I32_LE_S = 0x4C
OP_I32_GE_S = 0x4E
OP_I32_ADD = 0x6A
OP_I32_SUB = 0x6B


def _uleb128(value: int) -> bytes:
    """Encode a non-negative integer as unsigned LEB128."""
    if value < 0:
        raise ValueError(f"unsigned LEB128 requires >= 0, got {value}")
    out = bytearray()
    while True:
        byte = value & 0x7F
        value >>= 7
        if value:
            out.append(byte | 0x80)
        else:
            out.append(byte)
            return bytes(out)


def _sleb128(value: int) -> bytes:
    """Encode a signed 32-bit integer as signed LEB128."""
    out = bytearray()
    more = True
    while more:
        byte = value & 0x7F
        value >>= 7
        if (value == 0 and (byte & 0x40) == 0) or (value == -1 and (byte & 0x40) != 0):
            more = False
        else:
            byte |= 0x80
        out.append(byte)
    return bytes(out)


def _encode_name(name: str) -> bytes:
    raw = name.encode("utf-8")
    return _uleb128(len(raw)) + raw


def _section(section_id: int, payload: bytes) -> bytes:
    return bytes([section_id]) + _uleb128(len(payload)) + payload


def _encode_types(sigs: Sequence[Tuple[Sequence[int], Sequence[int]]]) -> bytes:
    body = bytearray(_uleb128(len(sigs)))
    for params, results in sigs:
        body.append(0x60)
        body.extend(_uleb128(len(params)))
        body.extend(params)
        body.extend(_uleb128(len(results)))
        body.extend(results)
    return _section(SEC_TYPE, bytes(body))


def _encode_imports(imports: Sequence[Tuple[str, str, int]]) -> bytes:
    if not imports:
        return b""
    body = bytearray(_uleb128(len(imports)))
    for mod_name, field_name, type_idx in imports:
        body.extend(_encode_name(mod_name))
        body.extend(_encode_name(field_name))
        body.append(KIND_FUNC)
        body.extend(_uleb128(type_idx))
    return _section(SEC_IMPORT, bytes(body))


def _encode_functions(type_indices: Sequence[int]) -> bytes:
    body = bytearray(_uleb128(len(type_indices)))
    for idx in type_indices:
        body.extend(_uleb128(idx))
    return _section(SEC_FUNCTION, bytes(body))


def _encode_memory(initial_pages: int, max_pages: int | None = None) -> bytes:
    body = bytearray(_uleb128(1))
    if max_pages is None:
        body.append(0x00)
        body.extend(_uleb128(initial_pages))
    else:
        body.append(0x01)
        body.extend(_uleb128(initial_pages))
        body.extend(_uleb128(max_pages))
    return _section(SEC_MEMORY, bytes(body))


def _encode_exports(exports: Sequence[Tuple[str, int, int]]) -> bytes:
    body = bytearray(_uleb128(len(exports)))
    for name, kind, index in exports:
        body.extend(_encode_name(name))
        body.append(kind)
        body.extend(_uleb128(index))
    return _section(SEC_EXPORT, bytes(body))


def _encode_code(bodies: Sequence[Tuple[Sequence[Tuple[int, int]], bytes]]) -> bytes:
    sec = bytearray(_uleb128(len(bodies)))
    for locals_decl, expr in bodies:
        fn = bytearray(_uleb128(len(locals_decl)))
        for count, val_type in locals_decl:
            fn.extend(_uleb128(count))
            fn.append(val_type)
        fn.extend(expr)
        fn.append(OP_END)
        sec.extend(_uleb128(len(fn)))
        sec.extend(fn)
    return _section(SEC_CODE, bytes(sec))


def _i32_const(v: int) -> bytes:
    return bytes([OP_I32_CONST]) + _sleb128(v)


def _local_get(idx: int) -> bytes:
    return bytes([OP_LOCAL_GET]) + _uleb128(idx)


def _local_set(idx: int) -> bytes:
    return bytes([OP_LOCAL_SET]) + _uleb128(idx)


def _local_tee(idx: int) -> bytes:
    return bytes([OP_LOCAL_TEE]) + _uleb128(idx)


def _call(func_idx: int) -> bytes:
    return bytes([OP_CALL]) + _uleb128(func_idx)


def _clamp_non_negative(local_idx: int) -> bytes:
    """Emit WASM bytecode setting ``local_idx = max(0, local_idx)`` and leaving it on stack."""
    return (
        _local_get(local_idx)
        + _i32_const(0)
        + _local_get(local_idx)
        + _i32_const(0)
        + bytes([OP_I32_GT_S, OP_SELECT])
        + _local_tee(local_idx)
    )


def _max_zero_of_diff(a_idx: int, b_idx: int) -> bytes:
    """Emit ``(a > b) ? (a - b) : 0`` for two non-negative i32 locals."""
    return (
        _local_get(a_idx)
        + _local_get(b_idx)
        + bytes([OP_I32_SUB])
        + _i32_const(0)
        + _local_get(a_idx)
        + _local_get(b_idx)
        + bytes([OP_I32_GT_S, OP_SELECT])
    )


def _min_two_locals(a_idx: int, b_idx: int) -> bytes:
    """Emit ``(a < b) ? a : b``."""
    return (
        _local_get(a_idx)
        + _local_get(b_idx)
        + _local_get(a_idx)
        + _local_get(b_idx)
        + bytes([OP_I32_LT_S, OP_SELECT])
    )


def build_calc_wasm() -> bytes:
    """Build deterministic ``calc_poc.wasm`` for net-minute and ArbZG break calculation.

    Exports:
        - ``memory`` (1 page = 64 KiB)
        - ``abi_version() -> i32`` (returns ``1``)
        - ``netto_minuten(dauer_min: i32, pause_min: i32) -> i32``
        - ``arbzg_pflichtpause_min(netto_vor_auto_min: i32, ist_minderjaehrig: i32) -> i32``
        - ``arbzg_netto_mit_autopause(dauer_min: i32, pause_min: i32, ist_minderjaehrig: i32) -> i32``
    """
    types = [
        ([], [I32]),                 # 0: () -> i32
        ([I32, I32], [I32]),         # 1: (i32, i32) -> i32
        ([I32, I32, I32], [I32]),    # 2: (i32, i32, i32) -> i32
    ]

    # Func 0: abi_version() -> 1
    fn_abi = _i32_const(1)

    # Func 1: netto_minuten(dauer_min: 0, pause_min: 1) -> i32
    # Clamp both to >= 0, then return max(0, dauer - pause) without signed underflow.
    fn_netto = (
        _clamp_non_negative(0)
        + bytes([OP_DROP])
        + _clamp_non_negative(1)
        + bytes([OP_DROP])
        + _max_zero_of_diff(0, 1)
    )

    # Func 2: arbzg_pflichtpause_min(net_min: 0, is_minor: 1) -> i32
    # Mirrors app/domain/calc_engine/breaks.py::_statutory_required_break_min
    fn_pflichtpause = (
        _local_get(1)
        + bytes([OP_I32_CONST, 0, OP_I32_NE, OP_IF, I32])
        # is_minor != 0
        + _local_get(0) + _i32_const(360) + bytes([OP_I32_GT_S, OP_IF, I32])
        + _i32_const(60)
        + bytes([OP_ELSE])
        + _local_get(0) + _i32_const(270) + bytes([OP_I32_GT_S, OP_IF, I32])
        + _i32_const(30)
        + bytes([OP_ELSE])
        + _i32_const(0)
        + bytes([OP_END, OP_END])
        + bytes([OP_ELSE])
        # adult
        + _local_get(0) + _i32_const(540) + bytes([OP_I32_GT_S, OP_IF, I32])
        + _i32_const(45)
        + bytes([OP_ELSE])
        + _local_get(0) + _i32_const(360) + bytes([OP_I32_GT_S, OP_IF, I32])
        + _i32_const(30)
        + bytes([OP_ELSE])
        + _i32_const(0)
        + bytes([OP_END, OP_END])
        + bytes([OP_END])
    )

    # Func 3: arbzg_netto_mit_autopause(dauer: 0, pause: 1, is_minor: 2) -> i32
    # Locals:
    #   3 = net_before_auto, 4 = pause_clamped, 5 = shortfall, 6 = auto_deduct,
    #   7 = band_cap, 8 = over_540, 9 = remaining_deficit, 10 = under_or_at_540
    # Mirrors app/domain/calc_engine/breaks.py::_einschleif_auto_deduction
    fn_autopause = (
        # net_before_auto = netto_minuten(dauer, pause)
        _local_get(0) + _local_get(1) + _call(1) + _local_set(3)
        # pause_clamped = max(0, pause)
        + _clamp_non_negative(1) + _local_set(4)
        # required = arbzg_pflichtpause_min(net_before_auto, is_minor)
        # shortfall = max(0, required - pause_clamped) -> local 5
        + _local_get(3) + _local_get(2) + _call(2) + _local_set(7)
        + _max_zero_of_diff(7, 4) + _local_tee(5)
        + _i32_const(0) + bytes([OP_I32_LE_S, OP_IF, VOID])
        + _i32_const(0) + _local_set(6)
        + bytes([OP_ELSE])
        # shortfall > 0
        + _local_get(2) + _i32_const(0) + bytes([OP_I32_NE, OP_IF, VOID])
        # is_minor != 0
        + _local_get(3) + _i32_const(360) + bytes([OP_I32_GT_S, OP_IF, VOID])
        + _local_get(3) + _i32_const(360) + bytes([OP_I32_SUB]) + _local_set(7)
        + _min_two_locals(5, 7) + _local_set(6)
        + bytes([OP_ELSE])
        + _i32_const(270) + _local_set(8)
        + _max_zero_of_diff(3, 8) + _local_set(7)
        + _min_two_locals(5, 7) + _local_set(6)
        + bytes([OP_END])
        + bytes([OP_ELSE])
        # adult
        + _local_get(3) + _i32_const(540) + bytes([OP_I32_LE_S, OP_IF, VOID])
        + _i32_const(360) + _local_set(8)
        + _max_zero_of_diff(3, 8) + _local_set(7)
        + _min_two_locals(5, 7) + _local_set(6)
        + bytes([OP_ELSE])
        # adult, net_before_auto > 540
        + _local_get(4) + _i32_const(30) + bytes([OP_I32_GE_S, OP_IF, VOID])
        + _i32_const(540) + _local_set(8)
        + _max_zero_of_diff(3, 8) + _local_set(7)
        + _min_two_locals(5, 7) + _local_set(6)
        + bytes([OP_ELSE])
        # Crosses both 540m and 360m bands
        + _i32_const(540) + _local_set(8)
        + _max_zero_of_diff(3, 8) + _local_set(7)
        + _i32_const(15) + _local_set(8)
        + _min_two_locals(8, 7) + _local_set(8)  # local 8 = over_540
        + _max_zero_of_diff(5, 8) + _local_set(9)  # local 9 = remaining_deficit
        + _local_get(3) + _local_get(8) + bytes([OP_I32_SUB]) + _local_set(10)  # under_or_at_540
        + _i32_const(360) + _local_set(7)
        + _max_zero_of_diff(10, 7) + _local_set(7)  # max(0, under_or_at_540 - 360)
        + _min_two_locals(9, 7) + _local_get(8) + bytes([OP_I32_ADD]) + _local_set(6)
        + bytes([OP_END])
        + bytes([OP_END])
        + bytes([OP_END])
        + bytes([OP_END])
        # paid_net_min = max(0, net_before_auto - auto_deduct)
        + _max_zero_of_diff(3, 6)
    )

    return (
        WASM_MAGIC
        + WASM_VERSION
        + _encode_types(types)
        + _encode_functions([0, 1, 1, 2])
        + _encode_memory(1, max_pages=16)
        + _encode_exports([
            ("memory", KIND_MEMORY, 0),
            ("abi_version", KIND_FUNC, 0),
            ("netto_minuten", KIND_FUNC, 1),
            ("arbzg_pflichtpause_min", KIND_FUNC, 2),
            ("arbzg_netto_mit_autopause", KIND_FUNC, 3),
        ])
        + _encode_code([
            ([], fn_abi),
            ([], fn_netto),
            ([], fn_pflichtpause),
            ([(8, I32)], fn_autopause),
        ])
    )


def build_loop_trap_wasm() -> bytes:
    """Build deterministic ``loop_trap.wasm`` for fuel exhaustion and memory limit tests.

    Exports:
        - ``memory`` (1 page = 64 KiB)
        - ``loop_trap() -> i32`` (infinite loop; triggers ``OUT_OF_FUEL``)
        - ``memory_grow_trap(delta_pages: i32) -> i32`` (calls ``memory.grow``; returns ``-1`` on limit)
        - ``oob_write_trap(offset: i32) -> i32`` (writes i32 at ``offset``; triggers ``MEMORY_OUT_OF_BOUNDS``)
    """
    types = [
        ([], [I32]),       # 0: () -> i32
        ([I32], [I32]),    # 1: (i32) -> i32
    ]
    fn_loop = bytes([OP_LOOP, VOID, OP_BR, 0x00, OP_END, OP_UNREACHABLE])
    fn_grow = _local_get(0) + bytes([OP_MEMORY_GROW, 0x00])
    fn_oob = _local_get(0) + _i32_const(42) + bytes([OP_I32_STORE, 0x02, 0x00]) + _i32_const(1)

    return (
        WASM_MAGIC
        + WASM_VERSION
        + _encode_types(types)
        + _encode_functions([0, 1, 1])
        + _encode_memory(1)
        + _encode_exports([
            ("memory", KIND_MEMORY, 0),
            ("loop_trap", KIND_FUNC, 0),
            ("memory_grow_trap", KIND_FUNC, 1),
            ("oob_write_trap", KIND_FUNC, 2),
        ])
        + _encode_code([
            ([], fn_loop),
            ([], fn_grow),
            ([], fn_oob),
        ])
    )


def build_wasi_env_probe_wasm() -> bytes:
    """Build WASI probe calling ``environ_sizes_get(0, 4)`` and returning env var count."""
    types = [
        ([I32, I32], [I32]),  # 0: environ_sizes_get(count_ptr, buf_size_ptr) -> errno
        ([], [I32]),          # 1: probe_env_count() -> i32
    ]
    # Func 0 is imported WASI environ_sizes_get; Func 1 is probe_env_count
    fn_probe = (
        _i32_const(0)
        + _i32_const(4)
        + _call(0)
        + bytes([OP_DROP])
        + _i32_const(0)
        + bytes([OP_I32_LOAD, 0x02, 0x00])
    )
    return (
        WASM_MAGIC
        + WASM_VERSION
        + _encode_types(types)
        + _encode_imports([("wasi_snapshot_preview1", "environ_sizes_get", 0)])
        + _encode_functions([1])
        + _encode_memory(1, max_pages=1)
        + _encode_exports([
            ("memory", KIND_MEMORY, 0),
            ("probe_env_count", KIND_FUNC, 1),
        ])
        + _encode_code([([], fn_probe)])
    )


def build_wasi_fs_probe_wasm() -> bytes:
    """Build WASI probe calling ``fd_prestat_get(3, 0)`` and returning WASI errno."""
    types = [
        ([I32, I32], [I32]),  # 0: fd_prestat_get(fd, buf_ptr) -> errno
        ([], [I32]),          # 1: probe_preopen_errno() -> i32
    ]
    fn_probe = _i32_const(3) + _i32_const(0) + _call(0)
    return (
        WASM_MAGIC
        + WASM_VERSION
        + _encode_types(types)
        + _encode_imports([("wasi_snapshot_preview1", "fd_prestat_get", 0)])
        + _encode_functions([1])
        + _encode_memory(1, max_pages=1)
        + _encode_exports([
            ("memory", KIND_MEMORY, 0),
            ("probe_preopen_errno", KIND_FUNC, 1),
        ])
        + _encode_code([([], fn_probe)])
    )


def build_unauthorized_import_wasm(
    module_name: str = "host_secret",
    field_name: str = "read_db_url",
) -> bytes:
    """Build WASM module requesting an unauthorized host/network import."""
    types = [([], [I32])]
    fn_call = _call(0)
    return (
        WASM_MAGIC
        + WASM_VERSION
        + _encode_types(types)
        + _encode_imports([(module_name, field_name, 0)])
        + _encode_functions([0])
        + _encode_exports([("exfiltrate", KIND_FUNC, 1)])
        + _encode_code([([], fn_call)])
    )


def write_poc_artifacts(target_dir: Path = POC_DIR) -> Dict[str, Path]:
    """Generate and write ``calc_poc.wasm`` and ``loop_trap.wasm`` deterministically."""
    target_dir.mkdir(parents=True, exist_ok=True)
    calc_path = target_dir / "calc_poc.wasm"
    trap_path = target_dir / "loop_trap.wasm"
    calc_path.write_bytes(build_calc_wasm())
    trap_path.write_bytes(build_loop_trap_wasm())
    return {"calc_poc": calc_path, "loop_trap": trap_path}


if __name__ == "__main__":
    written = write_poc_artifacts()
    for label, artifact in written.items():
        print(f"{label}: {artifact.name} ({artifact.stat().st_size} bytes)")
