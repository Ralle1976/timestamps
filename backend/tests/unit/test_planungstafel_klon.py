"""
Woche kopieren (Planer 2.0, Slice 2) — der Ablauf: Vorschau gegen
Echtlauf, deaktivierte Zeilen und Auftraege, Mandanten-Isolation. Die
blockierenden Gründe stehen in test_planungstafel_klon_gruende.py.
"""
from datetime import time, timedelta

import pytest

from app.services.planungstafel_ressourcen import PlanungstafelFehler
from tests.unit.planungstafel_assistent_fixtures import (
    QUELLE, QUELLE_BIS, TENANT, ZIEL, abwesenheit, assert_mandant, auftrag, einsatz,
    kopieren, make_ass_repo, make_tafel_repo, maschinen_ressource, maschine,
)
from tests.unit.planungstafel_zuweisung_fixtures import ma


@pytest.mark.asyncio
async def test_gleiche_woche_422_ohne_abfrage():
    repo = make_tafel_repo()

    with pytest.raises(PlanungstafelFehler) as exc:
        await kopieren(repo, ziel_von=QUELLE + timedelta(days=3))

    assert exc.value.status_code == 422
    repo.list_einsaetze.assert_not_awaited()


@pytest.mark.asyncio
async def test_vorschau_ohne_schreiben():
    """quell_von und ziel_von duerfen beliebige Wochentage sein."""
    a = auftrag()
    anna = ma("Anna")
    quelle = [
        einsatz(mitarbeiter=anna, auftrag=a),
        einsatz(mitarbeiter=anna, auftrag=a, datum=QUELLE + timedelta(days=2), slot="frueh"),
    ]
    repo = make_tafel_repo(quelle=quelle, mitarbeiter=[anna], auftraege=[a])

    session, antwort = await kopieren(
        repo, quell_von=QUELLE + timedelta(days=2), ziel_von=ZIEL + timedelta(days=6),
    )

    assert antwort.dry_run is True
    assert (antwort.quell_von, antwort.ziel_von) == (QUELLE, ZIEL)
    assert [(e.name, e.datum, e.slot, e.einsatz_id) for e in antwort.uebernommen] == [
        ("Anna", ZIEL, "tag", None),
        ("Anna", ZIEL + timedelta(days=2), "frueh", None),
    ]
    assert antwort.uebersprungen == []
    session.add.assert_not_called()
    session.flush.assert_not_awaited()


@pytest.mark.asyncio
async def test_echtlauf_legt_geplante_klone_an():
    a, m = auftrag(), maschine()
    anna, kran = ma("Anna"), maschinen_ressource("Kran")
    quelle = [
        einsatz(mitarbeiter=anna, auftrag=a, maschine=m, start=time(8, 0),
                end=time(15, 0), notiz="Tor 2"),
        einsatz(ressource=kran, auftrag=a, maschine=m, slot="frueh"),
    ]
    repo = make_tafel_repo(
        quelle=quelle, mitarbeiter=[anna], auftraege=[a], maschinen=[m], ressourcen=[kran],
    )

    session, antwort = await kopieren(repo, dry_run=False)

    assert antwort.dry_run is False
    assert session.add.call_count == 2
    session.flush.assert_awaited_once()
    erste, kran_klon = [c.args[0] for c in session.add.call_args_list]
    assert (
        erste.tenant_id, erste.mitarbeiter_id, erste.ressource_id,
        erste.auftrag_id, erste.maschine_id, erste.datum, erste.slot,
        erste.start_zeit, erste.end_zeit, erste.status, erste.notiz,
    ) == (
        TENANT, anna.id, None, a.id, m.id, ZIEL, "tag",
        time(8, 0), time(15, 0), "geplant", "Tor 2",
    )
    assert (kran_klon.mitarbeiter_id, kran_klon.ressource_id, kran_klon.slot) == (
        None, kran.id, "frueh",
    )
    assert [(e.name, e.auftrag_name) for e in antwort.uebernommen] == [
        ("Anna", "Baustelle Süd"), ("Kran", "Baustelle Süd"),
    ]
    assert [e.quell_einsatz_id for e in antwort.uebernommen] == [q.id for q in quelle]
    assert [e.einsatz_id for e in antwort.uebernommen] == [erste.id, kran_klon.id]


