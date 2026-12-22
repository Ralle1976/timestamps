"""
Regression & Scaling Tests fuer GitHub #124:
- O(1) SQL-Queries bei 311 Mitarbeitern in GET /urlaubskonten und GET /urlaubskonten/matrix
- Exakte Ergebnis-Paritaet zwischen konten_staende_batch und konto_stand
- Suche (q), Paging (limit/offset), X-Total-Count, ILIKE-Escaping & Matrix-Kollisionserhalt
"""
from datetime import UTC, date, datetime
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest
from starlette.requests import Request
from starlette.responses import Response

from app.models.antrag import Antrag
from app.models.urlaubskonto import Urlaubskonto
from app.routers import urlaubskonten as urlaubskonten_router
from app.services import urlaubskonto_batch_service as batch_svc
from app.services import urlaubskonto_matrix_service as matrix_svc
from app.services import urlaubskonto_service as uks


def _make_request(path: str = "/api/v1/urlaubskonten") -> Request:
    return Request(
        {
            "type": "http",
            "method": "GET",
            "path": path,
            "headers": [],
            "query_string": b"",
            "client": ("127.0.0.1", 12345),
        }
    )


def _token(tenant_id, user_id, rolle: str = "admin"):
    ma = SimpleNamespace(
        id=user_id,
        tenant_id=tenant_id,
        rolle=rolle,
        abteilung=None,
        kolonne_id=None,
        is_active=True,
    )
    return SimpleNamespace(
        user_id=user_id,
        tenant_id=tenant_id,
        role=rolle,
        mitarbeiter=ma,
    )


class _FakeResult:
    def __init__(self, *, scalar=None, scalars_list=None, all_list=None):
        self._scalar = scalar
        self._scalars = scalars_list if scalars_list is not None else []
        self._all = all_list if all_list is not None else []

    def scalar_one(self):
        return self._scalar

    def scalar_one_or_none(self):
        return self._scalar

    def scalars(self):
        return SimpleNamespace(all=lambda: list(self._scalars))

    def all(self):
        return list(self._all)


def _make_konto(tenant_id, user_id, jahr: int = 2026, **kw) -> Urlaubskonto:
    now = datetime(2026, 1, 15, 10, 0, tzinfo=UTC)
    return Urlaubskonto(
        id=uuid4(),
        tenant_id=tenant_id,
        user_id=user_id,
        jahr=jahr,
        jahresanspruch_tage=kw.get("jahresanspruch_tage", Decimal("30.0")),
        uebertrag_tage=kw.get("uebertrag_tage", Decimal("2.0")),
        eintrittsdatum=kw.get("eintrittsdatum"),
        austrittsdatum=kw.get("austrittsdatum"),
        verfallen_am=kw.get("verfallen_am", date(jahr + 1, 3, 31)),
        created_at=now,
        updated_at=now,
    )


@pytest.mark.asyncio
async def test_get_konten_311_employees_executes_constant_o1_queries():
    """Repro-Guard #124: 311 Konten duerfen nicht ~1.881 SQL-Queries ausloesen,
    sondern konstant <= 8 Statements (und mit limit=20 nur 20 Konten liefern)."""
    tenant_id = uuid4()
    admin_id = uuid4()
    user_ids = [uuid4() for _ in range(311)]
    konten = [_make_konto(tenant_id, uid, 2026) for uid in user_ids]
    rows_page = [(konten[i], f"Mitarbeiter {i:03d}", f"{1000 + i}", True) for i in range(20)]

    queries_executed = []

    async def _execute(stmt, *args, **kwargs):
        sql_txt = str(stmt)
        queries_executed.append(sql_txt)
        if "count(" in sql_txt.lower():
            return _FakeResult(scalar=311)
        if "FROM urlaubskonten" in sql_txt and "LEFT OUTER JOIN mitarbeiter" in sql_txt:
            return _FakeResult(all_list=rows_page)
        if "FROM mitarbeiter_zeitmodelle" in sql_txt:
            return _FakeResult(all_list=[])
        if "FROM antrag" in sql_txt:
            return _FakeResult(scalars_list=[])
        if "FROM konto_bewegungen" in sql_txt:
            return _FakeResult(all_list=[])
        return _FakeResult()

    db = SimpleNamespace(execute=AsyncMock(side_effect=_execute), commit=AsyncMock())
    resp = Response()

    with patch.object(
        batch_svc,
        "ArbeitszeitkalenderRepo",
        lambda _db: SimpleNamespace(
            get_kalender=AsyncMock(return_value=SimpleNamespace(arbeitstage_liste=["mo", "di", "mi", "do", "fr"])),
            list_feiertage=AsyncMock(return_value=[]),
        ),
    ), patch.object(uks, "betriebsferien_lesen", AsyncMock(return_value=[])):
        out = await urlaubskonten_router.get_konten(
            request=_make_request(),
            response=resp,
            jahr=2026,
            q=None,
            limit=20,
            offset=0,
            current_user=_token(tenant_id, admin_id, "admin"),
            tenant_id=tenant_id,
            db=db,
        )

    assert len(out) == 20
    assert resp.headers["X-Total-Count"] == "311"
    # 1 count + 1 paged select + 1 zeitmodelle + 1 antraege + 1 bewegungen (+ 3 kalender/feiertage/ferien via mocks) <= 8
    assert len(queries_executed) <= 5
    assert out[0].konto.mitarbeiter_name == "Mitarbeiter 000"
    assert out[0].konto.personalnummer == "1000"
    assert out[0].konto.mitarbeiter_aktiv is True
    assert out[0].stand.verbleibend_tage == 32.0
    # is_active comes from the paged select itself, not from a lookup per account (#125).
    paged_select = next(
        sql for sql in queries_executed if "LEFT OUTER JOIN mitarbeiter" in sql and "count(" not in sql.lower()
    )
    assert "mitarbeiter.is_active" in paged_select.lower()


