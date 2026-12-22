"""Gefuehrter Workflow zum Kolonnenkreis von Kollisionspruefung und Matrix
(GitHub #216) - gegen echtes PostgreSQL und die echten Routen.

Die Matrix zaehlte Kollegen nur ueber die Alt-Spalte mitarbeiter.kolonne_id,
die Kollisionspruefung nur ueber kolonne_mitglied. Wer als Neben-Kolonne
(ist_haupt=false) zugeordnet ist, stand in der Pruefung, aber nicht in der
Matrix; wer nur in der Alt-Spalte steht, umgekehrt. Hier: das Szenario des
Tickets (kolonnenkreis_support), die Gegenrichtung, das Gueltigkeitsfenster,
die Grenzen des Kreises (Ausgeschiedene, deaktivierte Kolonne), die
Zugriffsgrenzen, der Austritt ueber die Kolonnen-Verwaltung, der
Kolonnenfilter der Matrix und „Ohne Kolonne" auch bei Altdaten mit einer
stehengebliebenen Haupt-Zeile.
"""
from uuid import UUID

import pytest

from tests.integration.db_support import TENANT_ID, USER_ID
from tests.integration.kolonnenkreis_support import (
    ALT_1_ID,
    ALT_2_ID,
    ANTRAG_ID,
    FRUEHER_ID,
    FUEHRER_ID,
    HANS_ID,
    KOLLEGE_A_ID,
    KOLLEGE_B_ID,
    MATRIX,
    NEBEN_ID,
    NORD_ID,
    PRUEFUNG,
    SUED_ID,
    SUED_LEUTE,
    VERTRETERIN_ID,
    headers,
    kollisionen,
    namen,
    person,
    szenario_anlegen,
    urlaub,
    zeilennamen,
)
from tests.integration.wave11_support import person_anlegen, run


@pytest.mark.integration
def test_ticket_matrix_und_pruefung_nennen_dieselben(client, auth_headers):
    """/urlaubskonto, Zeitraum 14.-18.12.2026: „Zeitraum pruefen" und die Matrix
    darueber sehen dieselben Kollegen der Kolonne."""
    szenario_anlegen()

    pruefung = client.get(PRUEFUNG, headers=auth_headers)
    matrix = client.get(MATRIX, headers=auth_headers)

    assert pruefung.status_code == 200
    assert matrix.status_code == 200
    # „Zeitraum pruefen" listet die drei Abwesenheiten der Kolonne
    assert sorted(namen(pruefung.json())) == [
        "Anton Abwesend",
        "Berta Beurlaubt",
        "Vera Vertretung",
    ]
    daten = matrix.json()
    # dieselben Kollegen wie die Pruefung, dazu die pruefende Person selbst
    geprueft = {UUID(eintrag["user_id"]) for eintrag in pruefung.json()}
    assert {UUID(zeile["user_id"]) for zeile in daten["zeilen"]} == geprueft | {USER_ID}
    assert kollisionen(daten) == [
        ("2026-12-15", "Kolonne Sued", ["Anton Abwesend", "Berta Beurlaubt"]),
        ("2026-12-16", "Kolonne Sued", ["Anton Abwesend", "Vera Vertretung"]),
    ]
    assert daten["kolonnen"] == [{"id": str(SUED_ID), "name": "Kolonne Sued"}]


@pytest.mark.integration
def test_kolonnenfilter_folgt_der_mitgliedschaft(client, auth_headers_admin):
    """Der Kolonnen-Filter der Matrix findet Mitglieder ohne Haupt-Kolonne,
    und ihre Zeile nennt die Kolonne statt „Verwaltung / ohne Kolonne"."""
    szenario_anlegen()

    antwort = client.get(f"{MATRIX}&kolonne_id={SUED_ID}", headers=auth_headers_admin)

    assert antwort.status_code == 200
    daten = antwort.json()
    assert daten["total_zeilen"] == 4
    assert zeilennamen(daten) == SUED_LEUTE
    assert {zeile["kolonne_name"] for zeile in daten["zeilen"]} == {"Kolonne Sued"}
    # die Alt-Spalte bleibt, was sie ist: die Haupt-Kolonne, hier keine
    assert {zeile["kolonne_id"] for zeile in daten["zeilen"]} == {None}
    assert [k["name"] for k in daten["kolonnen"]] == ["Kolonne Nord", "Kolonne Sued"]


