"""
Unit-Tests fuer den GDPR-Export-Strangler (app/services/gdpr_export.py,
app/repositories/gdpr_repo.py).

Deckt ab:
- collect_user_data liefert befuellte Strukturen (keine stillen Leer-Exports)
- ORM-Spalten-Mappings (is_active, user_id, dauer_stunden, genehmigt_von,
  deutsche audit_log-Felder, Auftrag.name statt Phantom-bezeichnung)
- Identity-Aufloesung (JWT-sub-Fallback) inkl. ValueError bei fehlendem Profil
- tenant_id-Filter in allen Repo-Queries
- gps_consents: echte Records aus gps_consent (Consent-Persistenz Phase 3)

AsyncMock-Session-Muster wie test_arbzg_service.py (Repo bzw. Session
gemockt, keine echte DB).
"""
from datetime import date, datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from sqlalchemy.dialects import postgresql

from app.models.gdpr_schemas import GDPRDataCategory
from app.repositories.gdpr_repo import GDPRRepo
from app.services.gdpr_export import GDPRExportService

TENANT = uuid4()
MITARBEITER_ID = uuid4()
AUTH_USER_ID = uuid4()  # JWT-sub (legacy external auth_user_id), differing deliberately

UTC = timezone.utc
TS = datetime(2026, 11, 18, 8, 30, tzinfo=UTC)


# === Fixtures / Stub-Builder (Spaltennamen wie im ORM) ===


def mitarbeiter_stub():
    return SimpleNamespace(
        id=MITARBEITER_ID,
        tenant_id=TENANT,
        personalnummer="PN-42",
        vorname="Anna",
        nachname="Bauer",
        email="anna@example.com",
        telefon="+49 170 000000",
        rolle="mitarbeiter",
        kolonne_id=uuid4(),
        kolonne=SimpleNamespace(name="Kolonne Nord"),
        is_active=True,
        created_at=TS,
        updated_at=TS,
    )


def zeiteintrag_stub(auftrag=None, kolonne=None, timestamp_gerundet=None):
    ts = datetime(2026, 11, 18, 7, 58, tzinfo=UTC)
    return SimpleNamespace(
        id=uuid4(),
        timestamp=ts,
        effective_timestamp=timestamp_gerundet or ts,
        typ="kommen",
        notiz="Baustelle A",
        auftrag_id=auftrag.id if auftrag else None,
        auftrag=auftrag,
        kolonne_id=kolonne.id if kolonne else None,
        kolonne=kolonne,
        gps_lat=Decimal("52.52000000"),
        gps_lng=Decimal("13.40500000"),
        created_at=TS,
    )


def antrag_stub(genehmiger=None):
    return SimpleNamespace(
        id=uuid4(),
        typ="urlaub",
        von_datum=date(2026, 12, 24),
        bis_datum=date(2026, 12, 27),
        dauer_stunden=Decimal("8.00"),
        grund="Weihnachten",
        status="genehmigt",
        genehmigt_von=genehmiger.id if genehmiger else None,
        genehmiger=genehmiger,
        genehmigt_am=TS,
        ablehnungsgrund=None,
        created_at=TS,
        updated_at=TS,
    )


def arbeitszeitkonto_stub():
    return SimpleNamespace(
        id=uuid4(),
        monat=date(2026, 11, 1),
        soll_stunden=Decimal("160.00"),
        ist_stunden=Decimal("170.50"),
        ueberstunden=Decimal("10.50"),
        urlaub_stunden=Decimal("24.00"),
        krank_stunden=Decimal("8.00"),
        created_at=TS,
    )


def audit_log_stub():
    return SimpleNamespace(
        id=uuid4(),
        timestamp=TS,
        aktion="clockin",
        entitaet_typ="zeiteintrag",
        entitaet_id=uuid4(),
        neuer_wert={"typ": "kommen"},
        ip_adresse="10.0.0.1",
        user_agent="test-agent",
    )


