"""
Batch-Zuweisung (Planer 2.0), zweite Haelfte: Dedup bei mehrfach
getroffenen Zielen, Auftrag-/Maschine-Bezug im Mandanten, abgesagter
Bestand, Doppelbelegung ueber alle Zieltypen, Ruhezeit mit echten Zeiten.
"""
from datetime import time, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.services.planungstafel_zuweisung import zuweisung_anlegen
from app.services.planungstafel_service import PlanungstafelFehler
from tests.unit.planungstafel_zuweisung_fixtures import (
    BIS,
    TENANT,
    VON,
    anfrage,
    bestand,
    kolonne,
    ma,
    make_repo,
    make_session,
)

# === Dedup, Bezug, abgesagter Bestand =======================================


@pytest.mark.asyncio
async def test_kolonne_und_mitglied_ein_einsatz_je_tag():
    """Mitglied direkt UND ueber seine Kolonne: je Tag ein Einsatz, die Kolonne zaehlt."""
    mitglied = ma("Anna")
    direkt = ma("Ben")
    k, _ = kolonne([mitglied])
    repo = make_repo(
        mitarbeiter=[mitglied, direkt], kolonnen=[k], mitglieder={k.id: [mitglied]},
    )
    session = make_session()
    antwort = await zuweisung_anlegen(
        session, repo, tenant_id=TENANT,
        data=anfrage(ziele=[
            {"mitarbeiter_id": mitglied.id}, {"kolonne_id": k.id}, {"mitarbeiter_id": direkt.id},
        ]),
    )
    assert antwort.erstellt == 6  # (Anna + Ben) x 3 Tage statt 9
    anna = [
        call.args[0] for call in session.add.call_args_list
        if call.args[0].mitarbeiter_id == mitglied.id
    ]
    assert len(anna) == 3
    assert all(e.kolonne_id == k.id for e in anna)
    assert antwort.konflikte == []


@pytest.mark.asyncio
async def test_abwesenheit_ein_query_fuer_die_ganze_charge():
    mitarbeiter = [ma("A"), ma("B")]
    repo = make_repo(mitarbeiter=mitarbeiter)
    session = make_session()
    await zuweisung_anlegen(
        session, repo, tenant_id=TENANT,
        data=anfrage(ziele=[{"mitarbeiter_id": m.id} for m in mitarbeiter]),
    )
    repo.list_genehmigte_abwesenheiten.assert_awaited_once()
    assert repo.list_genehmigte_abwesenheiten.call_args.kwargs["tenant_id"] == TENANT
    assert repo.list_genehmigte_abwesenheiten.call_args.kwargs["von"] == VON


@pytest.mark.asyncio
async def test_auftrag_ausserhalb_des_mandanten_422_nichts_gespeichert():
    mitarbeiter = ma()
    repo = make_repo(mitarbeiter=[mitarbeiter], auftrag=None)
    session = make_session()
    with pytest.raises(PlanungstafelFehler) as exc:
        await zuweisung_anlegen(
            session, repo, tenant_id=TENANT,
            data=anfrage(ziele=[{"mitarbeiter_id": mitarbeiter.id}]),
        )
    assert exc.value.status_code == 422
    assert repo.get_auftrag.await_args.kwargs["tenant_id"] == TENANT
    session.add.assert_not_called()


@pytest.mark.asyncio
async def test_maschine_ausserhalb_des_mandanten_422_nichts_gespeichert():
    mitarbeiter = ma()
    repo = make_repo(mitarbeiter=[mitarbeiter], maschine=None)
    session = make_session()
    with pytest.raises(PlanungstafelFehler) as exc:
        await zuweisung_anlegen(
            session, repo, tenant_id=TENANT,
            data=anfrage(maschine_id=uuid4(), ziele=[{"mitarbeiter_id": mitarbeiter.id}]),
        )
    assert exc.value.status_code == 422
    assert repo.get_maschine.await_args.kwargs["tenant_id"] == TENANT
    session.add.assert_not_called()