@pytest.mark.asyncio
async def test_vorschau_entspricht_dem_echtlauf():
    a = auftrag()
    anna = ma("Anna")
    repo = make_tafel_repo(
        quelle=[
            einsatz(mitarbeiter=anna, auftrag=a),
            einsatz(mitarbeiter=anna, auftrag=a, datum=QUELLE + timedelta(days=1)),
        ],
        mitarbeiter=[anna], auftraege=[a],
        abwesenheiten=[abwesenheit(anna, von=ZIEL + timedelta(days=1), bis=ZIEL + timedelta(days=3))],
    )

    _, vorschau = await kopieren(repo)
    _, echt = await kopieren(repo, dry_run=False)

    def bilder(antwort):
        return (
            [(e.name, e.datum, e.slot, e.auftrag_name) for e in antwort.uebernommen],
            [(u.name, u.datum, u.typ, u.grund) for u in antwort.uebersprungen],
        )

    assert [(e.name, e.slot) for e in vorschau.uebernommen] == [("Anna", "tag")]
    assert [(u.name, u.typ) for u in vorschau.uebersprungen] == [("Anna", "abwesenheit")]
    assert bilder(vorschau) == bilder(echt)


@pytest.mark.asyncio
async def test_leere_quellwoche_ohne_weitere_abfragen():
    repo = make_tafel_repo()

    _, antwort = await kopieren(repo, dry_run=False)

    assert (antwort.uebernommen, antwort.uebersprungen) == ([], [])
    repo.list_einsaetze.assert_awaited_once()
    repo.list_mitarbeiter.assert_not_awaited()


@pytest.mark.asyncio
async def test_abgesagte_quell_einsaetze_werden_nicht_kopiert():
    a = auftrag()
    anna = ma("Anna")
    repo = make_tafel_repo(
        quelle=[
            einsatz(mitarbeiter=anna, auftrag=a),
            einsatz(mitarbeiter=anna, auftrag=a, slot="frueh", status="abgesagt"),
        ],
        mitarbeiter=[anna], auftraege=[a],
    )

    _, antwort = await kopieren(repo)

    assert [e.slot for e in antwort.uebernommen] == ["tag"]


@pytest.mark.asyncio
async def test_obergrenze_422():
    a = auftrag()
    repo = make_tafel_repo(
        quelle=[einsatz(mitarbeiter=ma("Anna"), auftrag=a) for _ in range(1001)],
    )

    with pytest.raises(PlanungstafelFehler) as exc:
        await kopieren(repo)

    assert exc.value.status_code == 422
    assert "1001" in exc.value.text


def _inaktiver_fall(typ):
    """(repo, erwarteter Name, erwarteter Grund) fuer einen deaktivierten Fall."""
    a, anna, m = auftrag(), ma("Anna"), maschine()
    if typ == "mitarbeiter_deaktiviert":
        inaktiv = ma("Anna", aktiv=False)
        repo = make_tafel_repo(
            quelle=[einsatz(mitarbeiter=inaktiv, auftrag=a)], inaktiver=inaktiv,
        )
        return repo, "Anna", "Mitarbeiter Anna ist deaktiviert"
    if typ == "mitarbeiter_geloescht":
        return make_tafel_repo(quelle=[einsatz(mitarbeiter=anna, auftrag=a)]), "", "Mitarbeiter existiert nicht mehr"
    if typ == "ressource_fehlt":
        repo = make_tafel_repo(quelle=[einsatz(ressource=maschinen_ressource("Kran"), auftrag=a)])
        return repo, "", "Ressource existiert nicht oder ist nicht planbar"
    if typ == "ressource_deaktiviert":
        kran = maschinen_ressource("Kran", aktiv=False)
        return make_tafel_repo(quelle=[einsatz(ressource=kran, auftrag=a)], ressourcen=[kran]), "Kran", "Ressource Kran ist deaktiviert"
    if typ == "maschine_deaktiviert":
        repo = make_tafel_repo(
            quelle=[einsatz(mitarbeiter=anna, auftrag=a, maschine=m)], mitarbeiter=[anna], auftraege=[a],
        )
        return repo, "Anna", "Maschine ist deaktiviert"
    if typ == "auftrag_pausiert":
        pausiert = auftrag(status="pausiert")
        repo = make_tafel_repo(
            quelle=[einsatz(mitarbeiter=anna, auftrag=pausiert)], mitarbeiter=[anna], auftraege=[pausiert],
        )
        return repo, "Anna", "Auftrag ist pausiert, abgeschlossen oder deaktiviert"
    if typ == "auftrag_geloescht":
        repo = make_tafel_repo(quelle=[einsatz(mitarbeiter=anna, auftrag=a)], mitarbeiter=[anna])
        return repo, "Anna", "Auftrag ist pausiert, abgeschlossen oder deaktiviert"
    raise AssertionError(typ)