@pytest.mark.asyncio
async def test_konten_staende_batch_matches_single_konto_stand_parity():
    """Batch-Stand liefert exakt dieselben Werte wie konto_stand fuer diverse Sonderfaelle."""
    tenant_id = uuid4()
    u1, u2 = uuid4(), uuid4()
    k1 = _make_konto(
        tenant_id,
        u1,
        2026,
        jahresanspruch_tage=Decimal("24.0"),
        uebertrag_tage=Decimal("4.0"),
        verfallen_am=date(2026, 3, 31),
    )
    k2 = _make_konto(
        tenant_id,
        u2,
        2026,
        jahresanspruch_tage=Decimal("30.0"),
        uebertrag_tage=Decimal("5.0"),
        eintrittsdatum=date(2026, 7, 1),
        verfallen_am=date(2027, 3, 31),
    )
    a1 = Antrag(
        tenant_id=tenant_id,
        user_id=u1,
        typ="urlaub",
        von_datum=date(2026, 6, 8),
        bis_datum=date(2026, 6, 12),
        status="genehmigt",
    )
    a2 = Antrag(
        tenant_id=tenant_id,
        user_id=u2,
        typ="urlaub",
        von_datum=date(2026, 8, 3),
        bis_datum=date(2026, 8, 5),
        status="genehmigt",
    )

    kalender = SimpleNamespace(arbeitstage_liste=["mo", "di", "mi", "do", "fr"])
    zm_u1 = (date(2026, 1, 1), None, {"arbeitstage": ["mo", "di", "mi", "do"]}, None)

    # Single-Mode Werte fuer k1 & k2 berechnen
    async def _exec_single_k1(stmt, *a, **kw):
        s = str(stmt)
        if "mitarbeiter_zeitmodelle" in s:
            return _FakeResult(all_list=[zm_u1])
        if "FROM antrag" in s:
            return _FakeResult(scalars_list=[a1])
        if "FROM konto_bewegungen" in s:
            return _FakeResult(scalar=Decimal("-1.5"))
        return _FakeResult()

    async def _exec_single_k2(stmt, *a, **kw):
        s = str(stmt)
        if "mitarbeiter_zeitmodelle" in s:
            return _FakeResult(all_list=[])
        if "FROM antrag" in s:
            return _FakeResult(scalars_list=[a2])
        if "FROM konto_bewegungen" in s:
            return _FakeResult(scalar=Decimal("2.0"))
        return _FakeResult()

    async def _exec_batch(stmt, *a, **kw):
        s = str(stmt)
        if "mitarbeiter_zeitmodelle" in s:
            return _FakeResult(all_list=[(u1, *zm_u1)])
        if "FROM antrag" in s:
            return _FakeResult(scalars_list=[a1, a2])
        if "FROM konto_bewegungen" in s:
            return _FakeResult(all_list=[(u1, Decimal("-1.5")), (u2, Decimal("2.0"))])
        return _FakeResult()

    stichtag = date(2026, 6, 15)

    def repo(_db):
        return SimpleNamespace(
            get_kalender=AsyncMock(return_value=kalender),
            list_feiertage=AsyncMock(return_value=[]),
        )

    # Einzel- und Batch-Pfad laden den Kalender jeweils ueber ihr eigenes Modul.
    with patch.object(uks, "ArbeitszeitkalenderRepo", repo), patch.object(
        batch_svc, "ArbeitszeitkalenderRepo", repo
    ), patch.object(uks, "betriebsferien_lesen", AsyncMock(return_value=[])):
        s1 = await uks.konto_stand(SimpleNamespace(execute=AsyncMock(side_effect=_exec_single_k1)), tenant_id, k1, stichtag=stichtag)
        s2 = await uks.konto_stand(SimpleNamespace(execute=AsyncMock(side_effect=_exec_single_k2)), tenant_id, k2, stichtag=stichtag)
        batch = await batch_svc.konten_staende_batch(
            SimpleNamespace(execute=AsyncMock(side_effect=_exec_batch)),
            tenant_id,
            [k1, k2],
            jahr=2026,
            stichtag=stichtag,
        )

    assert batch[u1] == s1
    assert batch[u2] == s2
    # u1: 4-Tage-Woche -> 4 verbrauchte Tage, Uebertrag 4.0 verfallen (>31.03.), -1.5 Korrektur => 24 - 1.5 - 4 = 18.5
    assert batch[u1]["verbleibend_tage"] == 18.5
    # u2: Eintritt 01.07. -> 15.0 Anspruch + 5.0 Uebertrag + 2.0 Korrektur - 3.0 Verbrauch = 19.0
    assert batch[u2]["verbleibend_tage"] == 19.0


