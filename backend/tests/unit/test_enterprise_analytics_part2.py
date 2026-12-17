"""Unit- & Router-Tests Teil 2: DSGVO-Konformitaet, Betriebsstatistik Plan-SOLL & HTTP/RBAC."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.auth import TokenPayload, get_current_tenant_id, get_current_user
from app.db.database import get_db
from app.main import app
from app.services.auth_service import build_token_pair
from app.services.portfolio_betrieb import export_betriebsstatistik, lade_betriebsstatistik
from app.services.portfolio_dsgvo import export_dsgvo_konformitaet, lade_dsgvo_konformitaet
from tests.unit.test_enterprise_analytics_part1 import _QueueDb, _token, _user


@pytest.mark.asyncio
async def test_dsgvo_konformitaet_fristen_grenzen_und_export():
    tid = uuid4()
    stichtag = date(2026, 3, 15)
    ref_dt = datetime(2026, 3, 15, 23, 59, 59, tzinfo=timezone.utc)

    admin = _user(tid=tid, rolle="admin", name="Admin Chef")
    admin.foto_storage_key = "fotos/a.webp"
    admin.foto_einwilligung_am = None
    admin.austrittsdatum = None

    alt_ma = _user(tid=tid, rolle="mitarbeiter", name="Alt Mitarbeiter")
    alt_ma.is_active = False
    alt_ma.austrittsdatum = date(2022, 1, 1)  # > 3 Jahre ohne Pseudonymisierung
    alt_ma.email = "alt@firma.de"
    alt_ma.foto_storage_key = None
    alt_ma.foto_einwilligung_am = None

    settings = SimpleNamespace(
        tenant_id=tid, gps_addon_aktiv=True, gps_modus="pflicht",
        gps_retention_days=90, monitor_pin_hash=None,
    )
    # 30 Tage offen -> noch in Frist; 31 Tage offen -> ueberfaellig!
    del_30 = SimpleNamespace(id=uuid4(), user_id=admin.id, requested_at=ref_dt - timedelta(days=30), status="pending", admin_decision_at=None, executed_at=None)
    del_31 = SimpleNamespace(id=uuid4(), user_id=alt_ma.id, requested_at=ref_dt - timedelta(days=31), status="pending", admin_decision_at=None, executed_at=None)

    breach_73h = SimpleNamespace(
        id=uuid4(), tenant_id=tid, reported_at=ref_dt - timedelta(hours=73),
        risk_level="HIGH", status="NOTIFICATION_PENDING",
        notification_deadline=ref_dt - timedelta(hours=1),
        authority_notified_at=None, notifications=[],
    )
    monitor = SimpleNamespace(
        id=uuid4(), tenant_id=tid, name="Leitstand 1", is_active=True,
        expires_at=None, letzter_zugriff=ref_dt - timedelta(days=100), created_at=ref_dt - timedelta(days=120),
    )

    queue = [
        [admin, alt_ma],      # Mitarbeiter
        [settings],           # TenantSettings
        [],                   # GPSConsent (fehlt -> rot im Pflicht-Modus)
        [del_30, del_31],     # deletion_requests
        [breach_73h],         # DataBreach
        [monitor],            # MonitorGeraet
    ]
    res = await lade_dsgvo_konformitaet(_QueueDb(queue), tenant_id=tid, current_user=_token(admin), stichtag=stichtag)
    assert res["ampel"] == "rot"
    assert res["gps_einwilligungen"]["ohne_einwilligung"] == 1
    assert res["loeschantraege_art17"]["offen"] == 2
    assert res["loeschantraege_art17"]["ueberfaellig_30_tage"] == 1
    assert res["vorfaelle_art33_34"]["frist_72h_ueberschritten"] == 1
    assert res["vorfaelle_art33_34"]["hohes_risiko_ohne_betroffenen_info"] == 1
    assert res["foto_einwilligungen"]["ohne_einwilligung"] == 1
    assert res["zweitmonitor_pin_hygiene"]["pin_gesetzt"] is False
    assert res["zweitmonitor_pin_hygiene"]["ungenutzt_ueber_90_tage"] == 1
    assert res["aufbewahrungsfristen"]["ausgetreten_ueber_3_jahre_aktiv_oder_unpseudonymisiert"] == 1
    assert b"GPS-Einwilligungen" in export_dsgvo_konformitaet(res, "csv")
    assert export_dsgvo_konformitaet(res, "pdf").startswith(b"%PDF")


@pytest.mark.asyncio
async def test_betriebsstatistik_plan_soll_einsatz_schicht_und_rueckstellung():
    tid = uuid4()
    kol_id = uuid4()
    emp = _user(tid=tid, rolle="admin", name="Sarah Schicht", stundenlohn=Decimal("25.00"), kolonne_id=kol_id)
    kol = SimpleNamespace(id=kol_id, tenant_id=tid, name="Schicht A")

    # Zeitraum: 2026-01-31 bis 2026-02-02 (ueber 2 Monate!)
    # Arbeitstag: je 8h Soll, 9h/8h/8h Stempel-IST -> 25h IST, 24h Kal-Soll (+1h Periodensaldo)
    at_rows = [
        SimpleNamespace(tenant_id=tid, user_id=emp.id, tag=date(2026, 1, 31), soll_stunden=Decimal("8.00"), netto_gerundet_sek=9 * 3600, saldierung_typ="arbeit", nacht_sek=0, sonntag_sek=0, feiertag_sek=0, verstoesse_json=None, erste_buchung=None, letzte_buchung=None),
        SimpleNamespace(tenant_id=tid, user_id=emp.id, tag=date(2026, 2, 1), soll_stunden=Decimal("8.00"), netto_gerundet_sek=8 * 3600, saldierung_typ="arbeit", nacht_sek=0, sonntag_sek=0, feiertag_sek=0, verstoesse_json=None, erste_buchung=None, letzte_buchung=None),
        SimpleNamespace(tenant_id=tid, user_id=emp.id, tag=date(2026, 2, 2), soll_stunden=Decimal("8.00"), netto_gerundet_sek=8 * 3600, saldierung_typ="arbeit", nacht_sek=0, sonntag_sek=0, feiertag_sek=0, verstoesse_json=None, erste_buchung=None, letzte_buchung=None),
    ]
    # Einsatz am 2026-01-31 (10h) + stornierter/abgesagter ignorieren!
    e1 = SimpleNamespace(tenant_id=tid, mitarbeiter_id=emp.id, datum=date(2026, 1, 31), slot="tag", start_zeit=time(6, 0), end_zeit=time(16, 0), status="geplant", is_storniert=False, slot_stunden=Decimal("10.0"))
    # Schicht: 2F-2FREI ab 2026-01-31 -> Tag 0=F(31.01, uebersteuert durch Einsatz!), Tag 1=F(01.02=8h), Tag 2=FREI(02.02=0h)
    sd_f_id, zyk_id = uuid4(), uuid4()
    sd_f = SimpleNamespace(id=sd_f_id, code="F", start_zeit=time(6, 0), ende_zeit=time(14, 30), kurzpausen_unbezahlt_min=30, ist_aktiv=True)
    zyk = SimpleNamespace(id=zyk_id, muster="2F-2FREI", zyklus_startdatum=date(2026, 1, 31))
    grp = SimpleNamespace(id=uuid4(), zyklus_id=zyk_id, gruppen_offset=0, kolonne_id=kol_id, ist_aktiv=True)
    # Buchungen: 6h produktiv, 2h unproduktiv -> 75.0% Produktivitaet
    zb_p = SimpleNamespace(user_id=emp.id, start_zeit=datetime(2026, 2, 1, 7, 0, tzinfo=timezone.utc), end_zeit=datetime(2026, 2, 1, 13, 0, tzinfo=timezone.utc), ist_produktiv=True)
    zb_u = SimpleNamespace(user_id=emp.id, start_zeit=datetime(2026, 2, 1, 13, 0, tzinfo=timezone.utc), end_zeit=datetime(2026, 2, 1, 15, 0, tzinfo=timezone.utc), ist_produktiv=False)
    kb = SimpleNamespace(user_id=emp.id, betrag=Decimal("3.00"))  # +3h Auszahlungs-/Korrektur-Stand
    url_k = SimpleNamespace(user_id=emp.id, jahr=2026, jahresanspruch_tage=Decimal("30.0"), uebertrag_tage=Decimal("0.0"), eintrittsdatum=None, austrittsdatum=None, verfallen_am=date(2026, 3, 31))

    queue = [
        [emp],              # lade_mitarbeiter
        [kol],              # Kolonne
        at_rows,            # lade_zeilen
        [],                 # lade_vortraege
        [],                 # feiertage
        [e1],               # Einsatz
        [sd_f],             # SchichtDefinition
        [zyk],              # SchichtZyklus
        [grp],              # SchichtGruppe
        [],                 # SchichtZuordnung
        [kb],               # KontoBewegung
        [url_k],            # Urlaubskonto
        [zb_p, zb_u],       # Zeitbuchung
        [emp],              # auswahl
    ]
    with patch("app.services.portfolio_betrieb_plan.konto_stand", AsyncMock(return_value={"verbleibend_tage": 10.0})):
        res = await lade_betriebsstatistik(
            _QueueDb(queue),
            tenant_id=tid, current_user=_token(emp),
            von_datum=date(2026, 1, 31), bis_datum=date(2026, 2, 2),
        )

    u = res["uebersicht"]
    assert u["kalender_soll_stunden"] == 24.0
    assert u["plan_soll_stunden"] == 18.0  # 10h Einsatz (31.01) + 8h Schicht (01.02), ohne Doppelzaehlung!
    assert u["stempel_ist_stunden"] == 25.0
    assert u["plan_ist_abweichung_stunden"] == 7.0
    assert u["produktivitaets_quote_prozent"] == 75.0
    assert u["zeitkonto_saldo_stunden"] == 4.0  # +1h Arbeitstag + 3h KontoBewegung
    assert u["zeitkonto_rueckstellung_eur"] == 100.0  # 4h * 25 EUR
    assert u["urlaub_rest_tage"] == 10.0
    assert u["urlaub_rueckstellung_eur"] == 2000.0  # 10d * 8h * 25 EUR
    assert u["rueckstellung_gesamt_eur"] == 2100.0
    assert len(res["kolonnen"]) == 1
    assert [m["monat"] for m in res["monatsverlauf"]] == ["2026-01", "2026-02"]
    assert b"Sarah Schicht" in export_betriebsstatistik(res, "csv")
    assert export_betriebsstatistik(res, "xlsx").startswith(b"PK")
    assert export_betriebsstatistik(res, "pdf").startswith(b"%PDF")


@pytest.mark.asyncio
async def test_betriebsstatistik_leere_plandaten_liefert_plan_erfuellung_none():
    tid = uuid4()
    kol_id = uuid4()
    emp = _user(tid=tid, rolle="admin", name="Ohne Plan", stundenlohn=Decimal("25.00"), kolonne_id=kol_id)
    kol = SimpleNamespace(id=kol_id, tenant_id=tid, name="Kolonne Leer")
    at_rows = [
        SimpleNamespace(
            tenant_id=tid,
            user_id=emp.id,
            tag=date(2026, 2, 2),
            soll_stunden=Decimal("8.00"),
            netto_gerundet_sek=8 * 3600,
            saldierung_typ="arbeit",
            nacht_sek=0,
            sonntag_sek=0,
            feiertag_sek=0,
            verstoesse_json=None,
            erste_buchung=None,
            letzte_buchung=None,
        ),
    ]
    queue = [
        [emp],      # lade_mitarbeiter
        [kol],      # Kolonne
        at_rows,    # lade_zeilen
        [],         # lade_vortraege
        [],         # feiertage
        [],         # Einsatz
        [],         # SchichtDefinition
        [],         # SchichtZyklus
        [],         # SchichtGruppe
        [],         # SchichtZuordnung
        [],         # KontoBewegung
        [],         # Urlaubskonto
        [],         # Zeitbuchung
        [emp],      # auswahl
    ]
    res = await lade_betriebsstatistik(
        _QueueDb(queue),
        tenant_id=tid,
        current_user=_token(emp),
        von_datum=date(2026, 2, 1),
        bis_datum=date(2026, 2, 2),
    )

    assert res["uebersicht"]["plan_soll_stunden"] == 0.0
    assert res["uebersicht"]["stempel_ist_stunden"] == 8.0
    assert res["uebersicht"]["plan_erfuellung_prozent"] is None
    assert len(res["kolonnen"]) == 1
    assert res["kolonnen"][0]["plan_soll_stunden"] == 0.0
    assert res["kolonnen"][0]["plan_erfuellung_prozent"] is None

    # Auch ohne Mitarbeiter bleibt plan_erfuellung_prozent sauber None
    res_empty = await lade_betriebsstatistik(
        _QueueDb([[], [], [], [], [], [], [], [], [], [], [], [], [], []]),
        tenant_id=tid,
        current_user=_token(emp),
        von_datum=date(2026, 2, 1),
        bis_datum=date(2026, 2, 2),
    )
    assert res_empty["uebersicht"]["plan_erfuellung_prozent"] is None
    assert res_empty["kolonnen"] == []


@pytest.mark.asyncio
async def test_router_rbac_und_alle_neuen_analytics_routen():
    tid = uuid4()
    admin = _user(tid=tid, rolle="admin")
    pruefer = _user(tid=tid, rolle="pruefer_readonly")
    mitarbeiter = _user(tid=tid, rolle="mitarbeiter")

    def _override(user_obj, db_obj=None):
        app.dependency_overrides[get_current_user] = lambda: _token(user_obj)
        app.dependency_overrides[get_current_tenant_id] = lambda: tid
        app.dependency_overrides[get_db] = lambda: (db_obj or _QueueDb([]))
        jwt = build_token_pair(user_obj)["access_token"]
        return {"Authorization": f"Bearer {jwt}"}

    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            # 1) DSGVO darf NICHT von mitarbeiter/projektleiter aufgerufen werden (403)
            hdr = _override(mitarbeiter)
            resp_403 = await client.get("/api/v1/analytics/dsgvo-konformitaet", headers=hdr)
            assert resp_403.status_code == 403
            hdr_pl = _override(_user(tid=tid, rolle="projektleiter"))
            assert (await client.get("/api/v1/analytics/dsgvo-konformitaet", headers=hdr_pl)).status_code == 403

            # 2) Pruefer & Admin duerfen DSGVO lesen (200)
            hdr = _override(pruefer, _QueueDb([[], [], [], [], [], []]))
            resp_pr = await client.get("/api/v1/analytics/dsgvo-konformitaet?stichtag=2026-03-15", headers=hdr)
            assert resp_pr.status_code == 200
            assert "kategorien" in resp_pr.json()

            # 3) Alle neuen/erweiterten Endpunkte erreichbar (0 Pflichtparameter)
            hdr = _override(admin)
            with patch("app.routers.analytics_enterprise.lade_feldzeitstatistik", AsyncMock(return_value={"zeitraum": {"von": "2026-02-01", "bis": "2026-02-28"}, "summe": {}})):
                r_feld = await client.get("/api/v1/analytics/feldzeit", headers=hdr)
                assert r_feld.status_code == 200

            with patch("app.routers.analytics_enterprise.lade_betriebsstatistik", AsyncMock(return_value={"zeitraum": {"von": "2026-02-01", "bis": "2026-02-28"}, "uebersicht": {}})):
                r_bet = await client.get("/api/v1/analytics/betriebsstatistik", headers=hdr)
                assert r_bet.status_code == 200

            with patch("app.routers.analytics.lade_leistungsnachweis", AsyncMock(return_value={"perspektive": "mitarbeiter", "mitarbeiter": []})):
                r_ln = await client.get("/api/v1/analytics/leistungsnachweis?perspektive=mitarbeiter", headers=hdr)
                assert r_ln.status_code == 200
                assert r_ln.json()["perspektive"] == "mitarbeiter"

            with patch("app.routers.analytics.lade_arbeitsnachweis", AsyncMock(return_value={"zeitraum": {"von": "2026-02-01", "bis": "2026-02-28"}, "mitarbeiter": [{"name": "Test", "personalnummer": "1", "tage": 1, "soll_stunden": Decimal("8"), "ist_stunden": Decimal("6"), "saldo_stunden": Decimal("-2"), "pause_minuten": 0, "urlaub_stunden": Decimal("0"), "krank_stunden": Decimal("0"), "nacht_stunden": Decimal("0"), "sonntag_stunden": Decimal("0"), "feiertag_stunden": Decimal("0"), "compliance_status": "gruen"}]})):
                r_an = await client.get("/api/v1/analytics/arbeitsnachweis?format=csv", headers=hdr)
                assert r_an.status_code == 200
                assert b"-2" in r_an.content
                assert b"'-2" not in r_an.content

            # 4) Export-Berechtigung greift auch bei DSGVO-Export (z.B. Pruefer mit Override)
            no_export_pruefer = _user(tid=tid, rolle="pruefer_readonly")
            no_export_pruefer.berechtigungen_json = {"auswertung_export": False}
            hdr = _override(no_export_pruefer)
            r_noexp = await client.get("/api/v1/analytics/dsgvo-konformitaet?format=csv", headers=hdr)
            assert r_noexp.status_code == 403

            # 5) POST /api/v1/antraege liefert EFZG-Warnung bei > 42 Tagen
            hdr = _override(mitarbeiter)
            fake_antrag = SimpleNamespace(
                id=uuid4(), typ="krank", von_datum=date(2026, 2, 11), bis_datum=date(2026, 2, 15),
                dauer_stunden=Decimal("24.0"), grund="Grippe", status="angezeigt",
                genehmigt_von=None, genehmigt_am=None, ablehnungsgrund=None,
                created_at=datetime(2026, 2, 11, 8, 0, tzinfo=timezone.utc),
            )
            fake_efzg = {
                "lfz_ueberschritten": True, "kritisch": False, "massgebliche_tage": 46,
                "rest_lfz_tage": 0, "tage_ueber_lfz": 4, "uebergang_k_zu_k0_datum": "2026-02-12",
                "uebergang_typ": "erreicht", "meldung": "EFZG 6-Wochen-Grenze ueberschritten",
            }
            with (
                patch("app.routers.antraege.berechne_abwesenheit", AsyncMock(return_value={"geschaetzte_stunden": Decimal("24.0"), "tage_je_jahr": {}})),
                patch("app.routers.antraege.pruefe_efzg_bei_antrag", AsyncMock(return_value=fake_efzg)),
                patch("app.routers.antraege.AntragRepo.create", AsyncMock(return_value=fake_antrag)),
                patch("app.routers.antraege.AuditRepo.log", AsyncMock()),
                patch("app.routers.antraege.record_change_history", AsyncMock()),
            ):
                r_ant = await client.post(
                    "/api/v1/antraege",
                    headers=hdr,
                    json={"typ": "krank", "von_datum": "2026-02-11", "bis_datum": "2026-02-15", "grund": "Grippe"},
                )
            assert r_ant.status_code == 201
            body = r_ant.json()
            assert body["efzg_hinweis"]["lfz_ueberschritten"] is True
            assert len(body["warnungen"]) == 1
    finally:
        app.dependency_overrides.clear()
