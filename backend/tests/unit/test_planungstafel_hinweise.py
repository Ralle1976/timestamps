"""
Tafel-Hinweise (Planer 2.0, Slice 2): Bedienpflicht am (Auftrag, Tag) und
Einsaetze ausserhalb des Sichtbarkeits-Horizonts — reine Lese-Sicht, kein
Hinweis blockiert etwas.
"""
from datetime import date, timedelta

import pytest

from app.services.planungstafel_hinweise import hinweise_laden
from app.services.planungstafel_ressourcen import PlanungstafelFehler
from tests.unit.planungstafel_assistent_fixtures import (
    TAG, TENANT, ZIEL, assert_mandant, auftrag, einsatz, einstellung,
    kolonne, make_ass_repo, make_tafel_repo, maschinen_ressource,
    mitarbeiter_ressource, plan_qualifikation,
)
from tests.unit.planungstafel_zuweisung_fixtures import ma

HEUTE = date(2026, 12, 1)


async def laden(repo, ass=None, *, von=ZIEL, bis=None, heute=HEUTE):
    return await hinweise_laden(
        repo, ass or make_ass_repo(), tenant_id=TENANT, von=von,
        bis=bis or ZIEL + timedelta(days=6), heute=heute,
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("bis", [ZIEL - timedelta(days=1), ZIEL + timedelta(days=191)])
async def test_fenster_ungueltig_422(bis):
    repo = make_tafel_repo()

    with pytest.raises(PlanungstafelFehler) as exc:
        await laden(repo, bis=bis)

    assert exc.value.status_code == 422
    repo.list_einsaetze.assert_not_awaited()


@pytest.mark.asyncio
async def test_fenster_voll_ausgenutzt():
    antwort = await laden(make_tafel_repo(), bis=ZIEL + timedelta(days=190))

    assert (antwort.von, antwort.bis, antwort.hinweise) == (ZIEL, ZIEL + timedelta(days=190), [])


@pytest.mark.asyncio
async def test_leer_ohne_weitere_abfragen():
    repo, ass = make_tafel_repo(), make_ass_repo()

    antwort = await laden(repo, ass)

    assert antwort.hinweise == []
    ass.list_bedienerpflichten.assert_not_awaited()
    assert_mandant(repo, ass)


@pytest.mark.asyncio
async def test_ohne_bedienpflicht_keine_nachweise():
    a = auftrag()
    anna = ma("Anna")
    repo = make_tafel_repo(bestand=[einsatz(mitarbeiter=anna, auftrag=a, datum=ZIEL)], mitarbeiter=[anna])
    ass = make_ass_repo()

    antwort = await laden(repo, ass)

    assert antwort.hinweise == []
    ass.list_bedienerpflichten.assert_awaited_once_with(tenant_id=TENANT)
    ass.list_mitarbeiter_ressourcen.assert_not_awaited()


@pytest.mark.asyncio
async def test_bedienpflicht_ohne_bediener():
    kran = maschinen_ressource("Kran", pflicht=plan_qualifikation())
    a = auftrag()
    einsatz_kran = einsatz(ressource=kran, auftrag=a, datum=ZIEL)
    repo = make_tafel_repo(bestand=[einsatz_kran])

    antwort = await laden(repo, make_ass_repo(pflichten=[kran]))

    assert [(h.typ, h.einsatz_id, h.text) for h in antwort.hinweise] == [(
        "qualifikation", einsatz_kran.id,
        f"Kein qualifizierter Bediener für Kran am {TAG} (erforderlich: KRAN)",
    )]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("gueltig_bis", "hinweise"),
    [(None, 0), (date(2027, 12, 31), 0), (ZIEL, 0), (ZIEL - timedelta(days=1), 1)],
)
async def test_bedienpflicht_zaehlt_gueltige_nachweise(gueltig_bis, hinweise):
    pflicht = plan_qualifikation()
    kran = maschinen_ressource("Kran", pflicht=pflicht)
    a = auftrag()
    ben = ma("Ben")
    repo = make_tafel_repo(
        bestand=[
            einsatz(ressource=kran, auftrag=a, datum=ZIEL),
            einsatz(mitarbeiter=ben, auftrag=a, datum=ZIEL),
        ],
        mitarbeiter=[ben],
    )
    ass = make_ass_repo(pflichten=[kran], mitarbeiter_ressourcen=[mitarbeiter_ressource(ben, (pflicht, gueltig_bis))])

    antwort = await laden(repo, ass)

    assert len(antwort.hinweise) == hinweise
    ass.list_mitarbeiter_ressourcen.assert_awaited_once_with(tenant_id=TENANT, mitarbeiter_ids=[ben.id])


