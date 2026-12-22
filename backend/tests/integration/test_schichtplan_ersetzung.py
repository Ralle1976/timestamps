"""Identical shift assignment replaces the storniert row instead of failing
with 500 (GitHub #232). Guided workflow over the real API and PostgreSQL:
create and re-create, plan, exception with and without a shift, swap forward
and back, swap collision - plus two races between concurrent requests and the
migration path from the old table-wide constraint. CI does not run this
directory."""
import importlib.util
import threading
import time
from pathlib import Path

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError

from app.core.limiter import limiter
from tests.integration.db_support import (
    ADMIN_ID, OTHER_USER_ID, TENANT_ID, USER_ID, connect, database_url,
)

pytestmark = pytest.mark.integration

API = "/api/v1"
MELDUNG = "bereits zugeordnet"
ALT = "unique_schicht_zuordnung_tenant_user_tag_def"
NEU = "unique_schicht_zuordnung_aktiv_tenant_user_tag_def"
ERSETZT = "storniert_durch_ersetzung"
VERSIONS = Path(__file__).resolve().parents[2] / "migrations" / "versions"


@pytest.fixture(autouse=True)
def _limiter_leeren():
    limiter.reset()


@pytest.fixture
def schichten(client, auth_headers_admin):
    """Two shift definitions of the tenant: Frueh and Spaet."""
    ids = {}
    for code, name, art, von, bis in (
        ("F", "Frueh", "frueh", "06:00:00", "14:00:00"),
        ("S", "Spaet", "spaet", "14:00:00", "22:00:00"),
    ):
        antwort = client.post(
            f"{API}/schichtplan/definitionen", headers=auth_headers_admin,
            json={"code": code, "name": name, "schichtart": art,
                  "start_zeit": von, "ende_zeit": bis},
        )
        assert antwort.status_code == 201, antwort.text
        ids[code] = antwort.json()["id"]
    return auth_headers_admin, ids["F"], ids["S"]


def _sql(anweisung, werte=(), *, zeilen=False):
    """Runs a statement as the table owner, outside the app's session."""
    conn = connect()
    conn.autocommit = True
    try:
        with conn.cursor() as cur:
            cur.execute(anweisung, tuple(str(w) for w in werte))
            return cur.fetchall() if zeilen else None
    finally:
        conn.close()


def _zeilen(user_id, datum):
    """type, cancelled, storno reason and definition of one person on one day."""
    return _sql(
        "SELECT typ, is_storniert, storno_grund, schicht_definition_id::text"
        " FROM schicht_zuordnungen"
        " WHERE tenant_id = %s AND user_id = %s AND datum = %s ORDER BY created_at, id",
        (TENANT_ID, user_id, datum), zeilen=True,
    )


def _ersetzt():
    """The cancelled predecessor every audit entry names, in order."""
    return [
        w["zuordnung_id"] for _, w in _sql(
            "SELECT aktion, alt_wert FROM audit_log"
            " WHERE tenant_id = %s AND entitaet_typ = 'schicht_zuordnung'"
            " ORDER BY sequence_number",
            (TENANT_ID,), zeilen=True,
        ) if w
    ]


def _zuordnung(client, kopf, user_id, datum, definition, **mehr):
    return client.post(
        f"{API}/schichtplan/zuordnungen", headers=kopf,
        json={"user_id": str(user_id), "datum": datum,
              "schicht_definition_id": str(definition) if definition else None, **mehr},
    )


def _tausch(client, kopf, zuordnung_id, neuer_user_id, **mehr):
    return client.post(
        f"{API}/schichtplan/tausche", headers=kopf,
        json={"zuordnung_id": str(zuordnung_id), "neuer_user_id": str(neuer_user_id), **mehr},
    )


# === Gefuehrter Workflow =====================================================