@pytest.mark.integration
def test_mitarbeiter_filtert_die_eigene_kolonne(client, auth_headers):
    szenario_anlegen()

    antwort = client.get(f"{MATRIX}&kolonne_id={SUED_ID}", headers=auth_headers)

    assert antwort.status_code == 200
    assert zeilennamen(antwort.json()) == SUED_LEUTE


@pytest.mark.integration
def test_kolonnenfuehrer_filtert_seine_kolonne_nach_mitgliedschaft(client):
    """Ein Kolonnenfuehrer, der selbst nicht Mitglied seiner Kolonne ist, sieht
    in ihr auch die Mitglieder ohne Haupt-Kolonne; vorher blieb die Auswahl leer.
    Eine andere Kolonne bleibt ihm verwehrt."""
    szenario_anlegen()
    person_anlegen(
        FUEHRER_ID,
        tenant=TENANT_ID,
        email="test.felix@testbetrieb.de",
        name="Felix Fuehrer",
        rolle="kolonnenführer",
    )
    # die Spalte traegt den Umlaut (handgeschriebenes Ausgangsschema)
    run(
        'UPDATE kolonnen SET "kolonnenführer_id" = %s WHERE id = %s',
        [(str(FUEHRER_ID), str(SUED_ID))],
    )
    felix = headers(FUEHRER_ID, "test.felix@testbetrieb.de")

    antwort = client.get(f"{MATRIX}&kolonne_id={SUED_ID}", headers=felix)

    assert antwort.status_code == 200
    assert zeilennamen(antwort.json()) == SUED_LEUTE
    fremd = client.get(f"{MATRIX}&kolonne_id={NORD_ID}", headers=felix)
    assert fremd.status_code == 403


@pytest.mark.integration
def test_ohne_kolonne_nimmt_aus_matrix_und_pruefung(client, auth_headers, auth_headers_admin):
    """Mitarbeiterliste „Ohne Kolonne" (PATCH clear_kolonne): Die Person scheidet
    aus ihrer Haupt-Kolonne aus - vorher nur in der Matrix, in der Pruefung
    zaehlte sie weiter. Die Neben-Kolonne bleibt."""
    szenario_anlegen()
    person(HANS_ID, "Hans Haupt")
    run(
        "INSERT INTO kolonne_mitglied (tenant_id, kolonne_id, user_id, ist_haupt)"
        " VALUES (%s, %s, %s, true)",
        [(str(TENANT_ID), str(SUED_ID), str(HANS_ID))],
    )
    run(
        "INSERT INTO kolonne_mitglied (tenant_id, kolonne_id, user_id) VALUES (%s, %s, %s)",
        [(str(TENANT_ID), str(NORD_ID), str(HANS_ID))],
    )
    run(
        "UPDATE mitarbeiter SET kolonne_id = %s WHERE id = %s",
        [(str(SUED_ID), str(HANS_ID))],
    )
    urlaub(4, HANS_ID, "2026-12-15", "2026-12-16")
    assert "Hans Haupt" in namen(client.get(PRUEFUNG, headers=auth_headers).json())

    antwort = client.patch(
        f"/api/v1/mitarbeiter/{HANS_ID}", json={"clear_kolonne": True}, headers=auth_headers_admin
    )

    assert antwort.status_code == 200
    assert "Hans Haupt" not in namen(client.get(PRUEFUNG, headers=auth_headers).json())
    sued = client.get(f"{MATRIX}&kolonne_id={SUED_ID}", headers=auth_headers_admin)
    assert "Hans Haupt" not in zeilennamen(sued.json())
    nord = client.get(f"{MATRIX}&kolonne_id={NORD_ID}", headers=auth_headers_admin)
    assert zeilennamen(nord.json()) == {"Hans Haupt"}
    # die alte Kolonne ist danach wieder als Haupt-Kolonne zuweisbar: ihre Haupt-Zeile
    # ist weg, es entsteht eine neue
    antwort = client.patch(
        f"/api/v1/mitarbeiter/{HANS_ID}", json={"kolonne_id": str(SUED_ID)}, headers=auth_headers_admin
    )
    assert antwort.status_code == 200
    mitglieder = client.get(f"/api/v1/kolonnen/{SUED_ID}/members", headers=auth_headers_admin)
    assert [(m["name"], m["ist_haupt"]) for m in mitglieder.json() if m["name"] == "Hans Haupt"] == [
        ("Hans Haupt", True)
    ]


