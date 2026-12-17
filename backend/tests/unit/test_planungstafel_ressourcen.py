"""
Unit-Tests Planungstafel: Ressourcen als Haupt-Ressource eines Einsatzes
und als eigene Board-Zeilen (fahrzeug/maschine).
Pattern: fake Repo via SimpleNamespace + AsyncMock.
"""
from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

import app.services.planungstafel_service as ps_mod
from app.models.planungstafel_schemas import EinsatzRequest
from app.services.planungstafel_service import (
    BoardFilter, PlanungstafelFehler, PlanungstafelService,
)

TENANT = uuid4()
USER = uuid4()
VON = date(2026, 12, 7)
BIS = date(2026, 12, 11)


# === Helpers ================================================================


def ressource(typ="fahrzeug", name="Transporter 1", *, kennzeichen=None,
              kategorie=None, ist_aktiv=True, kolonne_id=None):
    return SimpleNamespace(
        id=uuid4(), typ=typ, name=name, anzeigename=name,
        kennzeichen=kennzeichen, kategorie=kategorie,
        kolonne_id=kolonne_id, ist_aktiv=ist_aktiv,
    )


def ma(name="Anna Schmitt"):
    return SimpleNamespace(
        id=uuid4(), name=name, abteilung="Montage", kolonne_id=None,
        qualifikation_id=None, is_active=True,
    )


def einsatz_ma(mitarbeiter_id, *, datum=VON, slot="tag", status="geplant"):
    return SimpleNamespace(
        id=uuid4(), mitarbeiter_id=mitarbeiter_id, ressource_id=None,
        datum=datum, slot=slot, start_zeit=None, end_zeit=None,
        status=status, notiz=None, auftrag_id=None, kolonne_id=None,
        maschine_id=None, is_storniert=False,
    )


def einsatz_res(ressource_id, *, datum=VON, slot="tag", status="geplant"):
    return SimpleNamespace(
        id=uuid4(), mitarbeiter_id=None, ressource_id=ressource_id,
        datum=datum, slot=slot, start_zeit=None, end_zeit=None,
        status=status, notiz=None, auftrag_id=None, kolonne_id=None,
        maschine_id=None, is_storniert=False,
    )


def make_repo(monkeypatch, *, mitarbeiter=(), einsaetze=(), antraege=(),
              auftraege=(), maschinen=(), kolonnen=(), qualifikationen=(),
              ressourcen=(), get_ressource=None, get_mitarbeiter=None,
              get_einsatz=None, update_einsatz=None):
    repo = SimpleNamespace(
        list_mitarbeiter=AsyncMock(return_value=list(mitarbeiter)),
        list_einsaetze=AsyncMock(return_value=list(einsaetze)),
        list_abwesenheiten=AsyncMock(return_value=list(antraege)),
        list_auftraege=AsyncMock(return_value=list(auftraege)),
        list_maschinen=AsyncMock(return_value=list(maschinen)),
        list_kolonnen=AsyncMock(return_value=list(kolonnen)),
        list_qualifikationen=AsyncMock(return_value=list(qualifikationen)),
        list_planbare_ressourcen=AsyncMock(return_value=list(ressourcen)),
        get_ressource=AsyncMock(return_value=get_ressource),
        get_mitarbeiter=AsyncMock(return_value=get_mitarbeiter),
        get_einsatz=AsyncMock(return_value=get_einsatz),
        has_approved_absence=AsyncMock(return_value=None),
        update_einsatz=update_einsatz or AsyncMock(return_value=None),
    )
    monkeypatch.setattr(ps_mod, "PlanungstafelRepo", lambda session: repo)
    return repo


def make_session():
    session = MagicMock()
    session.flush = AsyncMock()
    session.refresh = AsyncMock()
    session.commit = AsyncMock()
    session.rollback = AsyncMock()
    return session


# === create_einsatz mit ressource_id ========================================


@pytest.mark.asyncio
async def test_create_einsatz_mit_ressource_id(monkeypatch):
    r = ressource(kennzeichen="B-AB 123", kategorie="Transporter")
    make_repo(monkeypatch, get_ressource=r)
    session = make_session()
    service = PlanungstafelService(session)

    einsatz = await service.create_einsatz(
        tenant_id=TENANT, user_id=USER,
        data=EinsatzRequest(ressource_id=r.id, datum=VON, slot="tag"),
    )
    added = session.add.call_args.args[0]
    assert added.ressource_id == r.id
    assert added.mitarbeiter_id is None
    assert added.maschine_id is None
    assert einsatz is added


@pytest.mark.asyncio
async def test_create_einsatz_ressource_404_unbekannt_oder_falscher_mandant(monkeypatch):
    make_repo(monkeypatch, get_ressource=None)  # falscher Mandant / unbekannt
    service = PlanungstafelService(make_session())
    with pytest.raises(PlanungstafelFehler) as exc:
        await service.create_einsatz(
            tenant_id=TENANT, user_id=USER,
            data=EinsatzRequest(ressource_id=uuid4(), datum=VON),
        )
    assert exc.value.status_code == 404
    assert exc.value.text == "Ressource existiert nicht oder ist nicht planbar"


