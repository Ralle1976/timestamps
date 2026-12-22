"""Static multi-/imported-memory gate (#288) and WASI stdio/import isolation tests (#291).

See ``docs/adr/ADR-001-isolation-architecture.md``.
"""
from __future__ import annotations

import builtins
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from sandbox_poc import (
    CapabilityViolationError,
    WasiHost,
    WasiSandboxPolicy,
    WasmMemoryLimit,
    build_unauthorized_import_wasm,
    build_wasi_env_probe_wasm,
    build_wasi_fs_probe_wasm,
    inspect_wasm_binary,
    probe_wasi_runtime,
)
from sandbox_poc import wasm_builder as wb

_RUNTIME = probe_wasi_runtime()
requires_wasmtime = pytest.mark.skipif(not _RUNTIME.available, reason="requires wasmtime")

_WASI = "wasi_snapshot_preview1"
_I64 = 0x7E
_SEC_DATA = 11
_OP_I64_CONST = 0x42
_OP_I64_LOAD = 0x29
_OP_I32_SHL = 0x74
_OP_I32_WRAP_I64 = 0xA7

STDIO_MARKER = b"WASI-GUEST-STDIO-ISOLATION-PROBE\n"


def _sleb64(value: int) -> bytes:
    out = bytearray()
    while True:
        byte = value & 0x7F
        value >>= 7
        if (value == 0 and (byte & 0x40) == 0) or (value == -1 and (byte & 0x40) != 0):
            out.append(byte)
            return bytes(out)
        out.append(byte | 0x80)


def _store_i32(value: int, offset: int) -> bytes:
    return (
        wb._i32_const(0)
        + wb._i32_const(value)
        + bytes([wb.OP_I32_STORE, 0x02])
        + wb._uleb128(offset)
    )


def _errno_plus_count(count_offset: int) -> bytes:
    return (
        wb._i32_const(8)
        + bytes([_OP_I32_SHL])
        + wb._i32_const(0)
        + bytes([wb.OP_I32_LOAD, 0x02])
        + wb._uleb128(count_offset)
        + bytes([wb.OP_I32_ADD])
    )


def _build_multi_memory_wasm(pages_list: list[tuple[int, int | None]]) -> bytes:
    """Build a minimal WASM binary declaring ``len(pages_list)`` defined memories."""
    body = bytearray(wb._uleb128(len(pages_list)))
    for initial_pages, max_pages in pages_list:
        if max_pages is None:
            body.append(0x00)
            body.extend(wb._uleb128(initial_pages))
        else:
            body.append(0x01)
            body.extend(wb._uleb128(initial_pages))
            body.extend(wb._uleb128(max_pages))
    return wb.WASM_MAGIC + wb.WASM_VERSION + wb._section(wb.SEC_MEMORY, bytes(body))


def _build_imported_memory_wasm(
    mod_name: str,
    field_name: str,
    initial_pages: int,
    max_pages: int | None = None,
    *,
    extra_defined_pages: int | None = None,
) -> bytes:
    """Build a minimal WASM binary importing one linear memory (optionally plus a defined one)."""
    imp = bytearray(wb._uleb128(1))
    imp.extend(wb._encode_name(mod_name))
    imp.extend(wb._encode_name(field_name))
    imp.append(wb.KIND_MEMORY)
    if max_pages is None:
        imp.append(0x00)
        imp.extend(wb._uleb128(initial_pages))
    else:
        imp.append(0x01)
        imp.extend(wb._uleb128(initial_pages))
        imp.extend(wb._uleb128(max_pages))
    binary = wb.WASM_MAGIC + wb.WASM_VERSION + wb._section(wb.SEC_IMPORT, bytes(imp))
    if extra_defined_pages is not None:
        binary += wb._encode_memory(extra_defined_pages)
    return binary