def urlaubskonto_stub():
    return SimpleNamespace(
        id=uuid4(),
        jahr=2026,
        jahresanspruch_tage=Decimal("30.0"),
        uebertrag_tage=Decimal("2.5"),
        eintrittsdatum=None,
        austrittsdatum=None,
        verfallen_am=date(2027, 3, 31),
        verreichte_tage_snapshot=Decimal("5.0"),
        vertreter_id=None,
        notiz="Resturlaub aus 2025",
        created_at=TS,
        updated_at=TS,
    )


def konto_bewegung_stub(konto_typ="urlaub", betrag="2.00", grund="Übertrag"):
    return SimpleNamespace(
        id=uuid4(),
        konto_typ=konto_typ,
        vorgangsart="uebertrag" if konto_typ == "urlaub" else "korrektur",
        betrag=Decimal(betrag),
        periode_jahr=2026,
        periode_monat=3,
        gueltig_am=date(2026, 3, 15),
        grund=grund,
        storniert_bewegung_id=None,
        created_at=TS,
    )


def repo_mock(
    mitarbeiter=None,
    zeiterfassung=(),
    antraege=(),
    konten=(),
    urlaubskonten=(),
    konto_bewegungen=(),
    audit_logs=(),
    gps_consents=(),
    resolved_id=MITARBEITER_ID,
):
    return SimpleNamespace(
        resolve_mitarbeiter_id=AsyncMock(return_value=resolved_id),
        get_mitarbeiter=AsyncMock(return_value=mitarbeiter),
        list_zeiteintraege=AsyncMock(return_value=list(zeiterfassung)),
        list_antraege=AsyncMock(return_value=list(antraege)),
        list_arbeitszeitkonto=AsyncMock(return_value=list(konten)),
        list_urlaubskonten=AsyncMock(return_value=list(urlaubskonten)),
        list_konto_bewegungen=AsyncMock(return_value=list(konto_bewegungen)),
        list_audit_log=AsyncMock(return_value=list(audit_logs)),
        list_gps_consents=AsyncMock(return_value=list(gps_consents)),
    )


# === Service: befuellte Strukturen + Spalten-Mappings ===


async def test_collect_liefert_befuellte_strukturen():
    auftrag = SimpleNamespace(id=uuid4(), name="Auftrag Alpha")
    kolonne = SimpleNamespace(id=uuid4(), name="Kolonne Nord")
    genehmiger = SimpleNamespace(
        id=uuid4(), vorname="Chefin", nachname="Kolonne",
        name="Chefin Kolonne", full_name="Chefin Kolonne",
    )
    repo = repo_mock(
        mitarbeiter=mitarbeiter_stub(),
        zeiterfassung=[zeiteintrag_stub(auftrag=auftrag, kolonne=kolonne)],
        antraege=[antrag_stub(genehmiger=genehmiger)],
        konten=[arbeitszeitkonto_stub()],
        audit_logs=[audit_log_stub()],
    )
    service = GDPRExportService(db=MagicMock())
    service.repo = repo

    data = await service.collect_user_data(
        user_id=MITARBEITER_ID, tenant_id=TENANT
    )

    # Stammdaten
    assert data.stammdaten is not None
    assert data.stammdaten.aktiv is True  # is_active -> aktiv
    assert data.stammdaten.kolonne_name == "Kolonne Nord"
    assert data.stammdaten.vorname == "Anna"

    # Zeiterfassung: Auftrag.name (ORM-Spalte), nicht Phantom-bezeichnung
    eintrag = data.zeiterfassung[0]
    assert eintrag.auftrag_name == "Auftrag Alpha"
    assert eintrag.kolonne_name == "Kolonne Nord"
    assert eintrag.gps_lat == pytest.approx(52.52)  # Decimal -> float

    # Antraege: dauer_stunden -> anzahl_tage, genehmiger aufgeloest
    antrag = data.antraege[0]
    assert antrag.anzahl_tage == pytest.approx(8.0)
    assert antrag.genehmigt_von_name is not None
    assert antrag.von_datum == datetime(2026, 12, 24, 0, 0)  # date -> datetime

    # Arbeitszeitkonto: monat konvertiert, kumuliert ehrlich 0 (kein DB-Feld)
    konto = data.arbeitszeitkonto[0]
    assert konto.monat == datetime(2026, 11, 1, 0, 0)
    assert konto.ueberstunden == pytest.approx(10.5)
    assert konto.ueberstunden_kumuliert == 0.0

    # Audit-Log: deutsche Felder auf Schema gemappt
    log = data.audit_log[0]
    assert log.action == "clockin"
    assert log.resource_type == "zeiteintrag"
    assert log.details == {"typ": "kommen"}
    assert log.ip_address == "10.0.0.1"

    # Statistiken konsistent mit Listen (keine stillen Leer-Exports)
    assert data.total_time_entries == 1
    assert data.total_leave_requests == 1
    assert data.total_audit_entries == 1


