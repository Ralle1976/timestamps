"""Own absences must not occupy the same day twice (GitHub #217).

Creation, approval and the counter-proposal routes refuse a period that hits
an own request already occupying those days; the approval context names the
overlap beforehand. Sick notes occupy no day (§ 5 EFZG): they remain possible
during a filed absence and are not looked up. A rejection is never blocked.
No Postgres here: the overlap lookup is replaced, two tests compile its
statement instead.
"""
import uuid
from datetime import date, datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from sqlalchemy.dialects import postgresql
from starlette.requests import Request

from app.models.antrag import Antrag
from app.models.schemas import AntragApprovalRequest, AntragCreateRequest
from app.routers import antraege, antraege_gegenvorschlag
from app.services import antrag_kontext_service, antrag_ueberlappung
from app.services.antrag_service import AntragGegenvorschlagRequest

TENANT, PERSON, ADMIN = (uuid.uuid4() for _ in range(3))
ZEITRAUM = dict(von_datum=date(2026, 12, 14), bis_datum=date(2026, 12, 18))
NENNUNG = "Urlaub, 14.12.2026 – 18.12.2026"
BEZUG = {
    "genehmigt": "bereits genehmigter Abwesenheit",
    "offen": "eigenem offenen Antrag",
    "gegenvorschlag": "eigenem Antrag im Gegenvorschlag",
}
SPERRE = "Eine Genehmigung ist nicht möglich."
MIT_GENEHMIGT = f"überschneidet sich mit {BEZUG['genehmigt']}: {NENNUNG}."


def _antrag(status="genehmigt", typ="urlaub", **zeitraum):
    jetzt = datetime.now(timezone.utc)
    felder = dict(
        id=uuid.uuid4(),
        tenant_id=TENANT,
        user_id=PERSON,
        typ=typ,
        status=status,
        grund="Test",
        created_at=jetzt,
        updated_at=jetzt,
    )
    felder.update(ZEITRAUM | zeitraum)
    return Antrag(**felder)


AKTIV = SimpleNamespace(is_active=True, eintrittsdatum=None, austrittsdatum=None)


class _Db:
    """Answers every lookup with the given requests, single-row reads with the employee."""

    # Employed without limits unless a test says otherwise (#116 reads the employee too).
    def __init__(self, *treffer, mitarbeiter=AKTIV):
        self.treffer = list(treffer)
        self.mitarbeiter = mitarbeiter
        self.statements = []
        self.added = []
        self.commit = AsyncMock()
        self.flush = AsyncMock()
        self.rollback = AsyncMock()

    async def execute(self, statement):
        self.statements.append(statement)
        return SimpleNamespace(
            scalars=lambda: SimpleNamespace(all=lambda: list(self.treffer)),
            scalar_one_or_none=lambda: self.mitarbeiter,
        )

    def add(self, entry):
        self.added.append(entry)


def _anfrage():
    return Request(
        {
            "type": "http",
            "method": "PATCH",
            "path": "/api/v1",
            "headers": [],
            "client": ("127.0.0.1", 12345),
            "query_string": b"",
        }
    )


def _administrator():
    return SimpleNamespace(user_id=ADMIN, mitarbeiter=SimpleNamespace(is_active=True, rolle="admin"))


async def _anlegen(data, db):
    return await antraege.create_antrag(
        request=_anfrage(),
        data=data,
        region=None,
        current_user=_administrator(),
        tenant_id=TENANT,
        db=db,
    )


async def _entscheiden(antrag, db, ziel="genehmigt", **zusatz):
    return await antraege.approve_antrag(
        request=_anfrage(),
        antrag_id=antrag.id,
        data=AntragApprovalRequest(status=ziel, **zusatz),
        current_user=_administrator(),
        tenant_id=TENANT,
        db=db,
    )


@pytest.fixture
def eigene(monkeypatch):
    """Replaces the overlap lookup; guards and context resolve it through their module."""
    lookup = AsyncMock(return_value=[])
    monkeypatch.setattr(antrag_ueberlappung, "eigene_abwesenheiten_im_zeitraum", lookup)
    return lookup


BERECHNUNG = {"geschaetzte_stunden": 40, "arbeitstage_netto": 5, "tage_je_jahr": {}}