@pytest.mark.asyncio
async def test_create_einsatz_ressource_falscher_typ_404(monkeypatch):
    make_repo(monkeypatch, get_ressource=ressource(typ="extern"))
    service = PlanungstafelService(make_session())
    with pytest.raises(PlanungstafelFehler) as exc:
        await service.create_einsatz(
            tenant_id=TENANT, user_id=USER,
            data=EinsatzRequest(ressource_id=uuid4(), datum=VON),
        )
    assert exc.value.status_code == 404


@pytest.mark.asyncio
async def test_create_einsatz_ressource_deaktiviert_422(monkeypatch):
    make_repo(monkeypatch, get_ressource=ressource(ist_aktiv=False))
    service = PlanungstafelService(make_session())
    with pytest.raises(PlanungstafelFehler) as exc:
        await service.create_einsatz(
            tenant_id=TENANT, user_id=USER,
            data=EinsatzRequest(ressource_id=uuid4(), datum=VON),
        )
    assert exc.value.status_code == 422
    assert exc.value.text == "Ressource ist deaktiviert"


@pytest.mark.asyncio
@pytest.mark.parametrize("mitarbeiter_id,ressource_id,erwarte", [
    (uuid4(), uuid4(), "genau eine Haupt-Ressource angeben: mitarbeiter_id oder ressource_id"),
    (None, None, "mitarbeiter_id oder ressource_id erforderlich"),
])
async def test_create_einsatz_beide_oder_keine_422(
    monkeypatch, mitarbeiter_id, ressource_id, erwarte,
):
    make_repo(monkeypatch)
    service = PlanungstafelService(make_session())
    with pytest.raises(PlanungstafelFehler) as exc:
        await service.create_einsatz(
            tenant_id=TENANT, user_id=USER,
            data=EinsatzRequest(
                mitarbeiter_id=mitarbeiter_id, ressource_id=ressource_id, datum=VON,
            ),
        )
    assert exc.value.status_code == 422
    assert exc.value.text == erwarte


# === update_einsatz: Wechsel der Haupt-Ressource ============================


@pytest.mark.asyncio
async def test_update_einsatz_wechselt_mitarbeiter_auf_ressource(monkeypatch):
    r = ressource()
    bestand = einsatz_ma(ma().id)
    mock_update = AsyncMock(return_value=bestand)
    make_repo(monkeypatch, get_einsatz=bestand, get_ressource=r,
              update_einsatz=mock_update)
    service = PlanungstafelService(make_session())

    await service.update_einsatz(
        tenant_id=TENANT, einsatz_id=bestand.id,
        data=EinsatzRequest(ressource_id=r.id, datum=VON),
    )
    felder = mock_update.call_args.kwargs["fields"]
    assert felder["ressource_id"] == r.id
    assert felder["mitarbeiter_id"] is None


@pytest.mark.asyncio
async def test_update_einsatz_wechselt_ressource_auf_mitarbeiter(monkeypatch):
    m = ma()
    bestand = einsatz_res(ressource().id)
    mock_update = AsyncMock(return_value=bestand)
    make_repo(monkeypatch, get_einsatz=bestand, get_mitarbeiter=m,
              update_einsatz=mock_update)
    service = PlanungstafelService(make_session())

    await service.update_einsatz(
        tenant_id=TENANT, einsatz_id=bestand.id,
        data=EinsatzRequest(mitarbeiter_id=m.id, datum=VON),
    )
    felder = mock_update.call_args.kwargs["fields"]
    assert felder["mitarbeiter_id"] == m.id
    assert felder["ressource_id"] is None


@pytest.mark.asyncio
async def test_update_einsatz_ohne_ids_laesst_haupt_ressource_unberuehrt(monkeypatch):
    bestand = einsatz_res(ressource().id)
    mock_update = AsyncMock(return_value=bestand)
    make_repo(monkeypatch, get_einsatz=bestand, update_einsatz=mock_update)
    service = PlanungstafelService(make_session())

    await service.update_einsatz(
        tenant_id=TENANT, einsatz_id=bestand.id,
        data=EinsatzRequest(datum=VON, notiz="nur Notiz"),
    )
    felder = mock_update.call_args.kwargs["fields"]
    assert "mitarbeiter_id" not in felder
    assert "ressource_id" not in felder


@pytest.mark.asyncio
async def test_update_einsatz_beide_ids_422(monkeypatch):
    bestand = einsatz_ma(ma().id)
    make_repo(monkeypatch, get_einsatz=bestand)
    service = PlanungstafelService(make_session())
    with pytest.raises(PlanungstafelFehler) as exc:
        await service.update_einsatz(
            tenant_id=TENANT, einsatz_id=bestand.id,
            data=EinsatzRequest(
                mitarbeiter_id=uuid4(), ressource_id=uuid4(), datum=VON,
            ),
        )
    assert exc.value.status_code == 422


