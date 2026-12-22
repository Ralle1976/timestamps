"""KolonneRepo am Kolonnenkreis (GitHub #216), ohne Datenbank.

kolonnenkreis_im_zeitraum liest Mitgliedschaften und Haupt-Kolonne in einer
Abfrage; remove_mitglied und haupt_kolonne_aufheben dürfen niemanden in der
Alt-Spalte zurücklassen, den sie aus der Kolonne genommen haben, und „Ohne
Kolonne" entwertet eine Haupt-Zeile, die früher stehen blieb. Das
Zusammenspiel mit Prüfung und Matrix steht in
test_urlaubskonto_kolonnenkreis.py, der Ablauf über echte Routen in
tests/integration/test_urlaubskonten_kolonnenkreis.py.
"""
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.repositories.kolonne_repo import KolonneRepo
from tests.unit.urlaubskonto_kreis_fixtures import (
    ANTON,
    BERTA,
    BIS,
    LOTTE,
    NORA,
    NORD,
    OLAF,
    SUED,
    TENANT,
    VON,
    Ergebnis,
    Session,
    person,
)

# --- KolonneRepo.kolonnenkreis_im_zeitraum ---------------------------------


@pytest.mark.asyncio
async def test_kreis_liest_beide_quellen_fuer_zeitraum_und_mandanten():
    db = Session()

    await KolonneRepo(db).kolonnenkreis_im_zeitraum(tenant_id=TENANT, von=VON, bis=BIS)

    assert len(db.stmts) == 1
    sql = str(db.stmts[0])
    assert "UNION ALL" in sql
    assert "FROM kolonne_mitglied" in sql and "FROM mitarbeiter" in sql
    # jede Quelle traegt den Mandanten-Filter, auch der Verweis der Zeile auf den Mitarbeiter
    assert sql.count("mitarbeiter.tenant_id = ") == 2
    assert "kolonne_mitglied.tenant_id = " in sql
    assert "kolonne_mitglied.gueltig_von <= " in sql
    assert "kolonne_mitglied.gueltig_bis >= " in sql
    # nur Aktive in aktiven Kolonnen, wie die Matrix sie listet
    assert "FROM kolonne_mitglied JOIN mitarbeiter ON mitarbeiter.id = kolonne_mitglied.user_id" in sql
    assert "mitarbeiter.is_active IS true" in sql
    assert "kolonnen.is_active IS true" in sql
    # die Alt-Spalte nur, wo keine Mitgliedschaftszeile das Fenster regelt
    assert "NOT (EXISTS" in sql
    assert "kolonne_mitglied.user_id = mitarbeiter.id" in sql
    # das Fenster folgt dem Zeitraum, nicht dem heutigen Tag
    assert set(db.stmts[0].compile().params.values()) == {TENANT, VON, BIS}


@pytest.mark.asyncio
async def test_kreis_filtert_und_mengt_doppelte():
    db = Session([(ANTON, SUED), (ANTON, SUED), (NORA, SUED)])

    kreis = await KolonneRepo(db).kolonnenkreis_im_zeitraum(
        tenant_id=TENANT, von=VON, bis=BIS, user_ids=[ANTON, NORA], kolonne_ids=[SUED]
    )

    assert kreis == {ANTON: {SUED}, NORA: {SUED}}
    # beide Grenzen sind an die Abfrage gebunden
    params = db.stmts[0].compile().params
    assert (params["user_id_1"], params["kolonne_id_1"]) == ([ANTON, NORA], [SUED])


# --- Austritt aus der Kolonne ----------------------------------------------


async def _entfernt(mitglied, mitarbeiter):
    session = AsyncMock()
    session.execute = AsyncMock(
        side_effect=[Ergebnis(zeilen=[mitglied]), Ergebnis(zeilen=[mitarbeiter])]
    )
    return await KolonneRepo(session).remove_mitglied(
        tenant_id=TENANT, kolonne_id=mitglied.kolonne_id, user_id=mitglied.user_id
    )


