"""
Ersatz-Vorschlag (Planer 2.0, Slice 2): wer kann einen Einsatz mit
Konflikt uebernehmen — und wer nicht. Geprueft wird gegen die
Tafel-Bestaende; das Umhaengen selbst laeuft ueber den Einsatz-Endpunkt.
"""
from datetime import time, timedelta

import pytest

from app.services.planungstafel_ersatz import ersatzvorschlag
from app.services.planungstafel_ressourcen import PlanungstafelFehler
from app.services.wegezeit_service import STANDARD_MINDESTPUFFER_MIN, erforderliche_luecke_minuten
from tests.unit.planungstafel_assistent_fixtures import (
    ANTRAG_GRUND, TAG, TENANT, ZIEL, abwesenheit, assert_mandant, auftrag, einsatz,
    kolonne, make_ass_repo, make_tafel_repo, maschinen_ressource,
    mitarbeiter_ressource, plan_qualifikation,
)
from tests.unit.planungstafel_zuweisung_fixtures import ma


def nachtschicht(mitarbeiter, auftrag):
    return einsatz(
        mitarbeiter=mitarbeiter, auftrag=auftrag, datum=ZIEL - timedelta(days=1),
        slot="nacht", start=time(22, 0), end=time(6, 0),
    )


async def vorschlag(repo, ziel, ass=None):
    return await ersatzvorschlag(
        repo, ass or make_ass_repo(), tenant_id=TENANT, einsatz_id=ziel.id,
    )


def namen(antwort):
    return [v.name for v in antwort.vorschlaege]


@pytest.mark.asyncio
@pytest.mark.parametrize("storniert", [False, True])
async def test_einsatz_fehlt_404(storniert):
    ziel = einsatz(mitarbeiter=ma("Anna"), auftrag=auftrag())
    ziel.is_storniert = storniert
    repo = make_tafel_repo(einsatz=None if storniert else ziel)

    with pytest.raises(PlanungstafelFehler) as exc:
        await vorschlag(repo, ziel)

    assert exc.value.status_code == 404
    repo.list_mitarbeiter.assert_not_awaited()


@pytest.mark.asyncio
async def test_ressourcen_einsatz_422():
    ziel = einsatz(ressource=maschinen_ressource("Kran"), auftrag=auftrag(), datum=ZIEL)

    with pytest.raises(PlanungstafelFehler) as exc:
        await vorschlag(make_tafel_repo(einsatz=ziel), ziel)

    assert exc.value.status_code == 422


@pytest.mark.asyncio
async def test_mitarbeiter_geloescht_404():
    ziel = einsatz(mitarbeiter=ma("Anna"), auftrag=auftrag(), datum=ZIEL)

    with pytest.raises(PlanungstafelFehler) as exc:
        await vorschlag(make_tafel_repo(einsatz=ziel), ziel)

    assert exc.value.status_code == 404


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("fall", "text"),
    [
        ("abwesenheit", "Urlaub: Anna ist am {tag} abwesend"),
        ("doppelbelegung", "Doppelbelegung: Anna ist am {tag} zu dieser Zeit bereits eingeteilt"),
        ("ruhezeit", "Ruhezeit: weniger als 11 h vor dem Einsatz am {tag} für Anna"),
        ("frei", None),
    ],
)
async def test_konflikt_des_bisherigen(fall, text):
    a, c = auftrag(), auftrag("C")
    anna = ma("Anna")
    ziel = einsatz(mitarbeiter=anna, auftrag=a, datum=ZIEL)
    repo = make_tafel_repo(einsatz=ziel, mitarbeiter=[anna], **{
        "abwesenheit": {"abwesenheiten": [abwesenheit(anna, von=ZIEL, bis=ZIEL)]},
        "doppelbelegung": {"bestand": [einsatz(mitarbeiter=anna, auftrag=c, datum=ZIEL)]},
        "ruhezeit": {"bestand": [nachtschicht(anna, c)]},
        "frei": {},
    }[fall])

    antwort = await vorschlag(repo, ziel)

    assert antwort.einsatz_id == ziel.id
    assert antwort.konflikte == ([text.format(tag=TAG)] if text else [])
    assert antwort.vorschlaege == []