@pytest.mark.asyncio
async def test_abgesagter_bestand_belegt_nichts():
    mitarbeiter = ma()
    maschine_id = uuid4()
    alt = bestand(mitarbeiter.id, datum=VON, slot="tag", maschine_id=maschine_id)
    alt.status = "abgesagt"
    repo = make_repo(mitarbeiter=[mitarbeiter], einsaetze=[alt])
    session = make_session()
    antwort = await zuweisung_anlegen(
        session, repo, tenant_id=TENANT,
        data=anfrage(maschine_id=maschine_id, ziele=[{"mitarbeiter_id": mitarbeiter.id}]),
    )
    assert antwort.konflikte == []
    assert antwort.erstellt == 3


@pytest.mark.asyncio
async def test_fahrzeug_doppelbelegung_wird_berichtet():
    """Fahrzeug-Zeilen kennen nur Doppelbelegung — die meldet die Charge auch."""
    fahrzeug = SimpleNamespace(
        id=uuid4(), typ="fahrzeug", ist_aktiv=True, name="Sprinter", anzeigename="Sprinter",
    )
    repo = make_repo(einsaetze=[bestand(ressource_id=fahrzeug.id, datum=VON, slot="tag")])
    repo.get_ressource = AsyncMock(return_value=fahrzeug)
    session = make_session()
    antwort = await zuweisung_anlegen(
        session, repo, tenant_id=TENANT, data=anfrage(ziele=[{"ressource_id": fahrzeug.id}]),
    )
    konflikte = [k for k in antwort.konflikte if k.typ == "doppelbelegung"]
    assert [k.datum for k in konflikte] == [VON]
    assert konflikte[0].hart is True
    assert antwort.erstellt == 3


@pytest.mark.asyncio
async def test_maschine_in_der_charge_doppelt_belegt_berichtet():
    """Zwei Mitarbeiter, eine Maschine, gleicher Slot: der zweite Treffer
    kollidiert — genau die Doppelbelegung, die danach im Board steht."""
    a, b = ma("A"), ma("B")
    repo = make_repo(mitarbeiter=[a, b])
    session = make_session()
    antwort = await zuweisung_anlegen(
        session, repo, tenant_id=TENANT,
        data=anfrage(
            maschine_id=uuid4(),
            ziele=[{"mitarbeiter_id": a.id}, {"mitarbeiter_id": b.id}],
        ),
    )
    kollisionen = [k for k in antwort.konflikte if k.typ == "maschinenkonflikt"]
    assert [k.datum for k in kollisionen] == [VON, VON + timedelta(days=1), BIS]
    assert all(k.hart for k in kollisionen)
    assert antwort.erstellt == 6


@pytest.mark.asyncio
async def test_ruhezeit_mit_echten_zeiten_zaehlt_vom_vortag():
    """Fruehschicht 06-14 am Vortag und Tagschicht heute: 18 h Ruhe — kein Verstoß.
    Spaetschicht 14-22 und Tagschicht 08:00: 10 h — Verstoß."""
    mitarbeiter = ma()
    frueh = bestand(
        mitarbeiter.id, datum=VON - timedelta(days=1), slot="frueh",
        start=time(6, 0), end=time(14, 0),
    )
    session = make_session()
    antwort = await zuweisung_anlegen(
        session, make_repo(mitarbeiter=[mitarbeiter], einsaetze=[frueh]), tenant_id=TENANT,
        data=anfrage(slot="tag", ziele=[{"mitarbeiter_id": mitarbeiter.id}]),
    )
    assert [k.typ for k in antwort.konflikte if k.typ == "ruhezeit"] == []

    spaet = bestand(
        mitarbeiter.id, datum=VON - timedelta(days=1), slot="spaet",
        start=time(14, 0), end=time(22, 0),
    )
    antwort = await zuweisung_anlegen(
        session, make_repo(mitarbeiter=[mitarbeiter], einsaetze=[spaet]), tenant_id=TENANT,
        data=anfrage(slot="tag", ziele=[{"mitarbeiter_id": mitarbeiter.id}]),
    )
    ruhezeit = [k for k in antwort.konflikte if k.typ == "ruhezeit"]
    assert [k.datum for k in ruhezeit] == [VON]