async def test_collect_ohne_daten_liefert_leere_aber_gueltige_strukturen():
    """Ehrlich leere DB -> leere Listen, stammdaten bleibt gefuellt."""
    repo = repo_mock(mitarbeiter=mitarbeiter_stub())
    service = GDPRExportService(db=MagicMock())
    service.repo = repo

    data = await service.collect_user_data(
        user_id=MITARBEITER_ID, tenant_id=TENANT
    )
    assert data.stammdaten is not None
    assert data.zeiterfassung == []
    assert data.antraege == []
    assert data.total_time_entries == 0


# === Service: Identity-Aufloesung ===


async def test_identity_jwt_sub_wird_auf_mitarbeiter_id_aufgeloest():
    """Router-Pfad liefert mitarbeiter.id; Scripts koennen noch JWT-sub reichen."""
    repo = repo_mock(mitarbeiter=mitarbeiter_stub(), resolved_id=MITARBEITER_ID)
    service = GDPRExportService(db=MagicMock())
    service.repo = repo

    data = await service.collect_user_data(
        user_id=AUTH_USER_ID, tenant_id=TENANT
    )

    repo.resolve_mitarbeiter_id.assert_awaited_once_with(AUTH_USER_ID, TENANT)
    # Alle Queries laufen auf der aufgeloesten Mitarbeiter-ID
    repo.get_mitarbeiter.assert_awaited_once_with(MITARBEITER_ID, TENANT)
    repo.list_zeiteintraege.assert_awaited_once_with(
        MITARBEITER_ID, TENANT, None, None
    )
    assert data.user_id == MITARBEITER_ID


async def test_identity_ohne_profil_raise_valueerror():
    repo = repo_mock(resolved_id=None)
    service = GDPRExportService(db=MagicMock())
    service.repo = repo

    with pytest.raises(ValueError, match="Kein Mitarbeiter-Profil"):
        await service.collect_user_data(user_id=AUTH_USER_ID, tenant_id=TENANT)
    repo.get_mitarbeiter.assert_not_awaited()


async def test_stammdaten_verschwunden_nach_resolve_raise_valueerror():
    """Race Condition: Resolve trifft, Stammdaten-Query nicht -> kein None-Export."""
    repo = repo_mock(mitarbeiter=None)
    service = GDPRExportService(db=MagicMock())
    service.repo = repo

    with pytest.raises(ValueError, match="nicht im Mandanten"):
        await service.collect_user_data(user_id=MITARBEITER_ID, tenant_id=TENANT)


# === Service: tenant-Filter + Kategorien-Auswahl ===


async def test_alle_queries_erhalten_tenant_filter():
    repo = repo_mock(mitarbeiter=mitarbeiter_stub())
    service = GDPRExportService(db=MagicMock())
    service.repo = repo

    await service.collect_user_data(user_id=MITARBEITER_ID, tenant_id=TENANT)

    for methode in (
        repo.resolve_mitarbeiter_id,
        repo.get_mitarbeiter,
        repo.list_zeiteintraege,
        repo.list_antraege,
        repo.list_arbeitszeitkonto,
        repo.list_urlaubskonten,
        repo.list_konto_bewegungen,
        repo.list_audit_log,
    ):
        args = methode.await_args.args
        assert TENANT in args, f"{methode} ohne tenant_id aufgerufen"


