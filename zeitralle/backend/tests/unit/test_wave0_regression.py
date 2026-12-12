"""Wave 0 targeted regression suite: security, RBAC, soft-delete, GoBD PDF,
arithmetic, Festgehalt protection, Vier-Augen single execution, and Satz rollback.
"""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import re
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4
import zlib

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from slowapi.errors import RateLimitExceeded
from sqlalchemy.exc import IntegrityError
from starlette.requests import Request

from app.core.auth import (
    ADMIN_ROLES,
    TokenPayload,
    get_current_tenant_id,
    get_current_user,
    require_admin,
)
from app.core.limiter import limiter, rate_limit_exceeded_handler
from app.core.middleware import tenant_context_middleware
from app.db.database import get_db
from app.exceptions import NotFoundError
from app.models.auftrag_leistung import AuftragLeistung
from app.models.export_batches import LohnartMapping
from app.models.maschinen_zeit import MaschinenZeiteintrag
from app.models.ressource_details import (
    RessourceQualifikation,
    RessourceSperrzeit,
    RessourceStundensatz,
)
from app.models.rollen import BACKOFFICE_ROLES, MitarbeiterRolle, ist_backoffice_rolle
from app.models.stundenzettel import Stundenzettel, StundenzettelPos
from app.repositories.export_batch_repo import ExportBatchRepo
from app.repositories.leistung_repo import LeistungRepo
from app.repositories.planung_maschinenzeit_repo import PlanungMaschinenzeitRepo
from app.repositories.planung_stammdaten_repo import PlanungStammdatenRepo
from app.repositories.stundenzettel_repo import PositionEingabe, StundenzettelRepo
from app.routers import metrics as metrics_router
from app.routers import mfa as mfa_router
from app.routers import muschutz as muschutz_router
from app.routers import regieberichte as regie_router
from app.schemas.aussendienst import RegieberichtUpdateRequest
from app.schemas.muschutz import MutterschutzProfilCreate
from app.services import satz_service, vier_augen_service
from app.services.analytics_auswertung import MitarbeiterKennzahlen
from app.services.auth_service import build_token_pair
from app.services.aussendienst_service import AussendienstError
from app.services.datev_export import datev_lohnarten_csv
from app.services.lohnauswertung import lohnart_wert
from app.services.muschg_service import MuSchGService
from app.services.regiebericht_pdf import regiebericht_pdf
from app.services.regiebericht_service import RegieberichtService
from app.services.satz_service import SatzUeberschneidung
from app.services.vier_augen_service import FreigabeNichtFreigegeben

TENANT = uuid4()


def _konto(rolle: str, user_id=None, tenant_id=TENANT):
    uid = user_id or uuid4()
    return SimpleNamespace(
        user_id=uid,
        tenant_id=tenant_id,
        email=f"{rolle}@demo.local",
        mitarbeiter=SimpleNamespace(
            id=uid,
            rolle=rolle,
            is_active=True,
            tenant_id=tenant_id,
            erfasst_eigene_zeit=True,
            email=f"{rolle}@demo.local",
        ),
    )


def _client_with(router, konto=None, db_session=None):
    app = FastAPI()
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)
    app.middleware("http")(tenant_context_middleware)
    app.include_router(router, prefix="/api/v1")

    async def _db():
        yield db_session or AsyncMock()

    app.dependency_overrides[get_db] = _db
    if konto is not None:
        app.dependency_overrides[get_current_user] = lambda: konto
        app.dependency_overrides[get_current_tenant_id] = lambda: konto.tenant_id
        token = build_token_pair(
            SimpleNamespace(
                id=konto.user_id,
                tenant_id=konto.tenant_id,
                email=konto.email,
                rolle=konto.mitarbeiter.rolle,
                token_version=0,
            )
        )["access_token"]
        return TestClient(app, headers={"Authorization": f"Bearer {token}"})
    return TestClient(app)


def _starlette_req(method: str = "PUT", path: str = "/api/v1/regieberichte/1") -> Request:
    return Request(
        {
            "type": "http",
            "method": method,
            "path": path,
            "headers": [(b"user-agent", b"pytest")],
            "client": ("127.0.0.1", 12345),
            "query_string": b"",
            "server": ("testserver", 80),
            "scheme": "http",
        }
    )


def _pdf_text_bytes(pdf_bytes: bytes) -> bytes:
    """Inflates any FlateDecode streams inside a ReportLab PDF so assertions inspect real text."""
    chunks = [pdf_bytes]
    for match in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", pdf_bytes, re.S):
        try:
            chunks.append(zlib.decompress(match.group(1)))
        except zlib.error:
            pass
    return b"\n".join(chunks)


@pytest.fixture(autouse=True)
def _reset_rate_limits():
    limiter.reset()
    yield
    limiter.reset()