@pytest.mark.asyncio
async def test_bedienpflicht_anderer_auftrag_zaehlt_nicht():
    pflicht = plan_qualifikation()
    kran = maschinen_ressource("Kran", pflicht=pflicht)
    a, b = auftrag(), auftrag("B")
    ben = ma("Ben")
    repo = make_tafel_repo(
        bestand=[
            einsatz(ressource=kran, auftrag=a, datum=ZIEL),
            einsatz(mitarbeiter=ben, auftrag=b, datum=ZIEL),
        ],
        mitarbeiter=[ben],
    )
    ass = make_ass_repo(pflichten=[kran], mitarbeiter_ressourcen=[mitarbeiter_ressource(ben, (pflicht, None))])

    antwort = await laden(repo, ass)

    assert [h.typ for h in antwort.hinweise] == ["qualifikation"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("kolonne_tage", "mandant_tage", "erwartet_tage"),
    [
        (7, None, 7),
        (None, 5, 5),
        (None, 20, None),
        (None, None, None),
        (30, 5, None),
        (5, 30, 5),
    ],
)
async def test_horizont_kolonne_vor_mandant_vor_standard(kolonne_tage, mandant_tage, erwartet_tage):
    a = auftrag()
    k1 = kolonne()
    anna = ma("Anna", kolonne_id=k1.id)
    repo = make_tafel_repo(
        bestand=[einsatz(mitarbeiter=anna, auftrag=a, datum=ZIEL)], mitarbeiter=[anna],
    )
    einstellungen = []
    if kolonne_tage is not None:
        einstellungen.append(einstellung(kolonne_tage, kolonne_id=k1.id))
    if mandant_tage is not None:
        einstellungen.append(einstellung(mandant_tage))

    antwort = await laden(repo, make_ass_repo(einstellungen=einstellungen))

    if erwartet_tage is None:
        assert antwort.hinweise == []
        return
    grenze = HEUTE + timedelta(days=erwartet_tage)
    assert [(h.typ, h.text) for h in antwort.hinweise] == [("horizont", (
        f"Außerhalb des Horizonts: Anna sieht freigegebene Termine "
        f"{erwartet_tage} Tage voraus (bis {grenze:%d.%m.%Y}), der Einsatz liegt am {TAG}."
    ))]


@pytest.mark.asyncio
async def test_deaktivierter_mitarbeiter_hat_keinen_horizont():
    a = auftrag()
    k1 = kolonne()
    anna = ma("Anna", kolonne_id=k1.id)
    repo = make_tafel_repo(bestand=[einsatz(mitarbeiter=anna, auftrag=a, datum=ZIEL)])

    antwort = await laden(repo, make_ass_repo(einstellungen=[einstellung(7, kolonne_id=k1.id)]))

    assert antwort.hinweise == []


@pytest.mark.asyncio
async def test_ressourcen_einsatz_hat_keinen_horizont():
    a = auftrag()
    kran = maschinen_ressource("Kran")
    repo = make_tafel_repo(bestand=[einsatz(ressource=kran, auftrag=a, datum=ZIEL)])

    antwort = await laden(repo)

    assert antwort.hinweise == []


@pytest.mark.asyncio
async def test_abgesagter_einsatz_kein_horizont():
    a = auftrag()
    anna = ma("Anna")
    repo = make_tafel_repo(
        bestand=[einsatz(mitarbeiter=anna, auftrag=a, datum=ZIEL, status="abgesagt")],
        mitarbeiter=[anna],
    )

    antwort = await laden(repo, make_ass_repo(einstellungen=[einstellung(7)]))

    assert antwort.hinweise == []