def _build_fd_write_probe_wasm() -> bytes:
    """Build WASI probe calling ``fd_write(fd, iov, 1, nwritten_ptr)`` -> ``errno * 256 + written``."""
    iovec = _store_i32(100, 0) + _store_i32(len(STDIO_MARKER), 4)
    fn = (
        iovec
        + wb._local_get(0)
        + wb._i32_const(0)
        + wb._i32_const(1)
        + wb._i32_const(60)
        + wb._call(0)
        + _errno_plus_count(60)
    )
    data = (
        wb._uleb128(1)
        + wb._uleb128(0)
        + wb._i32_const(100)
        + bytes([wb.OP_END])
        + wb._uleb128(len(STDIO_MARKER))
        + STDIO_MARKER
    )
    return (
        wb.WASM_MAGIC
        + wb.WASM_VERSION
        + wb._encode_types([([wb.I32, wb.I32, wb.I32, wb.I32], [wb.I32]), ([wb.I32], [wb.I32])])
        + wb._encode_imports([(_WASI, "fd_write", 0)])
        + wb._encode_functions([1])
        + wb._encode_memory(1, max_pages=1)
        + wb._encode_exports([("memory", wb.KIND_MEMORY, 0), ("write_to", wb.KIND_FUNC, 1)])
        + wb._encode_code([([], fn)])
        + wb._section(_SEC_DATA, data)
    )


def _build_fd_read_probe_wasm() -> bytes:
    """Build WASI probe calling ``fd_read(fd, iov, 1, nread_ptr)`` -> ``errno * 256 + nread``."""
    fn = (
        _store_i32(200, 0)
        + _store_i32(32, 4)
        + wb._local_get(0)
        + wb._i32_const(0)
        + wb._i32_const(1)
        + wb._i32_const(60)
        + wb._call(0)
        + _errno_plus_count(60)
    )
    return (
        wb.WASM_MAGIC
        + wb.WASM_VERSION
        + wb._encode_types([([wb.I32, wb.I32, wb.I32, wb.I32], [wb.I32]), ([wb.I32], [wb.I32])])
        + wb._encode_imports([(_WASI, "fd_read", 0)])
        + wb._encode_functions([1])
        + wb._encode_memory(1, max_pages=1)
        + wb._encode_exports([("memory", wb.KIND_MEMORY, 0), ("read_from", wb.KIND_FUNC, 1)])
        + wb._encode_code([([], fn)])
    )


def _build_random_get_probe_wasm() -> bytes:
    """Build WASI probe calling ``random_get(0, 16)``; returns first word or negative errno."""
    fn = (
        wb._i32_const(0)
        + wb._i32_const(16)
        + wb._call(0)
        + bytes([wb.OP_DROP])
        + wb._i32_const(0)
        + bytes([wb.OP_I32_LOAD, 0x02, 0x00])
    )
    return (
        wb.WASM_MAGIC
        + wb.WASM_VERSION
        + wb._encode_types([([wb.I32, wb.I32], [wb.I32]), ([], [wb.I32])])
        + wb._encode_imports([(_WASI, "random_get", 0)])
        + wb._encode_functions([1])
        + wb._encode_memory(1, max_pages=1)
        + wb._encode_exports([("memory", wb.KIND_MEMORY, 0), ("random_word", wb.KIND_FUNC, 1)])
        + wb._encode_code([([], fn)])
    )


def _build_clock_time_get_probe_wasm() -> bytes:
    """Build WASI probe calling ``clock_time_get(monotonic=1, 1, 64)`` -> errno."""
    fn = (
        wb._i32_const(1)
        + bytes([_OP_I64_CONST])
        + _sleb64(1)
        + wb._i32_const(64)
        + wb._call(0)
        + wb._i32_const(8)
        + bytes([_OP_I32_SHL])
        + wb._i32_const(64)
        + bytes([_OP_I64_LOAD, 0x03, 0x00, _OP_I32_WRAP_I64])
        + bytes([wb.OP_I32_EQZ, wb.OP_I32_ADD])
    )
    return (
        wb.WASM_MAGIC
        + wb.WASM_VERSION
        + wb._encode_types([([wb.I32, _I64, wb.I32], [wb.I32]), ([], [wb.I32])])
        + wb._encode_imports([(_WASI, "clock_time_get", 0)])
        + wb._encode_functions([1])
        + wb._encode_memory(1, max_pages=1)
        + wb._encode_exports([("memory", wb.KIND_MEMORY, 0), ("probe_clock", wb.KIND_FUNC, 1)])
        + wb._encode_code([([], fn)])
    )


