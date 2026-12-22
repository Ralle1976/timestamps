"""Requests need an employment: no leave for inactive or exited employees
and none for days outside the employment window (GitHub #116).

Creation, approval, the counter-proposal and its acceptance refuse such a
request with 409 and name the reason. The approval context publishes the
same sentence, so the panel locks the button before anyone tries. Sick
notes are displays (§ 5 EFZG): they stay possible and are never blocked. A
rejection is never blocked, so the open request of an exited employee can
still be closed. No Postgres here: the employee lookup is replaced, one
test compiles its statement instead.
"""
from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from sqlalchemy.dialects import postgresql

from app.models.schemas import AntragCreateRequest
from app.routers import antraege, antraege_gegenvorschlag
from app.services import antrag_beschaeftigungsfenster, antrag_kontext_service, antrag_ueberlappung
from app.services.antrag_service import AntragGegenvorschlagRequest
from tests.unit.test_antrag_ueberlappung import (
    BERECHNUNG,
    PERSON,
    TENANT,
    _Db,
    _administrator,
    _anfrage,
    _anlegen,
    _antrag,
    _entscheiden,
    _vermittle,
)

# Far future: the period never drifts into the past, whatever day the suite runs.
FERN = dict(von_datum=date(2099, 3, 2), bis_datum=date(2099, 3, 6))
NENNUNG = "02.03.2099 – 06.03.2099"
AKTIV = SimpleNamespace(is_active=True, eintrittsdatum=None, austrittsdatum=None)
INAKTIV = SimpleNamespace(is_active=False, eintrittsdatum=None, austrittsdatum=None)
# The account outlives the employment: the person can still log in and file (repro a of #116).
GESCHIEDEN = SimpleNamespace(is_active=True, eintrittsdatum=None, austrittsdatum=date(2000, 6, 30))
AUSTRITT_IM_ZEITRAUM = SimpleNamespace(is_active=True, eintrittsdatum=None, austrittsdatum=date(2099, 3, 4))
EINTRITT_NACH_ZEITRAUM = SimpleNamespace(is_active=True, eintrittsdatum=date(2099, 3, 9), austrittsdatum=None)

DEAKTIVIERT = "Mitarbeiterkonto ist deaktiviert (inaktiv)."
AUSGESCHIEDEN = "Mitarbeiter zum 30.06.2000 ausgeschieden."
NACH_AUSTRITT = f"Antragszeitraum ({NENNUNG}) reicht über das Austrittsdatum (04.03.2099) hinaus."
VOR_EINTRITT = f"Antragszeitraum ({NENNUNG}) liegt vor dem Eintrittsdatum (09.03.2099)."
SPERRGRUENDE = [
    (INAKTIV, DEAKTIVIERT),
    (GESCHIEDEN, AUSGESCHIEDEN),
    (AUSTRITT_IM_ZEITRAUM, NACH_AUSTRITT),
    (EINTRITT_NACH_ZEITRAUM, VOR_EINTRITT),
    (None, DEAKTIVIERT),  # nobody behind the id in this tenant
]
SPERRFALL = pytest.mark.parametrize(("mitarbeiter", "grund"), SPERRGRUENDE, ids=[
    "inaktiv", "ausgeschieden", "nach-austritt", "vor-eintritt", "ohne-mitarbeiter",
])


@pytest.fixture
def eigene(monkeypatch):
    """Replaces the overlap lookup; guards and context resolve it through their module."""
    lookup = AsyncMock(return_value=[])
    monkeypatch.setattr(antrag_ueberlappung, "eigene_abwesenheiten_im_zeitraum", lookup)
    return lookup


@pytest.fixture
def anlage(monkeypatch, eigene):
    _vermittle(monkeypatch, antraege)
    return eigene


