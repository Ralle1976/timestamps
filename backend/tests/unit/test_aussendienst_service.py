"""Unit-Tests Aussendienst-Service (MS 14): Feature-Flag-Default, VMA-
Vorschlag aus der Buchungsdauer, Fixierung des VMA-Betrags beim Schreiben und
das Upsert-Verhalten (abwesendes Feld bleibt, leerer Text loescht die Notiz)."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from app.schemas.aussendienst import AussendienstBuchungPutRequest
from app.services.aussendienst_service import (
    AussendienstError,
    AussendienstService,
    ist_aktiv,
)

TENANT = uuid4()
START = datetime(2026, 12, 8, 6, 0, tzinfo=timezone.utc)


def exec_one(wert):
    res = MagicMock()
    res.scalar_one_or_none.return_value = wert
    return res


def buchung(dauer_stunden: float | None = 9, storniert: bool = False):
    ende = None if dauer_stunden is None else START + timedelta(hours=dauer_stunden)
    return SimpleNamespace(
        id=uuid4(),
        tenant_id=TENANT,
        auftrag_id=uuid4(),
        start_zeit=START if dauer_stunden is not None else None,
        end_zeit=ende,
        is_storniert=storniert,
    )


def zeile(**overrides):
    base = dict(
        zeitbuchung_id=uuid4(),
        auftrag_id=uuid4(),
        fahrtzeit_minuten=None,
        fahrtzeit_bezahlt=None,
        kilometer=None,
        vma_typ="kein",
        vma_eur=None,
        ausloese_eur=None,
        material_notiz=None,
        updated_at=None,
    )
    base.update(overrides)
    return SimpleNamespace(**base)


# === Feature-Flag ======================================================


async def test_ist_aktiv_default_aus_ohne_settings_row():
    db = AsyncMock()
    db.execute = AsyncMock(return_value=exec_one(None))
    assert await ist_aktiv(db, TENANT) is False


async def test_ist_aktiv_liest_flag():
    db = AsyncMock()
    db.execute = AsyncMock(return_value=exec_one(True))
    assert await ist_aktiv(db, TENANT) is True


# === VMA-Vorschlag =====================================================


async def test_vorschlag_8h_aus_dauer():
    b = buchung(9)
    db = AsyncMock()
    db.execute = AsyncMock(return_value=exec_one(b))
    ergebnis = await AussendienstService(db).vorschlag(TENANT, b.id)
    assert ergebnis.dauer_minuten == 540
    assert ergebnis.vma_typ == "8h"
    assert ergebnis.vma_eur == "14.00"


async def test_vorschlag_24h_aus_dauer():
    b = buchung(25)
    db = AsyncMock()
    db.execute = AsyncMock(return_value=exec_one(b))
    ergebnis = await AussendienstService(db).vorschlag(TENANT, b.id)
    assert ergebnis.vma_typ == "24h"
    assert ergebnis.vma_eur == "28.00"


async def test_vorschlag_verlangt_beendete_buchung():
    b = buchung(dauer_stunden=None)
    db = AsyncMock()
    db.execute = AsyncMock(return_value=exec_one(b))
    with pytest.raises(AussendienstError) as exc:
        await AussendienstService(db).vorschlag(TENANT, b.id)
    assert exc.value.status_code == 422


# === Felder schreiben ==================================================


async def test_speichere_fixiert_vma_betrag_serverseitig():
    b = buchung(9)
    db = AsyncMock()
    db.execute = AsyncMock(side_effect=[exec_one(b), exec_one(None)])
    ergebnis = await AussendienstService(db).speichere_felder(
        tenant_id=TENANT,
        zeitbuchung_id=b.id,
        data=AussendienstBuchungPutRequest(vorschlag=True),
    )
    assert ergebnis.vma_typ == "8h"
    assert ergebnis.vma_eur == "14.00"
    db.add.assert_called_once()


async def test_speichere_haelt_abwesende_felder():
    vorhanden = zeile(
        fahrtzeit_minuten=45,
        fahrtzeit_bezahlt=True,
        kilometer=Decimal("120.5"),
        vma_typ="8h",
        vma_eur=Decimal("14.00"),
        material_notiz="Fliesen 5 Kartons",
    )
    db = AsyncMock()
    db.execute = AsyncMock(side_effect=[exec_one(buchung(9)), exec_one(vorhanden)])
    ergebnis = await AussendienstService(db).speichere_felder(
        tenant_id=TENANT,
        zeitbuchung_id=vorhanden.zeitbuchung_id,
        data=AussendienstBuchungPutRequest(kilometer="200.0"),
    )
    assert ergebnis.fahrtzeit_minuten == 45
    assert ergebnis.kilometer == "200.0"
    assert ergebnis.material_notiz == "Fliesen 5 Kartons"
    assert ergebnis.vma_typ == "8h"
    db.add.assert_not_called()


async def test_speichere_leere_notiz_loescht():
    vorhanden = zeile(material_notiz="alter Text")
    db = AsyncMock()
    db.execute = AsyncMock(side_effect=[exec_one(buchung(9)), exec_one(vorhanden)])
    ergebnis = await AussendienstService(db).speichere_felder(
        tenant_id=TENANT,
        zeitbuchung_id=vorhanden.zeitbuchung_id,
        data=AussendienstBuchungPutRequest(material_notiz="   "),
    )
    assert ergebnis.material_notiz is None


async def test_speichere_blockt_stornierte_buchung():
    b = buchung(9, storniert=True)
    db = AsyncMock()
    db.execute = AsyncMock(return_value=exec_one(b))
    with pytest.raises(AussendienstError) as exc:
        await AussendienstService(db).speichere_felder(
            tenant_id=TENANT,
            zeitbuchung_id=b.id,
            data=AussendienstBuchungPutRequest(kilometer="10.0"),
        )
    assert exc.value.status_code == 422


async def test_fremde_buchung_ist_nicht_sichtbar():
    db = AsyncMock()
    db.execute = AsyncMock(return_value=exec_one(None))
    with pytest.raises(AussendienstError) as exc:
        await AussendienstService(db).lese_felder(TENANT, uuid4())
    assert exc.value.status_code == 404