def _vermittle(monkeypatch, router):
    """Everything behind the guards answers, so a passing guard reaches the commit."""

    async def _create(self, **felder):
        # The real repo gets id and timestamps from the flush; the double has no flush.
        jetzt = datetime.now(timezone.utc)
        return Antrag(id=uuid.uuid4(), created_at=jetzt, updated_at=jetzt, **felder)

    monkeypatch.setattr(router, "berechne_abwesenheit", AsyncMock(return_value=BERECHNUNG))
    monkeypatch.setattr(router, "AuditRepo", lambda session: SimpleNamespace(log=AsyncMock()))
    monkeypatch.setattr(router, "record_change_history", AsyncMock())
    monkeypatch.setattr(router, "pruefe_urlaubskontingent", AsyncMock())
    monkeypatch.setattr(router, "pruefe_efzg_bei_antrag", AsyncMock(return_value=None), raising=False)
    monkeypatch.setattr(router, "assert_mitarbeiter_im_mandanten", AsyncMock(), raising=False)
    monkeypatch.setattr(router.AntragRepo, "create", _create)


@pytest.fixture
def anlage(monkeypatch, eigene):
    _vermittle(monkeypatch, antraege)
    return eigene


@pytest.fixture
def offen(monkeypatch):
    """An open request of PERSON, plus stubs for what an approval writes."""
    antrag = _antrag(status="offen")
    monkeypatch.setattr(antraege.AntragRepo, "get", AsyncMock(return_value=antrag))
    monkeypatch.setattr(antraege.AntragRepo, "set_status", AsyncMock(return_value=_antrag()))
    _vermittle(monkeypatch, antraege)
    return antrag


@pytest.fixture
def kontext(monkeypatch):
    monkeypatch.setattr(antrag_kontext_service, "berechne_abwesenheit", AsyncMock(return_value=BERECHNUNG))
    konto = antrag_kontext_service.urlaubskonto_service
    monkeypatch.setattr(konto, "konto_holen", AsyncMock(return_value=None))
    monkeypatch.setattr(konto, "kollisionen_pruefen", AsyncMock(return_value=[]))
    mitarbeiter = SimpleNamespace(name="Test", is_active=True, eintrittsdatum=None, austrittsdatum=None)

    async def _ermitteln(antrag):
        return await antrag_kontext_service.ermittle_antrag_pruef_kontext(
            _Db(mitarbeiter=mitarbeiter), TENANT, antrag
        )

    return _ermitteln


# --- creation ---


@pytest.mark.parametrize(
    ("bestand", "hinweis"),
    [
        ("genehmigt", "Ein Tag kann nicht doppelt abwesend sein, anderen Zeitraum wählen."),
        ("offen", "Offenen Antrag zuerst zurückziehen oder anderen Zeitraum wählen."),
        ("gegenvorschlag", "Zuerst über den Gegenvorschlag entscheiden."),
    ],
)
@pytest.mark.asyncio
async def test_anlage_blockt_belegten_zeitraum(anlage, bestand, hinweis):
    anlage.return_value = [_antrag(status=bestand)]
    db = _Db()

    with pytest.raises(HTTPException) as fehler:
        await _anlegen(AntragCreateRequest(typ="urlaub", **ZEITRAUM), db)

    assert fehler.value.status_code == 409
    assert fehler.value.detail == f"Zeitraum überschneidet sich mit {BEZUG[bestand]}: {NENNUNG}. {hinweis}"
    antraege.berechne_abwesenheit.assert_not_awaited()
    assert (db.added, db.commit.await_count) == ([], 0)


@pytest.mark.parametrize(("typ", "status"), [("krank", "angezeigt"), ("krank_ohne_lfz", "angezeigt"), ("gleitzeit", "offen")])
@pytest.mark.asyncio
async def test_anzeige_und_gleitzeit_belegen_keinen_tag(anlage, typ, status):
    """Sick notes during leave and Gleitzeit next to leave occupy no day."""
    anlage.return_value = [_antrag()]
    db = _Db()

    antwort = await _anlegen(AntragCreateRequest(typ=typ, **ZEITRAUM), db)

    assert antwort.status == status
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_anlage_ohne_treffer(anlage):
    antwort = await _anlegen(AntragCreateRequest(typ="urlaub", **ZEITRAUM), _Db())
    assert antwort.status == "offen"