@pytest.fixture
def offen(monkeypatch):
    """An open request of PERSON for the far future, plus stubs for what a decision writes."""
    antrag = _antrag(status="offen", **FERN)
    monkeypatch.setattr(antraege.AntragRepo, "get", AsyncMock(return_value=antrag))
    monkeypatch.setattr(antraege.AntragRepo, "set_status", AsyncMock(return_value=_antrag(**FERN)))
    _vermittle(monkeypatch, antraege)
    return antrag


@pytest.fixture
def kontext(monkeypatch, eigene):
    monkeypatch.setattr(antrag_kontext_service, "berechne_abwesenheit", AsyncMock(return_value=BERECHNUNG))
    konto = antrag_kontext_service.urlaubskonto_service
    monkeypatch.setattr(konto, "konto_holen", AsyncMock(return_value=None))
    monkeypatch.setattr(konto, "kollisionen_pruefen", AsyncMock(return_value=[]))

    async def _ermitteln(mitarbeiter, antrag):
        return await antrag_kontext_service.ermittle_antrag_pruef_kontext(
            _Db(mitarbeiter=mitarbeiter), TENANT, antrag
        )

    return _ermitteln


def _vorschlag(monkeypatch, status="offen"):
    """A request of PERSON in the counter-proposal workflow; the proposal covers FERN."""
    antrag = _antrag(
        status=status,
        gegenvorschlag_von_datum=FERN["von_datum"],
        gegenvorschlag_bis_datum=FERN["bis_datum"],
        **FERN,
    )
    monkeypatch.setattr(antraege_gegenvorschlag.AntragRepo, "get", AsyncMock(return_value=antrag))
    _vermittle(monkeypatch, antraege_gegenvorschlag)
    return antrag


# --- rule ---


@SPERRFALL
def test_grund_ausserhalb_der_beschaeftigung(mitarbeiter, grund):
    assert antrag_beschaeftigungsfenster.beschaeftigungs_sperre("urlaub", mitarbeiter, **FERN) == grund


@pytest.mark.parametrize(
    "mitarbeiter",
    [
        SimpleNamespace(is_active=True, eintrittsdatum=None, austrittsdatum=date(2099, 3, 6)),
        SimpleNamespace(is_active=True, eintrittsdatum=date(2099, 3, 2), austrittsdatum=None),
    ],
    ids=["bis-austritt", "ab-eintritt"],
)
def test_randtage_gehoeren_zur_beschaeftigung(mitarbeiter):
    assert antrag_beschaeftigungsfenster.beschaeftigungs_sperre("urlaub", mitarbeiter, **FERN) is None


def test_am_austrittstag_ist_die_beschaeftigung_vorbei():
    """The exit day counts as exited, as the status in the approval context does."""
    mitarbeiter = SimpleNamespace(is_active=True, eintrittsdatum=None, austrittsdatum=date(2099, 3, 2))

    grund = antrag_beschaeftigungsfenster.beschaeftigungs_sperre(
        "urlaub", mitarbeiter, **FERN, heute=date(2099, 3, 2)
    )

    assert grund == "Mitarbeiter zum 02.03.2099 ausgeschieden."


def test_ausgeschieden_auch_fuer_einen_zeitraum_innerhalb_der_beschaeftigung():
    """The employment ended: nothing is approved any more, account movements stay possible."""
    mitarbeiter = SimpleNamespace(is_active=True, eintrittsdatum=None, austrittsdatum=date(2099, 3, 31))

    grund = antrag_beschaeftigungsfenster.beschaeftigungs_sperre(
        "urlaub", mitarbeiter, **FERN, heute=date(2099, 4, 1)
    )

    assert grund == "Mitarbeiter zum 31.03.2099 ausgeschieden."


@pytest.mark.parametrize("typ", ["krank", "krank_ohne_lfz"])
def test_anzeige_ist_nie_gesperrt(typ):
    assert antrag_beschaeftigungsfenster.beschaeftigungs_sperre(typ, GESCHIEDEN, **FERN) is None


# --- guard ---