def test_gleiche_zuordnung_ersetzt_statt_500(client, schichten):
    kopf, f_id, s_id = schichten
    tag = "2031-03-03"

    erste = _zuordnung(client, kopf, USER_ID, tag, f_id, grund="Erster Versuch")
    assert erste.status_code == 201, erste.text
    assert erste.json()["ersetzt_zuordnung_id"] is None

    # Der Fall aus dem Ticket: dieselbe Zuordnung ein zweites Mal, ohne force.
    zweite = _zuordnung(client, kopf, USER_ID, tag, f_id, grund="Erneut geplant")
    assert zweite.status_code == 201, zweite.text
    assert zweite.json()["id"] != erste.json()["id"]
    assert zweite.json()["ersetzt_zuordnung_id"] == erste.json()["id"]

    dritte = _zuordnung(client, kopf, USER_ID, tag, f_id, grund="Dritter Anlauf")
    assert dritte.status_code == 201, dritte.text
    assert dritte.json()["ersetzt_zuordnung_id"] == zweite.json()["id"]
    assert _zeilen(USER_ID, tag) == [
        ("manuell", True, "Ersetzt durch neue Zuordnung (manuell)", str(f_id)),
        ("manuell", True, "Ersetzt durch neue Zuordnung (manuell)", str(f_id)),
        ("manuell", False, None, str(f_id)),
    ]

    # Eine andere Schicht am selben Tag bleibt nebenbei stehen.
    spaet = _zuordnung(client, kopf, USER_ID, tag, s_id, grund="zweite Schicht", force=True)
    assert spaet.status_code == 201, spaet.text
    assert spaet.json()["ersetzt_zuordnung_id"] is None
    plan = client.get(f"{API}/schichtplan/plan", headers=kopf, params={"von": tag, "bis": tag})
    assert plan.status_code == 200, plan.text
    aktiv = [z for z in plan.json()["zuordnungen"] if z["user_id"] == str(USER_ID)]
    assert sorted(z["schicht_definition_id"] for z in aktiv) == sorted([str(f_id), str(s_id)])

    # Eine Ausnahme mit Schicht nimmt an der Ersetzung teil, eine ohne ersetzt wie bisher.
    ausnahme = _zuordnung(client, kopf, USER_ID, "2031-03-06", f_id, typ="ausnahme", grund="Ausnahme")
    erneut = _zuordnung(client, kopf, USER_ID, "2031-03-06", f_id, typ="ausnahme", grund="Ausnahme neu")
    assert erneut.status_code == 201, erneut.text
    assert erneut.json()["ersetzt_zuordnung_id"] == ausnahme.json()["id"]
    frei = _zuordnung(client, kopf, USER_ID, "2031-03-07", None, typ="ausnahme", grund="frei")
    frei_neu = _zuordnung(client, kopf, USER_ID, "2031-03-07", None, typ="ausnahme", grund="frei")
    assert frei_neu.status_code == 201, frei_neu.text
    assert frei_neu.json()["ersetzt_zuordnung_id"] == frei.json()["id"]

    # Tausch hin und zurueck: die Rueckuebernahme lief vorher in den alten Constraint.
    ausgang = _zuordnung(client, kopf, USER_ID, "2031-03-11", f_id, grund="Tausch-Ausgang")
    assert ausgang.status_code == 201, ausgang.text
    zu_kollege = _tausch(client, kopf, ausgang.json()["id"], OTHER_USER_ID, grund="Uebernahme")
    assert zu_kollege.status_code == 201, zu_kollege.text
    zurueck = _tausch(client, kopf, zu_kollege.json()["id"], USER_ID, grund="zurueck")
    assert zurueck.status_code == 201, zurueck.text
    assert _zeilen(USER_ID, "2031-03-11") == [
        ("manuell", True, "Tausch an anderen Mitarbeiter", str(f_id)),
        ("tausch", False, None, str(f_id)),
    ]
    assert _zeilen(OTHER_USER_ID, "2031-03-11") == [
        ("tausch", True, "Tausch an anderen Mitarbeiter", str(f_id)),
    ]

    # Tausch auf jemanden, der die Schicht schon hat: 409 statt 500, nichts geschrieben.
    original = _zuordnung(client, kopf, USER_ID, "2031-03-12", f_id, grund="Kollision")
    assert original.status_code == 201, original.text
    schon = _zuordnung(client, kopf, OTHER_USER_ID, "2031-03-12", f_id, grund="hat sie schon")
    assert schon.status_code == 201, schon.text
    vorher = _ersetzt()

    kollision = _tausch(client, kopf, original.json()["id"], OTHER_USER_ID, grund="Kollision")

    assert kollision.status_code == 409, kollision.text
    assert MELDUNG in kollision.text
    assert _ersetzt() == vorher
    assert _zeilen(USER_ID, "2031-03-12") == [("manuell", False, None, str(f_id))]
    assert _zeilen(OTHER_USER_ID, "2031-03-12") == [("manuell", False, None, str(f_id))]

    # Die Kette der stornierten Vorgaengerinnen im Audit, in Reihenfolge.
    assert vorher == [
        erste.json()["id"], zweite.json()["id"], ausnahme.json()["id"], frei.json()["id"],
        ausgang.json()["id"], zu_kollege.json()["id"],
    ]


