"""
Unit-Tests fuer den Auftrags-Dock (Planer 2.0). Reiner Assembler mit
SimpleNamespace-Stubs; der Loader-Test prueft die tenant-gefilterten
Query-Argumente ueber die Mock-Aufrufe.
"""
from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import UUID, uuid4

import pytest

from app.services.planungstafel_dock import baue_auftrags_dock, lade_auftrags_dock

TENANT = uuid4()


def auftrag(name, *, status="aktiv", is_active=True, typ="kunde", budget=None,
            adresse=None, ende=None, nummer=None):
    return SimpleNamespace(
        id=uuid4(), name=name, nummer=nummer, status=status,
        is_active=is_active, typ=typ, budget_stunden=budget,
        adresse=adresse, kunde=None, start_datum=None, ende_datum=ende,
    )


def test_dock_nur_offene_und_laufende_auftraege():
    offen = auftrag("Baustelle Nord")
    abgeschlossen = auftrag("Alt", status="abgeschlossen")
    archiviert = auftrag("Archiv", status="archiviert")
    inaktiv = auftrag("Pausiert-Ruhe", is_active=False)
    dock = baue_auftrags_dock(
        auftraege=[offen, abgeschlossen, archiviert, inaktiv, auftrag("Pausiert", status="pausiert")],
        ist_map={}, plan_map={}, einsatz_ressourcen=[],
        standort_name={}, maschine_name={}, qualifikation_name={},
        mitarbeiter_quali={}, ressourcen=[],
    )
    assert [d.name for d in dock] == ["Baustelle Nord", "Pausiert"]


def test_dock_rest_stunden_mit_und_ohne_budget():
    mit_budget = auftrag("Mit Budget", budget=Decimal("100.00"))
    ohne_budget = auftrag("Ohne Budget")
    dock = baue_auftrags_dock(
        auftraege=[mit_budget, ohne_budget],
        ist_map={mit_budget.id: 30.0},
        plan_map={mit_budget.id: 40.0, ohne_budget.id: 8.0},
        einsatz_ressourcen=[], standort_name={}, maschine_name={},
        qualifikation_name={}, mitarbeiter_quali={}, ressourcen=[],
    )
    nach_name = {d.name: d for d in dock}
    assert nach_name["Mit Budget"].soll_stunden == 100.0
    assert nach_name["Mit Budget"].rest_stunden == 70.0
    assert nach_name["Ohne Budget"].soll_stunden is None
    assert nach_name["Ohne Budget"].rest_stunden is None
    assert nach_name["Mit Budget"].ist_stunden == 30.0
    assert nach_name["Mit Budget"].plan_stunden == 40.0


def test_dock_ableitung_qualifikation_und_geraet():
    quali_id, maschine_id, ressource_id, ma_id = uuid4(), uuid4(), uuid4(), uuid4()
    auf = auftrag("Ableitung")
    ressource = SimpleNamespace(
        id=ressource_id, anzeigename="Kran K-1", benoetigte_qualifikation_id=quali_id,
    )
    einsatz_ressourcen = [
        (auf.id, ma_id, maschine_id, ressource_id),  # Mitarbeiter + Maschine + Haupt-Ressource
        (auf.id, None, None, None),
    ]
    dock = baue_auftrags_dock(
        auftraege=[auf],
        ist_map={}, plan_map={},
        einsatz_ressourcen=einsatz_ressourcen,
        standort_name={}, maschine_name={maschine_id: "Bagger 2"},
        qualifikation_name={quali_id: "Kranfuehrer"},
        mitarbeiter_quali={ma_id: quali_id},
        ressourcen=[ressource],
    )[0]
    # Maschinen-Pflichtqualifikation UND Mitarbeiter-Qualifikation leiten auf
    # dieselbe Bezeichnung ab; Geraete = Maschine + Haupt-Ressource
    assert dock.qualifikationen == ["Kranfuehrer"]
    assert dock.geraete == ["Bagger 2", "Kran K-1"]
    assert dock.mitarbeiter_zaehler == 1


