"""Unit-Tests Regiebericht (MS 14): Signatur-Schema (PNG data-URL strikt),
Service-Lebenszyklus (offen -> signiert -> storniert), SHA-256-Nachweis,
gebrandetes PDF und Storno-Regeln."""
import base64
import hashlib
import struct
import zlib
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.schemas.aussendienst import (
    RegieberichtCreateRequest,
    RegieberichtSignaturRequest,
    RegieberichtUpdateRequest,
    regiebericht_response,
)
from app.services.aussendienst_service import AussendienstError
from app.services.regiebericht_service import RegieberichtService

TENANT = uuid4()
USER = uuid4()


def mini_png_data_url() -> str:
    """Echtes 1x1-PNG (mit IHDR/IDAT/IEND) als data-URL fuer die Tests."""
    def chunk(typ, data):
        laenge = struct.pack(">I", len(data))
        crc = struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)
        return laenge + typ + data + crc

    ihdr = chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 0))
    idat = chunk(b"IDAT", zlib.compress(b"\x00\xff\x00\x00\xff"))
    png = b"\x89PNG\r\n\x1a\n" + ihdr + idat + chunk(b"IEND", b"")
    return "data:image/png;base64," + base64.b64encode(png).decode()


def bericht_obj(**overrides):
    base = dict(
        id=uuid4(), tenant_id=TENANT, auftrag_id=uuid4(),
        zeitbuchung_id=None, erstellt_von_user_id=USER,
        bericht_nummer="RG-2026-001", titel="Regie-Arbeiten EG",
        positionen=[{"beschreibung": "Fliesen", "menge": 5, "einheit": "m2", "einzelpreis": "42.50"}],
        material_notiz="Fliesen 5 Kartons, Fotos #12-#15",
        status="offen",
        unterschrift_png=None, unterzeichner_name=None,
        unterschrift_zeitpunkt=None, unterschrift_hash=None,
        pdf_bytes=None, pdf_hash=None, pdf_erzeugt_am=None,
        storno_grund=None, storniert_am=None, created_at=None,
    )
    base.update(overrides)
    return SimpleNamespace(**base)


def exec_one(wert):
    res = MagicMock()
    res.scalar_one_or_none.return_value = wert
    return res


def count_result(n):
    res = MagicMock()
    res.scalar.return_value = n
    return res


# === Signatur-Schema (PNG data-URL strikt) ==============================


def test_signatur_akzeptiert_echtes_png():
    req = RegieberichtSignaturRequest(
        unterschrift_png=mini_png_data_url(),
        unterzeichner_name="Kunde des Mandanten",
    )
    assert req.unterschrift_png.startswith("data:image/png;base64,")


def test_signatur_lehnt_fehlenden_prefix_ab():
    with pytest.raises(ValidationError):
        RegieberichtSignaturRequest(
            unterschrift_png="data:image/jpeg;base64,AAAA",
            unterzeichner_name="Kunde",
        )


def test_signatur_lehnt_nicht_png_bytes_ab():
    falsch = "data:image/png;base64," + base64.b64encode(b"kein png").decode()
    with pytest.raises(ValidationError):
        RegieberichtSignaturRequest(
            unterschrift_png=falsch, unterzeichner_name="Kunde"
        )


def test_signatur_lehnt_garbage_base64_ab():
    with pytest.raises(ValidationError):
        RegieberichtSignaturRequest(
            unterschrift_png="data:image/png;base64,!!!!", unterzeichner_name="Kunde"
        )


def test_signatur_lehnt_kurzen_namen_ab():
    with pytest.raises(ValidationError):
        RegieberichtSignaturRequest(
            unterschrift_png=mini_png_data_url(), unterzeichner_name="K"
        )


# === Service: signieren =================================================


async def test_signieren_setzt_status_hash_und_pdf():
    bericht = bericht_obj()
    auftrag = SimpleNamespace(id=bericht.auftrag_id, name="Testauftrag")
    db = AsyncMock()
    db.execute = AsyncMock(
        side_effect=[exec_one(bericht), exec_one(auftrag), exec_one("Mandant GmbH")]
    )
    service = RegieberichtService(db)
    data_url = mini_png_data_url()
    data = RegieberichtSignaturRequest(
        unterschrift_png=data_url, unterzeichner_name="Kunde des Mandanten"
    )
    ergebnis = await service.signieren(
        tenant_id=TENANT, bericht_id=bericht.id, data=data
    )
    assert ergebnis.status == "signiert"
    assert ergebnis.unterzeichner_name == "Kunde des Mandanten"
    assert ergebnis.unterschrift_zeitpunkt is not None
    # SHA-256-Nachweis: PNG-Bytes + Name + Zeitpunkt
    png = base64.b64decode(data_url.split(",", 1)[1], validate=True)
    erwartet = hashlib.sha256(
        png + b"Kunde des Mandanten" + ergebnis.unterschrift_zeitpunkt.isoformat().encode()
    ).hexdigest()
    assert ergebnis.unterschrift_hash == erwartet
    # gebrandetes PDF als Beweis abgelegt
    assert ergebnis.pdf_bytes.startswith(b"%PDF")
    assert len(ergebnis.pdf_hash) == 64
    assert ergebnis.pdf_erzeugt_am is not None
    assert db.execute.await_count == 3  # laden + Auftrag + Mandantenname


