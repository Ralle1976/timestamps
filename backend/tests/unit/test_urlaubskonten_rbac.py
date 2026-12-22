"""HTTP-Grenze von /urlaubskonten nach #123: Nur (aktive) Admins lesen und
pflegen die Konten. Die Lohnsachbearbeitung arbeitet im Ledger (Lesen, Buchen,
Storno), prueft test_urlaubskonten_ledger_rbac.py, und bekommt die Kontenliste
nicht - auch nicht fuer ihre Abteilung."""
import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy.exc import IntegrityError

from app.core.limiter import limiter
from app.routers import urlaubskonten as urlaub_router
from tests.unit.urlaubskonten_fixtures import (
    STAND,
    baue_app,
    client_fuer,
    fake_konten,
    konto,
    konto_zeile,
)


@pytest.fixture(autouse=True)
def _limits_zuruecksetzen():
    limiter.reset()


def test_konten_ohne_login_ist_401():
    client = client_fuer(baue_app())
    assert client.get("/api/v1/urlaubskonten?jahr=2026").status_code == 401


def test_admin_liest_die_konten(monkeypatch):
    fake_konten(monkeypatch, [konto_zeile(uuid.uuid4()), konto_zeile(uuid.uuid4())])
    antwort = client_fuer(baue_app(), konto("admin")).get("/api/v1/urlaubskonten?jahr=2026")
    assert antwort.status_code == 200
    assert len(antwort.json()) == 2
    assert antwort.headers["X-Total-Count"] == "2"


@pytest.mark.parametrize(
    ("rolle", "abteilung"),
    [
        ("sachbearbeiter_lohn", None),
        ("sachbearbeiter_lohn", "personal"),
        ("sachbearbeiter_lohn", "Tiefbau"),
        ("mitarbeiter", None),
        ("kolonnenführer", None),
        ("disponent", None),
        ("projektleiter", None),
        ("pruefer_readonly", None),
    ],
)
def test_nur_admin_liest_die_konten(monkeypatch, rolle, abteilung):
    """#123: Die Kontenliste ist Admin-only. Ohne Abteilung, in einer zentralen
    und in einer operativen Abteilung bekommt die Lohnsachbearbeitung 403."""
    fake_konten(monkeypatch, [konto_zeile(uuid.uuid4())])
    client = client_fuer(baue_app(), konto(rolle, abteilung=abteilung))
    assert client.get("/api/v1/urlaubskonten?jahr=2026").status_code == 403


def test_inaktiver_admin_liest_nicht(monkeypatch):
    inaktiv = konto("admin")
    inaktiv.mitarbeiter.is_active = False
    fake_konten(monkeypatch, [konto_zeile(uuid.uuid4())])
    client = client_fuer(baue_app(), inaktiv)
    assert client.get("/api/v1/urlaubskonten?jahr=2026").status_code == 403


def test_anlegen_und_aendern_bleiben_admin(monkeypatch):
    """Stammdaten Konto (Anspruch, Uebertrag) bleibt Admin-only; Lohn bucht Bewegungen."""
    zeile = konto_zeile(uuid.uuid4())
    monkeypatch.setattr(urlaub_router, "konto_erstellen", AsyncMock(return_value=zeile))
    monkeypatch.setattr(urlaub_router, "konto_aktualisieren", AsyncMock(return_value=zeile))
    monkeypatch.setattr(urlaub_router, "konto_stand", AsyncMock(return_value=dict(STAND)))
    # Die Mandantenpruefung der Referenzen (#118) hat ihre eigenen Tests.
    monkeypatch.setattr(urlaub_router, "assert_mitarbeiter_im_mandanten", AsyncMock())
    monkeypatch.setattr(
        urlaub_router, "AuditRepo", MagicMock(return_value=SimpleNamespace(log=AsyncMock()))
    )
    daten = {"user_id": str(zeile.user_id), "jahr": 2026, "jahresanspruch_tage": 30}

    lohn = client_fuer(baue_app(), konto("sachbearbeiter_lohn"))
    assert lohn.post("/api/v1/urlaubskonten", json=daten).status_code == 403
    assert lohn.patch(f"/api/v1/urlaubskonten/{zeile.id}", json={"notiz": "x"}).status_code == 403

    admin = client_fuer(baue_app(), konto("admin"))
    assert admin.post("/api/v1/urlaubskonten", json=daten).status_code == 201
    assert admin.patch(f"/api/v1/urlaubskonten/{zeile.id}", json={"notiz": "x"}).status_code == 200


def _patch_mit_integrity_fehler(monkeypatch, fehler):
    monkeypatch.setattr(urlaub_router, "assert_mitarbeiter_im_mandanten", AsyncMock())
    monkeypatch.setattr(
        urlaub_router, "konto_aktualisieren", AsyncMock(side_effect=IntegrityError("UPDATE", {}, fehler()))
    )
    monkeypatch.setattr(urlaub_router.logger, "error", MagicMock())
    return client_fuer(baue_app(), konto("admin"))


def test_patch_loggt_fehler_als_update(monkeypatch):
    """#228: a patch that failed with an integrity error was logged under the
    create event. The patch cannot change year or employee, so no such error is
    a duplicate account; they all take the generic branch."""

    class _Fremd(Exception):
        sqlstate = "23503"

    admin = _patch_mit_integrity_fehler(monkeypatch, _Fremd)

    # The test client hands an unhandled exception to the test instead of a 500
    with pytest.raises(IntegrityError):
        admin.patch(f"/api/v1/urlaubskonten/{uuid.uuid4()}", json={"notiz": "x"})

    urlaub_router.logger.error.assert_called_once()
    assert urlaub_router.logger.error.call_args.args[0] == "update_urlaubskonto_persist_failed"
