"""
Fixtures fuer die Batch-Zuweisungs-Tests (Planer 2.0): Stub-Repo,
Stub-Session und Request-Helfer — alles ohne DB.
"""
from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

from app.models.planungstafel_schemas import ZuweisungRequest

TENANT = uuid4()
VON = date(2026, 12, 7)  # Montag
BIS = date(2026, 12, 9)


def ma(name="Anna", *, aktiv=True, kolonne_id=None):
    return SimpleNamespace(
        id=uuid4(), name=name, is_active=aktiv, kolonne_id=kolonne_id,
        qualifikation_id=None,
    )


def kolonne(mitglieder):
    return SimpleNamespace(
        id=uuid4(), name="Kolonne A", is_active=True,
    ), mitglieder


def bestand(mitarbeiter_id=None, *, datum=VON, slot="tag", auftrag_id=None,
            maschine_id=None, ressource_id=None, start=None, end=None):
    return SimpleNamespace(
        id=uuid4(), mitarbeiter_id=mitarbeiter_id, ressource_id=ressource_id,
        auftrag_id=auftrag_id, kolonne_id=None, maschine_id=maschine_id,
        datum=datum, slot=slot, start_zeit=start, end_zeit=end,
        status="geplant", is_storniert=False,
    )


AKTIV = SimpleNamespace(is_active=True)


def make_repo(*, mitarbeiter=(), mitglieder=None, einsaetze=(), abwesenheiten=(),
              kolonnen=(), auftrag=AKTIV, maschine=AKTIV):
    """mitglieder: {kolonne_id: [mitarbeiter]} fuer die Kolonne-Expansion.
    auftrag/maschine=None simuliert einen Satz, der im Mandanten fehlt."""
    mitglieder = mitglieder or {}

    async def _get_mitarbeiter(*, tenant_id, mitarbeiter_id):
        return next((m for m in mitarbeiter if m.id == mitarbeiter_id), None)

    async def _get_kolonne(*, tenant_id, kolonne_id):
        return next((k for k in kolonnen if k.id == kolonne_id), None)

    async def _abwesenheiten(*, tenant_id, von, bis, mitarbeiter_ids):
        return [
            a for a in abwesenheiten
            if a.user_id in mitarbeiter_ids and a.von_datum <= bis and a.bis_datum >= von
        ]

    return SimpleNamespace(
        get_mitarbeiter=AsyncMock(side_effect=_get_mitarbeiter),
        get_ressource=AsyncMock(return_value=None),
        get_kolonne=AsyncMock(side_effect=_get_kolonne),
        get_auftrag=AsyncMock(return_value=auftrag),
        get_maschine=AsyncMock(return_value=maschine),
        list_kolonne_mitglieder=AsyncMock(
            side_effect=lambda *, tenant_id, kolonne_id: mitglieder.get(kolonne_id, []),
        ),
        list_genehmigte_abwesenheiten=AsyncMock(side_effect=_abwesenheiten),
        list_einsaetze=AsyncMock(return_value=list(einsaetze)),
    )


def make_session():
    return SimpleNamespace(add=Mock(), flush=AsyncMock())


def anfrage(**kw):
    basis = {
        "von": VON, "bis": BIS, "slot": "tag", "auftrag_id": uuid4(),
        "ziele": [{"mitarbeiter_id": uuid4()}],
    }
    basis.update(kw)
    return ZuweisungRequest(**basis)
