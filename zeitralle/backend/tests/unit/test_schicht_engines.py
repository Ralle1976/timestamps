"""
MS 8 — Engine-Tests: Schichtzyklus (Vollkonti, deterministisch) und
§3b EStG Mitternachts-Split (Silvester, Kaskade, Vorfeiertag). Rein funktional.
"""
from datetime import date, datetime, timedelta, timezone

import pytest

from app.services.schichtzyklus_engine import (
    SchichtZyklusFehler, baue_zyklus, parse_muster, resolve_plan,
)
from app.services.sfn_3b import SfnConfig, splitte_schicht, splitte_nach_kalendertag

BERLIN = "Europe/Berlin"


def _utc(y, m, d, hh, mm=0):
    from zoneinfo import ZoneInfo
    return datetime(y, m, d, hh, mm, tzinfo=ZoneInfo(BERLIN)).astimezone(timezone.utc)


class TestSchichtZyklus:
    def test_vollkonti_2f_2s_2n_4frei(self):
        tage = parse_muster("2F-2S-2N-4FREI")
        assert len(tage) == 10
        codes = [t.code for t in tage]
        assert codes[:2] == ["F", "F"]
        assert codes[4:6] == ["N", "N"]
        assert codes[6:] == ["FREI"] * 4

    def test_deterministisch_aus_startdatum(self):
        zyklus = baue_zyklus("2F-2S-2N-4FREI", date(2026, 12, 1))
        # Tag 0 (01.12.) = F, Tag 1 = F, Tag 2 = S ...
        assert zyklus.code_fuer_datum(date(2026, 12, 1)) == "F"
        assert zyklus.code_fuer_datum(date(2026, 12, 2)) == "F"
        assert zyklus.code_fuer_datum(date(2026, 12, 3)) == "S"
        assert zyklus.code_fuer_datum(date(2026, 12, 5)) == "N"
        assert zyklus.code_fuer_datum(date(2026, 12, 7)) == "FREI"  # frei (kein Def-Code)
        # Nach 10 Tagen wieder F
        assert zyklus.code_fuer_datum(date(2026, 12, 11)) == "F"

    def test_gruppen_offset_verschiebt_muster(self):
        zyklus = baue_zyklus("2F-2S-2N-4FREI", date(2026, 12, 1))
        # Gruppe B (offset=2) sieht am 01.12. den Muster-Tag 3 (S)
        assert zyklus.code_fuer_datum(date(2026, 12, 1), offset=2) == "S"
        assert zyklus.code_fuer_datum(date(2026, 12, 1), offset=4) == "N"

    def test_datum_vor_start_wirft(self):
        zyklus = baue_zyklus("2F-2S-2N-4FREI", date(2026, 12, 1))
        with pytest.raises(SchichtZyklusFehler):
            zyklus.code_fuer_datum(date(2026, 11, 30))

    @pytest.mark.parametrize("muster", ["0F", "2X", "F", "2F--3S", "2F-2S-", "1F-1FREI-0N"])
    def test_ungueltige_muster_werfen(self, muster):
        with pytest.raises(SchichtZyklusFehler):
            parse_muster(muster)

    def test_zyklus_laenge_alle_varianten(self):
        assert len(parse_muster("5F-2FREI-5S-2FREI")) == 14       # 2-Schicht
        assert len(parse_muster("4N-4FREI")) == 8                  # 4-Schicht
        assert len(parse_muster("4F-4S-4N-4FREI")) == 16           # Vollkonti-16