async def test_signieren_blockt_signierten_bericht():
    bericht = bericht_obj(status="signiert", unterschrift_png="data:image/png;base64,AAAA")
    db = AsyncMock()
    db.execute = AsyncMock(return_value=exec_one(bericht))
    service = RegieberichtService(db)
    with pytest.raises(AussendienstError) as exc:
        await service.signieren(
            tenant_id=TENANT,
            bericht_id=bericht.id,
            data=RegieberichtSignaturRequest(
                unterschrift_png=mini_png_data_url(), unterzeichner_name="Kunde"
            ),
        )
    assert exc.value.status_code == 422


# === Service: aktualisieren / stornieren / pdf ==========================


async def test_aktualisieren_nur_offen():
    offen = bericht_obj()
    db = AsyncMock()
    db.execute = AsyncMock(return_value=exec_one(offen))
    service = RegieberichtService(db)
    ergebnis = await service.aktualisieren(
        tenant_id=TENANT,
        bericht_id=offen.id,
        data=RegieberichtUpdateRequest(titel="Neuer Titel"),
    )
    assert ergebnis.titel == "Neuer Titel"

    signiert = bericht_obj(status="signiert", unterschrift_png="data:image/png;base64,AAAA")
    db2 = AsyncMock()
    db2.execute = AsyncMock(return_value=exec_one(signiert))
    service2 = RegieberichtService(db2)
    with pytest.raises(AussendienstError) as exc:
        await service2.aktualisieren(
            tenant_id=TENANT,
            bericht_id=signiert.id,
            data=RegieberichtUpdateRequest(titel="Hack"),
        )
    assert exc.value.status_code == 422


async def test_aktualisieren_leere_notiz_loescht():
    offen = bericht_obj(material_notiz="alter Text")
    db = AsyncMock()
    db.execute = AsyncMock(return_value=exec_one(offen))
    ergebnis = await RegieberichtService(db).aktualisieren(
        tenant_id=TENANT,
        bericht_id=offen.id,
        data=RegieberichtUpdateRequest(material_notiz=""),
    )
    assert ergebnis.material_notiz is None


async def test_stornieren_setzt_grund_und_zeitpunkt():
    bericht = bericht_obj()
    db = AsyncMock()
    db.execute = AsyncMock(return_value=exec_one(bericht))
    service = RegieberichtService(db)
    ergebnis = await service.stornieren(
        tenant_id=TENANT, bericht_id=bericht.id, grund="Falscher Kunde"
    )
    assert ergebnis.status == "storniert"
    assert ergebnis.storno_grund == "Falscher Kunde"
    assert ergebnis.storniert_am is not None
    # Signatur-Bytes bleiben als Beweis erhalten (Storno statt Delete)
    assert ergebnis.unterschrift_png == bericht.unterschrift_png


async def test_stornieren_blockt_doppeltes_storno():
    bericht = bericht_obj(status="storniert", storno_grund="schon")
    db = AsyncMock()
    db.execute = AsyncMock(return_value=exec_one(bericht))
    service = RegieberichtService(db)
    with pytest.raises(AussendienstError) as exc:
        await service.stornieren(tenant_id=TENANT, bericht_id=bericht.id, grund="Nochmal")
    assert exc.value.status_code == 422


async def test_pdf_holen_liefert_gespeicherte_bytes():
    gespeichert = b"%PDF-gespeichert"
    bericht = bericht_obj(pdf_bytes=gespeichert, pdf_hash="a" * 64)
    db = AsyncMock()
    db.execute = AsyncMock(return_value=exec_one(bericht))
    service = RegieberichtService(db)
    pdf = await service.pdf_holen(tenant_id=TENANT, bericht_id=bericht.id)
    assert pdf == gespeichert


async def test_pdf_holen_offen_generiert_neu():
    bericht = bericht_obj(pdf_bytes=None)
    db = AsyncMock()
    db.execute = AsyncMock(
        side_effect=[
            exec_one(bericht),
            exec_one(SimpleNamespace(id=bericht.auftrag_id, name="Testauftrag")),
            exec_one("Mandant GmbH"),
        ]
    )
    service = RegieberichtService(db)
    pdf = await service.pdf_holen(tenant_id=TENANT, bericht_id=bericht.id, neu_generieren=True)
    assert pdf.startswith(b"%PDF")
    assert bericht.pdf_bytes == pdf
    assert len(bericht.pdf_hash) == 64