def _ist_entwertet(session, user_id):
    """Das letzte Statement entwertet jede weitere Haupt-Zeile der Person."""
    update_stmt = session.execute.await_args_list[-1].args[0]
    assert str(update_stmt).startswith("UPDATE kolonne_mitglied SET ist_haupt=")
    assert "kolonne_mitglied.ist_haupt IS true" in str(update_stmt)
    params = update_stmt.compile().params
    assert (params["ist_haupt"], params["tenant_id_1"], params["user_id_1"]) == (
        False, TENANT, user_id,
    )


@pytest.mark.asyncio
async def test_austritt_leert_die_altspalte_auch_ohne_haupt():
    """Ohne Mitgliedschaftszeile zaehlt die Alt-Spalte weiter zum Kreis - zeigt
    sie auf die verlassene Kolonne, darf sie nach dem Austritt nicht bleiben."""
    berta = person(BERTA, "Berta Beurlaubt", kolonne_id=SUED)
    mitglied = SimpleNamespace(kolonne_id=SUED, user_id=BERTA, ist_haupt=False)

    entfernt, geleert = await _entfernt(mitglied, berta)

    assert entfernt.ist_haupt is False
    assert geleert is True
    assert berta.kolonne_id is None


@pytest.mark.asyncio
async def test_austritt_aus_der_nebenkolonne_schont_die_hauptkolonne():
    nora = person(NORA, "Nora Neben", kolonne_id=NORD)
    mitglied = SimpleNamespace(kolonne_id=SUED, user_id=NORA, ist_haupt=False)

    _, geleert = await _entfernt(mitglied, nora)

    assert geleert is False
    assert nora.kolonne_id == NORD


@pytest.mark.asyncio
async def test_ohne_kolonne_loescht_die_haupt_zeile():
    """Ohne die Zeile zaehlte die Person trotz geleerter Alt-Spalte weiter zum
    Kolonnenkreis - in der Liste „ohne Kolonne", in Matrix und Pruefung Kollegin."""
    olaf = person(OLAF, "Olaf Ohne", kolonne_id=SUED)
    mitglied = SimpleNamespace(kolonne_id=SUED, user_id=OLAF, ist_haupt=True)
    session = AsyncMock()
    session.execute = AsyncMock(
        side_effect=[Ergebnis(zeilen=[mitglied]), Ergebnis(zeilen=[olaf]), Ergebnis()]
    )

    await KolonneRepo(session).haupt_kolonne_aufheben(tenant_id=TENANT, mitarbeiter=olaf)

    session.delete.assert_awaited_once_with(mitglied)
    assert olaf.kolonne_id is None
    _ist_entwertet(session, OLAF)

    # nur Alt-Spalte (Kolonne von vor der Mitgliedschaftstabelle): nichts zu loeschen
    lotte = person(LOTTE, "Lotte Legacies", kolonne_id=NORD)
    session = AsyncMock()
    session.execute = AsyncMock(return_value=Ergebnis())
    await KolonneRepo(session).haupt_kolonne_aufheben(tenant_id=TENANT, mitarbeiter=lotte)
    session.delete.assert_not_awaited()
    assert lotte.kolonne_id is None


@pytest.mark.asyncio
async def test_ohne_kolonne_entwertet_stehengebliebene_haupt_zeile():
    """Altdaten aus dem frueheren „Ohne Kolonne": Die Alt-Spalte ist leer, die
    Haupt-Zeile der Kolonne blieb stehen (bis #216 wurde nur die Spalte
    geleert). Erneut „Ohne Kolonne" macht auch daraus eine Neben-Mitgliedschaft
    - bliebe sie, bliebe die Person Haupt-Mitglied einer Kolonne, die sie
    verlassen hat."""
    nora = person(NORA, "Nora Neben")
    session = AsyncMock()
    session.execute = AsyncMock(side_effect=[Ergebnis()])

    await KolonneRepo(session).haupt_kolonne_aufheben(tenant_id=TENANT, mitarbeiter=nora)

    session.delete.assert_not_awaited()
    _ist_entwertet(session, NORA)
