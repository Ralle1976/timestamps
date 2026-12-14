"""Wave 7: Optionales Mitarbeiter-Profilfoto (DSGVO-konform ohne Biometrie).

- Strikt optional (kein Pflichtfeld, keine Gesichtserkennung / kein Art. 9 DSGVO).
- Akzeptiert ausschliesslich echte JPEG/PNG/WebP Magic-Bytes (max. 5 MB),
  blockt SVG/HTML/XML/Skripte mit HTTP 415.
- Entfernt saemtliche EXIF-/GPS-Metadaten, normalisiert die Orientierung und
  speichert ein kompaktes WebP-Quadrat (320x320) mandantenisoliert auf Platte.
"""
from __future__ import annotations

import io
import os
import tempfile
from pathlib import Path
from typing import Optional
from uuid import UUID

from fastapi import HTTPException, status
from PIL import Image, ImageOps

from app.core.config import settings

MAX_FOTO_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB
FOTO_TARGET_SIZE = (320, 320)
Image.MAX_IMAGE_PIXELS = 25_000_000


def mitarbeiter_fotos_root() -> Path:
    root = Path(settings.EXPORT_DIR).resolve().parent / "mitarbeiter_fotos"
    root.mkdir(parents=True, exist_ok=True)
    return root


def _safe_foto_path(storage_key: str) -> Path:
    if not storage_key or ".." in storage_key or storage_key.startswith(("/", "\\")):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Ungültiger Foto-Speicherpfad")
    root = mitarbeiter_fotos_root()
    target = (root / storage_key).resolve()
    if not target.is_relative_to(root):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Ungültiger Foto-Speicherpfad")
    return target


def sniff_and_normalize_foto(raw_bytes: bytes) -> bytes:
    """Prueft Magic-Bytes, kappt SVG/Skript-Payloads und normalisiert zu EXIF-freiem 320x320 WebP."""
    if not raw_bytes:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Leere Bilddatei abgelehnt")
    if len(raw_bytes) > MAX_FOTO_UPLOAD_BYTES:
        raise HTTPException(
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Profilfoto darf maximal 5 MB groß sein",
        )

    head_lower = raw_bytes[:512].lstrip().lower()
    if (
        head_lower.startswith(b"<svg")
        or head_lower.startswith(b"<?xml")
        or head_lower.startswith(b"<!doctype html")
        or head_lower.startswith(b"<html")
        or head_lower.startswith(b"<script")
    ):
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="SVG/HTML/Skript-Dateien sind als Mitarbeiterfoto gesperrt",
        )

    is_png = raw_bytes.startswith(b"\x89PNG\r\n\x1a\n")
    is_jpeg = raw_bytes.startswith(b"\xff\xd8\xff")
    is_webp = len(raw_bytes) >= 12 and raw_bytes[:4] == b"RIFF" and raw_bytes[8:12] == b"WEBP"
    if not (is_png or is_jpeg or is_webp):
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Ungültiges Bildformat — erlaubt sind ausschließlich JPEG, PNG oder WebP",
        )

    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            img.load()
            transposed = ImageOps.exif_transpose(img)
            if transposed.mode in ("RGBA", "LA") or (
                transposed.mode == "P" and "transparency" in transposed.info
            ):
                bg = Image.new("RGB", transposed.size, (255, 255, 255))
                rgba = transposed.convert("RGBA")
                bg.paste(rgba, mask=rgba.split()[3])
                rgb = bg
            else:
                rgb = transposed.convert("RGB")

            cropped = ImageOps.fit(
                rgb,
                FOTO_TARGET_SIZE,
                method=Image.Resampling.LANCZOS,
                centering=(0.5, 0.38),
            )
            out = io.BytesIO()
            cropped.save(out, format="WEBP", quality=84, method=4)
            return out.getvalue()
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Bilddatei konnte nicht sicher verarbeitet werden",
        ) from exc


def save_mitarbeiter_foto(
    *,
    tenant_id: UUID,
    mitarbeiter_id: UUID,
    raw_bytes: bytes,
) -> str:
    """Normalisiert und speichert das Foto atomar unter {tenant_id}/{mitarbeiter_id}.webp."""
    webp_bytes = sniff_and_normalize_foto(raw_bytes)
    storage_key = f"{tenant_id}/{mitarbeiter_id}.webp"
    target = _safe_foto_path(storage_key)
    target.parent.mkdir(parents=True, exist_ok=True)

    fd, tmp_name = tempfile.mkstemp(prefix=".foto_", suffix=".tmp", dir=str(target.parent))
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(webp_bytes)
        os.replace(tmp_name, target)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise
    return storage_key


def load_mitarbeiter_foto(storage_key: Optional[str]) -> Optional[bytes]:
    """Liest das gespeicherte WebP-Profilfoto sicher; None falls nicht vorhanden."""
    if not storage_key:
        return None
    target = _safe_foto_path(storage_key)
    if not target.is_file():
        return None
    return target.read_bytes()


def delete_mitarbeiter_foto_file(storage_key: Optional[str]) -> None:
    """Entfernt die physische Fotodatei spurlos (bei Widerruf oder Art.-17-DSGVO-Löschung)."""
    if not storage_key:
        return
    try:
        target = _safe_foto_path(storage_key)
        if target.is_file():
            target.unlink()
    except HTTPException:
        pass