@pytest.mark.asyncio
async def test_einsatz_selbst_ist_keine_belegung():
    a = auftrag()
    anna, ben = ma("Anna"), ma("Ben")
    ziel = einsatz(mitarbeiter=anna, auftrag=a, datum=ZIEL)
    repo = make_tafel_repo(einsatz=ziel, bestand=[ziel], mitarbeiter=[anna, ben])

    antwort = await vorschlag(repo, ziel)

    assert antwort.konflikte == []
    assert namen(antwort) == ["Ben"]
    assert antwort.vorschlaege[0].hinweise == []


@pytest.mark.asyncio
async def test_blockierte_kandidaten_fehlen():
    """Krank, Doppelbelegung, Ruhezeit und fehlender Nachweis schliessen aus."""
    a, c = auftrag(), auftrag("C")
    pflicht = plan_qualifikation()
    kran = maschinen_ressource("Kran", pflicht=pflicht)
    anna = ma("Anna")
    ben, carol, dan, emma, fritz = (ma(n) for n in ("Ben", "Carol", "Dan", "Emma", "Fritz"))
    ziel = einsatz(mitarbeiter=anna, auftrag=a, datum=ZIEL)
    repo = make_tafel_repo(
        einsatz=ziel, mitarbeiter=[anna, ben, carol, dan, emma, fritz],
        bestand=[
            einsatz(mitarbeiter=carol, auftrag=c, datum=ZIEL),
            nachtschicht(dan, c),
            einsatz(ressource=kran, auftrag=a, datum=ZIEL),
        ],
        abwesenheiten=[abwesenheit(ben, von=ZIEL, bis=ZIEL, status="angezeigt", typ="krank")],
    )
    ass = make_ass_repo(
        pflichten=[kran],
        mitarbeiter_ressourcen=[
            mitarbeiter_ressource(anna, (pflicht, None)), mitarbeiter_ressource(emma),
            mitarbeiter_ressource(fritz, (pflicht, None)),
        ],
    )

    antwort = await vorschlag(repo, ziel, ass)

    assert namen(antwort) == ["Fritz"]
    assert antwort.konflikte == []
    assert ANTRAG_GRUND not in antwort.model_dump_json()


@pytest.mark.asyncio
async def test_gleiche_kolonne_zuerst():
    a = auftrag()
    k1, k2 = kolonne("Kolonne 1"), kolonne("Kolonne 2")
    anna = ma("Anna", kolonne_id=k1.id)
    fritz = ma("Fritz", kolonne_id=k1.id)
    emma = ma("Emma", kolonne_id=k2.id)
    carol = ma("Carol")
    ziel = einsatz(mitarbeiter=anna, auftrag=a, datum=ZIEL)
    repo = make_tafel_repo(einsatz=ziel, mitarbeiter=[anna, emma, carol, fritz], kolonnen=[k1, k2])

    antwort = await vorschlag(repo, ziel)

    assert namen(antwort) == ["Fritz", "Carol", "Emma"]
    fritz_vorschlag, carol_vorschlag, emma_vorschlag = antwort.vorschlaege
    assert (fritz_vorschlag.gleiche_kolonne, fritz_vorschlag.kolonne_name) == (True, "Kolonne 1")
    assert (carol_vorschlag.gleiche_kolonne, carol_vorschlag.kolonne_name) == (False, None)
    assert (emma_vorschlag.gleiche_kolonne, emma_vorschlag.kolonne_name) == (False, "Kolonne 2")
    assert fritz_vorschlag.mitarbeiter_id == fritz.id


@pytest.mark.asyncio
async def test_wegezeit_ist_hinweis_und_steht_zurueck():
    a, c = auftrag(), auftrag("C")
    anna, ben, carol = ma("Anna"), ma("Ben"), ma("Carol")
    ziel = einsatz(mitarbeiter=anna, auftrag=a, datum=ZIEL, slot="spaet")
    repo = make_tafel_repo(
        einsatz=ziel, mitarbeiter=[anna, ben, carol],
        bestand=[einsatz(mitarbeiter=ben, auftrag=c, datum=ZIEL, slot="frueh")],
    )

    antwort = await vorschlag(repo, ziel)

    assert namen(antwort) == ["Carol", "Ben"]
    assert antwort.vorschlaege[0].hinweise == []
    assert antwort.vorschlaege[1].hinweise == [
        f"Wegezeit: nur 0 min Lücke zwischen zwei Aufträgen (Puffer {STANDARD_MINDESTPUFFER_MIN} min)",
    ]


