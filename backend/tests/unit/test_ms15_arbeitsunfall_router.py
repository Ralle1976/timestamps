"""Unit-Tests Arbeitsunfall-Router (MS 15): Backoffice-Lese-Gate (403),
Betroffenen-Zugang (Art. 15), PDF-Zugriff und Storno mit Pflicht-Grund.
Router-Funktionen werden DIREKT aufgerufen (Muster
test_aussendienst_router.py)."""
from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from starlette.requests import Request

import app.routers.arbeitsunfaelle as au_mod
import app.routers.arbeitsunfall_meldung as meldung_mod
from app.services.arbeitsunfall_service import ArbeitsunfallError

TENANT = uuid4()
USER = uuid4()
UNFALL_ID = uuid4()


def make_request(method="GET"):
    scope = {
        "type": "http",
        "method": method,
        "path": "/api/v1/arbeitsunfaelle",
        "headers": [(b"user-agent", b"pytest")],
        "client": ("127.0.0.1", 12345),
        "query_string": b"",
        "server": ("testserver", 80),
        "scheme": "http",
    }
    return Request(scope)


def exec_one(wert):
    res = MagicMock()
    res.scalar_one_or_none.return_value = wert
    return res


def nutzer(rolle, user_id=None):
    return SimpleNamespace(
        user_id=user_id or uuid4(),
        mitarbeiter=SimpleNamespace(rolle=rolle),
    )


def unfall(**overrides):
    basis = dict(
        id=UNFALL_ID,
        tenant_id=TENANT,
        mitarbeiter_id=uuid4(),
        unfall_nummer="AU-2026-001",
        status="erfasst",
        pdf_bytes=None,
        pdf_hash=None,
        storniert_am=None,
        created_at=SimpleNamespace(date=lambda: date(2026, 12, 8)),
    )
    basis.update(overrides)
    return SimpleNamespace(**basis)


def patch_service(monkeypatch, modul, **methoden):
    fake = SimpleNamespace(
        **{k: AsyncMock(return_value=v) for k, v in methoden.items()}
    )
    monkeypatch.setattr(modul, "ArbeitsunfallService", MagicMock(return_value=fake))
    return fake


def patch_audit(monkeypatch, modul):
    audit = SimpleNamespace(log=AsyncMock())
    monkeypatch.setattr(modul, "AuditRepo", MagicMock(return_value=audit))
    return audit


# === Lese-Gate =========================================================


async def test_liste_403_ohne_backoffice_rolle(monkeypatch):
    fake = patch_service(monkeypatch, au_mod, liste=[])
    with pytest.raises(HTTPException) as exc:
        await au_mod.liste_arbeitsunfaelle(
            request=make_request(),
            status_filter=None,
            mitarbeiter_id=None,
            current_user=nutzer("mitarbeiter"),
            tenant_id=TENANT,
            db=AsyncMock(),
        )
    assert exc.value.status_code == 403
    fake.liste.assert_not_called()


async def test_liste_ok_fuer_sachbearbeiter_lohn(monkeypatch):
    u = unfall()
    patch_response(monkeypatch, au_mod)
    ergebnis_zeilen = MagicMock()
    ergebnis_zeilen.scalars.return_value.all.return_value = [u]
    db = AsyncMock()
    db.execute = AsyncMock(return_value=ergebnis_zeilen)
    result = await au_mod.liste_arbeitsunfaelle(
        request=make_request(),
        status_filter=None,
        mitarbeiter_id=None,
        current_user=nutzer("sachbearbeiter_lohn"),
        tenant_id=TENANT,
        db=db,
    )
    assert len(result) == 1


def patch_response(monkeypatch, modul):
    """Response-Mapping identitaet setzen (Schema-Mapping nicht Teil des
    Router-Tests)."""
    monkeypatch.setattr(modul, "arbeitsunfall_response", lambda u: u)


async def test_lese_betroffener_selbst_ok(monkeypatch):
    betroffener_id = uuid4()
    u = unfall(mitarbeiter_id=betroffener_id)
    patch_service(monkeypatch, au_mod, laden=u)
    patch_response(monkeypatch, au_mod)
    result = await au_mod.lese_arbeitsunfall(
        request=make_request(),
        unfall_id=UNFALL_ID,
        current_user=nutzer("mitarbeiter", user_id=betroffener_id),
        tenant_id=TENANT,
        db=AsyncMock(),
    )
    assert result.id == UNFALL_ID


async def test_lese_403_fuer_fremde_person(monkeypatch):
    u = unfall(mitarbeiter_id=uuid4())
    patch_service(monkeypatch, au_mod, laden=u)
    with pytest.raises(HTTPException) as exc:
        await au_mod.lese_arbeitsunfall(
            request=make_request(),
            unfall_id=UNFALL_ID,
            current_user=nutzer("mitarbeiter"),
            tenant_id=TENANT,
            db=AsyncMock(),
        )
    assert exc.value.status_code == 403