def test_metrics_security_endpoints_require_tenant_admin():
    anon = _client_with(metrics_router.router)
    assert anon.get("/api/v1/metrics/security/events").status_code in (401, 403)
    assert anon.get("/api/v1/metrics/security/summary").status_code in (401, 403)

    vorarbeiter = _client_with(metrics_router.router, _konto("kolonnenführer"))
    assert vorarbeiter.get("/api/v1/metrics/security/events").status_code == 403
    assert vorarbeiter.get("/api/v1/metrics/security/summary").status_code == 403

    admin = _client_with(metrics_router.router, _konto("admin"))
    assert admin.get("/api/v1/metrics/security/events?limit=10").status_code == 200
    assert admin.get("/api/v1/metrics/security/summary").status_code == 200


def test_mfa_verify_login_has_rate_limit():
    client = _client_with(mfa_router.router)
    statuses = [
        client.post(
            "/api/v1/auth/mfa/verify-login",
            json={"mfa_token": "x" * 24, "code": "123456"},
        ).status_code
        for _ in range(7)
    ]
    assert 429 in statuses


def test_kolonnenfuehrer_excluded_from_admin_and_disponent_added():
    assert ADMIN_ROLES == ("admin",)
    assert MitarbeiterRolle.DISPONENT in BACKOFFICE_ROLES
    assert MitarbeiterRolle.PROJEKTLITER is MitarbeiterRolle.PROJEKTLEITER
    assert ist_backoffice_rolle("disponent") is True
    assert ist_backoffice_rolle("projektleiter") is True


def test_muschutz_role_guards_and_pydantic_v2():
    target_id = uuid4()
    other = _client_with(muschutz_router.router, _konto("mitarbeiter"))
    assert other.get(f"/api/v1/muschutz/profile/{target_id}").status_code == 403
    assert other.get(f"/api/v1/muschutz/restrictions/{target_id}").status_code == 403

    lead = _client_with(muschutz_router.router, _konto("kolonnenführer"))
    assert lead.post(
        "/api/v1/muschutz/register",
        json={
            "employee_id": str(target_id),
            "errechneter_entbindungstermin": (date.today() + timedelta(days=90)).isoformat(),
        },
    ).status_code == 403

    with pytest.raises(ValueError):
        MutterschutzProfilCreate(
            employee_id=target_id,
            errechneter_entbindungstermin=date.today() - timedelta(days=1),
        )


@pytest.mark.asyncio
async def test_muschutz_cross_tenant_register_blocked():
    db = AsyncMock()
    empty_res = MagicMock()
    empty_res.scalar_one_or_none.return_value = None
    db.execute = AsyncMock(return_value=empty_res)
    svc = MuSchGService(db)
    with pytest.raises(NotFoundError):
        await svc.register_pregnancy(
            employee_id=uuid4(),
            expected_date=date.today() + timedelta(days=90),
            tenant_id=TENANT,
        )


@pytest.mark.asyncio
async def test_no_physical_deletes_in_five_repositories():
    session = AsyncMock()
    session.delete = AsyncMock(side_effect=AssertionError("Physical DELETE forbidden"))
    session.flush = AsyncMock()

    # 1. PlanungMaschinenzeitRepo.loeschen -> GoBD storno
    mz = MaschinenZeiteintrag(
        tenant_id=TENANT,
        ressource_id=uuid4(),
        start=datetime.now(timezone.utc),
    )
    await PlanungMaschinenzeitRepo(session).loeschen(mz, grund="Tippfehler")
    assert mz.storniert is True
    assert mz.storno_grund == "Tippfehler"
    assert mz.storno_am is not None

    # 2. ExportBatchRepo.ersetze_mandant_mapping -> deactivate active rules
    old_rule = LohnartMapping(
        tenant_id=TENANT,
        quelle="normalstunden",
        ziel_schluessel="1000",
        ziel_bezeichnung="Normal",
        aktiv=True,
    )
    res_map = MagicMock()
    res_map.scalars.return_value.all.return_value = [old_rule]
    session.execute = AsyncMock(return_value=res_map)
    session.add_all = MagicMock()
    await ExportBatchRepo(session).ersetze_mandant_mapping(TENANT, [])
    assert old_rule.aktiv is False
    assert old_rule.gueltig_bis is not None

    # 3. LeistungRepo.leeren -> UPDATE is_active=False
    upd_res = MagicMock(rowcount=2)
    session.execute = AsyncMock(return_value=upd_res)
    count = await LeistungRepo(session).leeren(tenant_id=TENANT, auftrag_id=uuid4())
    assert count == 2
    stmt_sql = str(session.execute.await_args.args[0])
    assert "UPDATE" in stmt_sql.upper() and "DELETE" not in stmt_sql.upper()

    # 4. PlanungStammdatenRepo delete_* -> is_active=False
    stammdaten = PlanungStammdatenRepo(session)
    nw = RessourceQualifikation(tenant_id=TENANT, ressource_id=uuid4(), qualifikation_id=uuid4())
    sz = RessourceStundensatz(tenant_id=TENANT, ressource_id=uuid4(), satz_eur=Decimal("50.00"), gueltig_von=date.today())
    sp = RessourceSperrzeit(tenant_id=TENANT, ressource_id=uuid4(), typ="wartung", von=date.today(), bis=date.today())
    await stammdaten.delete_nachweis(nw)
    await stammdaten.delete_satz(sz)
    await stammdaten.delete_sperrzeit(sp)
    assert nw.is_active is False and sz.is_active is False and sp.is_active is False

    # 5. StundenzettelRepo.ersetze_positionen -> UPDATE is_active=False scoped by tenant_id
    bogen = Stundenzettel(id=uuid4(), tenant_id=TENANT, user_id=uuid4(), kw_start=date(2026, 12, 7))
    session.execute = AsyncMock(return_value=MagicMock())
    await StundenzettelRepo(session).ersetze_positionen(
        bogen, [PositionEingabe(auftrag_id=uuid4(), wochentag=0, stunden=Decimal("8.00"))]
    )
    pos_stmt = session.execute.await_args.args[0]
    pos_sql = str(pos_stmt.compile(compile_kwargs={"literal_binds": False}))
    assert "UPDATE" in pos_sql.upper() and "DELETE" not in pos_sql.upper()
    assert "tenant_id" in pos_sql