@pytest.mark.integration
def test_ohne_kolonne_raeumt_stehengebliebene_haupt_zeile_auf(client, auth_headers_admin):
    """Altdaten: Das fruehere „Ohne Kolonne" leerte nur die Alt-Spalte, die
    Haupt-Zeile blieb stehen. Erneut „Ohne Kolonne" macht daraus eine
    Neben-Mitgliedschaft - Mitglied der Kolonne bleibt die Person. Danach ist eine
    Haupt-Kolonne wieder zuweisbar: die stehengebliebene Haupt-Zeile verletzte den
    eindeutigen Index."""
    szenario_anlegen()
    person(HANS_ID, "Hans Haupt")
    run(
        "INSERT INTO kolonne_mitglied (tenant_id, kolonne_id, user_id, ist_haupt)"
        " VALUES (%s, %s, %s, true)",
        [(str(TENANT_ID), str(NORD_ID), str(HANS_ID))],
    )

    antwort = client.patch(
        f"/api/v1/mitarbeiter/{HANS_ID}", json={"clear_kolonne": True}, headers=auth_headers_admin
    )

    assert antwort.status_code == 200
    mitglieder = client.get(f"/api/v1/kolonnen/{NORD_ID}/members", headers=auth_headers_admin)
    assert [(m["name"], m["ist_haupt"]) for m in mitglieder.json()] == [("Hans Haupt", False)]
    nord = client.get(f"{MATRIX}&kolonne_id={NORD_ID}", headers=auth_headers_admin).json()
    assert zeilennamen(nord) == {"Hans Haupt"}
    antwort = client.patch(
        f"/api/v1/mitarbeiter/{HANS_ID}", json={"kolonne_id": str(SUED_ID)}, headers=auth_headers_admin
    )
    assert antwort.status_code == 200


@pytest.mark.integration
def test_altdaten_zaehlen_in_matrix_und_pruefung(client, auth_headers_admin):
    """Die Gegenrichtung: Kolonnen von vor der Mitgliedschaftstabelle stehen
    nur in mitarbeiter.kolonne_id. Die Matrix kannte sie, die Pruefung nicht."""
    szenario_anlegen()
    for user_id, name in ((ALT_1_ID, "Ludwig Altdaten"), (ALT_2_ID, "Lotte Legacies")):
        person(user_id, name)
        run(
            "UPDATE mitarbeiter SET kolonne_id = %s WHERE id = %s",
            [(str(NORD_ID), str(user_id))],
        )
    urlaub(4, ALT_1_ID, "2026-12-15", "2026-12-16")
    urlaub(5, ALT_2_ID, "2026-12-15", "2026-12-16")
    eigener_antrag = urlaub(6, ALT_1_ID, "2026-12-15", "2026-12-16", status="offen")
    ludwig = headers(ALT_1_ID, "test.ludwig@testbetrieb.de")

    matrix = client.get(MATRIX, headers=auth_headers_admin).json()
    pruefung = client.get(PRUEFUNG, headers=ludwig)
    kontext = client.get(f"/api/v1/antraege/{eigener_antrag}/kontext", headers=ludwig)
    eigene_matrix = client.get(MATRIX, headers=ludwig).json()

    assert ("2026-12-15", "Kolonne Nord", ["Lotte Legacies", "Ludwig Altdaten"]) in kollisionen(matrix)
    assert namen(pruefung.json()) == ["Lotte Legacies"]
    assert namen(kontext.json()["kollisionen"]) == ["Lotte Legacies"]
    assert zeilennamen(eigene_matrix) == {"Ludwig Altdaten", "Lotte Legacies"}