def test_dock_ort_aus_adresse_oder_erstem_standort():
    mit_adresse = auftrag("Mit Adresse", adresse="Hauptstr. 1")
    mit_standort = auftrag("Mit Standort")
    ohne = auftrag("Ohne Ort")
    dock = baue_auftrags_dock(
        auftraege=[mit_adresse, mit_standort, ohne],
        ist_map={}, plan_map={}, einsatz_ressourcen=[],
        standort_name={mit_standort.id: "Haupteingang"},
        maschine_name={}, qualifikation_name={}, mitarbeiter_quali={}, ressourcen=[],
    )
    nach_name = {d.name: d for d in dock}
    assert nach_name["Mit Adresse"].ort == "Hauptstr. 1"
    assert nach_name["Mit Standort"].ort == "Haupteingang"
    assert nach_name["Ohne Ort"].ort is None


def test_dock_sortierung_kunde_vor_intern_dann_ende_datum():
    kunde_offen = auftrag("Kunde offen")
    kunde_ende = auftrag("Kunde Ende", ende=date(2026, 12, 20))
    intern = auftrag("Intern offen", typ="intern")
    dock = baue_auftrags_dock(
        auftraege=[intern, kunde_offen, kunde_ende],
        ist_map={}, plan_map={}, einsatz_ressourcen=[],
        standort_name={}, maschine_name={}, qualifikation_name={},
        mitarbeiter_quali={}, ressourcen=[],
    )
    assert [d.name for d in dock] == ["Kunde Ende", "Kunde offen", "Intern offen"]
    assert dock[2].intern is True


@pytest.mark.asyncio
async def test_lade_auftrags_dock_reicht_tenant_id_weiter():
    auf = auftrag("Nur einer")
    abgeschlossen = auftrag("Zu", status="abgeschlossen")
    repo = SimpleNamespace(
        auftrag_ist_stunden=AsyncMock(return_value={auf.id: 5.0}),
        auftrag_plan_stunden=AsyncMock(return_value={auf.id: 8.0}),
        auftrag_einsatz_ressourcen=AsyncMock(return_value=[]),
        auftrag_standort_namen=AsyncMock(return_value={}),
    )
    dock = await lade_auftrags_dock(
        repo, tenant_id=TENANT, auftraege=[auf, abgeschlossen], maschinen=[],
        qualifikationen=[], mitarbeiter=[], ressourcen=[],
    )
    assert dock[0].ist_stunden == 5.0
    assert dock[0].plan_stunden == 8.0
    for name in ("auftrag_ist_stunden", "auftrag_plan_stunden", "auftrag_standort_namen"):
        assert getattr(repo, name).call_args.kwargs["tenant_id"] == TENANT
    # Aggregiert wird nur, was im Dock steht — nicht die Historie geschlossener Auftraege.
    for name in ("auftrag_ist_stunden", "auftrag_plan_stunden"):
        assert getattr(repo, name).call_args.kwargs["auftrag_ids"] == [auf.id]
    assert repo.auftrag_einsatz_ressourcen.call_args.kwargs == {
        "tenant_id": TENANT, "auftrag_ids": [auf.id],
    }


def test_dock_ignoriert_einsaetze_geschlossener_auftraege():
    """Einsaetze abgeschlossener Auftraege fliegen mit dem Auftrag raus,
    nicht in die Ableitung."""
    auf = auftrag("Offen")
    zu = auftrag("Zu", status="abgeschlossen")
    ma_id, quali_id = uuid4(), uuid4()
    dock = baue_auftrags_dock(
        auftraege=[auf, zu],
        ist_map={}, plan_map={},
        einsatz_ressourcen=[(zu.id, ma_id, None, None)],
        standort_name={}, maschine_name={},
        qualifikation_name={quali_id: "Kranfuehrer"},
        mitarbeiter_quali={ma_id: quali_id}, ressourcen=[],
    )
    assert len(dock) == 1
    assert dock[0].mitarbeiter_zaehler == 0
    assert isinstance(dock[0].id, UUID)