@pytest.mark.asyncio
async def test_wache_laedt_die_person_im_mandanten():
    db = _Db(mitarbeiter=INAKTIV)

    with pytest.raises(HTTPException) as fehler:
        await antrag_beschaeftigungsfenster.assert_antrag_im_beschaeftigungsfenster(
            db, TENANT, PERSON, "urlaub", **FERN
        )

    assert (fehler.value.status_code, fehler.value.detail) == (409, DEAKTIVIERT)
    sql = str(db.statements[0].compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}))
    assert f"mitarbeiter.tenant_id = '{TENANT}'" in sql
    assert f"mitarbeiter.id = '{PERSON}'" in sql


@pytest.mark.asyncio
async def test_wache_sucht_fuer_eine_anzeige_nicht():
    db = _Db()
    await antrag_beschaeftigungsfenster.assert_antrag_im_beschaeftigungsfenster(
        db, TENANT, PERSON, "krank", **FERN
    )
    assert db.statements == []


# --- creation ---


@pytest.mark.asyncio
@SPERRFALL
async def test_anlage_ausserhalb_der_beschaeftigung_abgelehnt(anlage, mitarbeiter, grund):
    db = _Db(mitarbeiter=mitarbeiter)

    with pytest.raises(HTTPException) as fehler:
        await _anlegen(AntragCreateRequest(typ="urlaub", **FERN), db)

    assert (fehler.value.status_code, fehler.value.detail) == (409, grund)
    anlage.assert_not_awaited()
    antraege.berechne_abwesenheit.assert_not_awaited()
    assert (db.added, db.commit.await_count) == ([], 0)


@pytest.mark.asyncio
@SPERRFALL
async def test_anlage_fuer_andere_person_zaehlt_deren_beschaeftigung(anlage, mitarbeiter, grund):
    """Repro b of #116: the admin is employed, the employee is not."""
    db = _Db(mitarbeiter=mitarbeiter)

    with pytest.raises(HTTPException) as fehler:
        await _anlegen(AntragCreateRequest(typ="urlaub", mitarbeiter_id=PERSON, **FERN), db)

    assert (fehler.value.status_code, fehler.value.detail) == (409, grund)


@pytest.mark.asyncio
async def test_eigene_anlage_nach_austritt_abgelehnt(anlage):
    """Repro a of #116: the account is still active, so the person gets as far as filing."""
    db = _Db(mitarbeiter=GESCHIEDEN)
    angestellter = SimpleNamespace(user_id=PERSON, mitarbeiter=SimpleNamespace(is_active=True, rolle="mitarbeiter"))

    with pytest.raises(HTTPException) as fehler:
        await antraege.create_antrag(
            request=_anfrage(),
            data=AntragCreateRequest(typ="urlaub", **FERN),
            region=None,
            current_user=angestellter,
            tenant_id=TENANT,
            db=db,
        )

    assert (fehler.value.status_code, fehler.value.detail) == (409, AUSGESCHIEDEN)
    sql = str(db.statements[0].compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}))
    assert f"mitarbeiter.id = '{PERSON}'" in sql


@pytest.mark.asyncio
@pytest.mark.parametrize("typ", ["urlaub", "sonderurlaub", "gleitzeit"])
async def test_anlage_innerhalb_der_beschaeftigung_moeglich(anlage, typ):
    """Entry before and exit after the period: every type that needs an approval passes."""
    db = _Db(mitarbeiter=SimpleNamespace(is_active=True, eintrittsdatum=date(2099, 1, 1), austrittsdatum=date(2099, 3, 31)))

    antwort = await _anlegen(AntragCreateRequest(typ=typ, **FERN), db)

    assert antwort.status == "offen"
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize("typ", ["krank", "krank_ohne_lfz"])
async def test_anzeige_bleibt_moeglich(anlage, typ):
    db = _Db(mitarbeiter=GESCHIEDEN)

    antwort = await _anlegen(AntragCreateRequest(typ=typ, **FERN), db)

    assert antwort.status == "angezeigt"
    db.commit.assert_awaited_once()


# --- approval ---