# === Board: ressourcen_zeilen ===============================================


@pytest.mark.asyncio
async def test_board_ressourcen_zeilen_aktiv_und_beauftragt(monkeypatch):
    aktiv = ressource("fahrzeug", "Transporter 1", kennzeichen="B-AB 123", kategorie="Transporter")
    inaktiv_mit_einsatz = ressource("maschine", "Bagger 2", ist_aktiv=False)
    inaktiv_ohne = ressource("fahrzeug", "Oldtimer", ist_aktiv=False)
    make_repo(
        monkeypatch,
        mitarbeiter=[ma()],
        einsaetze=[einsatz_res(inaktiv_mit_einsatz.id)],
        ressourcen=[aktiv, inaktiv_mit_einsatz, inaktiv_ohne],
    )
    resp = await PlanungstafelService(make_session()).board(
        tenant_id=TENANT, von=VON, bis=BIS, filter=BoardFilter(),
    )

    assert [z.name for z in resp.ressourcen_zeilen] == ["Transporter 1", "Bagger 2"]
    z = resp.ressourcen_zeilen[0]
    assert z.zeile_id == aktiv.id
    assert z.ressource_typ == "fahrzeug"
    assert z.kennzeichen == "B-AB 123"
    assert z.kategorie == "Transporter"
    assert z.mitarbeiter_id is None
    assert z.abwesenheiten == []
    assert z.abteilung is None and z.qualifikation_id is None


@pytest.mark.asyncio
async def test_board_ressourcen_zeile_liefert_einsaetze_mit_ressource_name(monkeypatch):
    r = ressource()
    make_repo(monkeypatch, mitarbeiter=[ma()], einsaetze=[einsatz_res(r.id)],
              ressourcen=[r])
    resp = await PlanungstafelService(make_session()).board(
        tenant_id=TENANT, von=VON, bis=BIS, filter=BoardFilter(),
    )
    ez = resp.ressourcen_zeilen[0].einsaetze[0]
    assert ez.ressource_id == r.id
    assert ez.ressource_name == "Transporter 1"
    assert ez.mitarbeiter_id is None


@pytest.mark.asyncio
async def test_board_doppelbelegung_auf_ressourcen_zeile(monkeypatch):
    r = ressource()
    make_repo(monkeypatch, mitarbeiter=[ma()],
              einsaetze=[einsatz_res(r.id), einsatz_res(r.id)], ressourcen=[r])
    resp = await PlanungstafelService(make_session()).board(
        tenant_id=TENANT, von=VON, bis=BIS, filter=BoardFilter(),
    )
    konflikte = resp.ressourcen_zeilen[0].konflikte
    assert {k.typ for k in konflikte} == {"doppelbelegung"}
    assert all(k.mitarbeiter_id is None for k in konflikte)


@pytest.mark.asyncio
async def test_board_kein_falscher_konflikt_zwei_ressourcen_gleicher_slot(monkeypatch):
    r1 = ressource("fahrzeug", "Transporter 1")
    r2 = ressource("maschine", "Bagger 2")
    make_repo(monkeypatch, mitarbeiter=[ma()],
              einsaetze=[einsatz_res(r1.id), einsatz_res(r2.id)],
              ressourcen=[r1, r2])
    resp = await PlanungstafelService(make_session()).board(
        tenant_id=TENANT, von=VON, bis=BIS, filter=BoardFilter(),
    )
    assert all(z.konflikte == [] for z in resp.ressourcen_zeilen)


@pytest.mark.asyncio
async def test_board_mitarbeiter_zeilen_unveraendert_trotz_ressourcen(monkeypatch):
    a = ma()
    r = ressource()
    e1 = einsatz_ma(a.id)
    e2 = einsatz_ma(a.id)  # Doppelbelegung beim Mitarbeiter
    make_repo(monkeypatch, mitarbeiter=[a],
              einsaetze=[e1, e2, einsatz_res(r.id), einsatz_res(r.id)],
              ressourcen=[r])
    resp = await PlanungstafelService(make_session()).board(
        tenant_id=TENANT, von=VON, bis=BIS, filter=BoardFilter(),
    )

    assert len(resp.zeilen) == 1
    zeile = resp.zeilen[0]
    assert zeile.zeile_id == a.id == zeile.mitarbeiter_id
    assert zeile.ressource_typ == "mitarbeiter"
    assert len(zeile.einsaetze) == 2  # nur die Mitarbeiter-Einsaetze
    assert {k.typ for k in zeile.konflikte} == {"doppelbelegung"}
    assert all(k.mitarbeiter_id == a.id for k in zeile.konflikte)
