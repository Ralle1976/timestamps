"""Unit- & Grenzwerttests Teil 1: Decimal-Export, Mitarbeiter-Leistungsnachweis, EFZG >42d & Feldzeit."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.auth import TokenPayload, get_current_tenant_id, get_current_user
from app.db.database import get_db
from app.main import app
from app.models.schemas import AntragCreateRequest
from app.services.efzg_ueberwachung import berechne_efzg_status, pruefe_efzg_bei_antrag
from app.services.portfolio_arbeitsnachweis import export_arbeitsnachweis, lade_arbeitsnachweis
from app.services.portfolio_fehlzeiten import export_fehlzeitenstatistik, lade_fehlzeitenstatistik
from app.services.portfolio_feldzeit import export_feldzeitstatistik, lade_feldzeitstatistik
from app.services.portfolio_leistungsnachweis import (
    export_leistungsnachweis,
    lade_leistungsnachweis,
)
from app.services.tabellen_export import _zelle


class _ScalarResult:
    def __init__(self, items):
        self._items = items

    def scalars(self):
        return self

    def all(self):
        return list(self._items)

    def first(self):
        return self._items[0] if self._items else None

    def fetchall(self):
        return list(self._items)


class _QueueDb:
    def __init__(self, queue):
        self._queue = list(queue)

    def add(self, _obj):
        return None

    async def flush(self):
        return None

    async def execute(self, *_args, **_kwargs):
        if not self._queue:
            return _ScalarResult([])
        return _ScalarResult(self._queue.pop(0))

    async def commit(self):
        return None

    async def rollback(self):
        return None


def _user(uid=None, tid=None, rolle="admin", name="Max Muster", stundenlohn=Decimal("25.00"), kolonne_id=None):
    return SimpleNamespace(
        id=uid or uuid4(),
        tenant_id=tid or uuid4(),
        name=name,
        vorname=name.split()[0],
        nachname=name.split()[-1],
        personalnummer="101",
        rolle=rolle,
        kolonne_id=kolonne_id,
        stundenlohn_eur=stundenlohn,
        ist_active=True,
        is_active=True,
        email="max@example.test",
        token_version=0,
        berechtigungen_json=None,
    )


def _token(emp):
    tp = TokenPayload(
        {
            "sub": str(emp.id),
            "tenant_id": str(emp.tenant_id),
            "email": emp.email,
            "exp": 9999999999,
        }
    )
    tp.user_id = emp.id
    tp.tenant_id = emp.tenant_id
    tp.mitarbeiter = emp
    return tp


def test_decimal_zelle_und_arbeitsnachweis_negatives_saldo_csv_xlsx():
    assert _zelle(Decimal("-2.50")) == -2.5
    assert _zelle(True) == "ja"
    assert _zelle("=SUM(A1)") == "'=SUM(A1)"
    daten = {
        "zeitraum": {"von": "2026-02-01", "bis": "2026-02-28"},
        "mitarbeiter": [
            {
                "name": "Lukas Becker",
                "personalnummer": "007",
                "tage": 5,
                "soll_stunden": Decimal("40.00"),
                "ist_stunden": Decimal("37.50"),
                "saldo_stunden": Decimal("-2.50"),
                "pause_minuten": 150,
                "urlaub_stunden": Decimal("0.00"),
                "krank_stunden": Decimal("0.00"),
                "nacht_stunden": Decimal("0.00"),
                "sonntag_stunden": Decimal("0.00"),
                "feiertag_stunden": Decimal("0.00"),
                "compliance_status": "gruen",
            }
        ],
    }
    csv_text = export_arbeitsnachweis(daten, "csv").decode("utf-8-sig")
    assert "-2.5" in csv_text
    assert "'-2.5" not in csv_text
    assert export_arbeitsnachweis(daten, "xlsx").startswith(b"PK")
    assert export_arbeitsnachweis(daten, "pdf").startswith(b"%PDF")


@pytest.mark.asyncio
async def test_leistungsnachweis_perspektive_mitarbeiter_und_finanz_masking():
    tid = uuid4()
    kol_id = uuid4()
    a1_id, a2_id = uuid4(), uuid4()
    emp1 = _user(tid=tid, rolle="admin", name="Anna Bau", stundenlohn=Decimal("30.00"), kolonne_id=kol_id)
    emp2 = _user(tid=tid, rolle="mitarbeiter", name="Tom Monteur", stundenlohn=Decimal("20.00"), kolonne_id=kol_id)

    a1 = SimpleNamespace(id=a1_id, tenant_id=tid, nummer="A-100", name="Dachstuhl", kunde="Mueller", status="aktiv", typ="kunde", kolonne_id=kol_id)
    a2 = SimpleNamespace(id=a2_id, tenant_id=tid, nummer="A-200", name="Fassade", kunde="Schulz", status="aktiv", typ="kunde", kolonne_id=kol_id)
    kol = SimpleNamespace(id=kol_id, tenant_id=tid, name="Kolonne Nord")

    zb1_id, zb2_id = uuid4(), uuid4()
    zb1 = SimpleNamespace(
        id=zb1_id, tenant_id=tid, user_id=emp1.id, auftrag_id=a1_id, auftrag_leistung_id=None,
        start_zeit=datetime(2026, 2, 2, 7, 0, tzinfo=timezone.utc),
        end_zeit=datetime(2026, 2, 2, 11, 0, tzinfo=timezone.utc),
        ist_produktiv=True, is_storniert=False,
    )
    zb2 = SimpleNamespace(
        id=zb2_id, tenant_id=tid, user_id=emp1.id, auftrag_id=a2_id, auftrag_leistung_id=None,
        start_zeit=datetime(2026, 2, 2, 12, 0, tzinfo=timezone.utc),
        end_zeit=datetime(2026, 2, 2, 14, 0, tzinfo=timezone.utc),
        ist_produktiv=False, is_storniert=False,
    )
    ad1 = SimpleNamespace(
        tenant_id=tid, zeitbuchung_id=zb1_id, fahrtzeit_minuten=45, fahrtzeit_bezahlt=True,
        kilometer=Decimal("32.5"), vma_typ="8h", vma_eur=Decimal("14.00"),
        uebernachtung=True, uebernachtung_pauschale_eur=Decimal("85.00"),
    )
    ad2 = SimpleNamespace(
        tenant_id=tid, zeitbuchung_id=zb2_id, fahrtzeit_minuten=15, fahrtzeit_bezahlt=False,
        kilometer=Decimal("10.0"), vma_typ="kein", vma_eur=Decimal("0.00"),
        uebernachtung=False, uebernachtung_pauschale_eur=Decimal("0.00"),
    )
    at1 = SimpleNamespace(
        tenant_id=tid, user_id=emp1.id, tag=date(2026, 2, 2), soll_stunden=Decimal("5.00"),
        netto_gerundet_sek=6 * 3600, pausen_sek=0, saldierung_typ="arbeit",
        nacht_sek=0, sonntag_sek=0, feiertag_sek=0, verstoesse_json=None,
        erste_buchung=None, letzte_buchung=None,
    )

    queue = [
        [emp1, emp2],           # lade_mitarbeiter
        [a1, a2],               # Auftrag
        [kol],                  # Kolonne
        [],                     # AuftragLeistung
        [zb1, zb2],             # Zeitbuchung
        [ad1, ad2],             # AussendienstBuchung
        [],                     # Regiebericht
        [at1],                  # lade_zeilen (Arbeitstag)
        [],                     # feiertage
        [emp1, emp2],           # auswahl
    ]
    bmf_stub = {
        "status": "bestaetigt",
        "veraltet": False,
        "fallback": False,
        "abschnitte": [{"bezugsjahr": 2026, "status": "bestaetigt", "hinweis": "BMF 2026 aktuell"}],
        "hinweis": "BMF 2026 aktuell",
    }
    with patch("app.services.portfolio_leistungsnachweis_mitarbeiter.aktualitaet_pruefen", AsyncMock(return_value=bmf_stub)):
        res = await lade_leistungsnachweis(
            _QueueDb(queue),
            tenant_id=tid,
            current_user=_token(emp1),
            von_datum=date(2026, 2, 1),
            bis_datum=date(2026, 2, 28),
            perspektive="mitarbeiter",
            modus="detail",
        )

    assert res["perspektive"] == "mitarbeiter"
    assert res["finanzen_sichtbar"] is True
    anna = res["mitarbeiter"][0]
    assert anna["auftraege_anzahl"] == 2
    assert anna["ist_stunden"] == 6.0
    assert anna["produktiv_stunden"] == 4.0
    assert anna["unproduktiv_stunden"] == 2.0
    assert anna["fahrtzeit_minuten"] == 60
    assert anna["fahrtzeit_bezahlt_minuten"] == 45
    assert anna["fahrtzeit_unbezahlt_minuten"] == 15
    assert anna["kilometer"] == 42.5
    assert anna["vma_eur"] == 14.0
    assert anna["uebernachtung_eur"] == 85.0
    assert anna["ueberstunden_stunden"] == 1.0
    assert anna["lohnkosten_eur"] == 180.0
    assert len(anna["auftraege"]) == 2
    assert b"Anna Bau" in export_leistungsnachweis(res, "csv")
    assert export_leistungsnachweis(res, "xlsx").startswith(b"PK")
    assert export_leistungsnachweis(res, "pdf").startswith(b"%PDF")

    # Mitarbeiter-Rolle darf keine Lohnkosten sehen
    with patch("app.services.portfolio_leistungsnachweis_mitarbeiter.aktualitaet_pruefen", AsyncMock(return_value=bmf_stub)):
        res_ma = await lade_leistungsnachweis(
            _QueueDb([[emp2], [a1], [kol], [], [], [], [], [], [emp2]]),
            tenant_id=tid,
            current_user=_token(emp2),
            von_datum=date(2026, 2, 1),
            bis_datum=date(2026, 2, 28),
            perspektive="mitarbeiter",
        )
    assert res_ma["finanzen_sichtbar"] is False
    assert res_ma["summe"]["lohnkosten_eur"] is None
    assert res_ma["mitarbeiter"][0]["lohnkosten_eur"] is None


def test_efzg_exakt_42_vs_43_kalendertage_und_fortsetzung():
    # Exakt 42 Kalendertage -> noch nicht ueberschritten
    e42 = [SimpleNamespace(typ="krank", status="angezeigt", von_datum=date(2026, 1, 1), bis_datum=date(2026, 2, 11))]
    r42 = berechne_efzg_status(e42, stichtag=date(2026, 2, 11))
    assert r42["aktuelle_strecke_tage"] == 42
    assert r42["lfz_ueberschritten"] is False
    assert r42["rest_lfz_tage"] == 0
    assert r42["tage_ueber_lfz"] == 0
    assert r42["status"] == "kritisch"
    assert r42["uebergang_typ"] == "prognose"
    assert r42["uebergang_k_zu_k0_datum"] == "2026-02-12"

    # Exakt 43 Kalendertage -> ueberschritten mit Stichtag K -> K0
    e43 = [SimpleNamespace(typ="krank", status="angezeigt", von_datum=date(2026, 1, 1), bis_datum=date(2026, 2, 12))]
    r43 = berechne_efzg_status(e43, stichtag=date(2026, 2, 12))
    assert r43["aktuelle_strecke_tage"] == 43
    assert r43["lfz_ueberschritten"] is True
    assert r43["tage_ueber_lfz"] == 1
    assert r43["status"] == "ueberschritten"
    assert r43["uebergang_typ"] == "erreicht"
    assert r43["uebergang_k_zu_k0_datum"] == "2026-02-12"
    assert r43["offene_umstellung_k_zu_k0"] is True

    # Nach Umstellung ab Tag 43 auf krank_ohne_lfz ist keine Umstellung mehr offen
    e_k0 = [
        SimpleNamespace(typ="krank", status="angezeigt", von_datum=date(2026, 1, 1), bis_datum=date(2026, 2, 11)),
        SimpleNamespace(typ="krank_ohne_lfz", status="angezeigt", von_datum=date(2026, 2, 12), bis_datum=date(2026, 2, 12)),
    ]
    assert berechne_efzg_status(e_k0, stichtag=date(2026, 2, 12))["offene_umstellung_k_zu_k0"] is False

    # kind_krank zaehlt nicht fuer EFZG §3
    r_kk = berechne_efzg_status(
        [SimpleNamespace(typ="kind_krank", status="genehmigt", von_datum=date(2026, 1, 1), bis_datum=date(2026, 2, 20))],
        stichtag=date(2026, 2, 20),
    )
    assert r_kk["massgebliche_tage"] == 0

    # Rollierendes 12-Monats-Fenster: 30d + 13d innerhalb 12M = 43d; >12M verfaellt
    e_fort = [
        SimpleNamespace(typ="krank", status="angezeigt", von_datum=date(2024, 12, 1), bis_datum=date(2024, 12, 20)),
        SimpleNamespace(typ="krank", status="angezeigt", von_datum=date(2025, 10, 1), bis_datum=date(2025, 10, 30)),
        SimpleNamespace(typ="krank", status="angezeigt", von_datum=date(2026, 2, 1), bis_datum=date(2026, 2, 13)),
    ]
    r_fort = berechne_efzg_status(e_fort, stichtag=date(2026, 2, 13))
    assert r_fort["aktuelle_strecke_tage"] == 13
    assert r_fort["kumulierte_tage_12m"] == 43
    assert r_fort["episoden_12m"] == 2
    assert r_fort["lfz_ueberschritten"] is True
    assert r_fort["uebergang_k_zu_k0_datum"] == "2026-02-13"


@pytest.mark.asyncio
async def test_antrag_create_liefert_efzg_warnung_ab_43_tagen():
    tid = uuid4()
    emp = _user(tid=tid, rolle="mitarbeiter")
    alt = SimpleNamespace(typ="krank", status="angezeigt", von_datum=date(2026, 1, 1), bis_datum=date(2026, 2, 10))
    hint = await pruefe_efzg_bei_antrag(
        _QueueDb([[alt]]), tenant_id=tid, user_id=emp.id, typ="krank",
        von_datum=date(2026, 2, 11), bis_datum=date(2026, 2, 15),
    )
    assert hint is not None
    assert hint["lfz_ueberschritten"] is True
    assert hint["tage_ueber_lfz"] == 4
    assert hint["uebergang_k_zu_k0_datum"] == "2026-02-12"


@pytest.mark.asyncio
async def test_fehlzeiten_enthaelt_efzg_ueberwachung_und_feldzeit_3monatsfrist():
    tid = uuid4()
    emp = _user(tid=tid, rolle="admin", name="Clara Bau")
    aid = uuid4()
    auf = SimpleNamespace(id=aid, tenant_id=tid, nummer="B-1", name="Bruecke", kunde="Stadt", status="aktiv")
    antrag_krank = SimpleNamespace(
        id=uuid4(), tenant_id=tid, user_id=emp.id, typ="krank", status="angezeigt",
        von_datum=date(2026, 1, 1), bis_datum=date(2026, 2, 15), dauer_stunden=Decimal("80.0"),
    )
    fz_daten = await lade_fehlzeitenstatistik(
        _QueueDb([[emp], [antrag_krank], [], [emp], [antrag_krank]]),
        tenant_id=tid, current_user=_token(emp), von_datum=date(2026, 2, 1), bis_datum=date(2026, 2, 15),
    )
    assert fz_daten["efzg_ueberwachung"]["summe"]["ueberschritten"] == 1
    assert b"EFZG >42 Kalendertage" in export_fehlzeitenstatistik(fz_daten, "csv")

    # Feldzeit mit 3-Monats-Frist-Warnung & GPS-Quote
    zb_id = uuid4()
    zb = SimpleNamespace(
        id=zb_id, tenant_id=tid, user_id=emp.id, auftrag_id=aid,
        start_zeit=datetime(2026, 2, 10, 7, 0, tzinfo=timezone.utc),
        end_zeit=datetime(2026, 2, 10, 15, 0, tzinfo=timezone.utc),
        start_gps_zone_status="green", end_gps_zone_status="yellow",
        end_gps_status="ok", is_storniert=False,
    )
    ad = SimpleNamespace(
        tenant_id=tid, zeitbuchung_id=zb_id, fahrtzeit_minuten=60, fahrtzeit_bezahlt=True,
        kilometer=Decimal("45.0"), vma_typ="8h", vma_eur=Decimal("14.00"),
        uebernachtung=False, uebernachtung_pauschale_eur=None,
    )
    # Historische Einsaetze alle 10 Tage seit > 3 Monaten (kein >=28d Gap)
    hist_zbs = [
        SimpleNamespace(user_id=emp.id, auftrag_id=aid, start_zeit=datetime.combine(date(2025, 11, 1) + timedelta(days=i * 10), time(7, 0), tzinfo=timezone.utc))
        for i in range(11)
    ]
    ze_gps = SimpleNamespace(user_id=emp.id, gps_zone_status="red", gps_status="ok")
    bmf_stub = {
        "status": "bestaetigt",
        "veraltet": False,
        "fallback": False,
        "abschnitte": [{"bezugsjahr": 2026, "status": "bestaetigt", "hinweis": "BMF 2026 aktuell"}],
        "hinweis": "BMF 2026 aktuell",
    }
    queue_feld = [[emp], [auf], [zb], [ad], [ze_gps], hist_zbs, [emp]]
    with patch("app.services.portfolio_feldzeit.aktualitaet_pruefen", AsyncMock(return_value=bmf_stub)):
        feld = await lade_feldzeitstatistik(
            _QueueDb(queue_feld),
            tenant_id=tid, current_user=_token(emp), von_datum=date(2026, 2, 1), bis_datum=date(2026, 2, 15),
        )
    assert feld["summe"]["baustellenzeit_stunden"] == 8.0
    assert feld["summe"]["fahrtzeit_bezahlt_minuten"] == 60
    assert feld["summe"]["dreimonatsfrist_warnungen"] == 1
    assert feld["dreimonatsfrist_warnungen"][0]["frist_abgelaufen"] is True
    assert feld["gps_compliance"]["gruen"] == 1
    assert feld["gps_compliance"]["gelb"] == 1
    assert feld["gps_compliance"]["rot"] == 1
    assert feld["gps_compliance"]["compliance_quote_prozent"] == 33.3
    assert b"Clara Bau" in export_feldzeitstatistik(feld, "csv")
    assert export_feldzeitstatistik(feld, "xlsx").startswith(b"PK")
    assert export_feldzeitstatistik(feld, "pdf").startswith(b"%PDF")


@pytest.mark.asyncio
async def test_arbeitsnachweis_liefert_efzg_hinweise_ab_43_kalendertagen():
    tid = uuid4()
    emp_lang = _user(tid=tid, rolle="admin", name="Anna Bau")
    emp_kurz = _user(tid=tid, rolle="mitarbeiter", name="Tom Kurz")

    antrag_46d = SimpleNamespace(
        id=uuid4(),
        tenant_id=tid,
        user_id=emp_lang.id,
        typ="krank",
        status="angezeigt",
        von_datum=date(2026, 1, 1),
        bis_datum=date(2026, 2, 15),
    )
    antrag_5d = SimpleNamespace(
        id=uuid4(),
        tenant_id=tid,
        user_id=emp_kurz.id,
        typ="krank",
        status="genehmigt",
        von_datum=date(2026, 2, 10),
        bis_datum=date(2026, 2, 14),
    )

    queue = [
        [emp_lang, emp_kurz],        # lade_mitarbeiter
        [],                          # lade_zeilen
        [],                          # lade_feiertage
        [],                          # lade_vortraege
        [emp_lang, emp_kurz],        # auswahl
        [antrag_46d, antrag_5d],     # lade_efzg_ueberwachung -> _lade_krank_antraege
    ]
    with patch(
        "app.services.portfolio_arbeitsnachweis.SchutzStatusService.lade",
        AsyncMock(return_value={}),
    ):
        res = await lade_arbeitsnachweis(
            _QueueDb(queue),
            tenant_id=tid,
            current_user=_token(emp_lang),
            von_datum=date(2026, 2, 1),
            bis_datum=date(2026, 2, 15),
        )

    assert "efzg_hinweise" in res
    assert len(res["efzg_hinweise"]) == 1
    item = res["efzg_hinweise"][0]
    assert item["user_id"] == str(emp_lang.id)
    assert item["name"] == "Anna Bau"
    assert item["krank_kalendertage"] == 46
    assert item["ueber_42_tage"] is True
    assert item["hinweis"]

