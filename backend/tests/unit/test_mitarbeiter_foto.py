"""Wave 7 Unit-Tests: Optionales Mitarbeiterfoto (DSGVO Art. 6 Abs. 1 lit. a, EXIF-Strip, RBAC, Art. 17)."""
from __future__ import annotations

import io
import uuid
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from PIL import Image

from app.models.mitarbeiter import Mitarbeiter
from app.models.tenant import Tenant
from app.models.tenant_settings import TenantSettings
from app.schemas.settings import BrandingSettingsPutRequest, ThemePreset, UiVariant
from app.services.branding_service import lese_branding, setze_branding
from app.services.mitarbeiter_foto_service import (
    MAX_FOTO_UPLOAD_BYTES,
    delete_mitarbeiter_foto_file,
    load_mitarbeiter_foto,
    save_mitarbeiter_foto,
    sniff_and_normalize_foto,
)


def _make_sample_png_bytes(width: int = 640, height: int = 480) -> bytes:
    img = Image.new("RGB", (width, height), color=(194, 65, 12))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _make_jpeg_with_exif_bytes() -> bytes:
    img = Image.new("RGB", (500, 400), color=(29, 78, 216))
    exif = img.getexif()
    exif[271] = "TestCameraMaker"
    exif[305] = "GPS-Test-Tag"
    buf = io.BytesIO()
    img.save(buf, format="JPEG", exif=exif)
    return buf.getvalue()


def test_foto_magic_bytes_rejects_svg_and_script():
    for payload in (
        b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>",
        b"<?xml version='1.0'?><svg/>",
        b"<html><body>xss</body></html>",
        b"not an image at all",
    ):
        with pytest.raises(HTTPException) as exc:
            sniff_and_normalize_foto(payload)
        assert exc.value.status_code == 415


def test_foto_rejects_empty_or_oversize():
    with pytest.raises(HTTPException) as empty_exc:
        sniff_and_normalize_foto(b"")
    assert empty_exc.value.status_code == 400

    oversize = b"\x89PNG\r\n\x1a\n" + (b"\x00" * (MAX_FOTO_UPLOAD_BYTES + 1))
    with pytest.raises(HTTPException) as big_exc:
        sniff_and_normalize_foto(oversize)
    assert big_exc.value.status_code == 413


def test_foto_strips_exif_and_normalizes_square_webp():
    jpeg_with_exif = _make_jpeg_with_exif_bytes()
    webp_bytes = sniff_and_normalize_foto(jpeg_with_exif)
    assert webp_bytes[:4] == b"RIFF" and webp_bytes[8:12] == b"WEBP"
    with Image.open(io.BytesIO(webp_bytes)) as parsed:
        assert parsed.size == (320, 320)
        assert len(parsed.getexif()) == 0


def test_foto_save_load_delete_cycle(tmp_path, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "EXPORT_DIR", str(tmp_path / "exports"))
    tenant_id = uuid.uuid4()
    ma_id = uuid.uuid4()

    key = save_mitarbeiter_foto(
        tenant_id=tenant_id,
        mitarbeiter_id=ma_id,
        raw_bytes=_make_sample_png_bytes(),
    )
    assert key == f"{tenant_id}/{ma_id}.webp"
    loaded = load_mitarbeiter_foto(key)
    assert loaded is not None and loaded[:4] == b"RIFF"

    delete_mitarbeiter_foto_file(key)
    assert load_mitarbeiter_foto(key) is None


def test_mitarbeiter_and_tenant_settings_wave7_model_columns():
    cols_ma = {c.name for c in Mitarbeiter.__table__.columns}
    assert "foto_storage_key" in cols_ma
    assert "foto_einwilligung_am" in cols_ma

    cols_ts = {c.name for c in TenantSettings.__table__.columns}
    assert "ui_variant" in cols_ts
    constraint_names = {c.name for c in TenantSettings.__table__.constraints}
    assert "check_ui_variant_values" in constraint_names
