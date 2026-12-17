"""
Unit-Tests fuer die Batch-Zuweisung (Planer 2.0): Validierung, Expansion,
Abwesenheit und Konflikte gegen den Bestand. Service mit Stubs (kein DB).
Validierung ist alles-oder-nichts: ein ungueltiges Ziel -> 422 und
session.add nie aufgerufen. Dedup/Bezug in test_planungstafel_zuweisung_batch.py,
Router in test_planungstafel_zuweisung_router.py.
"""
from datetime import time, timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.models.planungstafel_schemas import ZuweisungResponse
from app.services.planungstafel_zuweisung import MAX_EINSAETZE, zuweisung_anlegen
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

# === Validierung (422, nichts gespeichert) =================================


@pytest.mark.asyncio
async def test_ungueltiges_ziel_422_nichts_gespeichert():
    repo = make_repo(mitarbeiter=[])
    session = make_session()
    with pytest.raises(PlanungstafelFehler) as exc:
        await zuweisung_anlegen(session, repo, tenant_id=TENANT, data=anfrage())
    assert exc.value.status_code == 422
    assert repo.get_mitarbeiter.call_args.kwargs["tenant_id"] == TENANT
    session.add.assert_not_called()


@pytest.mark.asyncio
async def test_deaktivierter_mitarbeiter_422():
    inaktiv = ma("Ruhe", aktiv=False)
    repo = make_repo(mitarbeiter=[inaktiv])
    session = make_session()
    with pytest.raises(PlanungstafelFehler) as exc:
        await zuweisung_anlegen(
            session, repo, tenant_id=TENANT,
            data=anfrage(ziele=[{"mitarbeiter_id": inaktiv.id}]),
        )
    assert exc.value.status_code == 422
    session.add.assert_not_called()


def test_zwei_ids_in_einem_ziel_pydantic_error():
    with pytest.raises(ValidationError):
        anfrage(ziele=[{"mitarbeiter_id": uuid4(), "kolonne_id": uuid4()}])


def test_wochentage_nur_0_bis_6():
    with pytest.raises(ValidationError):
        anfrage(wochentage=[7])
    with pytest.raises(ValidationError):
        anfrage(wochentage=[-1])
    anfrage(wochentage=[0, 6])  # Montag bis Sonntag ist der ganze Rahmen


@pytest.mark.asyncio
async def test_zeitraum_regeln_422():
    session = make_session()
    repo = make_repo(mitarbeiter=[ma()])
    with pytest.raises(PlanungstafelFehler):
        await zuweisung_anlegen(
            session, repo, tenant_id=TENANT,
            data=anfrage(von=BIS, bis=VON),
        )
    with pytest.raises(PlanungstafelFehler) as exc:
        await zuweisung_anlegen(
            session, repo, tenant_id=TENANT,
            data=anfrage(von=VON, bis=VON + timedelta(days=63)),
        )
    assert exc.value.status_code == 422
    session.add.assert_not_called()


# === Expansion ==============================================================


@pytest.mark.asyncio
async def test_kolonne_ein_einsatz_je_mitglied_mit_kolonne_id():
    k, mitglieder = kolonne([ma("A"), ma("B"), ma("C")])
    repo = make_repo(kolonnen=[k], mitglieder={k.id: mitglieder})
    session = make_session()
    antwort = await zuweisung_anlegen(
        session, repo, tenant_id=TENANT,
        data=anfrage(ziele=[{"kolonne_id": k.id}]),
    )
    assert antwort.erstellt == 9  # 3 Mitglieder x 3 Tage
    assert repo.list_kolonne_mitglieder.call_args.kwargs["tenant_id"] == TENANT
    hinzugefuegt = [call.args[0] for call in session.add.call_args_list]
    assert all(e.kolonne_id == k.id for e in hinzugefuegt)
    assert {e.mitarbeiter_id for e in hinzugefuegt} == {m.id for m in mitglieder}
    assert all(e.tenant_id == TENANT for e in hinzugefuegt)


@pytest.mark.asyncio
async def test_notiz_an_jedem_einsatz_ohne_angabe_leer():
    mitarbeiter = ma()
    repo = make_repo(mitarbeiter=[mitarbeiter])
    session = make_session()
    ziel = [{"mitarbeiter_id": mitarbeiter.id}]
    await zuweisung_anlegen(session, repo, tenant_id=TENANT, data=anfrage(ziele=ziel, notiz="  Phase Rohbau "))
    await zuweisung_anlegen(session, repo, tenant_id=TENANT, data=anfrage(ziele=ziel))
    notizen = [call.args[0].notiz for call in session.add.call_args_list]
    assert notizen == ["Phase Rohbau"] * 3 + [None] * 3


