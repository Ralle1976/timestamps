"""Unit-Tests Wave 10B: in die Registry der BMF-Pauschalen schreiben.

Import, Abruf der Quelle und Jahres-Bestaetigung: Jeder Schreibvorgang steht
mit seinem Audit-Eintrag, und im Fehlerfall bleibt alles unveraendert. Das
Lesen mit Standard-Fallback steht in test_bmf_sync.py.
"""
import functools
from datetime import date, datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import httpx
import pytest
from sqlalchemy.exc import OperationalError, ProgrammingError

from app.core.config import settings
from app.models.bmf import BmfAktualitaetBestaetigung, BmfPauschalenVersion
from app.services import bmf_sync
from app.services.bmf_registry import STANDARD_KENNUNG, standard_version
from app.services.bmf_sync import BmfSyncError
from tests.unit.bmf_sync_fixtures import (
    QUELLE,
    TENANT,
    USER,
    Db,
    dokument,
    leseergebnis,
    registry_zeile,
)


@pytest.fixture
def audit(monkeypatch):
    log = AsyncMock()
    monkeypatch.setattr(bmf_sync, "AuditRepo", lambda db: SimpleNamespace(log=log))
    return log


# 1. Import ----------------------------------------------------------------------------


async def test_import_legt_neuen_stand_und_audit_an(audit):
    db = Db([leseergebnis(scalar=None)])

    version, ersetzt = await bmf_sync.importiere(
        db, TENANT, USER, dokument(), quelle_typ="upload"
    )

    assert ersetzt is False
    (zeile,) = db.added
    assert isinstance(zeile, BmfPauschalenVersion)
    assert (zeile.tenant_id, zeile.kennung, zeile.quelle_typ) == (TENANT, "bmf-ausland-2027", "upload")
    assert zeile.importiert_von == USER
    assert [satz["code"] for satz in zeile.pauschalen] == ["DE", "AT"]
    assert version.pruefsumme == zeile.pruefsumme and len(zeile.pruefsumme) == 64

    audit.assert_awaited_once()
    eintrag = audit.await_args.kwargs
    assert (
        eintrag["aktion"],
        eintrag["entitaet_typ"],
        eintrag["tenant_id"],
        eintrag["user_id"],
    ) == ("bmf_pauschalen_import", "bmf_pauschalen_version", TENANT, USER)
    assert eintrag["alt_wert"] is None
    assert eintrag["neuer_wert"] == {
        "kennung": "bmf-ausland-2027",
        "gueltig_ab": "2027-01-01",
        "stand_datum": "2026-12-04",
        "quelle_typ": "upload",
        "quelle_hinweis": "BMF-Schreiben vom 04.12.2026",
        "anzahl": 2,
        "pruefsumme": zeile.pruefsumme,
    }


async def test_import_ersetzt_stand_gleicher_kennung(audit):
    alt = registry_zeile(
        pruefsumme="0" * 64, stand_datum=date(2026, 11, 1), quelle_url="https://alt.example.com"
    )
    db = Db([leseergebnis(scalar=alt)])

    version, ersetzt = await bmf_sync.importiere(
        db, TENANT, USER, dokument(), quelle_typ="url"
    )

    assert ersetzt is True and db.added == []
    assert alt.pruefsumme == version.pruefsumme != "0" * 64
    assert (alt.gueltig_ab, alt.stand_datum, alt.importiert_von) == (
        date(2027, 1, 1),
        date(2026, 12, 4),
        USER,
    )
    assert (alt.quelle_typ, alt.quelle_url) == ("url", None)
    assert audit.await_args.kwargs["alt_wert"] == {"pruefsumme": "0" * 64, "stand_datum": "2026-11-01"}


async def test_unzulaessiges_dokument_aendert_nichts(audit):
    db = Db()
    with pytest.raises(BmfSyncError) as fehler:
        await bmf_sync.importiere(
            db, TENANT, USER, {**dokument(), "pauschalen": []}, quelle_typ="upload"
        )
    assert fehler.value.status_code == 422
    assert "pauschalen" in fehler.value.detail
    assert db.added == []
    audit.assert_not_awaited()


@pytest.mark.parametrize("kennung", [STANDARD_KENNUNG, "bmf-standard-2027"])
async def test_import_unter_standard_kennung_aendert_nichts(audit, kennung):
    # unter dieser Kennung verdraengte der Import den Standard, die Bestaetigung faende ihn nicht mehr
    db = Db()
    with pytest.raises(BmfSyncError) as fehler:
        await bmf_sync.importiere(
            db, TENANT, USER, dokument(kennung=kennung), quelle_typ="upload"
        )
    assert fehler.value.status_code == 422
    assert "mitgelieferten Ständen" in fehler.value.detail
    assert db.added == []
    audit.assert_not_awaited()