@pytest.mark.integration
def test_mitgliedschaft_vor_dem_zeitraum_geendet(client, auth_headers):
    """Das Gueltigkeitsfenster gilt auf beiden Seiten - auch fuer die Kollegen."""
    szenario_anlegen()
    person(FRUEHER_ID, "Frida Frueher")
    # die Alt-Spalte zeigt weiter auf die Kolonne; die befristete Zeile regelt
    run(
        "UPDATE mitarbeiter SET kolonne_id = %s WHERE id = %s",
        [(str(SUED_ID), str(FRUEHER_ID))],
    )
    run(
        "INSERT INTO kolonne_mitglied (tenant_id, kolonne_id, user_id, gueltig_bis)"
        " VALUES (%s, %s, %s, '2026-12-10')",
        [(str(TENANT_ID), str(SUED_ID), str(FRUEHER_ID))],
    )
    urlaub(7, FRUEHER_ID, "2026-12-15", "2026-12-16")

    pruefung = client.get(PRUEFUNG, headers=auth_headers)
    matrix = client.get(MATRIX, headers=auth_headers)

    assert "Frida Frueher" not in namen(pruefung.json())
    daten = matrix.json()
    assert "Frida Frueher" not in zeilennamen(daten)
    assert all("Frida Frueher" not in k["mitarbeiter_namen"] for k in daten["kollisionen"])


@pytest.mark.integration
def test_ausgeschiedene_zaehlen_nicht(client, auth_headers):
    """Kontrolle der Grenze: Wer ausgeschieden ist, fehlt in Pruefung und Matrix
    gleichermaassen - sonst listet die Pruefung eine Abwesenheit, die die Matrix
    gar nicht zeigt."""
    szenario_anlegen()
    run("UPDATE mitarbeiter SET is_active = false WHERE id = %s", [(str(KOLLEGE_A_ID),)])

    pruefung = client.get(PRUEFUNG, headers=auth_headers)
    daten = client.get(MATRIX, headers=auth_headers).json()

    assert namen(pruefung.json()) == ["Vera Vertretung", "Berta Beurlaubt"]
    assert "Anton Abwesend" not in zeilennamen(daten)


@pytest.mark.integration
def test_deaktivierte_kolonne_bildet_keine_kollision(client, auth_headers_admin):
    """Eine deaktivierte Kolonne ist kein Team mehr: ihre Mitglieder zaehlen nur
    ueber ihre uebrigen Kolonnen - vorher standen ihre Abwesenheiten als "Team"
    weiter in der Liste."""
    szenario_anlegen()
    run(
        "UPDATE mitarbeiter SET kolonne_id = %s WHERE id IN (%s, %s, %s)",
        [(str(SUED_ID), str(KOLLEGE_A_ID), str(KOLLEGE_B_ID), str(VERTRETERIN_ID))],
    )
    run("UPDATE kolonnen SET is_active = false WHERE id = %s", [(str(SUED_ID),)])

    daten = client.get(MATRIX, headers=auth_headers_admin).json()

    assert kollisionen(daten) == []
    # die Admin wählt weiter unter allen aktiven Kolonnen
    assert daten["kolonnen"] == [{"id": str(NORD_ID), "name": "Kolonne Nord"}]
    assert {zeile["kolonne_name"] for zeile in daten["zeilen"]} == {None}