async def test_kategorie_auswahl_liest_nur_angeordnete_tabellen():
    repo = repo_mock(mitarbeiter=mitarbeiter_stub())
    service = GDPRExportService(db=MagicMock())
    service.repo = repo

    data = await service.collect_user_data(
        user_id=MITARBEITER_ID,
        tenant_id=TENANT,
        categories=[GDPRDataCategory.STAMMDATEN],
    )
    assert data.stammdaten is not None
    repo.list_zeiteintraege.assert_not_awaited()
    repo.list_audit_log.assert_not_awaited()
    assert data.total_time_entries == 0


async def test_datumsfilter_wird_an_repo_durchgereicht():
    von, bis = datetime(2026, 1, 1, tzinfo=UTC), datetime(2026, 6, 30, tzinfo=UTC)
    repo = repo_mock(mitarbeiter=mitarbeiter_stub())
    service = GDPRExportService(db=MagicMock())
    service.repo = repo

    await service.collect_user_data(
        user_id=MITARBEITER_ID, tenant_id=TENANT, date_from=von, date_to=bis
    )
    repo.list_zeiteintraege.assert_awaited_once_with(MITARBEITER_ID, TENANT, von, bis)


# === Service: gps_consents aus der persistierten Tabelle ===


def gps_consent_stub(**overrides):
    base = dict(
        id=uuid4(),
        consent_given=True,
        zweck="Arbeitszeitnachweis Baustelle",
        gegeben_am=TS,
        widerrufen_am=None,
    )
    base.update(overrides)
    return SimpleNamespace(**base)


async def test_gps_consents_liest_echte_records():
    """Art. 7 Abs. 1: Der Export weist persistierte Einwilligungen nach."""
    widerrufen_am = datetime(2026, 11, 20, 12, 0, tzinfo=UTC)
    repo = repo_mock(
        mitarbeiter=mitarbeiter_stub(),
        gps_consents=[
            gps_consent_stub(),
            gps_consent_stub(
                zweck="Kolonnen-Tracking",
                widerrufen_am=widerrufen_am,
            ),
        ],
    )
    service = GDPRExportService(db=MagicMock())
    service.repo = repo

    data = await service.collect_user_data(
        user_id=MITARBEITER_ID, tenant_id=TENANT
    )

    repo.list_gps_consents.assert_awaited_once_with(MITARBEITER_ID, TENANT)
    assert len(data.gps_consents) == 2
    aktiv, widerrufen = data.gps_consents
    assert aktiv.consent_given is True
    assert aktiv.zweck == "Arbeitszeitnachweis Baustelle"
    assert aktiv.timestamp == TS  # gegeben_am -> timestamp
    assert aktiv.revoked_at is None
    assert widerrufen.revoked_at == widerrufen_am


async def test_gps_consents_ohne_records_bleibt_leer():
    repo = repo_mock(mitarbeiter=mitarbeiter_stub())
    service = GDPRExportService(db=MagicMock())
    service.repo = repo

    data = await service.collect_user_data(
        user_id=MITARBEITER_ID, tenant_id=TENANT
    )
    assert data.gps_consents == []


# === Repo: Queries gegen gemockte AsyncSession ===


def session_mit_results(*results):
    session = MagicMock()
    session.execute = AsyncMock(side_effect=list(results))
    return session


def scalars_result(rows):
    res = MagicMock()
    res.scalars.return_value.all.return_value = list(rows)
    return res


def scalar_result(value):
    res = MagicMock()
    res.scalar_one_or_none.return_value = value
    return res


def where_sql(stmt) -> str:
    """Kompiliertes Statement (Postgres-Dialekt) als String."""
    return str(stmt.compile(dialect=postgresql.dialect()))