async def test_import_nicht_lesbare_registry_ist_503(audit):
    db = Db(fehler=ProgrammingError("SELECT 1", {}, Exception("relation does not exist")))
    with pytest.raises(BmfSyncError) as fehler:
        await bmf_sync.importiere(db, TENANT, USER, dokument(), quelle_typ="upload")
    assert fehler.value.status_code == 503
    assert db.added == []
    audit.assert_not_awaited()


# 2. Abruf der Quelle --------------------------------------------------------------------


async def test_abruf_ohne_konfigurierte_quelle_ist_409(monkeypatch):
    monkeypatch.setattr(settings, "BMF_PAUSCHALEN_QUELLE_URL", None)
    lade = AsyncMock()
    monkeypatch.setattr(bmf_sync, "lade_quelle", lade)

    with pytest.raises(BmfSyncError) as fehler:
        await bmf_sync.importiere_aus_quelle(Db(), TENANT, USER)

    assert fehler.value.status_code == 409
    assert "BMF_PAUSCHALEN_QUELLE_URL" in fehler.value.detail
    lade.assert_not_awaited()


@pytest.mark.parametrize(
    "eigene_url, erwartet",
    [(None, None), ("https://amt.example.com/schreiben", "https://amt.example.com/schreiben")],
)
async def test_abruf_speichert_nur_die_quelle_des_dokuments(monkeypatch, eigene_url, erwartet):
    # die Abruf-URL ist Server-Konfiguration und kann Zugangsdaten enthalten
    monkeypatch.setattr(settings, "BMF_PAUSCHALEN_QUELLE_URL", QUELLE)
    monkeypatch.setattr(
        bmf_sync, "lade_quelle", AsyncMock(return_value=dokument(quelle_url=eigene_url))
    )
    db = Db([leseergebnis(scalar=None)])

    version, ersetzt = await bmf_sync.importiere_aus_quelle(db, TENANT, USER)

    assert ersetzt is False
    assert (version.quelle_typ, version.quelle_url) == ("url", erwartet)


def _quelle(monkeypatch, handler):
    """Lenkt jeden AsyncClient der Quelle auf den nachgestellten Transport um."""
    transport = httpx.MockTransport(handler)
    monkeypatch.setattr(httpx, "AsyncClient", functools.partial(httpx.AsyncClient, transport=transport))


async def test_quelle_liefert_das_json(monkeypatch):
    _quelle(monkeypatch, lambda request: httpx.Response(200, json={"kennung": "bmf-test"}))
    assert await bmf_sync.lade_quelle(QUELLE) == {"kennung": "bmf-test"}


async def test_quelle_ohne_https_ist_409(monkeypatch):
    # ohne TLS waere der Tabellenstand auf dem Weg austauschbar
    aufgerufen = []
    _quelle(monkeypatch, lambda request: aufgerufen.append(str(request.url)) or httpx.Response(200, json={}))

    with pytest.raises(BmfSyncError) as fehler:
        await bmf_sync.lade_quelle("http://quelle.example.com/bmf-pauschalen.json")

    assert fehler.value.status_code == 409
    assert "https://" in fehler.value.detail
    assert aufgerufen == []


async def test_quelle_mit_ungueltiger_url_ist_409(monkeypatch):
    # ein Tippfehler in der Server-Konfiguration ist kein unerwarteter Serverfehler
    _quelle(monkeypatch, lambda request: httpx.Response(200, json={}))

    with pytest.raises(BmfSyncError) as fehler:
        await bmf_sync.lade_quelle("https://[::1/bmf-pauschalen.json")

    assert fehler.value.status_code == 409
    assert "keine gültige URL" in fehler.value.detail


@pytest.mark.parametrize(
    "antwort, text",
    [
        (httpx.Response(503, text="Wartung"), "HTTP 503"),
        (httpx.Response(302, headers={"Location": "https://example.com/woanders"}), "HTTP 302"),
        (httpx.Response(200, text="<html>kein JSON</html>"), "kein gültiges JSON"),
        (httpx.Response(200, content=b"x" * 1_000_001), "größer als 1 MB"),
        (httpx.ConnectError("verweigert"), "nicht erreichbar"),
        (httpx.ReadTimeout("zu langsam"), "nicht erreichbar"),
    ],
)
async def test_quelle_nicht_nutzbar_ist_502(monkeypatch, antwort, text):
    aufgerufen = []

    def handler(request):
        aufgerufen.append(str(request.url))
        if isinstance(antwort, Exception):
            raise antwort
        return antwort

    _quelle(monkeypatch, handler)
    with pytest.raises(BmfSyncError) as fehler:
        await bmf_sync.lade_quelle(QUELLE)

    assert fehler.value.status_code == 502
    assert text in fehler.value.detail
    # Redirects werden nicht verfolgt: ein Aufruf, naemlich der der konfigurierten Quelle
    assert aufgerufen == [QUELLE]