@pytest.mark.asyncio
async def test_anlage_fuer_mitarbeiter_prueft_dessen_tage(anlage):
    await _anlegen(AntragCreateRequest(typ="urlaub", mitarbeiter_id=PERSON, **ZEITRAUM), _Db())
    assert anlage.await_args.args[1:3] == (TENANT, PERSON)


# --- approval ---


@pytest.mark.asyncio
async def test_genehmigung_blockt_gebuchte_tage(eigene, offen):
    eigene.return_value = [_antrag()]
    db = _Db()

    with pytest.raises(HTTPException) as fehler:
        await _entscheiden(offen, db)

    assert (fehler.value.status_code, fehler.value.detail) == (409, f"Antrag {MIT_GENEHMIGT} {SPERRE}")
    antraege.AntragRepo.set_status.assert_not_awaited()
    db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_genehmigung_trotz_ausstehender_doppelung(eigene, offen):
    eigene.return_value = [_antrag(status="offen")]
    await _entscheiden(offen, _Db())
    antraege.AntragRepo.set_status.assert_awaited_once()


@pytest.mark.asyncio
async def test_ablehnung_ist_nie_blockiert(eigene, offen):
    eigene.return_value = [_antrag()]
    await _entscheiden(offen, _Db(), ziel="abgelehnt", ablehnungsgrund="Doppelt")
    eigene.assert_not_awaited()
    antraege.AntragRepo.set_status.assert_awaited_once()


@pytest.mark.asyncio
async def test_genehmigung_meidet_antrag_selbst(eigene, offen):
    await _entscheiden(offen, _Db())
    assert eigene.await_args.kwargs["ausgeschlossen_id"] == offen.id


# --- counter-proposal ---


@pytest.fixture
def vorschlag(monkeypatch):
    antrag = _antrag(status="offen", von_datum=date(2026, 12, 21), bis_datum=date(2026, 12, 23))
    monkeypatch.setattr(antraege_gegenvorschlag.AntragRepo, "get", AsyncMock(return_value=antrag))
    _vermittle(monkeypatch, antraege_gegenvorschlag)
    return antrag


@pytest.mark.asyncio
async def test_gegenvorschlag_blockt_belegten_zeitraum(eigene, vorschlag):
    eigene.return_value = [_antrag()]
    db = _Db()

    with pytest.raises(HTTPException) as fehler:
        await antraege_gegenvorschlag.antrag_gegenvorschlag(
            request=_anfrage(),
            antrag_id=vorschlag.id,
            data=AntragGegenvorschlagRequest(grund="Anderer Zeitraum", **ZEITRAUM),
            current_user=_administrator(),
            tenant_id=TENANT,
            db=db,
        )

    assert fehler.value.detail == f"Gegenvorschlag {MIT_GENEHMIGT} Anderen Zeitraum wählen."
    db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_gegenvorschlag_annahme_prueft_neuen_zeitraum(eigene, monkeypatch):
    antrag = _antrag(
        status="gegenvorschlag",
        von_datum=date(2026, 12, 21),
        bis_datum=date(2026, 12, 23),
        gegenvorschlag_von_datum=ZEITRAUM["von_datum"],
        gegenvorschlag_bis_datum=ZEITRAUM["bis_datum"],
    )
    monkeypatch.setattr(antraege_gegenvorschlag.AntragRepo, "get", AsyncMock(return_value=antrag))
    eigene.return_value = [_antrag()]

    with pytest.raises(HTTPException) as fehler:
        await antraege_gegenvorschlag.antrag_gegenvorschlag_annehmen(
            request=_anfrage(),
            antrag_id=antrag.id,
            data=None,
            current_user=SimpleNamespace(user_id=PERSON),
            tenant_id=TENANT,
            db=_Db(),
        )

    assert fehler.value.detail == f"Antrag {MIT_GENEHMIGT} {SPERRE}"
    assert eigene.await_args.args[3:5] == (ZEITRAUM["von_datum"], ZEITRAUM["bis_datum"])
    assert eigene.await_args.kwargs["ausgeschlossen_id"] == antrag.id


# --- approval context ---