@pytest.mark.asyncio
async def test_matrix_311_employees_o1_queries_paging_and_keeps_all_collisions():
    """Matrix paginiert zeilen auf 20, fuehrt keinen N+1-Loop aus und erhaelt
    Team-Kollisionen auch fuer Mitarbeiter jenseits der aktuellen Seite."""
    tenant_id = uuid4()
    admin_id = uuid4()
    kol_id = uuid4()
    kol = SimpleNamespace(id=kol_id, tenant_id=tenant_id, name="Kolonne Nord", is_active=True)

    mitarbeiter = [
        SimpleNamespace(
            id=uuid4(),
            tenant_id=tenant_id,
            name=f"Person {i:03d}",
            personalnummer=f"PNR-{i:03d}",
            kolonne_id=kol_id,
            is_active=True,
        )
        for i in range(311)
    ]
    konten = [_make_konto(tenant_id, m.id, 2026) for m in mitarbeiter]

    # Kollision zwischen Person 250 und Person 251 (liegen NICHT auf Seite 1!)
    antrag_250 = Antrag(
        id=uuid4(),
        tenant_id=tenant_id,
        user_id=mitarbeiter[250].id,
        typ="urlaub",
        von_datum=date(2026, 6, 8),
        bis_datum=date(2026, 6, 10),
        status="genehmigt",
    )
    antrag_251 = Antrag(
        id=uuid4(),
        tenant_id=tenant_id,
        user_id=mitarbeiter[251].id,
        typ="urlaub",
        von_datum=date(2026, 6, 9),
        bis_datum=date(2026, 6, 11),
        status="genehmigt",
    )

    executed = []

    async def _exec(stmt, *args, **kwargs):
        s = str(stmt)
        executed.append(s)
        if "UNION ALL" in s:
            # Kolonnenkreis der Zeilen (#216): alle 311 stehen in derselben Kolonne
            return _FakeResult(all_list=[(m.id, kol_id) for m in mitarbeiter])
        if "FROM kolonnen" in s:
            return _FakeResult(scalars_list=[kol])
        if "FROM mitarbeiter_zeitmodelle" in s:
            return _FakeResult(all_list=[])
        if "FROM mitarbeiter" in s:
            return _FakeResult(scalars_list=mitarbeiter)
        if "FROM urlaubskonten" in s:
            return _FakeResult(scalars_list=konten)
        if "FROM antrag" in s:
            return _FakeResult(scalars_list=[antrag_250, antrag_251])
        if "FROM konto_bewegungen" in s:
            return _FakeResult(all_list=[])
        return _FakeResult()

    db = SimpleNamespace(execute=AsyncMock(side_effect=_exec))
    with patch.object(
        matrix_svc,
        "ArbeitszeitkalenderRepo",
        lambda _db: SimpleNamespace(list_feiertage=AsyncMock(return_value=[])),
    ), patch.object(matrix_svc, "betriebsferien_lesen", AsyncMock(return_value=[])), patch.object(
        batch_svc,
        "ArbeitszeitkalenderRepo",
        lambda _db: SimpleNamespace(
            get_kalender=AsyncMock(return_value=None),
            list_feiertage=AsyncMock(return_value=[]),
        ),
    ):
        res = await matrix_svc.lade_abwesenheits_matrix(
            db,
            tenant_id=tenant_id,
            current_user=_token(tenant_id, admin_id, "admin"),
            von=date(2026, 6, 8),
            bis=date(2026, 6, 14),
            limit=20,
            offset=0,
        )

    assert len(res["zeilen"]) == 20
    assert res["total_zeilen"] == 311
    assert res["limit"] == 20
    assert res["offset"] == 0
    assert len(executed) <= 8
    # Kollision am 09.06. und 10.06. zwischen Person 250 & 251 bleibt sichtbar!
    koll_tage = {k["datum"] for k in res["kollisionen"]}
    assert date(2026, 6, 9) in koll_tage
    assert date(2026, 6, 10) in koll_tage