# 3. Bestaetigung ------------------------------------------------------------------------


async def test_bestaetigen_legt_eintrag_und_audit_an(audit):
    db = Db()
    db.folgen = [
        leseergebnis(zeilen=[]),
        leseergebnis(zeilen=[]),
        leseergebnis(scalar=None),
        leseergebnis(zeilen=[]),
        leseergebnis(zeilen=db.added),  # der zweite Lesezugriff sieht den neuen Eintrag
    ]

    ergebnis = await bmf_sync.bestaetige(db, TENANT, USER, jahr=2026, kennung=STANDARD_KENNUNG)

    (eintrag,) = db.added
    assert isinstance(eintrag, BmfAktualitaetBestaetigung)
    assert (eintrag.tenant_id, eintrag.jahr, eintrag.kennung, eintrag.bestaetigt_von) == (
        TENANT,
        2026,
        STANDARD_KENNUNG,
        USER,
    )
    assert eintrag.pruefsumme == standard_version().pruefsumme
    assert ergebnis["status"] == "bestaetigt" and ergebnis["bezugsjahr"] == 2026

    audit.assert_awaited_once()
    eintrag_audit = audit.await_args.kwargs
    assert eintrag_audit["aktion"] == "bmf_aktualitaet_bestaetigt"
    assert eintrag_audit["entitaet_typ"] == "bmf_aktualitaet_bestaetigung"
    assert eintrag_audit["alt_wert"] is None
    assert eintrag_audit["neuer_wert"] == {
        "jahr": 2026,
        "kennung": STANDARD_KENNUNG,
        "pruefsumme": standard_version().pruefsumme,
    }


async def test_bestaetigen_aktualisiert_vorhandenen_eintrag(audit):
    frueherer = uuid4()
    alt = SimpleNamespace(
        id=uuid4(),
        jahr=2026,
        kennung=STANDARD_KENNUNG,
        pruefsumme="0" * 64,
        bestaetigt_am=datetime(2026, 12, 1, 8, 0, tzinfo=timezone.utc),
        bestaetigt_von=frueherer,
    )
    db = Db([
        leseergebnis(zeilen=[]),
        leseergebnis(zeilen=[]),
        leseergebnis(scalar=alt),
        leseergebnis(zeilen=[]),
        leseergebnis(zeilen=[alt]),
    ])

    ergebnis = await bmf_sync.bestaetige(db, TENANT, USER, jahr=2026, kennung=STANDARD_KENNUNG)

    assert db.added == []
    assert alt.pruefsumme == standard_version().pruefsumme and alt.bestaetigt_von == USER
    assert alt.bestaetigt_am > datetime(2026, 1, 1, tzinfo=timezone.utc)
    assert ergebnis["status"] == "bestaetigt"
    # die Ueberschreibung bleibt nachvollziehbar: der Audit-Eintrag nennt die fruehere Bestaetigung
    assert audit.await_args.kwargs["alt_wert"] == {
        "pruefsumme": "0" * 64,
        "bestaetigt_am": "2026-12-01T08:00:00+00:00",
        "bestaetigt_von": str(frueherer),
    }


@pytest.mark.parametrize(
    "jahr, kennung, status, text",
    [
        (2026, "bmf-ausland-2027", 404, "Kein Tabellenstand"),
        (2025, STANDARD_KENNUNG, 409, "gilt im Jahr 2025 nicht"),
    ],
)
async def test_bestaetigen_lehnt_unpassenden_stand_ab(audit, jahr, kennung, status, text):
    with pytest.raises(BmfSyncError) as fehler:
        await bmf_sync.bestaetige(Db(), TENANT, USER, jahr=jahr, kennung=kennung)
    assert fehler.value.status_code == status
    assert text in fehler.value.detail
    audit.assert_not_awaited()


async def test_bestaetigen_nicht_lesbar_ist_503(audit):
    db = Db(fehler=OperationalError("SELECT 1", {}, Exception("down")))
    with pytest.raises(BmfSyncError) as fehler:
        await bmf_sync.bestaetige(db, TENANT, USER, jahr=2026, kennung=STANDARD_KENNUNG)
    assert fehler.value.status_code == 503
    audit.assert_not_awaited()