@pytest.mark.asyncio
async def test_wochentage_filter_nur_mo_bis_fr():
    mitarbeiter = ma()
    # 2026-12-07 ist Montag, 2026-12-13 Sonntag
    repo = make_repo(mitarbeiter=[mitarbeiter])
    session = make_session()
    antwort = await zuweisung_anlegen(
        session, repo, tenant_id=TENANT,
        data=anfrage(
            von=VON, bis=VON + timedelta(days=6), wochentage=[0, 1, 2, 3, 4],
            ziele=[{"mitarbeiter_id": mitarbeiter.id}],
        ),
    )
    assert antwort.erstellt == 5
    daten = {call.args[0].datum.weekday() for call in session.add.call_args_list}
    assert daten == {0, 1, 2, 3, 4}


@pytest.mark.asyncio
async def test_wochentage_leer_bedeutet_alle_tage():
    mitarbeiter = ma()
    repo = make_repo(mitarbeiter=[mitarbeiter])
    session = make_session()
    antwort = await zuweisung_anlegen(
        session, repo, tenant_id=TENANT,
        data=anfrage(
            von=VON, bis=VON + timedelta(days=6), wochentage=[],
            ziele=[{"mitarbeiter_id": mitarbeiter.id}],
        ),
    )
    assert antwort.erstellt == 7


@pytest.mark.asyncio
async def test_obergrenze_500_einsaetze_422_nichts_gespeichert():
    k, mitglieder = kolonne([ma(f"M{i}") for i in range(9)])
    repo = make_repo(kolonnen=[k], mitglieder={k.id: mitglieder})
    session = make_session()
    with pytest.raises(PlanungstafelFehler) as exc:
        await zuweisung_anlegen(
            session, repo, tenant_id=TENANT,
            data=anfrage(
                von=VON, bis=VON + timedelta(days=55),  # 9 x 56 = 504 > 500
                ziele=[{"kolonne_id": k.id}],
            ),
        )
    assert exc.value.status_code == 422
    session.add.assert_not_called()
    assert MAX_EINSAETZE == 500


# === Abwesenheit + Konflikte =================================================


@pytest.mark.asyncio
async def test_abwesenheit_ueberspringt_tag_rest_erstellt():
    mitarbeiter = ma("Krank")
    abwesenheit = SimpleNamespace(
        user_id=mitarbeiter.id, typ="urlaub",
        von_datum=VON, bis_datum=VON,
    )
    repo = make_repo(mitarbeiter=[mitarbeiter], abwesenheiten=[abwesenheit])
    session = make_session()
    antwort = await zuweisung_anlegen(
        session, repo, tenant_id=TENANT,
        data=anfrage(ziele=[{"mitarbeiter_id": mitarbeiter.id}]),
    )
    assert antwort.erstellt == 2  # VON uebersprungen, BIS-Mitte + BIS erstellt
    assert len(antwort.uebersprungen) == 1
    assert antwort.uebersprungen[0].name == "Krank"
    assert antwort.uebersprungen[0].grund == "Urlaub"
    assert antwort.uebersprungen[0].datum == VON


@pytest.mark.asyncio
async def test_doppelbelegung_berichtet_nicht_blockiert():
    mitarbeiter = ma()
    repo = make_repo(
        mitarbeiter=[mitarbeiter],
        einsaetze=[bestand(mitarbeiter.id, datum=VON, slot="tag")],
    )
    session = make_session()
    antwort = await zuweisung_anlegen(
        session, repo, tenant_id=TENANT,
        data=anfrage(ziele=[{"mitarbeiter_id": mitarbeiter.id}]),
    )
    assert antwort.erstellt == 3  # wird trotzdem gespeichert
    konflikt = antwort.konflikte[0]
    assert konflikt.typ == "doppelbelegung" and konflikt.hart is True
    assert konflikt.datum == VON and konflikt.slot == "tag"