# === Race ====================================================================


def _wartet_auf_anderes_transaktionsende(timeout=10):
    """True once a backend waits for another transaction, as the request does
    while the blocker's row is uncommitted."""
    bis = time.monotonic() + timeout
    while time.monotonic() < bis:
        conn = connect()
        conn.autocommit = True
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT count(*) FROM pg_locks WHERE NOT granted")
                if cur.fetchone()[0]:
                    return True
        finally:
            conn.close()
        time.sleep(0.05)
    return False


def test_zwei_gleichzeitig_eine_gewinnt(client, schichten):
    kopf, f_id, _ = schichten
    tag = "2031-03-11"

    # Der Insert eines zweiten Planers, noch nicht committet: die Anfrage
    # sieht die Zeile beim Lesen nicht und trifft sie nur im Unique-Index.
    blocker = connect()
    blocker.autocommit = False
    with blocker.cursor() as cur:
        cur.execute(
            "INSERT INTO schicht_zuordnungen"
            " (tenant_id, user_id, datum, schicht_definition_id, typ, created_by)"
            " VALUES (%s, %s, %s, %s, 'manuell', %s)",
            (str(TENANT_ID), str(USER_ID), tag, str(f_id), str(ADMIN_ID)),
        )

    ergebnis = {}

    def anfrage():
        try:
            ergebnis["antwort"] = _zuordnung(client, kopf, USER_ID, tag, f_id, grund="Race")
        except BaseException as exc:  # pragma: no cover - nur bei kaputtem Test
            ergebnis["fehler"] = exc

    thread = threading.Thread(target=anfrage)
    thread.start()
    try:
        ergebnis["wartet"] = _wartet_auf_anderes_transaktionsende()
        blocker.commit()
    finally:
        blocker.close()
    thread.join(timeout=30)

    assert "fehler" not in ergebnis, ergebnis.get("fehler")
    assert ergebnis["wartet"], "die Anfrage hat nicht auf die offene Transaktion gewartet"
    antwort = ergebnis["antwort"]
    assert antwort.status_code == 409, antwort.text
    assert MELDUNG in antwort.text
    assert _ersetzt() == []
    assert _zeilen(USER_ID, tag) == [("manuell", False, None, str(f_id))]


def test_zweiter_tausch_verliert(client, schichten):
    """Two swaps of the same original to different people: only the first one
    wins. Its storno is not committed yet when the second reads - without the
    row lock both got 201 and the shift had two holders."""
    kopf, f_id, _ = schichten
    tag = "2031-03-13"

    original = _zuordnung(client, kopf, USER_ID, tag, f_id, grund="Sperre")
    assert original.status_code == 201, original.text

    # Der Storno des ersten Tauschs, noch nicht committet: haelt die Zeile.
    erster = connect()
    erster.autocommit = False
    with erster.cursor() as cur:
        cur.execute(
            "UPDATE schicht_zuordnungen SET is_storniert = true"
            " WHERE tenant_id = %s AND id = %s",
            (str(TENANT_ID), original.json()["id"]),
        )

    ergebnis = {}

    def anfrage():
        try:
            ergebnis["antwort"] = _tausch(
                client, kopf, original.json()["id"], OTHER_USER_ID, grund="zu spaet"
            )
        except BaseException as exc:  # pragma: no cover - nur bei kaputtem Test
            ergebnis["fehler"] = exc

    thread = threading.Thread(target=anfrage)
    thread.start()
    try:
        ergebnis["wartet"] = _wartet_auf_anderes_transaktionsende()
        erster.commit()
    finally:
        erster.close()
    thread.join(timeout=30)

    assert "fehler" not in ergebnis, ergebnis.get("fehler")
    assert ergebnis["wartet"], "die Anfrage hat nicht auf die offene Transaktion gewartet"
    antwort = ergebnis["antwort"]
    assert antwort.status_code == 400, antwort.text
    assert "storniert" in antwort.text
    assert _zeilen(USER_ID, tag) == [("manuell", True, None, str(f_id))]
    assert _zeilen(OTHER_USER_ID, tag) == []
    assert _ersetzt() == []