# === Response-Schema: Bytes bleiben draussen ============================


def test_response_ohne_bytes_aber_mit_vorhanden_flag():
    bericht = bericht_obj(
        unterschrift_png="data:image/png;base64,AAAA",
        pdf_bytes=b"%PDF",
        status="signiert",
    )
    r = regiebericht_response(bericht)
    assert r.unterschrift_vorhanden is True
    assert r.pdf_vorhanden is True
    assert r.status == "signiert"
    # die Schema-Response enthaelt die Bytes selbst nicht
    assert "AAAA" not in r.model_dump_json()
    assert "%PDF" not in r.model_dump_json()


# === Anlage: Nummernkreis + Snapshot ====================================


async def test_anlegen_erstellt_offen_mit_nummer():
    auftrag = SimpleNamespace(id=uuid4(), name="Testauftrag", tenant_id=TENANT)
    db = AsyncMock()
    db.execute = AsyncMock(side_effect=[exec_one(auftrag), count_result(7)])
    db.flush = AsyncMock()
    service = RegieberichtService(db)
    data = RegieberichtCreateRequest(
        auftrag_id=auftrag.id,
        titel="Regie-Arbeiten EG",
        positionen=None,
        material_notiz=None,
    )
    ergebnis = await service.anlegen(tenant_id=TENANT, user_id=USER, data=data)
    assert ergebnis.status == "offen"
    from datetime import datetime, timezone
    jahr = int(ergebnis.bericht_nummer.split("-")[1])
    assert jahr == datetime.now(timezone.utc).year
    assert ergebnis.bericht_nummer.startswith("RG-")


async def test_anlegen_blockt_fremde_zeitbuchung():
    """Der FK prueft nur Existenz - die Mandanten-Grenze muss der Service
    ziehen, sonst laesst sich eine fremde Buchung referenzieren."""
    auftrag = SimpleNamespace(id=uuid4(), name="Testauftrag", tenant_id=TENANT)
    db = AsyncMock()
    db.execute = AsyncMock(side_effect=[exec_one(auftrag), exec_one(None)])
    service = RegieberichtService(db)
    with pytest.raises(AussendienstError) as exc:
        await service.anlegen(
            tenant_id=TENANT,
            user_id=USER,
            data=RegieberichtCreateRequest(
                auftrag_id=auftrag.id,
                zeitbuchung_id=uuid4(),
                titel="Regie-Arbeiten EG",
            ),
        )
    assert exc.value.status_code == 404
    db.add.assert_not_called()


async def test_anlegen_und_aktualisieren_serialisieren_decimal_positionen():
    """#91: Decimal-Felder (menge/einzelpreis) muessen JSONB-tauglich (ohne Decimal-Objekte) abgelegt werden."""
    import json
    from decimal import Decimal
    from app.schemas.aussendienst import RegiePosition
    from app.services.regiebericht_pdf import regiebericht_pdf
    from datetime import datetime, timezone

    auftrag = SimpleNamespace(id=uuid4(), name="Testauftrag", tenant_id=TENANT)
    db = AsyncMock()
    db.execute = AsyncMock(side_effect=[exec_one(auftrag), count_result(0)])
    db.flush = AsyncMock()
    service = RegieberichtService(db)
    pos = [RegiePosition(beschreibung="Kupferrohr", menge=Decimal("2.50"), einheit="m", einzelpreis=Decimal("18.40"))]

    erstellt = await service.anlegen(
        tenant_id=TENANT,
        user_id=USER,
        data=RegieberichtCreateRequest(auftrag_id=auftrag.id, titel="Sanitär", positionen=pos),
    )
    dumped = json.dumps(erstellt.positionen)
    assert '"2.50"' in dumped and '"18.40"' in dumped

    pos2 = [RegiePosition(beschreibung="Ventil", menge=Decimal("1.25"), einheit="Stk", einzelpreis=Decimal("12.00"))]
    db2 = AsyncMock()
    db2.execute = AsyncMock(return_value=exec_one(erstellt))
    db2.flush = AsyncMock()
    aktualisiert = await RegieberichtService(db2).aktualisieren(
        tenant_id=TENANT,
        bericht_id=erstellt.id,
        data=RegieberichtUpdateRequest(positionen=pos2),
    )
    assert '"1.25"' in json.dumps(aktualisiert.positionen)

    pdf = regiebericht_pdf(
        bericht=aktualisiert,
        mandant="Sanitär GmbH",
        auftrag_name="Testauftrag",
        erstellt_am=datetime(2026, 12, 17, 10, 0, tzinfo=timezone.utc),
    )
    assert pdf.startswith(b"%PDF")
    assert b"1,25" in pdf and b"12,00" in pdf