@pytest.mark.integration
def test_nebenkolonne_zaehlt_in_jeder_kolonne(client, auth_headers_admin):
    """Eine Person in zwei Kolonnen kollidiert in jeder, in der an dem Tag
    sonst jemand fehlt."""
    szenario_anlegen()
    person(NEBEN_ID, "Nora Neben")
    person(ALT_2_ID, "Lotte Legacies")
    run(
        "UPDATE mitarbeiter SET kolonne_id = %s WHERE id IN (%s, %s)",
        [(str(NORD_ID), str(NEBEN_ID), str(ALT_2_ID))],
    )
    run(
        "INSERT INTO kolonne_mitglied (tenant_id, kolonne_id, user_id, ist_haupt)"
        " VALUES (%s, %s, %s, true), (%s, %s, %s, false)",
        [
            (
                str(TENANT_ID), str(NORD_ID), str(NEBEN_ID),
                str(TENANT_ID), str(SUED_ID), str(NEBEN_ID),
            )
        ],
    )
    urlaub(8, NEBEN_ID, "2026-12-15", "2026-12-16")
    urlaub(9, ALT_2_ID, "2026-12-15", "2026-12-16")

    daten = client.get(MATRIX, headers=auth_headers_admin).json()

    assert kollisionen(daten) == [
        ("2026-12-15", "Kolonne Nord", ["Lotte Legacies", "Nora Neben"]),
        ("2026-12-15", "Kolonne Sued", ["Anton Abwesend", "Berta Beurlaubt", "Nora Neben"]),
        ("2026-12-16", "Kolonne Nord", ["Lotte Legacies", "Nora Neben"]),
        ("2026-12-16", "Kolonne Sued", ["Anton Abwesend", "Nora Neben", "Vera Vertretung"]),
    ]
    nora = next(zeile for zeile in daten["zeilen"] if zeile["name"] == "Nora Neben")
    assert (nora["kolonne_id"], nora["kolonne_name"]) == (str(NORD_ID), "Kolonne Nord")


@pytest.mark.integration
def test_kolonnenfilter_zaehlt_nur_diese_kolonne(client, auth_headers_admin):
    """Mit Kolonnenfilter listet die Matrix nur die Kollisionen dieser Kolonne.
    Berta und Nora fehlen am 15.12. auch in Kolonne Nord, die Admin hat aber
    Sued gewaehlt - so fuehrte es die Matrix schon vor #216 auf."""
    szenario_anlegen()
    person(NEBEN_ID, "Nora Neben")
    run(
        "UPDATE mitarbeiter SET kolonne_id = %s WHERE id IN (%s, %s)",
        [(str(NORD_ID), str(KOLLEGE_B_ID), str(NEBEN_ID))],
    )
    run(
        "INSERT INTO kolonne_mitglied (tenant_id, kolonne_id, user_id, ist_haupt)"
        " VALUES (%s, %s, %s, true), (%s, %s, %s, false)",
        [
            (
                str(TENANT_ID), str(NORD_ID), str(NEBEN_ID),
                str(TENANT_ID), str(SUED_ID), str(NEBEN_ID),
            )
        ],
    )
    urlaub(8, NEBEN_ID, "2026-12-15", "2026-12-16")

    sued = client.get(f"{MATRIX}&kolonne_id={SUED_ID}", headers=auth_headers_admin).json()
    ohne = client.get(MATRIX, headers=auth_headers_admin).json()

    # ohne Filter zaehlt Nora in beiden Kolonnen
    assert ("2026-12-15", "Kolonne Nord", ["Berta Beurlaubt", "Nora Neben"]) in kollisionen(ohne)
    assert kollisionen(sued) == [
        ("2026-12-15", "Kolonne Sued", ["Anton Abwesend", "Berta Beurlaubt", "Nora Neben"]),
        ("2026-12-16", "Kolonne Sued", ["Anton Abwesend", "Nora Neben", "Vera Vertretung"]),
    ]
    # das Etikett nennt weiter die Haupt-Kolonne
    nora = next(zeile for zeile in sued["zeilen"] if zeile["name"] == "Nora Neben")
    assert (nora["kolonne_id"], nora["kolonne_name"]) == (str(NORD_ID), "Kolonne Nord")


