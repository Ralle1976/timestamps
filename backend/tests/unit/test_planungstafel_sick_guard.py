"""Unit-Tests Sick-Guard der Planungstafel (§ 5 EFZG): create_einsatz und
update_einsatz legen keinen Einsatz auf einen Tag mit genehmigter oder
angezeigter Abwesenheit - Absagen bleibt immer moeglich."""
from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest

import app.services.planungstafel_service as ps_mod
from app.models.planungstafel_schemas import EinsatzRequest
from app.services.planungstafel_service import PlanungstafelFehler, PlanungstafelService

TENANT = uuid4()
VON = date(2026, 12, 7)
KRANK_ANGEZEIGT = SimpleNamespace(typ="krank", status="angezeigt")


def ma(name, *, aktiv=True):
    return SimpleNamespace(id=uuid4(), name=name, is_active=aktiv)


def einsatz(mitarbeiter_id, *, status="geplant"):
    return SimpleNamespace(
        id=uuid4(), mitarbeiter_id=mitarbeiter_id, datum=VON, status=status, is_storniert=False,
    )


def make_repo(monkeypatch, *, mitarbeiter, gespeichert, abwesenheit):
    repo = SimpleNamespace(
        get_einsatz=AsyncMock(return_value=gespeichert),
        get_mitarbeiter=AsyncMock(return_value=mitarbeiter),
        has_approved_absence=AsyncMock(return_value=abwesenheit),
        update_einsatz=AsyncMock(return_value=gespeichert),
    )
    monkeypatch.setattr(ps_mod, "PlanungstafelRepo", lambda session: repo)
    return repo


@pytest.mark.asyncio
async def test_wechsel_auf_abwesenden_mitarbeiter_blockiert(monkeypatch):
    """Die Mitarbeiter-ID im Payload zaehlt - nicht der bisherige Einsatz."""
    neu = ma("Ruth Sommer")
    repo = make_repo(
        monkeypatch, mitarbeiter=neu, gespeichert=einsatz(uuid4()), abwesenheit=KRANK_ANGEZEIGT,
    )

    with pytest.raises(PlanungstafelFehler) as exc:
        await PlanungstafelService(AsyncMock()).update_einsatz(
            tenant_id=TENANT, einsatz_id=uuid4(),
            data=EinsatzRequest(mitarbeiter_id=neu.id, datum=VON),
        )
    assert exc.value.status_code == 422
    assert "Ruth Sommer" in exc.value.text and "angezeigte Abwesenheit" in exc.value.text
    repo.has_approved_absence.assert_awaited_once_with(
        tenant_id=TENANT, mitarbeiter_id=neu.id, datum=VON,
    )
    repo.update_einsatz.assert_not_awaited()


@pytest.mark.asyncio
async def test_verschieben_ohne_status_laesst_abgesagten_einsatz_abgesagt(monkeypatch):
    """Ein PUT ohne status darf den gespeicherten Zustand nicht anfassen:
    vorher stand danach immer 'geplant' - und der Guard lehnte mit 422 ab."""
    a = ma("Sam Winter")
    gespeichert = einsatz(a.id, status="abgesagt")
    repo = make_repo(
        monkeypatch, mitarbeiter=a, gespeichert=gespeichert, abwesenheit=KRANK_ANGEZEIGT,
    )

    await PlanungstafelService(AsyncMock()).update_einsatz(
        tenant_id=TENANT, einsatz_id=gespeichert.id, data=EinsatzRequest(datum=VON),
    )
    repo.has_approved_absence.assert_not_awaited()
    assert "status" not in repo.update_einsatz.await_args.kwargs["fields"]


@pytest.mark.asyncio
async def test_abgesagter_einsatz_darf_an_abwesenheitstag_angelegt_werden(monkeypatch):
    a = ma("Tina Falk")
    repo = make_repo(monkeypatch, mitarbeiter=a, gespeichert=None, abwesenheit=KRANK_ANGEZEIGT)
    session = SimpleNamespace(add=Mock(), flush=AsyncMock(), refresh=AsyncMock())

    await PlanungstafelService(session).create_einsatz(
        tenant_id=TENANT, user_id=uuid4(),
        data=EinsatzRequest(mitarbeiter_id=a.id, datum=VON, status="abgesagt"),
    )
    repo.has_approved_absence.assert_not_awaited()
    session.add.assert_called_once()


@pytest.mark.asyncio
async def test_umplanen_auf_deaktivierten_mitarbeiter_422(monkeypatch):
    """Wie beim Anlegen: ein neuer Haupt-Mitarbeiter muss aktiv sein."""
    inaktiv = ma("Uwe Kern", aktiv=False)
    repo = make_repo(
        monkeypatch, mitarbeiter=inaktiv, gespeichert=einsatz(uuid4()), abwesenheit=None,
    )

    with pytest.raises(PlanungstafelFehler) as exc:
        await PlanungstafelService(AsyncMock()).update_einsatz(
            tenant_id=TENANT, einsatz_id=uuid4(),
            data=EinsatzRequest(mitarbeiter_id=inaktiv.id, datum=VON),
        )
    assert exc.value.text == "Mitarbeiter ist deaktiviert"
    repo.update_einsatz.assert_not_awaited()