@pytest.mark.asyncio
async def test_regiebericht_immutability_and_no_material_notiz_in_pdf(monkeypatch):
    # Router PUT returns RegieberichtResponse
    bericht_id = uuid4()
    auftrag_id = uuid4()
    now = datetime.now(timezone.utc)
    fake_bericht = SimpleNamespace(
        id=bericht_id,
        tenant_id=TENANT,
        auftrag_id=auftrag_id,
        zeitbuchung_id=None,
        erstellt_von_user_id=uuid4(),
        bericht_nummer="RG-2026-0001",
        titel="Test",
        positionen=[],
        material_notiz="INTERNER_GEHEIMTEXT_XYZ",
        unterzeichner_name="Kunde",
        unterschrift_zeitpunkt=now,
        unterschrift_hash="abc",
        unterschrift_png=None,
        pdf_bytes=b"%PDF-LOCKED",
        pdf_hash="a" * 64,
        pdf_erzeugt_am=now,
        status="offen",
        storno_grund=None,
        storniert_am=None,
        created_at=now,
    )
    monkeypatch.setattr(regie_router, "_gate", AsyncMock())
    monkeypatch.setattr(
        regie_router,
        "RegieberichtService",
        lambda db: SimpleNamespace(aktualisieren=AsyncMock(return_value=fake_bericht)),
    )
    monkeypatch.setattr(
        regie_router,
        "AuditRepo",
        lambda db: SimpleNamespace(log=AsyncMock()),
    )
    req = _starlette_req()
    resp = await regie_router.aktualisiere_regiebericht(
        request=req,
        bericht_id=bericht_id,
        data=RegieberichtUpdateRequest(titel="Neu"),
        current_user=_konto("admin"),
        tenant_id=TENANT,
        db=AsyncMock(),
    )
    assert resp.id == bericht_id

    # PDF excludes internal material_notiz (verify both raw and inflated PDF streams)
    pdf_bytes = regiebericht_pdf(
        bericht=fake_bericht,
        mandant="Firma GmbH",
        auftrag_name="Baustelle X",
        erstellt_am=now,
    )
    decoded_pdf = _pdf_text_bytes(pdf_bytes)
    assert b"Baustelle X" in decoded_pdf
    assert b"INTERNER_GEHEIMTEXT_XYZ" not in decoded_pdf
    assert b"Material-/Foto-Notiz" not in decoded_pdf

    # Signed report rejects neu_generieren=True and preserves existing bytes
    signed = SimpleNamespace(**{**fake_bericht.__dict__, "status": "signiert"})
    res = MagicMock()
    res.scalar_one_or_none.return_value = signed
    db = AsyncMock()
    db.execute = AsyncMock(return_value=res)
    svc = RegieberichtService(db)
    assert await svc.pdf_holen(tenant_id=TENANT, bericht_id=bericht_id) == b"%PDF-LOCKED"
    with pytest.raises(AussendienstError) as exc:
        await svc.pdf_holen(tenant_id=TENANT, bericht_id=bericht_id, neu_generieren=True)
    assert exc.value.status_code == 422