@pytest.mark.asyncio
@SPERRFALL
async def test_genehmigung_ausserhalb_der_beschaeftigung_abgelehnt(eigene, offen, mitarbeiter, grund):
    db = _Db(mitarbeiter=mitarbeiter)

    with pytest.raises(HTTPException) as fehler:
        await _entscheiden(offen, db)

    assert (fehler.value.status_code, fehler.value.detail) == (409, grund)
    eigene.assert_not_awaited()
    antraege.AntragRepo.set_status.assert_not_awaited()
    db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_ablehnung_bleibt_moeglich(eigene, offen):
    """Repro c of #116: what is left is rejecting it — with the exit named in the panel."""
    await _entscheiden(offen, _Db(mitarbeiter=GESCHIEDEN), ziel="abgelehnt", ablehnungsgrund="Beschäftigung beendet")
    antraege.AntragRepo.set_status.assert_awaited_once()


@pytest.mark.asyncio
async def test_genehmigung_innerhalb_der_beschaeftigung_moeglich(eigene, offen):
    db = _Db(mitarbeiter=SimpleNamespace(is_active=True, eintrittsdatum=date(2099, 1, 1), austrittsdatum=date(2099, 3, 31)))
    await _entscheiden(offen, db)
    antraege.AntragRepo.set_status.assert_awaited_once()


# --- counter-proposal ---


@pytest.mark.asyncio
@SPERRFALL
async def test_gegenvorschlag_braucht_ebenfalls_die_beschaeftigung(eigene, monkeypatch, mitarbeiter, grund):
    """#217 names the counter-proposal as the way out of booked days — it needs an employment too."""
    antrag = _vorschlag(monkeypatch)
    db = _Db(mitarbeiter=mitarbeiter)

    with pytest.raises(HTTPException) as fehler:
        await antraege_gegenvorschlag.antrag_gegenvorschlag(
            request=_anfrage(),
            antrag_id=antrag.id,
            data=AntragGegenvorschlagRequest(grund="Anderer Zeitraum", **FERN),
            current_user=_administrator(),
            tenant_id=TENANT,
            db=db,
        )

    assert (fehler.value.status_code, fehler.value.detail) == (409, grund)
    eigene.assert_not_awaited()
    db.commit.assert_not_awaited()


@pytest.mark.asyncio
@SPERRFALL
async def test_gegenvorschlag_annahme_prueft_die_beschaeftigung_nochmal(eigene, monkeypatch, mitarbeiter, grund):
    """Between proposal and acceptance the employee may have left."""
    antrag = _vorschlag(monkeypatch, status="gegenvorschlag")
    db = _Db(mitarbeiter=mitarbeiter)

    with pytest.raises(HTTPException) as fehler:
        await antraege_gegenvorschlag.antrag_gegenvorschlag_annehmen(
            request=_anfrage(),
            antrag_id=antrag.id,
            data=None,
            current_user=SimpleNamespace(user_id=PERSON),
            tenant_id=TENANT,
            db=db,
        )

    assert (fehler.value.status_code, fehler.value.detail) == (409, grund)
    eigene.assert_not_awaited()
    antraege_gegenvorschlag.berechne_abwesenheit.assert_not_awaited()


# --- approval context ---


@pytest.mark.asyncio
@SPERRFALL
async def test_kontext_nannt_denselben_grund_wie_die_weigerung(kontext, mitarbeiter, grund):
    erg = await kontext(mitarbeiter, _antrag(status="offen", **FERN))
    assert erg.beschaeftigungs_sperre_grund == grund


@pytest.mark.asyncio
async def test_kontext_ohne_sperre(kontext):
    erg = await kontext(AKTIV, _antrag(status="offen", **FERN))
    assert erg.beschaeftigungs_sperre_grund is None


@pytest.mark.asyncio
async def test_kontext_einer_anzeige_kennt_keine_sperre(kontext):
    erg = await kontext(GESCHIEDEN, _antrag(status="angezeigt", typ="krank", **FERN))
    assert erg.beschaeftigungs_sperre_grund is None