class TestSfn3bSplit:
    def test_silvester_nachtschicht_2218_0600(self):
        # 31.12. 22:00 - 01.01. 06:00 (kein Feiertag gesetzt: Feiertag = {1.1.})
        start = _utc(2026, 12, 31, 22)
        ende = _utc(2027, 1, 1, 6)
        split = splitte_schicht(
            schicht=(start, ende),
            feiertage={date(2027, 1, 1)},
            config=SfnConfig(),
        )
        assert split.netto_sek == 8 * 3600
        # Steuerliche Nacht 20-04: 22:00-04:00 = 6 h (00:00-04:00 gehört zum 1.1.)
        assert split.nacht_sek == 6 * 3600
        # Feiertag 00:00-24:00 am 1.1. = 00:00-06:00 = 6 h
        assert split.feiertag_sek == 6 * 3600
        # Sonntag 25.12.? nein: 31.12. ist kein Sonntag — Test um 3.1. ergänzt
        # Kaskade: > 3 h in 00:00-05:00 (4 h) → kumulativ True
        assert split.kumuliert is True

    def test_vorfeiertag_anteil(self):
        # 24.12. 19:00 - 25.12. 02:00; 25.12. Feiertag → 24.12. Vorfeiertag
        start = _utc(2026, 12, 24, 19)
        ende = _utc(2026, 12, 25, 2)
        split = splitte_schicht(
            schicht=(start, ende),
            feiertage={date(2026, 12, 25)},
            config=SfnConfig(vorfeiertag_pct=25),
        )
        assert split.vorfeiertag_sek == 5 * 3600
        assert split.feiertag_sek == 2 * 3600

    def test_sonntag_anteil(self):
        # 2026-12-06 ist ein Sonntag: Sa 22:00 - So 06:00
        start = _utc(2026, 12, 5, 22)
        ende = _utc(2026, 12, 6, 6)
        split = splitte_schicht(schicht=(start, ende))
        assert split.sonntag_sek == 6 * 3600

    def test_pausen_abzug_in_kategorienfenstern(self):
        # Nacht 22:00-06:00, Pause 01:00-02:00: Nacht 6h-1h=5h, netto 7h
        start = _utc(2026, 12, 31, 22)
        ende = _utc(2027, 1, 1, 6)
        pause = (_utc(2027, 1, 1, 1), _utc(2027, 1, 1, 2))
        split = splitte_schicht(
            schicht=(start, ende),
            pausen=[pause],
            feiertage={date(2027, 1, 1)},
        )
        assert split.netto_sek == 7 * 3600
        assert split.nacht_sek == 5 * 3600
        assert split.feiertag_sek == 5 * 3600

    def test_kaskade_hoechster_modus(self):
        # Samstagszuschlag aktiviert (25 %) + Nacht — 'hoechster' gibt nur max-Kategorie
        start = _utc(2026, 12, 5, 22)  # Samstag 22:00 - 06:00 So
        ende = _utc(2026, 12, 6, 6)
        cfg = SfnConfig(samstag_pct=25, kaskade="hoechster")
        split = splitte_schicht(schicht=(start, ende), config=cfg)
        assert split.kaskade_modus == "hoechster"
        assert split.samstag_sek == 2 * 3600
        assert split.nacht_sek == 6 * 3600

    def test_splitte_nach_kalendertag_beginntag_prinzip(self):
        # Nachtschicht 22:00-06:00: kalendertag → 2h auf Starttag, 6h auf Folgetag
        start = _utc(2026, 12, 31, 22)
        ende = _utc(2027, 1, 1, 6)
        teile = splitte_nach_kalendertag(schicht=(start, ende))
        als_dict = dict(teile)
        assert als_dict[date(2026, 12, 31)] == 2 * 3600
        assert als_dict[date(2027, 1, 1)] == 6 * 3600

    def test_dst_fruehling_3h_utc_kein_verlust(self):
        # 29.03.2026: 02:00→03:00 CET→CEST. Nacht Sa 22:00 - So 06:00 = 7 h netto
        start = _utc(2026, 3, 28, 22)
        ende = _utc(2026, 3, 29, 6)
        split = splitte_schicht(schicht=(start, ende))
        assert split.netto_sek == 7 * 3600


class TestResolvePlan:
    """resolve_plan: Mapping zyklus_id -> Zyklus joint Gruppen an den Zyklus."""

    def test_grid_join_ueber_zyklus_id_mapping(self):
        from types import SimpleNamespace
        import uuid
        zid = uuid.uuid4()
        zyklus = baue_zyklus("2F-2S-2N-4FREI", date(2026, 12, 1))
        gruppen = [
            SimpleNamespace(name="A", zyklus_id=zid, gruppen_offset=0),
            SimpleNamespace(id=None, name="B", zyklus_id=zid, gruppen_offset=5),
        ]
        plan = resolve_plan(
            von=date(2026, 12, 1), bis=date(2026, 12, 3),
            zyklen={zid: zyklus}, gruppen=gruppen,
        )
        assert [(z["gruppe"], z["code"]) for z in plan[0]["gruppen"]] == [("A", "F"), ("B", "N")]
        assert plan[1]["gruppen"][0]["code"] == "F"
        assert plan[1]["gruppen"][1]["code"] == "FREI"

    def test_gruppe_ohne_zyklus_ist_kein_zyklus(self):
        from types import SimpleNamespace
        import uuid
        gruppen = [SimpleNamespace(name="C", zyklus_id=uuid.uuid4(), gruppen_offset=0)]
        plan = resolve_plan(
            von=date(2026, 12, 1), bis=date(2026, 12, 1),
            zyklen={}, gruppen=gruppen,
        )
        assert plan[0]["gruppen"][0]["quelle"] == "kein_zyklus"
        assert plan[0]["gruppen"][0]["code"] is None
