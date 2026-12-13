"""Unit-Tests Arbeitsunfall-Service (MS 15): tenant-scoped Laden (404),
Nummern-Kreis je Tenant/Jahr (AU-YYYY-NNN), Lifecycle-Regeln (Bearbeitung
nur 'erfasst', Meldung nicht vor Kenntnisnahme, Doppel-Storno 409) und
serverseitige Meldefrist-Berechnung. Zusaetzlich: SAVEPOINT-Retry bei
Nummern-Kollision (Unique-Index uq_arbeitsunfall_nummer_je_tenant)."""
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

from sqlalchemy.exc import IntegrityError
import pytest

from app.schemas.arbeitsunfall import (
    ArbeitsunfallCreateRequest,
    ArbeitsunfallMeldungRequest,
    ArbeitsunfallUpdateRequest,
)
from app.services.arbeitsunfall_service import (
    ArbeitsunfallError,
    ArbeitsunfallService,
)

TENANT = uuid4()
USER = uuid4()
MITARBEITER_ID = uuid4()
EREIGNIS = datetime(2026, 12, 8, 7, 30, tzinfo=timezone.utc)


def exec_one(wert, methode="scalar_one_or_none"):
    res = MagicMock()
    getattr(res, methode).return_value = wert
    return res


def savepoint():
    """begin_nested als echter async CM - pro Aufruf ein FRISCHES CM-Objekt
    (ein verbrauchter _AsyncGeneratorContextManager kann nicht erneut
    betreten werden und ein AsyncMock-Kind ergaebe eine Coroutine ohne
    Context-Manager-Protokoll)."""
    @asynccontextmanager
    async def sp():
        yield
    return MagicMock(side_effect=lambda: sp())


def zeile(**overrides):
    basis = dict(
        id=uuid4(),
        tenant_id=TENANT,
        status="erfasst",
        unfall_nummer="AU-2026-001",
        mitarbeiter_id=MITARBEITER_ID,
        kenntnisnahme_am=date(2026, 12, 8),
        meldefrist_bis=date(2026, 12, 11),
        bg_gemeldet_am=None,
        bg_aktenzeichen=None,
        auftrag_id=None,
        updated_at=None,
    )
    basis.update(overrides)
    return SimpleNamespace(**basis)


async def test_laden_404_bei_fremdem_mandanten():
    db = AsyncMock()
    db.execute = AsyncMock(return_value=exec_one(None))
    with pytest.raises(ArbeitsunfallError) as exc:
        await ArbeitsunfallService(db).laden(TENANT, uuid4())
    assert exc.value.status_code == 404


async def test_anlegen_nummer_name_frist_serverseitig():
    mitarbeiter = SimpleNamespace(vorname="Anna", nachname="Backe")
    db = AsyncMock()
    db.begin_nested = savepoint()
    db.execute = AsyncMock(side_effect=[
        exec_one(mitarbeiter),          # Betroffene Person im Mandanten
        exec_one(0, "scalar"),          # Zaehler fuer Nummern-Kreis
    ])
    data = ArbeitsunfallCreateRequest(
        mitarbeiter_id=MITARBEITER_ID,
        ereignis_zeitpunkt=EREIGNIS,
        ort="Baustelle Nord",
        unfallhergang="Glatt getretene Treppe, Handgelenk gestuerzt",
        verletzungsart="Prellung",
        arbeitsunfaehig_tage=2,
    )
    unfall = await ArbeitsunfallService(db).anlegen(
        tenant_id=TENANT, user_id=USER, data=data
    )
    assert unfall.unfall_nummer.startswith("AU-")
    assert unfall.betroffener_name == "Anna Backe"
    assert unfall.status == "erfasst"
    assert unfall.erfasst_durch_user_id == USER
    assert unfall.meldefrist_bis == unfall.kenntnisnahme_am + timedelta(days=3)
    db.add.assert_called_once()
    db.flush.assert_awaited_once()


async def test_anlegen_retry_bei_nummern_kollision():
    """Zwei gleichzeitige Erfassungen: die erste Nummer kollidiert am
    Unique-Index, der SAVEPOINT-Retry zaehlt neu (AU-JJJJ-002) und legt
    den Unfall sauber an."""
    jahr = datetime.now(timezone.utc).year
    mitarbeiter = SimpleNamespace(vorname="Anna", nachname="Backe")
    db = AsyncMock()
    db.begin_nested = savepoint()
    db.execute = AsyncMock(side_effect=[
        exec_one(mitarbeiter),          # Betroffene Person im Mandanten
        exec_one(0, "scalar"),          # Zaehler -> AU-...-001 (kollidiert)
        exec_one(1, "scalar"),          # Zaehler -> AU-...-002
    ])
    db.flush = AsyncMock(side_effect=[
        IntegrityError(
            "duplicate key value violates unique constraint "
            '"uq_arbeitsunfall_nummer_je_tenant"',
            {}, Exception("dup"),
        ),
        None,
    ])
    data = ArbeitsunfallCreateRequest(
        mitarbeiter_id=MITARBEITER_ID,
        ereignis_zeitpunkt=EREIGNIS,
        ort="Baustelle Nord",
        unfallhergang="Glatt getretene Treppe, Handgelenk gestuerzt",
        verletzungsart="Prellung",
    )
    unfall = await ArbeitsunfallService(db).anlegen(
        tenant_id=TENANT, user_id=USER, data=data
    )
    assert unfall.unfall_nummer == f"AU-{jahr}-002"
    assert db.add.call_count == 2
    assert db.flush.await_count == 2