@pytest.mark.asyncio
async def test_fahrzeit_erst_mit_standort_pins():
    """30 min Luecke reichen ohne Koordinaten — mit Pins kommt die Fahrzeit dazu."""
    a, c = auftrag(), auftrag("C")
    anna, ben = ma("Anna"), ma("Ben")
    ziel = einsatz(mitarbeiter=anna, auftrag=a, datum=ZIEL, slot="spaet", start=time(14, 30))
    pins = {a.id: (50.0, 8.0), c.id: (50.0, 8.4)}
    fahrt = erforderliche_luecke_minuten(50.0, 8.0, 50.0, 8.4)
    assert fahrt > STANDARD_MINDESTPUFFER_MIN
    kwargs = {
        "einsatz": ziel, "mitarbeiter": [anna, ben],
        "bestand": [einsatz(mitarbeiter=ben, auftrag=c, datum=ZIEL, slot="frueh")],
    }

    ohne = await vorschlag(make_tafel_repo(**kwargs), ziel)
    mit = await vorschlag(make_tafel_repo(standorte=pins, **kwargs), ziel)

    assert ohne.vorschlaege[0].hinweise == []
    assert mit.vorschlaege[0].hinweise == [
        f"Wegezeit: nur 30 min Lücke zwischen zwei Aufträgen (Fahrt ca. {fahrt} min)",
    ]


@pytest.mark.asyncio
async def test_entfernung_ohne_weiteren_einsatz_steht_vorne():
    a, b, c = auftrag(), auftrag("B"), auftrag("C")
    anna, ben, carol, dan = (ma(n) for n in ("Anna", "Ben", "Carol", "Dan"))
    ziel = einsatz(mitarbeiter=anna, auftrag=a, datum=ZIEL, slot="spaet")
    kwargs = {
        "einsatz": ziel, "mitarbeiter": [anna, ben, carol, dan],
        "bestand": [
            einsatz(mitarbeiter=ben, auftrag=b, datum=ZIEL, slot="frueh"),
            einsatz(mitarbeiter=carol, auftrag=c, datum=ZIEL, slot="frueh"),
        ],
    }

    ohne = await vorschlag(make_tafel_repo(**kwargs), ziel)
    mit = await vorschlag(
        make_tafel_repo(standorte={a.id: (50.0, 8.0), b.id: (50.0, 9.0), c.id: (50.0, 8.02)}, **kwargs),
        ziel,
    )

    assert [(v.name, v.entfernung_m) for v in ohne.vorschlaege] == [
        ("Dan", None), ("Ben", None), ("Carol", None),
    ]
    assert namen(mit) == ["Dan", "Carol", "Ben"]
    dan_vorschlag, carol_vorschlag, ben_vorschlag = mit.vorschlaege
    assert dan_vorschlag.entfernung_m is None
    assert 0 < carol_vorschlag.entfernung_m < 3_000
    assert 70_000 < ben_vorschlag.entfernung_m < 73_000


@pytest.mark.asyncio
async def test_hoechens_20_vorschlaege():
    a = auftrag()
    anna = ma("Anna")
    ziel = einsatz(mitarbeiter=anna, auftrag=a, datum=ZIEL)
    repo = make_tafel_repo(einsatz=ziel, mitarbeiter=[anna, *(ma(f"M{i:02d}") for i in range(25))])

    antwort = await vorschlag(repo, ziel)

    assert len(antwort.vorschlaege) == 20


@pytest.mark.asyncio
async def test_mandant():
    a = auftrag()
    anna, ben = ma("Anna"), ma("Ben")
    ziel = einsatz(mitarbeiter=anna, auftrag=a, datum=ZIEL)
    repo = make_tafel_repo(einsatz=ziel, mitarbeiter=[anna, ben])
    ass = make_ass_repo()

    await vorschlag(repo, ziel, ass)

    repo.get_einsatz.assert_awaited_once_with(tenant_id=TENANT, einsatz_id=ziel.id)
    repo.list_primare_standorte.assert_awaited_once_with(tenant_id=TENANT, auftrag_ids=[a.id])
    assert_mandant(repo, ass)


@pytest.mark.asyncio
async def test_abgesagter_einsatz_422():
    """Ein abgesagter Einsatz braucht keinen Ersatz."""
    ziel = einsatz(mitarbeiter=ma("Anna"), auftrag=auftrag(), status="abgesagt")
    repo = make_tafel_repo(einsatz=ziel)

    with pytest.raises(PlanungstafelFehler) as exc:
        await vorschlag(repo, ziel)

    assert exc.value.status_code == 422
    assert "Abgesagt" in exc.value.text