@pytest.mark.asyncio
async def test_matrix_search_filter_and_non_admin_rbac():
    """Matrix-Suche filtert nach Name/Personalnummer; normale Mitarbeiter sehen nur eigenen Resturlaub."""
    tenant_id = uuid4()
    kol_id = uuid4()
    ma_self = SimpleNamespace(id=uuid4(), tenant_id=tenant_id, name="Anna Selbst", personalnummer="101", kolonne_id=kol_id, is_active=True)
    ma_col = SimpleNamespace(id=uuid4(), tenant_id=tenant_id, name="Berta Kollegin", personalnummer="202", kolonne_id=kol_id, is_active=True)
    konten = [_make_konto(tenant_id, ma_self.id, 2026), _make_konto(tenant_id, ma_col.id, 2026)]

    async def _exec(stmt, *args, **kwargs):
        s = str(stmt)
        if "UNION ALL" in s:
            # Kolonnenkreis (#216): beide stehen in derselben Kolonne
            return _FakeResult(all_list=[(ma_self.id, kol_id), (ma_col.id, kol_id)])
        if "FROM kolonnen" in s:
            return _FakeResult(scalars_list=[])
        if "FROM mitarbeiter_zeitmodelle" in s:
            return _FakeResult(all_list=[])
        if "FROM mitarbeiter" in s:
            return _FakeResult(scalars_list=[ma_self, ma_col])
        if "FROM urlaubskonten" in s:
            return _FakeResult(scalars_list=konten)
        if "FROM antrag" in s:
            return _FakeResult(scalars_list=[])
        if "FROM konto_bewegungen" in s:
            return _FakeResult(all_list=[])
        return _FakeResult()

    db = SimpleNamespace(execute=AsyncMock(side_effect=_exec))
    with patch.object(
        matrix_svc,
        "ArbeitszeitkalenderRepo",
        lambda _db: SimpleNamespace(list_feiertage=AsyncMock(return_value=[])),
    ), patch.object(matrix_svc, "betriebsferien_lesen", AsyncMock(return_value=[])), patch.object(
        batch_svc,
        "ArbeitszeitkalenderRepo",
        lambda _db: SimpleNamespace(
            get_kalender=AsyncMock(return_value=None),
            list_feiertage=AsyncMock(return_value=[]),
        ),
    ):
        # 1) Ohne Suche: eigener Resturlaub sichtbar, Kollegin None (RBAC)
        res_all = await matrix_svc.lade_abwesenheits_matrix(
            db,
            tenant_id=tenant_id,
            current_user=_token(tenant_id, ma_self.id, "mitarbeiter"),
            von=date(2026, 6, 8),
            bis=date(2026, 6, 14),
        )
        by_id = {z["user_id"]: z for z in res_all["zeilen"]}
        assert by_id[ma_self.id]["urlaub_rest_tage"] is not None
        assert by_id[ma_col.id]["urlaub_rest_tage"] is None

        # 2) Mit Suche nach Personalnummer "202": nur Berta in zeilen
        res_q = await matrix_svc.lade_abwesenheits_matrix(
            db,
            tenant_id=tenant_id,
            current_user=_token(tenant_id, ma_self.id, "mitarbeiter"),
            von=date(2026, 6, 8),
            bis=date(2026, 6, 14),
            q="202",
        )
        assert res_q["total_zeilen"] == 1
        assert [z["name"] for z in res_q["zeilen"]] == ["Berta Kollegin"]


def test_escape_ilike_escapes_wildcards():
    assert uks._escape_ilike("100%_\\test") == "100\\%\\_\\\\test"