async def test_anlegen_409_nach_verbrauchten_retries():
    """Alle Savepoint-Retries kollidieren -> ArbeitsunfallError 409, kein
    halb persistierter Eintrag bleibt haengen."""
    mitarbeiter = SimpleNamespace(vorname="Anna", nachname="Backe")
    db = AsyncMock()
    db.begin_nested = savepoint()
    # Erster execute (Mitarbeiter-lookup) liefert die Person, danach
    # liefern alle Zaehler 0 -> immer dieselbe Nummer.
    db.execute = AsyncMock(side_effect=[
        exec_one(mitarbeiter),
        exec_one(0, "scalar"),
        exec_one(0, "scalar"),
        exec_one(0, "scalar"),
    ])
    db.flush = AsyncMock(
        side_effect=IntegrityError("dup", {}, Exception("dup"))
    )
    data = ArbeitsunfallCreateRequest(
        mitarbeiter_id=MITARBEITER_ID,
        ereignis_zeitpunkt=EREIGNIS,
        ort="Baustelle Nord",
        unfallhergang="Glatt getretene Treppe, Handgelenk gestuerzt",
        verletzungsart="Prellung",
    )
    with pytest.raises(ArbeitsunfallError) as exc:
        await ArbeitsunfallService(db).anlegen(
            tenant_id=TENANT, user_id=USER, data=data
        )
    assert exc.value.status_code == 409
    # 3 Versuche = 3 Zaehler-Abfragen + 3 Flush-Kollisionen, nichts haengt.
    assert db.flush.await_count == 3


async def test_anlegen_422_bei_fremdem_mitarbeiter():
    db = AsyncMock()
    db.execute = AsyncMock(return_value=exec_one(None))
    data = ArbeitsunfallCreateRequest(
        mitarbeiter_id=MITARBEITER_ID,
        ereignis_zeitpunkt=EREIGNIS,
        ort="Baustelle Nord",
        unfallhergang="Glatt getretene Treppe, Handgelenk gestuerzt",
        verletzungsart="Prellung",
    )
    with pytest.raises(ArbeitsunfallError) as exc:
        await ArbeitsunfallService(db).anlegen(
            tenant_id=TENANT, user_id=USER, data=data
        )
    assert exc.value.status_code == 422


async def test_aktualisieren_nur_erfasst():
    unfall = zeile(status="gemeldet")
    db = AsyncMock()
    db.execute = AsyncMock(return_value=exec_one(unfall))
    with pytest.raises(ArbeitsunfallError) as exc:
        await ArbeitsunfallService(db).aktualisieren(
            tenant_id=TENANT, unfall_id=unfall.id,
            data=ArbeitsunfallUpdateRequest(ort="Neuer Ort"),
        )
    assert exc.value.status_code == 409


async def test_aktualisieren_kenntnisnahme_setzt_frist_neu():
    unfall = zeile()
    db = AsyncMock()
    db.execute = AsyncMock(return_value=exec_one(unfall))
    await ArbeitsunfallService(db).aktualisieren(
        tenant_id=TENANT, unfall_id=unfall.id,
        data=ArbeitsunfallUpdateRequest(kenntnisnahme_am=date(2026, 12, 20)),
    )
    assert unfall.kenntnisnahme_am == date(2026, 12, 20)
    assert unfall.meldefrist_bis == date(2026, 12, 23)


async def test_melden_erfasst_zu_gemeldet():
    unfall = zeile()
    db = AsyncMock()
    db.execute = AsyncMock(return_value=exec_one(unfall))
    ergebnis = await ArbeitsunfallService(db).melden(
        tenant_id=TENANT, unfall_id=unfall.id,
        data=ArbeitsunfallMeldungRequest(
            gemeldet_am=date(2026, 12, 10), bg_aktenzeichen="BG-2026-4711",
        ),
    )
    assert ergebnis.status == "gemeldet"
    assert ergebnis.bg_aktenzeichen == "BG-2026-4711"


async def test_melden_409_nach_gemeldet():
    unfall = zeile(status="gemeldet")
    db = AsyncMock()
    db.execute = AsyncMock(return_value=exec_one(unfall))
    with pytest.raises(ArbeitsunfallError) as exc:
        await ArbeitsunfallService(db).melden(
            tenant_id=TENANT, unfall_id=unfall.id,
            data=ArbeitsunfallMeldungRequest(),
        )
    assert exc.value.status_code == 409


async def test_melden_422_vor_kenntnisnahme():
    unfall = zeile(kenntnisnahme_am=date(2026, 12, 8))
    db = AsyncMock()
    db.execute = AsyncMock(return_value=exec_one(unfall))
    with pytest.raises(ArbeitsunfallError) as exc:
        await ArbeitsunfallService(db).melden(
            tenant_id=TENANT, unfall_id=unfall.id,
            data=ArbeitsunfallMeldungRequest(gemeldet_am=date(2026, 12, 7)),
        )
    assert exc.value.status_code == 422


async def test_abschliessen_409_bei_storniert():
    unfall = zeile(status="storniert")
    db = AsyncMock()
    db.execute = AsyncMock(return_value=exec_one(unfall))
    with pytest.raises(ArbeitsunfallError) as exc:
        await ArbeitsunfallService(db).abschliessen(
            tenant_id=TENANT, unfall_id=unfall.id
        )
    assert exc.value.status_code == 409


async def test_stornieren_doppelt_409():
    unfall = zeile(status="storniert")
    db = AsyncMock()
    db.execute = AsyncMock(return_value=exec_one(unfall))
    with pytest.raises(ArbeitsunfallError) as exc:
        await ArbeitsunfallService(db).stornieren(
            tenant_id=TENANT, unfall_id=unfall.id,
            user_id=USER, grund="Doppelt erfasst",
        )
    assert exc.value.status_code == 409