# === Migrationspfad ==========================================================


def test_migration_vom_alten_constraint(schichten):
    """On real PostgreSQL from the table-wide constraint to the partial index
    and back, in one transaction that is rolled back at the end."""
    _, f_id, _ = schichten
    treffer = sorted(VERSIONS.glob("f2a3b4c5d6e7_*.py"))
    spec = importlib.util.spec_from_file_location("schichtplan_ersetzung_migration", treffer[0])
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)

    url = database_url().replace("postgresql+asyncpg://", "postgresql://")
    engine = create_engine(url)
    einfuegen = text(
        "INSERT INTO schicht_zuordnungen"
        " (tenant_id, user_id, datum, schicht_definition_id, typ, is_storniert, created_by)"
        " VALUES (:t, :u, '2031-03-03', :d, 'manuell', :s, :c)"
    )
    zeile = dict(t=str(TENANT_ID), u=str(USER_ID), d=str(f_id), c=str(ADMIN_ID))
    constraint = text("SELECT count(*) FROM pg_constraint WHERE conname = :n")
    indexdef = text("SELECT indexdef FROM pg_indexes WHERE indexname = :n")

    with engine.connect() as conn:
        trans = conn.begin()
        try:
            # Der aufgesetzten DB steckt der Index schon: Frisch-Installation wie Upgrade.
            assert conn.execute(indexdef, {"n": NEU}).scalar().endswith("WHERE (is_storniert = false)")

            conn.execute(text(f"DROP INDEX IF EXISTS {NEU}"))
            conn.execute(text(f"ALTER TABLE schicht_zuordnungen ADD CONSTRAINT {ALT} UNIQUE (tenant_id, user_id, datum, schicht_definition_id)"))
            conn.execute(einfuegen, {**zeile, "s": True})
            with pytest.raises(IntegrityError), conn.begin_nested():
                conn.execute(einfuegen, {**zeile, "s": False})  # alte Welt: der Storno blockiert

            with Operations.context(MigrationContext.configure(conn)):
                migration.upgrade()
                migration.upgrade()  # idempotent

            assert conn.execute(constraint, {"n": ALT}).scalar() == 0
            assert conn.execute(indexdef, {"n": NEU}).scalar().endswith("WHERE (is_storniert = false)")
            conn.execute(einfuegen, {**zeile, "s": False})  # jetzt ersetzt er
            with pytest.raises(IntegrityError, match=NEU), conn.begin_nested():
                conn.execute(einfuegen, {**zeile, "s": False})  # eine zweite aktive Zeile nicht

            with Operations.context(MigrationContext.configure(conn)), pytest.raises(RuntimeError, match=ALT):
                migration.downgrade()
            assert conn.execute(indexdef, {"n": NEU}).scalar()  # der Index ueberlebt die Weigerung

            conn.execute(text("DELETE FROM schicht_zuordnungen WHERE tenant_id = :t"), {"t": str(TENANT_ID)})
            with Operations.context(MigrationContext.configure(conn)):
                migration.downgrade()

            assert conn.execute(indexdef, {"n": NEU}).scalar() is None
            assert conn.execute(constraint, {"n": ALT}).scalar() == 1
        finally:
            trans.rollback()
    engine.dispose()