@pytest.mark.integration
def test_mitarbeiter_matrix_ohne_fremde_kolonnen(client, auth_headers):
    """Kontrolle der Grenze: Die Zugehoerigkeit ueber die Mitgliedschaft weitet
    den Blick nicht auf andere Kolonnen; fremde Krankheit bleibt maskiert."""
    szenario_anlegen()
    person(ALT_2_ID, "Lotte Legacies")
    # Berta und Anton gehoeren zusaetzlich zu Kolonne Nord (Alt-Spalte bzw. Mitgliedschaft)
    run(
        "UPDATE mitarbeiter SET kolonne_id = %s WHERE id IN (%s, %s)",
        [(str(NORD_ID), str(ALT_2_ID), str(KOLLEGE_B_ID))],
    )
    run(
        "INSERT INTO kolonne_mitglied (tenant_id, kolonne_id, user_id)"
        " VALUES (%s, %s, %s)",
        [(str(TENANT_ID), str(NORD_ID), str(KOLLEGE_A_ID))],
    )
    run(
        "INSERT INTO antrag (id, tenant_id, user_id, typ, status, von_datum, bis_datum)"
        " VALUES (%s, %s, %s, 'krank', 'genehmigt', '2026-12-17', '2026-12-17')",
        [(str(UUID(int=ANTRAG_ID.int + 9)), str(TENANT_ID), str(KOLLEGE_A_ID))],
    )

    fremde_kolonne = client.get(f"{MATRIX}&kolonne_id={NORD_ID}", headers=auth_headers)
    daten = client.get(MATRIX, headers=auth_headers).json()

    assert fremde_kolonne.status_code == 403
    assert "Lotte Legacies" not in zeilennamen(daten)
    assert daten["kolonnen"] == [{"id": str(SUED_ID), "name": "Kolonne Sued"}]
    # am 15.12. fehlen Berta und Anton auch in Kolonne Nord: fuer die Mitarbeiterin
    # zaehlt nur die eigene Kolonne, auch im Etikett
    assert {k["kolonne_name"] for k in daten["kollisionen"]} == {"Kolonne Sued"}
    assert {z["kolonne_name"] for z in daten["zeilen"]} == {"Kolonne Sued"}
    # Kolonne Nord ist Bertas Haupt-Kolonne, geht die Mitarbeiterin aber nichts an
    berta = next(zeile for zeile in daten["zeilen"] if zeile["name"] == "Berta Beurlaubt")
    assert berta["kolonne_id"] is None
    anton = next(zeile for zeile in daten["zeilen"] if zeile["name"] == "Anton Abwesend")
    krank = next(eintrag for eintrag in anton["eintraege"] if eintrag["von_datum"] == "2026-12-17")
    assert krank["typ"] == "abwesend" and krank["grund"] is None


@pytest.mark.integration
def test_austritt_gilt_in_matrix_und_pruefung(client, auth_headers, auth_headers_admin):
    """Der Ablauf mit Abhaengigkeit: Die Admin entfernt Berta ueber die
    Kolonnen-Verwaltung aus Kolonne Sued. Die Alt-Spalte ihres Stamms zeigt noch
    auf die Kolonne - fuer Matrix und Pruefung gehoert sie trotzdem nicht mehr
    dazu, Anton bleibt."""
    szenario_anlegen()
    run(
        "UPDATE mitarbeiter SET kolonne_id = %s WHERE id = %s",
        [(str(SUED_ID), str(KOLLEGE_B_ID))],
    )

    antwort = client.delete(
        f"/api/v1/kolonnen/{SUED_ID}/members/{KOLLEGE_B_ID}", headers=auth_headers_admin
    )

    assert antwort.status_code == 204
    assert namen(client.get(PRUEFUNG, headers=auth_headers).json()) == [
        "Vera Vertretung",
        "Anton Abwesend",
    ]
    daten = client.get(f"{MATRIX}&kolonne_id={SUED_ID}", headers=auth_headers_admin).json()
    assert zeilennamen(daten) == SUED_LEUTE - {"Berta Beurlaubt"}
    assert all("Berta Beurlaubt" not in k["mitarbeiter_namen"] for k in daten["kollisionen"])
