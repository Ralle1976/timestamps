"""Static WASM 1.0 binary inspector for ADR-001 Pillar 1 PoC.

See ``docs/adr/ADR-001-isolation-architecture.md``. Decodes the section frame,
imports, exports, and all memory limits (defined and imported) of a module
without executing it, so the host can reject a binary before it compiles.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Tuple

from sandbox_poc.wasm_builder import (
    KIND_FUNC,
    KIND_MEMORY,
    SEC_EXPORT,
    SEC_IMPORT,
    SEC_MEMORY,
    WASM_MAGIC,
)


def _read_uleb128(data: bytes, offset: int) -> Tuple[int, int]:
    """Decode unsigned LEB128 starting at ``offset``; returns ``(value, next_offset)``."""
    result = 0
    shift = 0
    while offset < len(data):
        byte = data[offset]
        offset += 1
        result |= (byte & 0x7F) << shift
        if (byte & 0x80) == 0:
            return result, offset
        shift += 7
        if shift > 35:
            raise ValueError("LEB128 overflow in WASM binary")
    raise ValueError("Truncated LEB128 in WASM binary")


@dataclass(frozen=True)
class WasmMemoryLimit:
    """Memory limits decoded from a WASM import or memory section."""

    initial_pages: int
    max_pages: int | None
    imported: bool = False


@dataclass(frozen=True)
class WasmBinaryInfo:
    """Decoded metadata from a WASM 1.0 binary header without executing it."""

    size_bytes: int
    version: int
    section_ids: Tuple[int, ...]
    imports: Tuple[Tuple[str, str], ...]
    exports: Tuple[str, ...]
    initial_memory_pages: int
    max_memory_pages: int | None
    memories: Tuple[WasmMemoryLimit, ...] = ()


def inspect_wasm_binary(wasm_bytes: bytes) -> WasmBinaryInfo:
    """Validate WASM 1.0 magic/version and parse imports, exports, and memory limits.

    Raises ``ValueError`` for input it cannot decode, where a bare parse would
    raise ``IndexError``. It does not validate the whole binary: what it leaves
    unchecked is rejected by the runtime at compile time.
    """
    if not isinstance(wasm_bytes, (bytes, bytearray)):
        raise ValueError(f"WASM binary must be bytes, got {type(wasm_bytes).__name__}")
    if len(wasm_bytes) < 8:
        raise ValueError("WASM binary shorter than 8-byte header")
    if wasm_bytes[:4] != WASM_MAGIC:
        raise ValueError("Invalid WASM magic header")
    version = int.from_bytes(wasm_bytes[4:8], "little")
    if version != 1:
        raise ValueError(f"Unsupported WASM version: {version}")
    try:
        return _inspect_sections(wasm_bytes, version)
    except (IndexError, UnicodeDecodeError) as exc:
        raise ValueError(f"Malformed WASM binary: {type(exc).__name__} in section body") from exc


def _read_memory_limit(payload: bytes, offset: int, *, imported: bool) -> Tuple[WasmMemoryLimit, int]:
    """Decode one WASM 1.0 memory limit entry (flags 0x00 or 0x01)."""
    flags = payload[offset]
    offset += 1
    if flags not in (0x00, 0x01):
        raise ValueError(f"Unsupported WASM memory limits flags: {flags:#x}")
    initial_pages, offset = _read_uleb128(payload, offset)
    max_pages: int | None = None
    if flags & 0x01:
        max_pages, offset = _read_uleb128(payload, offset)
        if max_pages < initial_pages:
            raise ValueError(
                f"WASM memory max_pages ({max_pages}) smaller than initial_pages ({initial_pages})"
            )
    return WasmMemoryLimit(initial_pages=initial_pages, max_pages=max_pages, imported=imported), offset


def _inspect_sections(wasm_bytes: bytes, version: int) -> WasmBinaryInfo:
    """Parse the section frame following the 8-byte header."""
    offset = 8
    section_ids: List[int] = []
    imports: List[Tuple[str, str]] = []
    exports: List[str] = []
    memories: List[WasmMemoryLimit] = []

    while offset < len(wasm_bytes):
        sec_id = wasm_bytes[offset]
        offset += 1
        # WASM 1.0 defines sections 0-12; anything else is left to the runtime.
        if sec_id > 12:
            raise ValueError(f"Unknown WASM section id {sec_id}")
        sec_len, offset = _read_uleb128(wasm_bytes, offset)
        if offset + sec_len > len(wasm_bytes):
            raise ValueError(f"Truncated WASM section {sec_id}")
        payload = wasm_bytes[offset : offset + sec_len]
        offset += sec_len
        section_ids.append(sec_id)

        if sec_id == SEC_IMPORT:
            p = 0
            count, p = _read_uleb128(payload, p)
            for _ in range(count):
                mlen, p = _read_uleb128(payload, p)
                mod = payload[p : p + mlen].decode("utf-8")
                p += mlen
                flen, p = _read_uleb128(payload, p)
                fld = payload[p : p + flen].decode("utf-8")
                p += flen
                kind = payload[p]
                p += 1
                if kind == KIND_FUNC:
                    _, p = _read_uleb128(payload, p)
                elif kind == KIND_MEMORY:
                    mem_limit, p = _read_memory_limit(payload, p, imported=True)
                    memories.append(mem_limit)
                else:
                    raise ValueError(f"Unsupported import kind {kind} in static inspector")
                imports.append((mod, fld))
        elif sec_id == SEC_MEMORY:
            p = 0
            count, p = _read_uleb128(payload, p)
            for _ in range(count):
                mem_limit, p = _read_memory_limit(payload, p, imported=False)
                memories.append(mem_limit)
        elif sec_id == SEC_EXPORT:
            p = 0
            count, p = _read_uleb128(payload, p)
            for _ in range(count):
                nlen, p = _read_uleb128(payload, p)
                name = payload[p : p + nlen].decode("utf-8")
                p += nlen
                p += 1  # kind
                _, p = _read_uleb128(payload, p)
                exports.append(name)

    initial_pages = memories[0].initial_pages if memories else 0
    max_pages = memories[0].max_pages if memories else None

    return WasmBinaryInfo(
        size_bytes=len(wasm_bytes),
        version=version,
        section_ids=tuple(section_ids),
        imports=tuple(imports),
        exports=tuple(exports),
        initial_memory_pages=initial_pages,
        max_memory_pages=max_pages,
        memories=tuple(memories),
    )