@pytest.mark.parametrize(
    ("treffer", "blockt", "detail"),
    [
        (_antrag(status="genehmigt"), True, f"Antrag {MIT_GENEHMIGT} {SPERRE}"),
        (_antrag(status="offen"), False, f"Antrag überschneidet sich mit {BEZUG['offen']}: {NENNUNG}."),
    ],
    ids=["genehmigt", "offen"],
)
@pytest.mark.asyncio
async def test_kontext_nannt_eigene_ueberlappung(kontext, eigene, treffer, blockt, detail):
    eigene.return_value = [treffer]
    erg = await kontext(_antrag(status="offen"))
    assert (erg.genehmigung_geblockt, erg.warnungen) == (blockt, [detail])


@pytest.mark.asyncio
async def test_kontext_ohne_ueberlappung(kontext, eigene):
    erg = await kontext(_antrag(status="offen"))
    assert (erg.genehmigung_geblockt, erg.warnungen) == (False, [])


# --- quota check on approval ---


@pytest.mark.asyncio
async def test_genehmigung_prueft_urlaubskontingent(eigene, monkeypatch):
    """Issue #113: When approving a vacation request, the quota must be checked
    because open requests don't count as consumed days."""
    antrag = _antrag(status="offen", typ="urlaub")
    monkeypatch.setattr(antraege.AntragRepo, "get", AsyncMock(return_value=antrag))
    monkeypatch.setattr(antraege.AntragRepo, "set_status", AsyncMock(return_value=_antrag()))
    _vermittle(monkeypatch, antraege)

    # Ensure the overlap check passes
    eigene.return_value = []

    db = _Db()
    await _entscheiden(antrag, db)

    # Verify quota check was called
    antraege.pruefe_urlaubskontingent.assert_awaited_once()
    # Verify the calculation was done for this request
    berechnung_args = antraege.berechne_abwesenheit.await_args
    assert berechnung_args is not None
    assert berechnung_args.kwargs["mitarbeiter_id"] == PERSON


@pytest.mark.asyncio
async def test_genehmigung_gleitzeit_prueft_kein_kontingent(eigene, monkeypatch):
    """Non-vacation requests (e.g. gleitzeit) don't need quota check."""
    antrag = _antrag(status="offen", typ="gleitzeit")
    monkeypatch.setattr(antraege.AntragRepo, "get", AsyncMock(return_value=antrag))
    monkeypatch.setattr(antraege.AntragRepo, "set_status", AsyncMock(return_value=_antrag()))
    _vermittle(monkeypatch, antraege)

    eigene.return_value = []

    db = _Db()
    await _entscheiden(antrag, db)

    # Quota check should NOT be called for non-vacation types
    antraege.pruefe_urlaubskontingent.assert_not_awaited()


# --- lookup ---


def _sql(db):
    return str(
        db.statements[0].compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True})
    )


@pytest.mark.asyncio
async def test_abfrage_gilt_fuer_mandant_und_person_ohne_antrag_selbst():
    db = _Db()
    antrag_id = uuid.uuid4()

    await antrag_ueberlappung.eigene_abwesenheiten_im_zeitraum(
        db, TENANT, PERSON, ZEITRAUM["von_datum"], ZEITRAUM["bis_datum"], ausgeschlossen_id=antrag_id
    )

    sql = _sql(db)
    assert f"antrag.tenant_id = '{TENANT}'" in sql
    assert f"antrag.user_id = '{PERSON}'" in sql
    assert f"antrag.id != '{antrag_id}'" in sql
    assert "antrag.typ != 'gleitzeit'" in sql
    assert "antrag.status IN ('genehmigt', 'gegenvorschlag', 'offen')" in sql
    # Sick notes are displays nobody can correct or withdraw: they never lock a day.
    assert "angezeigt" not in sql
    assert "antrag.von_datum <= '2026-12-18'" in sql and "antrag.bis_datum >= '2026-12-14'" in sql


@pytest.mark.asyncio
async def test_abfrage_ohne_ausschluss_kennt_keine_id_bedingung():
    db = _Db()
    await antrag_ueberlappung.eigene_abwesenheiten_im_zeitraum(
        db, TENANT, PERSON, ZEITRAUM["von_datum"], ZEITRAUM["bis_datum"]
    )
    assert "antrag.id !=" not in _sql(db)