@pytest.mark.asyncio
async def test_satz_service_no_inner_rollback_and_nulls_last():
    db = AsyncMock()
    db.add = MagicMock()
    orig = SimpleNamespace(sqlstate="23P01")
    db.flush = AsyncMock(side_effect=IntegrityError("stmt", {}, orig))
    db.rollback = AsyncMock()
    with pytest.raises(SatzUeberschneidung):
        await satz_service._version_anlegen(db, object())
    db.rollback.assert_not_awaited()

    scalar_db = AsyncMock()
    scalar_db.scalar = AsyncMock(return_value=None)
    await satz_service.aufloesen_verrechnungssatz(scalar_db, TENANT, "Bagger", date.today())
    stmt = scalar_db.scalar.await_args.args[0]
    assert "NULLS LAST" in str(stmt).upper()


@pytest.mark.asyncio
async def test_vier_augen_ausfuehren_is_single_use(monkeypatch):
    freigabe = SimpleNamespace(
        id=uuid4(),
        tenant_id=TENANT,
        aktion="mfa_reset",
        status="freigegeben",
        ausfuehrung_ergbnis=None,
        payload={"mitarbeiter_id": str(uuid4())},
    )
    res = MagicMock()
    res.scalar_one_or_none.return_value = freigabe
    db = AsyncMock()
    db.execute = AsyncMock(return_value=res)
    db.flush = AsyncMock()
    monkeypatch.setattr(
        vier_augen_service,
        "_mfa_reset_ausfuehren",
        AsyncMock(return_value={"mfa_reset": True}),
    )

    _, erg = await vier_augen_service.ausfuehren(db, TENANT, uuid4(), freigabe.id)
    assert erg == {"mfa_reset": True}
    assert freigabe.ausfuehrung_ergbnis is not None

    with pytest.raises(FreigabeNichtFreigegeben):
        await vier_augen_service.ausfuehren(db, TENANT, uuid4(), freigabe.id)


def test_overtime_and_festgehalt_export_guards():
    kz = MitarbeiterKennzahlen(
        user_id=uuid4(),
        name="Hans",
        personalnummer="100",
        kolonne_id=None,
        soll_stunden=Decimal("160.00"),
        ist_stunden=Decimal("175.00"),
        saldo_stunden=Decimal("15.00"),
        kumulativ_saldo_stunden=Decimal("15.00"),
        urlaub_stunden=Decimal("0.00"),
        krank_stunden=Decimal("0.00"),
        nacht_stunden=Decimal("2.00"),
        sonntag_stunden=Decimal("0.00"),
        feiertag_stunden=Decimal("0.00"),
        pausen_verstoesse=0,
        tages_verstoesse=0,
        ruhezeit_verstoesse=0,
        tage=20,
        compliance_status="gruen",
        warnungen=(),
        ist_festgehalt=False,
    )
    assert lohnart_wert(kz, "normalstunden") == Decimal("160.00")
    assert lohnart_wert(kz, "ueberstunden") == Decimal("15.00")

    kz_fest = MitarbeiterKennzahlen(**{**kz.__dict__, "ist_festgehalt": True})
    assert lohnart_wert(kz_fest, "normalstunden") == Decimal("0.00")
    csv_text = datev_lohnarten_csv([kz_fest], "12/2026").decode("utf-8-sig")
    assert ";1000;" not in csv_text
    assert ";1001;Ueberstunden;15,00;STD" in csv_text


@pytest.mark.asyncio
async def test_monatsabschluss_missing_row_rejects_without_fk_insert():
    from app.routers import monatsabschluesse as monats_router
    from app.services import monatsabschluss_service as mas

    empty = MagicMock()
    empty.scalar_one_or_none.return_value = None
    db = AsyncMock()
    db.execute = AsyncMock(return_value=empty)
    db.add = MagicMock()
    db.flush = AsyncMock()
    admin = _konto("admin")

    with pytest.raises(ValueError, match="Stufe 1"):
        await mas.vorgesetzt_pruefung(db, TENANT, uuid4(), 2026, 12, admin.user_id)
    with pytest.raises(ValueError, match="Stufe 2"):
        await mas.lohn_festschreibung(db, TENANT, uuid4(), 2026, 12, admin.user_id)
    db.add.assert_not_called()
    db.flush.assert_not_called()

    with _client_with(monats_router.router, admin, db_session=db) as client:
        r_conflict = client.post(
            f"/api/v1/monatsabschluesse/{uuid4()}/2026/12/festschreibung"
        )
        assert r_conflict.status_code == 409
        r_bad_month = client.post(
            f"/api/v1/monatsabschluesse/{uuid4()}/2026/13/festschreibung"
        )
        assert r_bad_month.status_code == 422