async def test_repo_tenant_und_user_filter_in_jeder_list_query():
    fälle = [
        ("list_zeiteintraege", (MITARBEITER_ID, TENANT), "zeiteintrag"),
        ("list_antraege", (MITARBEITER_ID, TENANT), "antrag"),
        ("list_arbeitszeitkonto", (MITARBEITER_ID, TENANT), "arbeitszeitkonto"),
        ("list_urlaubskonten", (MITARBEITER_ID, TENANT), "urlaubskonten"),
        ("list_konto_bewegungen", (MITARBEITER_ID, TENANT), "konto_bewegungen"),
        ("list_audit_log", (MITARBEITER_ID, TENANT), "audit_log"),
    ]
    for methode_name, args, tabelle in fälle:
        session = session_mit_results(scalars_result([]))
        repo = GDPRRepo(session)
        await getattr(repo, methode_name)(*args)

        stmt = session.execute.await_args.args[0]
        sql = where_sql(stmt)
        assert "tenant_id" in sql and tabelle in sql, (
            f"{methode_name}: tenant-Filter fehlt ({sql})"
        )


async def test_urlaubskonto_kategorie_export_und_formatter():
    """#101: Selektive Kategorie 'urlaubskonto' liefert Urlaubskonten + Urlaubs-Ledger."""
    from app.services.gdpr_exporters import CSVExporter, JSONExporter

    uk = urlaubskonto_stub()
    bw_urlaub = konto_bewegung_stub("urlaub", "2.50", "=CMD|'formula'")
    bw_ueber = konto_bewegung_stub("ueberstunden", "4.00", "Überstunden März")
    repo = repo_mock(
        mitarbeiter=mitarbeiter_stub(),
        urlaubskonten=[uk],
        konto_bewegungen=[bw_urlaub],
    )
    service = GDPRExportService(db=MagicMock())
    service.repo = repo

    data = await service.collect_user_data(
        user_id=MITARBEITER_ID,
        tenant_id=TENANT,
        categories=[GDPRDataCategory.URLAUBSKONTO],
    )
    repo.list_urlaubskonten.assert_awaited_once_with(MITARBEITER_ID, TENANT)
    repo.list_konto_bewegungen.assert_awaited_once_with(
        MITARBEITER_ID, TENANT, konto_typ="urlaub"
    )
    repo.list_arbeitszeitkonto.assert_not_awaited()
    assert len(data.urlaubskonto) == 1
    assert data.urlaubskonto[0].jahr == 2026
    assert data.urlaubskonto[0].jahresanspruch_tage == pytest.approx(30.0)
    assert len(data.konto_bewegungen) == 1
    assert data.konto_bewegungen[0].konto_typ == "urlaub"

    # CSV-Formula-Injection-Schutz greift auch fuer KontoBewegung.grund
    csv_text = CSVExporter.export(data).decode("utf-8-sig")
    assert "Urlaubskonto" in csv_text
    assert "KontoBewegung" in csv_text
    assert "'=CMD" in csv_text

    # JSON enthaelt beide Listen
    json_text = JSONExporter.export(data).decode("utf-8")
    assert '"urlaubskonto"' in json_text
    assert '"konto_bewegungen"' in json_text

    # Vollexport laedt alle konto_bewegungen in einem Aufruf (konto_typ=None)
    repo_full = repo_mock(
        mitarbeiter=mitarbeiter_stub(),
        urlaubskonten=[uk],
        konto_bewegungen=[bw_urlaub, bw_ueber],
    )
    service_full = GDPRExportService(db=MagicMock())
    service_full.repo = repo_full
    full_data = await service_full.collect_user_data(
        user_id=MITARBEITER_ID,
        tenant_id=TENANT,
        categories=None,
    )
    repo_full.list_konto_bewegungen.assert_awaited_once_with(
        MITARBEITER_ID, TENANT, konto_typ=None
    )
    assert len(full_data.konto_bewegungen) == 2

    # Router: categories=urlaubskonto -> 200; ungueltige Kategorie nennt urlaubskonto
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from app.core.auth import get_current_tenant_id, get_current_user
    from app.core.limiter import limiter
    from app.db.database import get_db
    from app.routers import gdpr as gdpr_router

    limiter.reset()
    test_app = FastAPI()
    test_app.state.limiter = limiter
    test_app.include_router(gdpr_router.router, prefix="/api/v1")
    # the route writes the audit row itself: where it awaits the session, the
    # mock has to be awaitable
    audit_session = MagicMock()
    audit_session.flush = AsyncMock()
    audit_session.commit = AsyncMock()
    test_app.dependency_overrides[get_db] = lambda: (yield audit_session)  # type: ignore[misc]
    test_app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(user_id=MITARBEITER_ID)
    test_app.dependency_overrides[get_current_tenant_id] = lambda: TENANT

    async def _fake_export(**kwargs):
        assert kwargs["categories"] == [GDPRDataCategory.URLAUBSKONTO]
        return (b'{"urlaubskonto": [], "konto_bewegungen": []}', "export.json", "application/json")

    orig_export = gdpr_router.GDPRExportFacade.export_user_data
    gdpr_router.GDPRExportFacade.export_user_data = staticmethod(_fake_export)
    try:
        http = TestClient(test_app)
        ok = http.get("/api/v1/gdpr/export-my-data/custom?format=json&categories=urlaubskonto")
        assert ok.status_code == 200
        # and commits the audit row of the export
        eintrag = audit_session.add.call_args.args[0]
        assert eintrag.aktion == "gdpr_export_custom"
        assert str(eintrag.user_id) == str(MITARBEITER_ID)
        audit_session.commit.assert_awaited_once()
        bad = http.get("/api/v1/gdpr/export-my-data/custom?format=json&categories=unbekannt")
        assert bad.status_code == 400
        assert "urlaubskonto" in bad.json()["detail"]
    finally:
        gdpr_router.GDPRExportFacade.export_user_data = orig_export