def _build_sched_yield_probe_wasm() -> bytes:
    """Build WASI probe calling ``sched_yield()`` -> errno."""
    return (
        wb.WASM_MAGIC
        + wb.WASM_VERSION
        + wb._encode_types([([], [wb.I32])])
        + wb._encode_imports([(_WASI, "sched_yield", 0)])
        + wb._encode_functions([0])
        + wb._encode_memory(1, max_pages=1)
        + wb._encode_exports([("memory", wb.KIND_MEMORY, 0), ("probe_yield", wb.KIND_FUNC, 1)])
        + wb._encode_code([([], wb._call(0))])
    )


# ---------------------------------------------------------------------------
# 1. Static memory gate: multi-memory and imported memory (#288, no wasmtime)
# ---------------------------------------------------------------------------


def test_inspector_decodes_all_defined_and_imported_memories() -> None:
    two_mem = _build_multi_memory_wasm([(1, None), (2000, 4000)])
    info_two = inspect_wasm_binary(two_mem)
    assert info_two.memories == (
        WasmMemoryLimit(initial_pages=1, max_pages=None, imported=False),
        WasmMemoryLimit(initial_pages=2000, max_pages=4000, imported=False),
    )
    assert info_two.initial_memory_pages == 1

    imp_mem = _build_imported_memory_wasm(_WASI, "memory", 2000, None)
    info_imp = inspect_wasm_binary(imp_mem)
    assert info_imp.memories == (WasmMemoryLimit(initial_pages=2000, max_pages=None, imported=True),)
    assert info_imp.initial_memory_pages == 2000

    # Unsupported memory limits flags (e.g. 0x03 shared memory) are rejected cleanly.
    bad_flags = wb.WASM_MAGIC + wb.WASM_VERSION + wb._section(wb.SEC_MEMORY, b"\x01\x03\x01\x02")
    with pytest.raises(ValueError, match="memory limits flags"):
        inspect_wasm_binary(bad_flags)

    # Inverted limits (max_pages < initial_pages) are rejected cleanly.
    inverted = _build_multi_memory_wasm([(10, 2)])
    with pytest.raises(ValueError, match="smaller than initial_pages"):
        inspect_wasm_binary(inverted)


