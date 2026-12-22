"""Wave 1 / Wave 5 Unit Tests:
- Granular Berechtigungen (Role defaults, overrides, admin/pruefer invariants, auftraege/mitarbeiter/analytics/zeitmodelle)
- 4-Quadrant Kategorie (ist_produktiv x ist_bezahlt) & inheritance from AuftragLeistung
- KontoBewegung (+/- validation, CLOSED_GOBD 409 lock, storno, urlaubskonto_service integration)
- Merkmale (slugify, select options, batch upsert validation, role visibility)
- Mitarbeiter lifecycle (voraussetzungen, private contacts visibility, MitarbeiterHistorie, zeitmodell close, token_version)
- X-API-Key hashing, auth fallback, scope enforcement & CRUD
- Cross-cutting fixes (zeitmodelle zuweisung PATCH, jahr arbeitstage, gleitzeit <=0, zertifikate kolonnenfuehrer, audit & monatsabschluesse sachbearbeiter_lohn, GDPR cleanup)
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from pydantic import ValidationError
from starlette.requests import Request

from app.core.auth import (
    AuthError,
    TokenPayload,
    get_current_tenant_id,
    get_current_user,
    hash_api_key,
)
from app.core.berechtigungen import (
    BerechtigungsProfil,
    resolve_berechtigungen,
    validate_berechtigungen_override,
)
from app.core.limiter import limiter, rate_limit_exceeded_handler
from app.core.middleware import tenant_context_middleware
from app.db.database import get_db
from app.models.auftrag_leistung import AuftragLeistung
from app.models.buchung_schemas import (
    LeistungCreateRequest,
    ZeitbuchungStartRequest,
    compute_kategorie,
)
from app.models.mitarbeiter import Mitarbeiter
from app.models.urlaubskonto import Urlaubskonto
from app.models.wave5 import (
    ApiToken,
    KontoBewegung,
    MerkmalDefinition,
    MerkmalWert,
    MitarbeiterHistorie,
)
from app.models.zeitbuchung import Zeitbuchung
from app.routers import arbeitszeitkonto as azk_router
from app.routers import auftraege as auftraege_router
from app.routers import auftraege_helfer as auftraege_helfer
from app.routers import audit as audit_router
from app.routers import audit_objekt as audit_objekt_router
from app.routers import integrations as integrations_router
from app.routers import merkmale as merkmale_router
from app.routers import mitarbeiter as mitarbeiter_router
from app.routers import monatsabschluesse as monats_router
from app.routers import urlaubskonten as urlaub_router
from app.routers import zeitmodelle as zm_router
from app.routers import zertifikate as zert_router
from app.schemas.arbeitszeitkonto import ArbeitszeitkontoBewegungCreateRequest
from app.schemas.urlaubskonto import UrlaubskontoBewegungCreateRequest
from app.services import buchung_service as bs_mod
from app.services import urlaubskonto_service as uks
from app.services import zeitmodell_service as zm_svc
from app.services.analytics_service import AnalyticsService
from app.services.gdpr_deletion import GDPRDeletionService
from slowapi.errors import RateLimitExceeded

TENANT = uuid4()


def _req(method: str = "GET", path: str = "/api/v1/test", headers=None) -> Request:
    raw_headers = [(k.lower().encode(), v.encode()) for k, v in (headers or {}).items()]
    return Request(
        {
            "type": "http",
            "method": method,
            "path": path,
            "headers": raw_headers,
            "client": ("127.0.0.1", 12345),
            "query_string": b"",
            "server": ("testserver", 80),
            "scheme": "http",
        }
    )


def _emp(
    rolle: str,
    *,
    uid=None,
    abteilung=None,
    kolonne_id=None,
    berechtigungen_json=None,
    is_active=True,
    email_privat="priv@example.com",
    telefon_privat="+491701234",
):
    eid = uid or uuid4()
    return SimpleNamespace(
        id=eid,
        tenant_id=TENANT,
        auth_user_id=eid,
        email=f"{rolle}.{str(eid)[:4]}@demo.local",
        email_privat=email_privat,
        telefon="+4930123",
        telefon_privat=telefon_privat,
        name=f"Test {rolle}",
        vorname="Test",
        nachname=rolle,
        namenskuerzel="TR",
        personalnummer="101",
        abteilung=abteilung,
        stammabteilung=abteilung,
        qualifikation_id=None,
        eintrittsdatum=date(2026, 1, 1),
        austrittsdatum=None,
        rolle=rolle,
        kolonne_id=kolonne_id,
        kolonne_mitgliedschaften=[],
        erfasst_eigene_zeit=(rolle in ("mitarbeiter", "kolonnenführer")),
        erfassungsmodus="kolonne" if rolle == "kolonnenführer" else "kommen_gehen",
        berechtigungen_json=berechtigungen_json,
        is_active=is_active,
        token_version=0,
        created_at=datetime.now(timezone.utc),
    )


def _tok(emp) -> TokenPayload:
    tp = TokenPayload(
        {
            "sub": str(emp.id),
            "tenant_id": str(emp.tenant_id),
            "email": emp.email,
            "type": "access",
            "exp": int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp()),
        }
    )
    tp.user_id = emp.id
    tp.tenant_id = emp.tenant_id
    tp.mitarbeiter = emp
    return tp


def _res(scalar=None, scalars=None, all_rows=None):
    res = MagicMock()
    res.scalar_one_or_none.return_value = scalar
    res.scalar.return_value = scalar
    res.scalars.return_value.all.return_value = list(scalars or [])
    res.scalars.return_value.first.return_value = (scalars or [scalar])[0] if (scalars or scalar is not None) else None
    res.all.return_value = list(all_rows if all_rows is not None else (scalars or []))
    res.mappings.return_value.all.return_value = []
    res.mappings.return_value.first.return_value = None
    return res


class _FakeDb:
    def __init__(self, queue=None):
        self._queue = list(queue or [])
        self.added = []
        self.executed_sql = []
        self.commits = 0
        self.rollbacks = 0

    def add(self, obj):
        if getattr(obj, "id", None) is None:
            obj.id = uuid4()
        if getattr(obj, "created_at", None) is None:
            obj.created_at = datetime.now(timezone.utc)
        if getattr(obj, "updated_at", None) is None:
            obj.updated_at = datetime.now(timezone.utc)
        self.added.append(obj)
        return obj

    async def flush(self):
        return None

    async def commit(self):
        self.commits += 1

    async def rollback(self):
        self.rollbacks += 1

    async def execute(self, stmt, params=None):
        self.executed_sql.append((str(stmt), params))
        if self._queue:
            return self._queue.pop(0)
        return _res()


# =============================================================================
# 1. MODELS & SCHEMAS
# =============================================================================


def test_wave5_models_registered_and_have_columns():
    assert "berechtigungen_json" in Mitarbeiter.__table__.columns
    assert "namenskuerzel" in Mitarbeiter.__table__.columns
    assert "stammabteilung" in Mitarbeiter.__table__.columns
    assert "ist_produktiv" in AuftragLeistung.__table__.columns
    assert "ist_bezahlt" in AuftragLeistung.__table__.columns
    assert "ist_bezahlt" in Zeitbuchung.__table__.columns
    assert MitarbeiterHistorie.__tablename__ == "mitarbeiter_historie"
    assert KontoBewegung.__tablename__ == "konto_bewegungen"
    assert MerkmalDefinition.__tablename__ == "merkmal_definitionen"
    assert MerkmalWert.__tablename__ == "merkmal_werte"
    assert ApiToken.__tablename__ == "api_tokens"


# =============================================================================
# 2. 4-QUADRANT KATEGORIE & INHERITANCE
# =============================================================================


@pytest.mark.parametrize(
    ("prod", "bez", "expected"),
    [
        (True, True, "produktiv_bezahlt"),
        (True, False, "produktiv_unbezahlt"),
        (False, True, "unproduktiv_bezahlt"),
        (False, False, "unproduktiv_unbezahlt"),
    ],
)
def test_compute_kategorie_all_four_quadrants(prod, bez, expected):
    assert compute_kategorie(prod, bez) == expected


def test_leistung_create_schema_defaults_and_flags():
    req = LeistungCreateRequest(name="Wartezeit Kunde", ist_produktiv=False, ist_bezahlt=True)
    assert req.ist_produktiv is False
    assert req.ist_bezahlt is True
    default_req = LeistungCreateRequest(name="Montage")
    assert default_req.ist_produktiv is True
    assert default_req.ist_bezahlt is True


@pytest.mark.asyncio
async def test_zeitbuchung_inherits_4quadrant_flags_from_leistung(monkeypatch):
    auftrag = SimpleNamespace(id=uuid4(), tenant_id=TENANT, typ="kunde", status="aktiv", is_active=True)
    leistung = SimpleNamespace(
        id=uuid4(), auftrag_id=auftrag.id, is_active=True, ist_produktiv=False, ist_bezahlt=False
    )
    ma = _emp("mitarbeiter")
    db = _FakeDb([_res(scalar=auftrag), _res(scalar=leistung)])

    captured = {}

    def fake_create(**kw):
        captured.update(kw)
        return SimpleNamespace(**{k: v for k, v in kw.items() if k != "tenant_id"}, id=uuid4())

    repo = SimpleNamespace(
        offene_buchung_sperrend=AsyncMock(return_value=None),
        ueberschneidung=AsyncMock(return_value=None),
        create=AsyncMock(side_effect=fake_create),
    )
    monkeypatch.setattr(bs_mod, "ZeitbuchungRepo", MagicMock(return_value=repo))

    svc = bs_mod.BuchungService(db)
    # 1) Inherit from Leistung when omitted
    await svc.start_buchung(
        current_user=_tok(ma),
        tenant_id=TENANT,
        auftrag_id=auftrag.id,
        auftrag_leistung_id=leistung.id,
        modus="einzelbuchung",
        kolonne_id=None,
        mitglieder_ids=None,
        start=None,
        notiz=None,
    )
    assert captured["ist_produktiv"] is False
    assert captured["ist_bezahlt"] is False

    # 2) Explicit override beats Leistung defaults
    db2 = _FakeDb([_res(scalar=auftrag), _res(scalar=leistung)])
    svc2 = bs_mod.BuchungService(db2)
    await svc2.start_buchung(
        current_user=_tok(ma),
        tenant_id=TENANT,
        auftrag_id=auftrag.id,
        auftrag_leistung_id=leistung.id,
        modus="einzelbuchung",
        kolonne_id=None,
        mitglieder_ids=None,
        start=None,
        notiz=None,
        ist_produktiv=True,
        ist_bezahlt=True,
    )
    assert captured["ist_produktiv"] is True
    assert captured["ist_bezahlt"] is True


# =============================================================================
# 3. KONTO-BEWEGUNG (+/- VALIDATION, CLOSED_GOBD, STORNO, URLAUBSKONTO)
# =============================================================================


def test_konto_bewegung_nonzero_and_signed_values():
    with pytest.raises(ValidationError):
        ArbeitszeitkontoBewegungCreateRequest(
            user_id=uuid4(),
            vorgangsart="korrektur",
            betrag=Decimal("0"),
            gueltig_am=date(2026, 6, 1),
            grund="Ungueltig Null",
        )
    pos = ArbeitszeitkontoBewegungCreateRequest(
        user_id=uuid4(),
        vorgangsart="korrektur",
        betrag=Decimal("4.50"),
        gueltig_am=date(2026, 6, 1),
        grund="Uebertrag Altjahr",
    )
    neg = ArbeitszeitkontoBewegungCreateRequest(
        user_id=uuid4(),
        vorgangsart="auszahlung",
        betrag=Decimal("-10.00"),
        gueltig_am=date(2026, 6, 1),
        grund="Lohn-Auszahlung Juni",
    )
    assert pos.betrag == Decimal("4.50")
    assert neg.betrag == Decimal("-10.00")

    u_neg = UrlaubskontoBewegungCreateRequest(
        user_id=uuid4(),
        vorgangsart="verfall",
        betrag=Decimal("-2.5"),
        gueltig_am=date(2026, 4, 1),
        grund="Resturlaub Verfall",
    )
    assert u_neg.betrag == Decimal("-2.5")


@pytest.mark.asyncio
async def test_arbeitszeitkonto_bewegung_blocks_closed_gobd_409():
    admin = _emp("admin")
    target = _emp("mitarbeiter")
    locked_id = uuid4()
    db = _FakeDb([_res(scalar=target), _res(scalar=locked_id)])

    with pytest.raises(HTTPException) as exc:
        await azk_router.create_arbeitszeitkonto_bewegung(
            request=_req("POST"),
            data=ArbeitszeitkontoBewegungCreateRequest(
                user_id=target.id,
                vorgangsart="auszahlung",
                betrag=Decimal("-8.00"),
                gueltig_am=date(2026, 5, 15),
                grund="Auszahlung Mai",
            ),
            current_user=_tok(admin),
            tenant_id=TENANT,
            db=db,
        )
    assert exc.value.status_code == 409
    assert "CLOSED_GOBD" in exc.value.detail


@pytest.mark.asyncio
async def test_arbeitszeitkonto_uebersicht_and_storno():
    admin = _emp("admin")
    target = _emp("mitarbeiter")
    azk_row = SimpleNamespace(
        monat=date(2026, 1, 1),
        soll_stunden=Decimal("160.00"),
        ist_stunden=Decimal("172.00"),
        urlaub_stunden=Decimal("0.00"),
        krank_stunden=Decimal("0.00"),
    )
    bew_row = SimpleNamespace(
        id=uuid4(),
        tenant_id=TENANT,
        user_id=target.id,
        konto_typ="ueberstunden",
        vorgangsart="auszahlung",
        betrag=Decimal("-5.00"),
        periode_jahr=2026,
        periode_monat=1,
        gueltig_am=date(2026, 1, 31),
        grund="Auszahlung Jan",
        storniert_bewegung_id=None,
        lohn_export_batch_id=None,
        actor_user_id=admin.id,
        created_at=datetime.now(timezone.utc),
    )
    db = _FakeDb([_res(scalars=[azk_row]), _res(scalars=[bew_row])])
    res = await azk_router.get_arbeitszeitkonto_uebersicht(
        request=_req("GET"),
        user_id=target.id,
        jahr=2026,
        current_user=_tok(admin),
        tenant_id=TENANT,
        db=db,
    )
    assert res.erarbeitet_saldo_stunden == Decimal("12.00")
    assert res.bewegungen_summe_stunden == Decimal("-5.00")
    assert res.aktueller_saldo_stunden == Decimal("7.00")

    # Storno creates counter-entry (+5.00)
    db_storno = _FakeDb([_res(scalar=bew_row), _res(scalar=None), _res(scalar=None)])
    with (
        patch.object(azk_router.AuditRepo, "log", new=AsyncMock()),
        patch.object(azk_router, "record_change_history", new=AsyncMock()),
    ):
        storno_res = await azk_router.storno_arbeitszeitkonto_bewegung(
            request=_req("POST"),
            bewegung_id=bew_row.id,
            data=azk_router.KontoBewegungStornoRequest(grund="Fehlbuchung korrigiert"),
            current_user=_tok(admin),
            tenant_id=TENANT,
            db=db_storno,
        )
    assert storno_res.vorgangsart == "storno"
    assert storno_res.betrag == Decimal("5.00")
    assert storno_res.storniert_bewegung_id == bew_row.id


@pytest.mark.asyncio
async def test_urlaubskonto_stand_includes_konto_bewegungen():
    konto = Urlaubskonto(
        tenant_id=TENANT,
        user_id=uuid4(),
        jahr=2026,
        jahresanspruch_tage=Decimal("30.0"),
        uebertrag_tage=Decimal("2.0"),
        verfallen_am=date(2027, 3, 31),
    )
    db = _FakeDb([_res(scalar=Decimal("-3.5"))])
    with (
        patch.object(uks, "konto_kontext", new=AsyncMock(return_value={})),
        patch.object(uks, "verbrauchte_tage", new=AsyncMock(return_value=Decimal("5.0"))),
    ):
        stand = await uks.konto_stand(db, TENANT, konto, stichtag=date(2026, 6, 1))
    assert stand["bewegungen_tage"] == -3.5
    assert stand["gesamtkontingent_tage"] == 28.5
    assert stand["verbleibend_tage"] == 23.5


# =============================================================================
# 4. MERKMALE VALIDATION & BATCH UPSERT
# =============================================================================


def test_merkmal_definition_validation_and_slug():
    assert merkmale_router.slugify_schluessel("Führerschein Klasse C1E!") == "fuehrerschein_klasse_c1e"
    defn = merkmale_router.MerkmalDefinitionCreateRequest(
        ziel_typ="mitarbeiter",
        bezeichnung="Größe Arbeitskleidung",
        datentyp="select",
        optionen=["S", "M", "L", "M"],
    )
    assert defn.schluessel == "groesse_arbeitskleidung"
    assert defn.optionen == ["S", "M", "L"]

    with pytest.raises(ValidationError):
        merkmale_router.MerkmalDefinitionCreateRequest(
            ziel_typ="mitarbeiter",
            bezeichnung="Ohne Optionen",
            datentyp="select",
            optionen=[],
        )


@pytest.mark.asyncio
async def test_merkmal_upsert_validates_types_and_options():
    admin = _emp("admin")
    target = _emp("mitarbeiter")
    d_bool = SimpleNamespace(
        id=uuid4(), schluessel="ersthelfer", bezeichnung="Ersthelfer",
        datentyp="boolean", optionen_json=None, sichtbarkeit="team",
    )
    d_sel = SimpleNamespace(
        id=uuid4(), schluessel="kleidung", bezeichnung="Kleidung",
        datentyp="select", optionen_json=["S", "M", "L"], sichtbarkeit="team",
    )

    # Invalid boolean -> 422
    db_bad = _FakeDb([_res(scalar=target), _res(scalars=[d_bool]), _res(scalars=[])])
    with pytest.raises(HTTPException) as exc_b:
        await merkmale_router.upsert_werte(
            request=_req("PUT"),
            ziel_typ="mitarbeiter",
            entitaet_id=target.id,
            data=merkmale_router.MerkmalWerteBatchRequest(werte={"ersthelfer": "ja"}),
            current_user=_tok(admin),
            tenant_id=TENANT,
            db=db_bad,
        )
    assert exc_b.value.status_code == 422

    # Invalid select option -> 422
    db_bad_sel = _FakeDb([_res(scalar=target), _res(scalars=[d_sel]), _res(scalars=[])])
    with pytest.raises(HTTPException) as exc_s:
        await merkmale_router.upsert_werte(
            request=_req("PUT"),
            ziel_typ="mitarbeiter",
            entitaet_id=target.id,
            data=merkmale_router.MerkmalWerteBatchRequest(werte={"kleidung": "XXL"}),
            current_user=_tok(admin),
            tenant_id=TENANT,
            db=db_bad_sel,
        )
    assert exc_s.value.status_code == 422

    # Valid batch upsert
    db_ok = _FakeDb([_res(scalar=target), _res(scalars=[d_bool, d_sel]), _res(scalars=[])])
    with patch.object(merkmale_router, "record_change_history", new=AsyncMock()):
        res = await merkmale_router.upsert_werte(
            request=_req("PUT"),
            ziel_typ="mitarbeiter",
            entitaet_id=target.id,
            data=merkmale_router.MerkmalWerteBatchRequest(
                werte={"ersthelfer": True, "kleidung": "M"}
            ),
            current_user=_tok(admin),
            tenant_id=TENANT,
            db=db_ok,
        )
    assert {r.schluessel: r.wert for r in res} == {"ersthelfer": True, "kleidung": "M"}


# =============================================================================
# 5. GRANULARE BERECHTIGUNGEN & ENFORCEMENT
# =============================================================================


def test_berechtigungen_merging_and_role_invariants():
    # Admin keeps full access even if berechtigungen_json attempts downgrade
    admin = _emp("admin", berechtigungen_json={"mitarbeiter_bearbeiten": False, "audit_lesen": False})
    p_admin = resolve_berechtigungen(admin)
    assert p_admin.mitarbeiter_bearbeiten is True
    assert p_admin.audit_lesen is True
    assert p_admin.api_schluessel_verwalten is True

    # pruefer_readonly strictly stays read-only even if write flags are injected
    pruefer = _emp(
        "pruefer_readonly",
        berechtigungen_json={"mitarbeiter_bearbeiten": True, "lohn_auszahlung_buchen": True, "auswertung_export": True},
    )
    p_pruefer = resolve_berechtigungen(pruefer)
    assert p_pruefer.audit_lesen is True
    assert p_pruefer.mitarbeiter_bearbeiten is False
    assert p_pruefer.lohn_auszahlung_buchen is False
    assert p_pruefer.auswertung_export is False
    assert p_pruefer.api_schluessel_verwalten is False

    # Normal employee override
    disp = _emp("disponent", berechtigungen_json={"auftraege_sichtbarkeit": "eigene", "merkmale_verwalten": True})
    p_disp = resolve_berechtigungen(disp)
    assert p_disp.auftraege_sichtbarkeit == "eigene"
    assert p_disp.merkmale_verwalten is True

    with pytest.raises(ValueError):
        validate_berechtigungen_override({"unbekannt": True})
    with pytest.raises(ValueError):
        validate_berechtigungen_override({"mitarbeiter_bearbeiten": "yes"})


@pytest.mark.asyncio
async def test_auftraege_sichtbarkeit_eigene_and_alle(monkeypatch):
    kol_id = uuid4()
    own_order = SimpleNamespace(
        id=uuid4(), tenant_id=TENANT, name="Eigen", nummer="1", beschreibung=None,
        kunde=None, adresse=None, start_datum=None, ende_datum=None, status="aktiv",
        budget_stunden=None, is_active=True, created_at=datetime.now(timezone.utc),
        kolonne_id=kol_id, typ="kunde",
    )
    other_order = SimpleNamespace(
        id=uuid4(), tenant_id=TENANT, name="Fremd", nummer="2", beschreibung=None,
        kunde=None, adresse=None, start_datum=None, ende_datum=None, status="aktiv",
        budget_stunden=None, is_active=True, created_at=datetime.now(timezone.utc),
        kolonne_id=None, typ="kunde",
    )
    intern_order = SimpleNamespace(
        id=uuid4(), tenant_id=TENANT, name="Intern", nummer=None, beschreibung=None,
        kunde=None, adresse=None, start_datum=None, ende_datum=None, status="aktiv",
        budget_stunden=None, is_active=True, created_at=datetime.now(timezone.utc),
        kolonne_id=None, typ="intern",
    )
    repo = SimpleNamespace(
        list=AsyncMock(return_value=[own_order, other_order, intern_order]),
        list_standorte_map=AsyncMock(return_value={}),
    )
    monkeypatch.setattr(auftraege_router, "AuftragRepo", lambda _db: repo)
    monkeypatch.setattr(auftraege_helfer, "load_user_kolonne_ids", AsyncMock(return_value=frozenset({kol_id})))

    emp_eigene = _emp("disponent", kolonne_id=kol_id, berechtigungen_json={"auftraege_sichtbarkeit": "eigene"})
    db = _FakeDb([_res(scalars=[])])  # booked Zeitbuchung.auftrag_id = []
    res_eigene = await auftraege_router.list_auftraege(
        request=_req(),
        is_active=None,
        status_filter=None,
        current_user=_tok(emp_eigene),
        tenant_id=TENANT,
        db=db,
    )
    assert [a.name for a in res_eigene] == ["Eigen", "Intern"]

    emp_alle = _emp("mitarbeiter", berechtigungen_json={"auftraege_sichtbarkeit": "alle"})
    res_alle = await auftraege_router.list_auftraege(
        request=_req(),
        is_active=None,
        status_filter=None,
        current_user=_tok(emp_alle),
        tenant_id=TENANT,
        db=_FakeDb(),
    )
    assert len(res_alle) == 3


@pytest.mark.asyncio
async def test_mitarbeiter_private_contacts_and_lifecycle_historie():
    # Private contacts visible ONLY to admin / sachbearbeiter_lohn
    target = _emp("mitarbeiter", email_privat="priv@home.test", telefon_privat="0171-999")
    assert mitarbeiter_router._to_response(target, actor_role="admin").email_privat == "priv@home.test"
    assert mitarbeiter_router._to_response(target, actor_role="sachbearbeiter_lohn").telefon_privat == "0171-999"
    assert mitarbeiter_router._to_response(target, actor_role="disponent").email_privat is None
    assert mitarbeiter_router._to_response(target, actor_role="kolonnenführer").telefon_privat is None

    # Update with role switch + deactivation closes open Zeitmodell & bumps token_version
    admin = _emp("admin")
    open_zm = SimpleNamespace(gueltig_von=date(2026, 1, 1), gueltig_bis=None)
    db = _FakeDb([_res(scalar=target), _res(scalars=[open_zm])])
    with (
        patch.object(mitarbeiter_router.AuditRepo, "log", new=AsyncMock()),
        patch.object(mitarbeiter_router, "record_change_history", new=AsyncMock()),
    ):
        await mitarbeiter_router.update_mitarbeiter(
            request=_req("PATCH"),
            mitarbeiter_id=target.id,
            data=mitarbeiter_router.MitarbeiterUpdateRequest(
                abteilung="Hochbau",
                is_active=False,
                austrittsdatum=date(2026, 12, 31),
            ),
            current_user=_tok(admin),
            tenant_id=TENANT,
            db=db,
        )
    assert target.token_version == 1
    assert open_zm.gueltig_bis == date(2026, 12, 31)
    historie_rows = [x for x in db.added if isinstance(x, MitarbeiterHistorie)]
    assert {(h.kategorie, h.aktion) for h in historie_rows} == {
        ("abteilung", "wechsel"),
        ("beschaeftigung", "austritt"),
    }


@pytest.mark.asyncio
async def test_analytics_respects_auswertung_sichtbarkeit_keine():
    ma_blocked = _emp("disponent", berechtigungen_json={"auswertung_sichtbarkeit": "keine"})
    svc = AnalyticsService(_FakeDb())
    with pytest.raises(PermissionError):
        await svc.lade_mitarbeiter(tenant_id=TENANT, current_user=_tok(ma_blocked))


# =============================================================================
# 6. X-API-KEY HASHING & AUTH FALLBACK
# =============================================================================


@pytest.mark.asyncio
async def test_x_api_key_auth_fallback_and_read_scope_block():
    from app.core.auth import get_current_user as real_get_current_user

    raw_key = "zr_super_secret_test_key_123456"
    tok_row = SimpleNamespace(
        id=uuid4(),
        tenant_id=TENANT,
        name="ERP Sync",
        prefix=raw_key[:12],
        token_hash=hash_api_key(raw_key),
        scope="read",
        erstellt_von=None,
        gueltig_bis=datetime.now(timezone.utc) + timedelta(days=30),
        letzte_nutzung_am=None,
        is_active=True,
    )

    # Missing both Authorization and X-API-Key -> exact message preserved
    with pytest.raises(AuthError) as exc_missing:
        await real_get_current_user(request=_req("GET"), credentials=None, db=_FakeDb())
    assert exc_missing.value.detail == "Missing Authorization header or X-API-Key"

    # Read-scoped X-API-Key works on GET
    db_get = _FakeDb([_res(scalar=tok_row)])
    payload = await real_get_current_user(
        request=_req("GET", headers={"X-API-Key": raw_key}),
        credentials=None,
        db=db_get,
    )
    assert payload.tenant_id == TENANT
    assert payload.api_token_scope == "read"
    assert payload.mitarbeiter.rolle == "pruefer_readonly"

    # Read-scoped X-API-Key blocked on POST with 403
    db_post = _FakeDb([_res(scalar=tok_row)])
    with pytest.raises(HTTPException) as exc_write:
        await real_get_current_user(
            request=_req("POST", headers={"X-API-Key": raw_key}),
            credentials=None,
            db=db_post,
        )
    assert exc_write.value.status_code == 403


# =============================================================================
# 7. CROSS-CUTTING FIXES & GDPR DELETION
# =============================================================================


def test_zeitmodell_cross_cutting_fixes():
    # jahr accepts arbeitstage and works without arbeitstage too
    assert zm_svc.pruefe_konfiguration("jahr", {"soll_jahresstunden": 1920, "arbeitstage": ["mo", "di", "mi", "do", "fr"]}) == []
    assert zm_svc.tages_soll("jahr", {"soll_jahresstunden": 2000}, date(2026, 6, 15)) > Decimal("0.00")
    assert zm_svc.tages_soll("jahr", {"soll_jahresstunden": 2000}, date(2026, 6, 20)) == Decimal("0.00")

    # gleitzeit rejects <= 0 soll_wochenstunden
    errs = zm_svc.pruefe_konfiguration(
        "gleitzeit",
        {
            "soll_wochenstunden": 0,
            "arbeitstage": ["mo", "di", "mi", "do", "fr"],
            "rahmenzeit_von": "06:00",
            "rahmenzeit_bis": "20:00",
            "kernzeit_von": "09:00",
            "kernzeit_bis": "15:00",
        },
    )
    assert errs


@pytest.mark.asyncio
async def test_zeitmodell_zuweisung_patch_sets_gueltig_bis():
    admin = _emp("admin")
    zuw = SimpleNamespace(
        id=uuid4(),
        tenant_id=TENANT,
        mitarbeiter_id=uuid4(),
        zeitmodell_id=uuid4(),
        gueltig_von=date(2026, 1, 1),
        gueltig_bis=None,
        grund="Initial",
    )
    db = _FakeDb([_res(scalar=zuw)])
    with patch.object(zm_router, "record_change_history", new=AsyncMock()):
        res = await zm_router.zuweisung_aktualisieren(
            zuweisung_id=zuw.id,
            data=zm_router.ZuweisungUpdate(gueltig_bis=date(2026, 6, 30), grund="Modellwechsel"),
            db=db,
            tenant=_tok(admin),
        )
    assert res.gueltig_bis == date(2026, 6, 30)
    assert res.grund == "Modellwechsel"


@pytest.mark.asyncio
async def test_zertifikate_kolonnenfuehrer_crew_scoped_readonly(monkeypatch):
    kol_id = uuid4()
    kf = _emp("kolonnenführer", kolonne_id=kol_id)
    crew_member_id = uuid4()
    other_member_id = uuid4()
    z_own = SimpleNamespace(mitarbeiter_id=crew_member_id)
    z_other = SimpleNamespace(mitarbeiter_id=other_member_id)

    monkeypatch.setattr(
        zert_router.ZertifikatService,
        "liste",
        AsyncMock(return_value=[z_own, z_other]),
    )
    monkeypatch.setattr(zert_router, "resolve_department_scope", AsyncMock(return_value=SimpleNamespace(is_tenant_wide=False)))
    monkeypatch.setattr(zert_router, "load_allowed_kolonne_ids", AsyncMock(return_value={kol_id}))
    monkeypatch.setattr(zert_router, "load_scoped_user_ids", AsyncMock(return_value={crew_member_id}))

    res = await zert_router.liste(
        request=_req("GET"),
        mitarbeiter_id=None,
        ablaufend_in_tage=None,
        current_user=_tok(kf),
        tenant_id=TENANT,
        db=_FakeDb(),
    )
    assert [r.mitarbeiter_id for r in res] == [crew_member_id]


@pytest.mark.asyncio
async def test_sachbearbeiter_lohn_allowed_on_audit_and_monatsabschluss():
    lohn_user = _emp("sachbearbeiter_lohn")
    from app.core.auth import require_audit_leser, require_lohn_schreiber

    assert (await require_audit_leser(_tok(lohn_user))).user_id == lohn_user.id
    assert (await require_lohn_schreiber(_tok(lohn_user))).user_id == lohn_user.id


@pytest.mark.asyncio
async def test_gdpr_pseudonymization_clears_wave5_fields_and_dsgvo_merkmale():
    db = _FakeDb([
        SimpleNamespace(rowcount=1),  # mitarbeiter
        SimpleNamespace(rowcount=2),  # merkmal_werte
        SimpleNamespace(rowcount=0),  # zeiteintrag
        SimpleNamespace(rowcount=0),  # zeiteintrag_leistungen
        SimpleNamespace(rowcount=0),  # antrag
        SimpleNamespace(rowcount=1),  # urlaubskonten
        SimpleNamespace(rowcount=3),  # konto_bewegungen
        SimpleNamespace(rowcount=1),  # mitarbeiter_historie
    ])
    svc = GDPRDeletionService(db)
    res = await svc.execute_pseudonymization(user_id=uuid4(), tenant_id=TENANT)
    assert res["records_modified"]["merkmal_werte"] == 2
    assert res["records_modified"]["urlaubskonten"] == 1
    assert res["records_modified"]["konto_bewegungen"] == 3
    assert res["records_modified"]["mitarbeiter_historie"] == 1
    mit_sql = db.executed_sql[0][0]
    for col in ("namenskuerzel", "stammabteilung", "email_privat", "telefon_privat", "berechtigungen_json"):
        assert col in mit_sql
    mw_sql = db.executed_sql[1][0]
    assert "merkmal_werte" in mw_sql and "dsgvo_relevant = true" in mw_sql
    assert "intern_notiz = NULL" in db.executed_sql[2][0]
    assert "urlaubskonten" in db.executed_sql[5][0]
    assert "konto_bewegungen" in db.executed_sql[6][0]
    assert "mitarbeiter_historie" in db.executed_sql[7][0]