@pytest.mark.asyncio
async def test_maschinenkonflikt_gegen_bestand():
    mitarbeiter = ma()
    maschine_id = uuid4()
    anderer = ma("Anderer")
    repo = make_repo(
        mitarbeiter=[mitarbeiter, anderer],
        einsaetze=[bestand(anderer.id, datum=VON, slot="tag", maschine_id=maschine_id)],
    )
    session = make_session()
    antwort = await zuweisung_anlegen(
        session, repo, tenant_id=TENANT,
        data=anfrage(maschine_id=maschine_id, ziele=[{"mitarbeiter_id": mitarbeiter.id}]),
    )
    typen = {k.typ for k in antwort.konflikte}
    assert "maschinenkonflikt" in typen


@pytest.mark.asyncio
async def test_ruhezeit_durch_vortags_nachtschicht():
    mitarbeiter = ma()
    repo = make_repo(
        mitarbeiter=[mitarbeiter],
        einsaetze=[bestand(mitarbeiter.id, datum=VON - timedelta(days=1), slot="nacht")],
    )
    session = make_session()
    antwort = await zuweisung_anlegen(
        session, repo, tenant_id=TENANT,
        data=anfrage(slot="frueh", ziele=[{"mitarbeiter_id": mitarbeiter.id}]),
    )
    ruhezeit = [k for k in antwort.konflikte if k.typ == "ruhezeit"]
    assert len(ruhezeit) == 1  # nur der erste Tag folgt direkt auf die Nachtschicht
    assert ruhezeit[0].datum == VON
    assert ruhezeit[0].hart is True


@pytest.mark.asyncio
async def test_ruhezeit_nur_eigene_vortagsschicht():
    """Nachtschicht eines ANDEREN Mitarbeiters ist keine eigene Ruhezeit."""
    mitarbeiter = ma()
    fremd = ma("Ben")
    repo = make_repo(
        mitarbeiter=[mitarbeiter, fremd],
        einsaetze=[bestand(fremd.id, datum=VON - timedelta(days=1), slot="nacht")],
    )
    session = make_session()
    antwort = await zuweisung_anlegen(
        session, repo, tenant_id=TENANT,
        data=anfrage(slot="frueh", ziele=[{"mitarbeiter_id": mitarbeiter.id}]),
    )
    assert [k.typ for k in antwort.konflikte if k.typ == "ruhezeit"] == []
    assert antwort.erstellt == 3


@pytest.mark.asyncio
async def test_ruhezeit_frueh_dann_tag_ok():
    mitarbeiter = ma()
    repo = make_repo(
        mitarbeiter=[mitarbeiter],
        einsaetze=[bestand(mitarbeiter.id, datum=VON - timedelta(days=1), slot="frueh")],
    )
    session = make_session()
    antwort = await zuweisung_anlegen(
        session, repo, tenant_id=TENANT,
        data=anfrage(slot="tag", ziele=[{"mitarbeiter_id": mitarbeiter.id}]),
    )
    assert "ruhezeit" not in {k.typ for k in antwort.konflikte}


@pytest.mark.asyncio
async def test_wegezeit_gegen_bestand_weich():
    mitarbeiter = ma()
    auftrag_alt = uuid4()
    repo = make_repo(
        mitarbeiter=[mitarbeiter],
        einsaetze=[bestand(
            mitarbeiter.id, datum=VON, slot="frueh", auftrag_id=auftrag_alt,
            start=time(6, 0), end=time(14, 0),
        )],
    )
    session = make_session()
    antwort = await zuweisung_anlegen(
        session, repo, tenant_id=TENANT,
        data=anfrage(slot="spaet", ziele=[{"mitarbeiter_id": mitarbeiter.id}]),
    )
    wegezeit = [k for k in antwort.konflikte if k.typ == "wegezeit"]
    assert len(wegezeit) == 1  # spaet am ersten Tag startet 14:00 -> Luecke 0
    assert wegezeit[0].datum == VON
    assert wegezeit[0].hart is False


@pytest.mark.asyncio
async def test_antwortform_und_tenant_filter_im_bestand():
    mitarbeiter = ma()
    repo = make_repo(mitarbeiter=[mitarbeiter])
    session = make_session()
    antwort = await zuweisung_anlegen(
        session, repo, tenant_id=TENANT,
        data=anfrage(ziele=[{"mitarbeiter_id": mitarbeiter.id}]),
    )
    assert isinstance(antwort, ZuweisungResponse)
    assert antwort.erstellt == 3
    assert antwort.uebersprungen == []
    assert antwort.konflikte == []
    assert repo.list_einsaetze.call_args.kwargs["tenant_id"] == TENANT
    assert repo.list_einsaetze.call_args.kwargs["von"] == VON - timedelta(days=1)
    session.flush.assert_awaited_once()