@pytest.mark.parametrize(
    ("wasm_bytes", "match"),
    [
        (_build_multi_memory_wasm([(2000, None)]), "defined memory #0 initial size"),
        (_build_multi_memory_wasm([(1, None), (2000, None)]), "declares 2 linear memories"),
        (_build_multi_memory_wasm([(1, None), (1, None)]), "declares 2 linear memories"),
        (_build_imported_memory_wasm(_WASI, "memory", 2000), "imported memory #0 initial size"),
        (
            _build_imported_memory_wasm(_WASI, "memory", 1, extra_defined_pages=1),
            "declares 2 linear memories",
        ),
        (_build_imported_memory_wasm("env", "memory", 1), "Unauthorized import module"),
    ],
)
def test_static_memory_gate_rejects_before_compile(
    wasm_bytes: bytes, match: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    policy = WasiSandboxPolicy()
    info = inspect_wasm_binary(wasm_bytes)
    with pytest.raises(CapabilityViolationError, match=match):
        policy.validate_module_info(info)

    # Block wasmtime to prove rejection occurs statically before compilation starts.
    real_import = builtins.__import__

    def _forbid_wasmtime(name: str, *args, **kwargs):
        if name == "wasmtime":
            raise AssertionError("compile_module reached wasmtime despite static gate violation")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", _forbid_wasmtime)
    with pytest.raises(CapabilityViolationError, match=match):
        WasiHost(policy).compile_module(wasm_bytes)


# ---------------------------------------------------------------------------
# 2. Real stdio isolation & allowed/rejected WASI import probes (#291)
# ---------------------------------------------------------------------------


@requires_wasmtime
def test_wasi_stdio_writes_do_not_reach_host_streams(capfd: pytest.CaptureFixture[str]) -> None:
    host = WasiHost()
    probe = _build_fd_write_probe_wasm()

    res_stdout = host.call(probe, "write_to", 1)
    res_stderr = host.call(probe, "write_to", 2)
    captured = capfd.readouterr()

    # Result packs errno * 256 + bytes_written: errno=0 and full marker accepted by null sink.
    assert res_stdout.value == len(STDIO_MARKER)
    assert res_stderr.value == len(STDIO_MARKER)
    marker_text = STDIO_MARKER.decode("utf-8").strip()
    assert marker_text not in captured.out
    assert marker_text not in captured.err


@requires_wasmtime
def test_wasi_stdio_isolation_in_subprocess_with_piped_stdin() -> None:
    backend_dir = Path(__file__).resolve().parents[2]
    script = (
        "import json; "
        "from sandbox_poc import WasiHost; "
        "from tests.unit.test_wasi_sandbox_isolation import "
        "_build_fd_write_probe_wasm, _build_fd_read_probe_wasm; "
        "h = WasiHost(); "
        "print(json.dumps({"
        "'w1': h.call(_build_fd_write_probe_wasm(), 'write_to', 1).value, "
        "'w2': h.call(_build_fd_write_probe_wasm(), 'write_to', 2).value, "
        "'r0': h.call(_build_fd_read_probe_wasm(), 'read_from', 0).value, "
        "'r3': h.call(_build_fd_read_probe_wasm(), 'read_from', 3).value"
        "}))"
    )
    env = dict(os.environ)
    env["PYTHONPATH"] = str(backend_dir)
    proc = subprocess.run(
        [sys.executable, "-c", script],
        input=b"HOST-STDIN-SECRET-PAYLOAD\n",
        capture_output=True,
        cwd=str(backend_dir),
        env=env,
        timeout=30,
        check=True,
    )
    marker_text = STDIO_MARKER.decode("utf-8").strip()
    out = proc.stdout.decode("utf-8")
    err = proc.stderr.decode("utf-8")
    assert marker_text not in out
    assert marker_text not in err

    payload = json.loads(out.strip())
    assert payload["w1"] == len(STDIO_MARKER)
    assert payload["w2"] == len(STDIO_MARKER)
    assert payload["r0"] == 0        # errno=0, 0 bytes read (host stdin never exposed)
    assert payload["r3"] == 8 * 256  # errno=8 (WASI EBADF), 0 bytes read


@requires_wasmtime
def test_allowed_and_rejected_wasi_imports_behavior(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TIMESTAMPS_SENSITIVE_PROBE", "must_not_leak")
    host = WasiHost()

    # Allowed WASI imports exercised individually (including documented Known Limits).
    assert host.call(build_wasi_env_probe_wasm(), "probe_env_count").value == 0
    assert host.call(build_wasi_fs_probe_wasm(), "probe_preopen_errno").value == 8
    assert host.call(_build_sched_yield_probe_wasm(), "probe_yield").value == 0

    # clock_time_get packs errno*256 + (low32 == 0): errno must be 0.
    clock_val = host.call(_build_clock_time_get_probe_wasm(), "probe_clock").value
    assert (clock_val >> 8) == 0

    # random_get is currently allowed (Known Limit) and reads non-deterministic host entropy.
    rand_mod = host.compile_module(_build_random_get_probe_wasm())
    samples = {host.call(rand_mod, "random_word").value for _ in range(4)}
    assert len(samples) > 1

    # Rejected imports: non-WASI module and sock_* WASI prefix never compile.
    for mod, fld in (
        ("wasi_unstable", "fd_write"),
        ("host_secret", "read_db_url"),
        (_WASI, "sock_accept"),
        (_WASI, "sock_recv"),
    ):
        with pytest.raises(CapabilityViolationError):
            host.compile_module(build_unauthorized_import_wasm(mod, fld))