async def test_repo_list_konto_bewegungen_filters_konto_typ():
    session = session_mit_results(scalars_result([]))
    repo = GDPRRepo(session)
    await repo.list_konto_bewegungen(MITARBEITER_ID, TENANT, konto_typ="urlaub")
    sql = where_sql(session.execute.await_args.args[0])
    assert "konto_typ" in sql and "tenant_id" in sql


async def test_repo_resolve_mitarbeiter_id_id_zuerst():
    """Router-Pfad: mitarbeiter.id als Primaerschluessel zuerst."""
    session = session_mit_results(scalar_result(MITARBEITER_ID))
    repo = GDPRRepo(session)

    found = await repo.resolve_mitarbeiter_id(MITARBEITER_ID, TENANT)
    assert found == MITARBEITER_ID
    assert session.execute.await_count == 1  # Fallback nicht noetig


async def test_repo_resolve_mitarbeiter_id_fallback_auth_user_id():
    """Legacy-Aufrufer: JWT-sub trifft erst auf auth_user_id-Spalte."""
    session = session_mit_results(
        scalar_result(None),  # id verfehlt
        scalar_result(MITARBEITER_ID),  # auth_user_id trifft
    )
    repo = GDPRRepo(session)

    found = await repo.resolve_mitarbeiter_id(AUTH_USER_ID, TENANT)
    assert found == MITARBEITER_ID
    assert session.execute.await_count == 2
    zweite_query = where_sql(session.execute.await_args_list[1].args[0])
    assert "auth_user_id" in zweite_query


async def test_repo_resolve_nichts_gefunden_liefert_none():
    session = session_mit_results(scalar_result(None), scalar_result(None))
    repo = GDPRRepo(session)

    assert await repo.resolve_mitarbeiter_id(AUTH_USER_ID, TENANT) is None


async def test_repo_datumsfilter_und_limit_in_sql():
    von = datetime(2026, 1, 1, tzinfo=UTC)
    bis = datetime(2026, 6, 30, tzinfo=UTC)

    session = session_mit_results(scalars_result([]))
    repo = GDPRRepo(session)
    await repo.list_zeiteintraege(MITARBEITER_ID, TENANT, von, bis)
    sql_zeit = where_sql(session.execute.await_args.args[0])
    assert ">=" in sql_zeit and "<=" in sql_zeit

    session_audit = session_mit_results(scalars_result([]))
    await GDPRRepo(session_audit).list_audit_log(MITARBEITER_ID, TENANT)
    sql_audit = where_sql(session_audit.execute.await_args.args[0])
    assert "LIMIT" in sql_audit