@pytest.mark.asyncio
@pytest.mark.parametrize("typ", [
    "mitarbeiter_deaktiviert", "mitarbeiter_geloescht", "ressource_fehlt",
    "ressource_deaktiviert", "maschine_deaktiviert", "auftrag_pausiert", "auftrag_geloescht",
])
async def test_deaktiviert_und_inaktiv(typ):
    repo, name, grund = _inaktiver_fall(typ)
    erwartet = "auftrag_inaktiv" if typ.startswith("auftrag") else "deaktiviert"

    _, antwort = await kopieren(repo)

    assert antwort.uebernommen == []
    uebersprungen = antwort.uebersprungen[0]
    assert (uebersprungen.name, uebersprungen.typ, uebersprungen.grund) == (name, erwartet, grund)


@pytest.mark.asyncio
async def test_fenster_und_mandant():
    a = auftrag()
    anna = ma("Anna")
    repo = make_tafel_repo(quelle=[einsatz(mitarbeiter=anna, auftrag=a)], mitarbeiter=[anna], auftraege=[a])
    ass = make_ass_repo()

    await kopieren(repo, ass)

    repo.list_einsaetze.assert_any_await(tenant_id=TENANT, von=QUELLE, bis=QUELLE_BIS)
    repo.list_einsaetze.assert_any_await(
        tenant_id=TENANT, von=ZIEL - timedelta(days=1), bis=ZIEL + timedelta(days=6),
    )
    repo.list_abwesenheiten.assert_awaited_once_with(tenant_id=TENANT, von=ZIEL, bis=ZIEL + timedelta(days=6))
    ass.list_feiertage.assert_awaited_once_with(tenant_id=TENANT, von=ZIEL, bis=ZIEL + timedelta(days=6))
    repo.list_primare_standorte.assert_awaited_once_with(tenant_id=TENANT, auftrag_ids=[a.id])
    ass.list_mitarbeiter_ressourcen.assert_not_awaited()  # keine Bedienpflicht im Mandanten
    assert_mandant(repo, ass)


@pytest.mark.asyncio
async def test_mitarbeiter_eine_abfrage():
    """Auch die deaktivierten Mitarbeiter kommen mit — in einer Abfrage,
    nicht je Einsatz (bis 1000 Abfragen bei einer grossen Woche)."""
    a = auftrag()
    anna = ma("Anna")
    inaktiv = ma("Ben", aktiv=False)
    repo = make_tafel_repo(
        quelle=[einsatz(mitarbeiter=anna, auftrag=a), einsatz(mitarbeiter=inaktiv, auftrag=a)],
        mitarbeiter=[anna], inaktiver=inaktiv, auftraege=[a],
    )

    await kopieren(repo)

    repo.list_mitarbeiter_alle.assert_awaited_once_with(tenant_id=TENANT)
    repo.get_mitarbeiter.assert_not_awaited()
