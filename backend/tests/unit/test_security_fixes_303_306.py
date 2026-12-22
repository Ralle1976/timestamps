"""Regression tests for security & robustness issues #303, #304, #305, #306."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import UUID, uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from starlette.requests import Request

from app.core.auth import TokenPayload, require_tenant_admin
from app.models.auftrag import Auftrag
from app.models.kolonne import Kolonne
from app.models.kolonne_mitglied import KolonneMitglied
from app.models.mitarbeiter import Mitarbeiter
from app.models.planung_eintrag import PlanEintrag
from app.models.tenant import TenantSettings
from app.models.zeitbuchung import Zeitbuchung
from app.repositories.audit_repo import AuditRepo
from app.routers import auftrag_leistungen as lv_router
from app.routers import auftraege as auftraege_router
from app.routers import bauakte as bauakte_router
from app.routers import leistungen as leistungen_router
from app.routers import mitarbeiter as mitarbeiter_router
from app.routers import regieberichte as regie_router
from app.routers import urlaubskonten as urlaub_router
from app.schemas.aussendienst import RegieberichtCreateRequest
from app.schemas.urlaubskonto import UrlaubskontoCreateRequest
from app.services import urlaubskonto_service as uks

TENANT = uuid4()
K1 = uuid4()
K2 = uuid4()
AUFTRAG_K2_ID = uuid4()
AUFTRAG_K1_ID = uuid4()


def _req(method: str = "GET", path: str = "/api/v1/test") -> Request:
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


def _emp(
    rolle: str,
    *,
    kolonne_id: UUID | None = None,
    abteilung: str | None = None,
    berechtigungen_json: dict | None = None,
    emp_id: UUID | None = None,
):
    uid = emp_id or uuid4()
    return SimpleNamespace(
        id=uid,
        tenant_id=TENANT,
        auth_user_id=uid,
        email=f"{rolle}@demo.test",
        vorname="Test",
        nachname=rolle,
        name=f"Test {rolle}",
        namenskuerzel=None,
        personalnummer=None,
        rolle=rolle,
        kolonne_id=kolonne_id,
        abteilung=abteilung,
        stammabteilung=abteilung,
        qualifikation_id=None,
        telefon=None,
        eintrittsdatum=None,
        austrittsdatum=None,
        email_privat=None,
        telefon_privat=None,
        erfasst_eigene_zeit=rolle not in ("admin", "disponent", "projektleiter", "sachbearbeiter_lohn", "pruefer_readonly"),
        erfassungsmodus="kolonne" if rolle == "kolonnenführer" else "kommen_gehen",
        berechtigungen_json=berechtigungen_json,
        foto_storage_key=None,
        foto_einwilligung_am=None,
        is_active=True,
        token_version=0,
        created_at=datetime.now(timezone.utc),
    )


def _tok(emp) -> TokenPayload:
    tok = TokenPayload(
        {
            "sub": str(emp.id),
            "tenant_id": str(TENANT),
            "email": emp.email,
            "role": "authenticated",
        }
    )
    tok.mitarbeiter = emp
    return tok


class _Result:
    def __init__(self, *, scalar=None, scalars=None, rows=None):
        self._scalar = scalar
        self._scalars = list(scalars or ([] if scalar is None else [scalar]))
        self._rows = list(rows or [])

    def scalar_one_or_none(self):
        return self._scalar

    def scalars(self):
        scalars = self._scalars

        class _ScalarView:
            def all(self):
                return scalars

        return _ScalarView()

    def all(self):
        return self._rows if self._rows else self._scalars


class _ScopeDb:
    """Minimal AsyncSession fake that answers RBAC/order queries from in-memory rows."""

    def __init__(
        self,
        *,
        auftraege: list[SimpleNamespace] | None = None,
        kolonne_mitglieder: list[SimpleNamespace] | None = None,
        kolonnen: list[SimpleNamespace] | None = None,
        mitarbeiter: list[SimpleNamespace] | None = None,
        zeitbuchungen: list[SimpleNamespace] | None = None,
        aussendienst_aktiv: bool = True,
    ):
        self.auftraege = list(auftraege or [])
        self.kolonne_mitglieder = list(kolonne_mitglieder or [])
        self.kolonnen = list(kolonnen or [])
        self.mitarbeiter = list(mitarbeiter or [])
        self.zeitbuchungen = list(zeitbuchungen or [])
        self.aussendienst_aktiv = aussendienst_aktiv
        self.added: list[object] = []
        self.rolled_back = False

    async def execute(self, stmt):
        sql = str(stmt)
        desc = getattr(stmt, "column_descriptions", None) or []
        entity = desc[0].get("entity") if desc else None
        type_ = desc[0].get("type") if desc else None

        if entity is Auftrag:
            return _Result(scalar=self.auftraege[0] if self.auftraege else None, scalars=self.auftraege)
        if entity is TenantSettings or "tenant_settings.aussendienst_pro_aktiv" in sql:
            return _Result(scalar=self.aussendienst_aktiv)
        if entity is KolonneMitglied or "kolonne_mitglieder" in sql:
            if len(desc) == 1:
                ids = [km.kolonne_id for km in self.kolonne_mitglieder]
                return _Result(scalars=ids)
            return _Result(rows=[(km.user_id, km.kolonne_id) for km in self.kolonne_mitglieder])
        if entity is Kolonne or "kolonnen.id" in sql:
            return _Result(scalars=[k.id for k in self.kolonnen])
        if entity is Mitarbeiter:
            if len(desc) == 1 and desc[0].get("expr") is not Mitarbeiter:
                return _Result(scalars=[m.kolonne_id for m in self.mitarbeiter if m.kolonne_id])
            return _Result(scalar=self.mitarbeiter[0] if self.mitarbeiter else None, scalars=self.mitarbeiter)
        if entity is Zeitbuchung or "zeitbuchungen" in sql:
            if type_ is UUID:
                return _Result(scalar=None, scalars=[])
            return _Result(scalar=self.zeitbuchungen[0] if self.zeitbuchungen else None, scalars=self.zeitbuchungen)
        if entity is PlanEintrag:
            return _Result(scalar=None, scalars=[])
        return _Result(scalar=None, scalars=[])

    def add(self, obj):
        if getattr(obj, "id", None) is None:
            obj.id = uuid4()
        if getattr(obj, "created_at", None) is None:
            obj.created_at = datetime.now(timezone.utc)
        self.added.append(obj)

    async def flush(self):
        return None

    async def commit(self):
        return None

    async def rollback(self):
        self.rolled_back = True


# =============================================================================
# #303: GET /auftraege/{id}/lv & /leistungen visibility parity across roles
# =============================================================================


@pytest.mark.parametrize(
    ("rolle", "kolonne_id", "erwartet_status"),
    [
        ("admin", None, 200),
        ("sachbearbeiter_lohn", None, 200),
        ("disponent", K1, 403),
        ("projektleiter", K1, 403),
        ("kolonnenführer", K1, 403),
        ("mitarbeiter", K1, 403),
        ("disponent", K2, 200),
        ("projektleiter", K2, 200),
        ("kolonnenführer", K2, 200),
        ("mitarbeiter", K2, 200),
    ],
)
@pytest.mark.asyncio
async def test_303_lv_detail_liste_und_bauakte_gleiche_sichtbarkeit(
    monkeypatch, rolle: str, kolonne_id: UUID | None, erwartet_status: int
):
    auftrag_k2 = SimpleNamespace(
        id=AUFTRAG_K2_ID,
        tenant_id=TENANT,
        name="Auftrag K2",
        nummer="A-K2",
        beschreibung=None,
        kunde=None,
        adresse=None,
        start_datum=None,
        ende_datum=None,
        status="aktiv",
        budget_stunden=None,
        is_active=True,
        created_at=datetime.now(timezone.utc),
        kolonne_id=K2,
        arbzg_zeitzone=None,
        typ="kunde",
        standorte=[],
    )
    abteilung = "Abt-1" if kolonne_id == K1 else ("Abt-2" if kolonne_id == K2 else None)
    actor = _emp(rolle, kolonne_id=kolonne_id, abteilung=abteilung)
    tok = _tok(actor)
    db = _ScopeDb(
        auftraege=[auftrag_k2],
        kolonne_mitglieder=[SimpleNamespace(user_id=actor.id, kolonne_id=kolonne_id)] if kolonne_id else [],
        mitarbeiter=[actor],
    )

    fake_auftrag_repo = SimpleNamespace(
        get=AsyncMock(return_value=auftrag_k2),
        list=AsyncMock(return_value=[auftrag_k2]),
        list_standorte_map=AsyncMock(return_value={}),
    )
    fake_lv_repo = SimpleNamespace(list=AsyncMock(return_value=[]))
    fake_leistung_repo = SimpleNamespace(list=AsyncMock(return_value=[]))

    monkeypatch.setattr("app.routers.auftraege_helfer.AuftragRepo", lambda _db: fake_auftrag_repo)
    monkeypatch.setattr(auftraege_router, "AuftragRepo", lambda _db: fake_auftrag_repo)
    monkeypatch.setattr(lv_router, "LeistungRepo", lambda _db: fake_lv_repo)
    monkeypatch.setattr(leistungen_router, "AuftragRepo", lambda _db: fake_auftrag_repo)
    monkeypatch.setattr(leistungen_router, "AuftragsLeistungRepo", lambda _db: fake_leistung_repo)

    # 1. Liste
    liste = await auftraege_router.list_auftraege(
        request=_req("GET", "/api/v1/auftraege"),
        is_active=None,
        status_filter=None,
        current_user=tok,
        tenant_id=TENANT,
        db=db,
    )
    assert len(liste) == (1 if erwartet_status == 200 else 0)

    # 2. Detail + 3. LV + 4. Leistungen + 5. Bauakte (operative Rollen)
    if erwartet_status == 200:
        detail = await auftraege_router.get_auftrag(
            request=_req("GET"), auftrag_id=AUFTRAG_K2_ID, current_user=tok, tenant_id=TENANT, db=db
        )
        assert detail.id == AUFTRAG_K2_ID
        assert (
            await lv_router.list_leistungen(
                request=_req("GET"), auftrag_id=AUFTRAG_K2_ID, current_user=tok, tenant_id=TENANT, db=db
            )
            == []
        )
        assert (
            await leistungen_router.list_leistungen(
                request=_req("GET"), auftrag_id=AUFTRAG_K2_ID, nur_aktive=True, current_user=tok, tenant_id=TENANT, db=db
            )
            == []
        )
        if rolle != "sachbearbeiter_lohn":
            with patch.object(bauakte_router, "lade_bauakte_uebersicht", new=AsyncMock(return_value={"ok": True})):
                res = await bauakte_router.get_bauakte(
                    request=_req("GET"), auftrag_id=AUFTRAG_K2_ID, include_storniert=False, current_user=tok, tenant_id=TENANT, db=db
                )
                assert res == {"ok": True}
    else:
        with pytest.raises(HTTPException) as exc_detail:
            await auftraege_router.get_auftrag(
                request=_req("GET"), auftrag_id=AUFTRAG_K2_ID, current_user=tok, tenant_id=TENANT, db=db
            )
        assert exc_detail.value.status_code == 403

        with pytest.raises(HTTPException) as exc_lv:
            await lv_router.list_leistungen(
                request=_req("GET"), auftrag_id=AUFTRAG_K2_ID, current_user=tok, tenant_id=TENANT, db=db
            )
        assert exc_lv.value.status_code == 403
        assert exc_lv.value.detail == exc_detail.value.detail

        with pytest.raises(HTTPException) as exc_leist:
            await leistungen_router.list_leistungen(
                request=_req("GET"), auftrag_id=AUFTRAG_K2_ID, nur_aktive=True, current_user=tok, tenant_id=TENANT, db=db
            )
        assert exc_leist.value.status_code == 403
        assert exc_leist.value.detail == exc_detail.value.detail

        if rolle not in ("sachbearbeiter_lohn", "disponent", "projektleiter"):
            with pytest.raises(HTTPException) as exc_bau:
                await bauakte_router.get_bauakte(
                    request=_req("GET"), auftrag_id=AUFTRAG_K2_ID, include_storniert=False, current_user=tok, tenant_id=TENANT, db=db
                )
            assert exc_bau.value.status_code == 403


# =============================================================================
# #304: Delegierter Mitarbeiter-Editor darf Rolle & Berechtigungen nie ändern
# =============================================================================


@pytest.mark.parametrize("rolle", ["disponent", "kolonnenführer", "mitarbeiter"])
@pytest.mark.asyncio
async def test_304_delegierter_editor_blockt_rolle_und_berechtigungen(rolle: str):
    editor = _emp(rolle, berechtigungen_json={"mitarbeiter_bearbeiten": True})
    tok = _tok(editor)
    target = _emp("mitarbeiter", emp_id=editor.id)
    db = _ScopeDb(mitarbeiter=[target])

    # Dependency lässt den delegierten Bearbeiter grundsätzlich durch …
    assert await mitarbeiter_router._require_mitarbeiter_bearbeiter(tok) is tok

    # 1a. PATCH rolle -> 403
    with pytest.raises(HTTPException) as exc_rolle:
        await mitarbeiter_router.update_mitarbeiter(
            request=_req("PATCH"),
            mitarbeiter_id=target.id,
            data=mitarbeiter_router.MitarbeiterUpdateRequest(rolle="admin"),
            current_user=tok,
            tenant_id=TENANT,
            db=db,
        )
    assert exc_rolle.value.status_code == 403
    assert target.rolle == "mitarbeiter"

    # 1b. PATCH berechtigungen_json -> 403
    with pytest.raises(HTTPException) as exc_perms:
        await mitarbeiter_router.update_mitarbeiter(
            request=_req("PATCH"),
            mitarbeiter_id=target.id,
            data=mitarbeiter_router.MitarbeiterUpdateRequest(
                berechtigungen_json={"mitarbeiter_bearbeiten": True}
            ),
            current_user=tok,
            tenant_id=TENANT,
            db=db,
        )
    assert exc_perms.value.status_code == 403

    # 2. POST /mitarbeiter mit rolle=admin oder berechtigungen_json -> 403
    with pytest.raises(HTTPException) as exc_create_role:
        await mitarbeiter_router.create_mitarbeiter(
            request=_req("POST"),
            data=mitarbeiter_router.MitarbeiterCreateRequest(
                vorname="Neu",
                nachname="Admin",
                email="neu-admin@example.com",
                password="SicheresPasswort123!",
                rolle="admin",
            ),
            current_user=tok,
            tenant_id=TENANT,
            db=db,
        )
    assert exc_create_role.value.status_code == 403

    with pytest.raises(HTTPException) as exc_create_perms:
        await mitarbeiter_router.create_mitarbeiter(
            request=_req("POST"),
            data=mitarbeiter_router.MitarbeiterCreateRequest(
                vorname="Neu",
                nachname="Privilegiert",
                email="neu-priv@example.com",
                password="SicheresPasswort123!",
                berechtigungen_json={"mitarbeiter_bearbeiten": True},
            ),
            current_user=tok,
            tenant_id=TENANT,
            db=db,
        )
    assert exc_create_perms.value.status_code == 403

    # 3. PUT /mitarbeiter/{id}/berechtigungen hängt an require_tenant_admin -> 403
    with pytest.raises(HTTPException) as exc_put:
        await require_tenant_admin(current_user=tok)
    assert exc_put.value.status_code == 403

    # Stammdaten-Änderung ohne Rolle/Berechtigungen bleibt erlaubt (200).
    with (
        patch.object(mitarbeiter_router.AuditRepo, "log", new=AsyncMock()),
        patch.object(mitarbeiter_router, "record_change_history", new=AsyncMock()),
    ):
        updated = await mitarbeiter_router.update_mitarbeiter(
            request=_req("PATCH"),
            mitarbeiter_id=target.id,
            data=mitarbeiter_router.MitarbeiterUpdateRequest(telefon="0171-123456"),
            current_user=tok,
            tenant_id=TENANT,
            db=db,
        )
    assert updated.telefon == "0171-123456"
    assert updated.rolle == "mitarbeiter"


# =============================================================================
# #305: POST /aussendienst/regieberichte prüft sichtbaren Auftrags-Scope
# =============================================================================


@pytest.mark.parametrize(
    ("rolle", "kolonne_id", "erwartet_status"),
    [
        ("admin", None, 201),
        ("pruefer_readonly", None, 403),
        ("disponent", K1, 403),
        ("projektleiter", K1, 403),
        ("kolonnenführer", K1, 403),
        ("mitarbeiter", K1, 403),
        ("disponent", K2, 201),
        ("projektleiter", K2, 201),
        ("kolonnenführer", K2, 201),
        ("mitarbeiter", K2, 201),
    ],
)
@pytest.mark.asyncio
async def test_305_regiebericht_anlegen_prueft_auftrag_scope(
    monkeypatch, rolle: str, kolonne_id: UUID | None, erwartet_status: int
):
    auftrag_k2 = SimpleNamespace(id=AUFTRAG_K2_ID, tenant_id=TENANT, kolonne_id=K2, typ="kunde")
    abteilung = "Abt-1" if kolonne_id == K1 else ("Abt-2" if kolonne_id == K2 else None)
    actor = _emp(rolle, kolonne_id=kolonne_id, abteilung=abteilung)
    tok = _tok(actor)
    db = _ScopeDb(
        auftraege=[auftrag_k2],
        kolonne_mitglieder=[SimpleNamespace(user_id=actor.id, kolonne_id=kolonne_id)] if kolonne_id else [],
        mitarbeiter=[actor],
        aussendienst_aktiv=True,
    )

    monkeypatch.setattr(
        "app.routers.auftraege_helfer.AuftragRepo",
        lambda _db: SimpleNamespace(get=AsyncMock(return_value=auftrag_k2)),
    )

    payload = RegieberichtCreateRequest(
        auftrag_id=AUFTRAG_K2_ID,
        titel="Zusatzarbeit K2",
    )

    if erwartet_status == 201:
        fake_bericht = SimpleNamespace(
            id=uuid4(),
            tenant_id=TENANT,
            auftrag_id=AUFTRAG_K2_ID,
            zeitbuchung_id=None,
            erstellt_von_user_id=actor.id,
            bericht_nummer="RG-2026-001",
            titel="Zusatzarbeit K2",
            positionen=None,
            material_notiz=None,
            kunden_notiz=None,
            ist_produktiv=True,
            uebernachtung=False,
            kilometer=None,
            status="offen",
            unterschrift_png=None,
            unterschrift_zeitpunkt=None,
            unterzeichner_name=None,
            unterschrift_hash=None,
            pdf_bytes=None,
            pdf_hash=None,
            pdf_erzeugt_am=None,
            storno_grund=None,
            storniert_am=None,
            created_at=datetime.now(timezone.utc),
        )
        with (
            patch.object(regie_router.RegieberichtService, "anlegen", new=AsyncMock(return_value=fake_bericht)),
            patch.object(regie_router.AuditRepo, "log", new=AsyncMock()),
        ):
            res = await regie_router.anlegen_regiebericht(
                request=_req("POST"),
                data=payload,
                current_user=tok,
                tenant_id=TENANT,
                db=db,
            )
        assert res.auftrag_id == AUFTRAG_K2_ID
    else:
        with pytest.raises(HTTPException) as exc:
            await regie_router.anlegen_regiebericht(
                request=_req("POST"),
                data=payload,
                current_user=tok,
                tenant_id=TENANT,
                db=db,
            )
        assert exc.value.status_code == 403
        if rolle != "pruefer_readonly":
            assert exc.value.detail == "Zugriff außerhalb der eigenen Abteilung oder Kolonne nicht erlaubt"
        assert db.rolled_back is True


@pytest.mark.asyncio
async def test_305_regiebericht_blockt_fremde_zeitbuchung_auf_auftrag_k2(monkeypatch):
    auftrag_k1 = SimpleNamespace(id=AUFTRAG_K1_ID, tenant_id=TENANT, kolonne_id=K1, typ="kunde")
    auftrag_k2 = SimpleNamespace(id=AUFTRAG_K2_ID, tenant_id=TENANT, kolonne_id=K2, typ="kunde")
    actor = _emp("mitarbeiter", kolonne_id=K1, abteilung="Abt-1")
    tok = _tok(actor)
    zb_k2 = SimpleNamespace(
        id=uuid4(),
        tenant_id=TENANT,
        user_id=actor.id,
        kolonne_id=K2,
        auftrag_id=AUFTRAG_K2_ID,
    )
    db = _ScopeDb(
        auftraege=[auftrag_k1, auftrag_k2],
        kolonne_mitglieder=[SimpleNamespace(user_id=actor.id, kolonne_id=K1)],
        mitarbeiter=[actor],
        zeitbuchungen=[zb_k2],
        aussendienst_aktiv=True,
    )

    async def _get_auftrag(*, tenant_id, auftrag_id):
        return auftrag_k1 if auftrag_id == AUFTRAG_K1_ID else auftrag_k2

    monkeypatch.setattr(
        "app.routers.auftraege_helfer.AuftragRepo",
        lambda _db: SimpleNamespace(get=AsyncMock(side_effect=_get_auftrag)),
    )

    with pytest.raises(HTTPException) as exc:
        await regie_router.anlegen_regiebericht(
            request=_req("POST"),
            data=RegieberichtCreateRequest(
                auftrag_id=AUFTRAG_K1_ID,
                zeitbuchung_id=zb_k2.id,
                titel="Verschobene Buchung",
            ),
            current_user=tok,
            tenant_id=TENANT,
            db=db,
        )
    assert exc.value.status_code == 403
    assert exc.value.detail == "Zugriff außerhalb der eigenen Abteilung oder Kolonne nicht erlaubt"


# =============================================================================
# #306: Urlaubskonto parallele Anlage -> IntegrityError wird 409 Conflict
# =============================================================================


@pytest.mark.asyncio
async def test_306_konto_erstellen_fängt_unique_integrity_error_als_value_error():
    class _UniqueErr(Exception):
        constraint_name = "unique_urlaubskonto_tenant_user_jahr"
        sqlstate = "23505"

    db = _ScopeDb()
    db.flush = AsyncMock(side_effect=IntegrityError("INSERT INTO urlaubskonten", {}, _UniqueErr()))

    with patch.object(uks, "konto_holen", new=AsyncMock(return_value=None)):
        with pytest.raises(ValueError) as exc:
            await uks.konto_erstellen(
                db,
                TENANT,
                user_id=uuid4(),
                jahr=2033,
                jahresanspruch_tage=Decimal("30"),
            )
    assert str(exc.value) == "Es existiert bereits ein Urlaubskonto für 2033"


def test_306_post_urlaubskonten_gibt_409_ohne_error_log_bei_integrity_error():
    import asyncio

    class _UniqueErr(Exception):
        constraint_name = "unique_urlaubskonto_tenant_user_jahr"
        sqlstate = "23505"

    admin = _emp("admin")
    target_id = uuid4()
    db = _ScopeDb(mitarbeiter=[admin])
    db.flush = AsyncMock(side_effect=IntegrityError("INSERT INTO urlaubskonten", {}, _UniqueErr()))

    async def _call():
        with (
            patch.object(urlaub_router, "assert_mitarbeiter_im_mandanten", new=AsyncMock()),
            patch.object(urlaub_router, "stamm_fenster", new=AsyncMock(return_value=(None, None))),
            patch.object(uks, "konto_holen", new=AsyncMock(return_value=None)),
            patch.object(urlaub_router.logger, "error") as err_log,
        ):
            with pytest.raises(HTTPException) as exc:
                await urlaub_router.create_konto(
                    request=_req("POST", "/api/v1/urlaubskonten"),
                    data=UrlaubskontoCreateRequest(
                        user_id=target_id,
                        jahr=2033,
                        jahresanspruch_tage=Decimal("30"),
                    ),
                    current_user=_tok(admin),
                    tenant_id=TENANT,
                    db=db,
                )
            err_log.assert_not_called()
            return exc.value

    exc = asyncio.run(_call())
    assert exc.status_code == 409
    assert exc.detail == "Es existiert bereits ein Urlaubskonto für 2033"
    assert db.rolled_back is True