# === PDF ===============================================================


async def test_pdf_backoffice_erzeugt_und_bezegt(monkeypatch):
    u = unfall()
    patch_service(monkeypatch, meldung_mod, laden=u)
    audit = patch_audit(monkeypatch, meldung_mod)
    monkeypatch.setattr(
        meldung_mod, "arbeitsunfall_pdf", MagicMock(return_value=b"%PDF-1.4 test")
    )
    monkeypatch.setattr(
        meldung_mod, "content_disposition", lambda name: "attachment; filename=x.pdf"
    )
    db = AsyncMock()
    db.execute = AsyncMock(return_value=exec_one("Muster GmbH"))
    antwort = await meldung_mod.arbeitsunfall_pdf_download(
        request=make_request(),
        unfall_id=UNFALL_ID,
        current_user=nutzer("sachbearbeiter_lohn"),
        tenant_id=TENANT,
        db=db,
    )
    assert antwort.media_type == "application/pdf"
    assert u.pdf_bytes == b"%PDF-1.4 test"
    assert u.pdf_hash.startswith("a1b2") or len(u.pdf_hash) == 64
    audit.log.assert_awaited_once()
    assert audit.log.call_args.kwargs["aktion"] == "arbeitsunfall_pdf_erzeugt"
    db.commit.assert_awaited_once()


async def test_pdf_403_fuer_fremde_person(monkeypatch):
    u = unfall(mitarbeiter_id=uuid4())
    patch_service(monkeypatch, meldung_mod, laden=u)
    pdf_aufrufe = MagicMock()
    monkeypatch.setattr(meldung_mod, "arbeitsunfall_pdf", pdf_aufrufe)
    with pytest.raises(HTTPException) as exc:
        await meldung_mod.arbeitsunfall_pdf_download(
            request=make_request(),
            unfall_id=UNFALL_ID,
            current_user=nutzer("mitarbeiter"),
            tenant_id=TENANT,
            db=AsyncMock(),
        )
    assert exc.value.status_code == 403
    pdf_aufrufe.assert_not_called()


async def test_pdf_betroffener_selbst_ok(monkeypatch):
    betroffener_id = uuid4()
    u = unfall(mitarbeiter_id=betroffener_id)
    patch_service(monkeypatch, meldung_mod, laden=u)
    patch_audit(monkeypatch, meldung_mod)
    monkeypatch.setattr(
        meldung_mod, "arbeitsunfall_pdf", MagicMock(return_value=b"%PDF-1.4")
    )
    monkeypatch.setattr(
        meldung_mod, "content_disposition", lambda name: "attachment; filename=x.pdf"
    )
    db = AsyncMock()
    db.execute = AsyncMock(return_value=exec_one("Muster GmbH"))
    antwort = await meldung_mod.arbeitsunfall_pdf_download(
        request=make_request(),
        unfall_id=UNFALL_ID,
        current_user=nutzer("mitarbeiter", user_id=betroffener_id),
        tenant_id=TENANT,
        db=db,
    )
    assert antwort.media_type == "application/pdf"


# === Storno ============================================================


async def test_storno_schreibt_audit_und_commit(monkeypatch):
    u = unfall(status="erfasst")
    fake = patch_service(monkeypatch, meldung_mod, stornieren=u)
    audit = patch_audit(monkeypatch, meldung_mod)
    db = AsyncMock()
    await meldung_mod.storno_arbeitsunfall(
        request=make_request(method="DELETE"),
        unfall_id=UNFALL_ID,
        grund="Erfassung war ein Fehler",
        current_user=nutzer("admin"),
        tenant_id=TENANT,
        db=db,
    )
    fake.stornieren.assert_awaited_once()
    kwargs = fake.stornieren.call_args.kwargs
    assert kwargs["grund"] == "Erfassung war ein Fehler"
    assert audit.log.call_args.kwargs["aktion"] == "arbeitsunfall_storniert"
    db.commit.assert_awaited_once()


async def test_storno_409_bei_doppeltem_storno(monkeypatch):
    patch_service(
        monkeypatch, meldung_mod,
        fehler=ArbeitsunfallError("Bereits storniert", status_code=409),
    )
    fake = SimpleNamespace(
        stornieren=AsyncMock(
            side_effect=ArbeitsunfallError("Bereits storniert", status_code=409)
        )
    )
    monkeypatch.setattr(meldung_mod, "ArbeitsunfallService", MagicMock(return_value=fake))
    patch_audit(monkeypatch, meldung_mod)
    with pytest.raises(HTTPException) as exc:
        await meldung_mod.storno_arbeitsunfall(
            request=make_request(method="DELETE"),
            unfall_id=UNFALL_ID,
            grund="Erfassung war ein Fehler",
            current_user=nutzer("admin"),
            tenant_id=TENANT,
            db=AsyncMock(),
        )
    assert exc.value.status_code == 409
