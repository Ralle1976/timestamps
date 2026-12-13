"""
Unit-Tests fuer den GAEB-Import (MS 6) — Parser + Repo-Guards + Router-Dedup.

Keine DB noetig: Parser sind rein, LeistungRepo.einfuegen laeuft gegen
einen gemockten AsyncSession-Flush.
"""
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID

import pytest

from app.repositories.leistung_repo import (
    _MAX_GESAMT,
    _MAX_MENGE,
    _MAX_PREIS,
    LeistungRepo,
    _dezimal as _repo_dezimal,
)
from app.routers.auftrag_leistungen import _dedupliziere
from app.services.gaeb_import import (
    GaebFormatFehler,
    GaebPosition,
    MAX_GAEB_BYTES,
    _dezimal as _parser_dezimal,
    parse_gaeb,
    phase_aus_dateiname,
)

FIXTURES = "tests/fixtures/gaeb"


def _lade(name: str) -> bytes:
    with open(f"{FIXTURES}/{name}", "rb") as fh:
        return fh.read()


# =============================================================================
# DA XML (X81/X83/X86)
# =============================================================================


class TestDaXml:
    def test_lv_d81_phase_flags_pfad(self):
        r = parse_gaeb(_lade("lv_d81.xml"), "lv.X81")
        assert r.quelle == "gaeb_da_xml"
        assert r.gaeb_phase == "81"
        z = r.zaehle()
        assert (z.positionen, z.titel) == (3, 2)

        pauschal = next(p for p in r.positionen if p.pos_nummer == "01.001")
        assert pauschal.art == "pauschal"
        assert pauschal.menge == Decimal("1.000")
        assert pauschal.einzelpreis == Decimal("2500.00")

        position = next(p for p in r.positionen if p.pos_nummer == "01.002")
        assert position.art == "position"
        assert position.menge == Decimal("150.500")
        assert position.einheit == "m3"
        assert "Wiederverfüllung" in position.langtext

        # nested BoQBody: Kategorie 01 > 01 > Item 001
        verschachtelt = next(p for p in r.positionen if p.pos_nummer == "01.01.001")
        assert verschachtelt.kurztext == "Vermessung"

    def test_angebot_d83_ohne_preise(self):
        r = parse_gaeb(_lade("angebot_d83.xml"), "angebot.X83")
        assert r.gaeb_phase == "83"
        ohne_preis = next(p for p in r.positionen if p.pos_nummer == "02.002")
        assert ohne_preis.menge is None
        assert ohne_preis.einzelpreis is None

    def test_ab_d86_stundenlohn_wahl(self):
        r = parse_gaeb(_lade("ab_d86.xml"), "ab.X86")
        assert r.gaeb_phase == "86"
        stunden = next(p for p in r.positionen if p.pos_nummer == "03.001")
        assert stunden.art == "stundenlohn"
        wahl = next(p for p in r.positionen if p.pos_nummer == "03.002")
        assert wahl.art == "wahl"


# =============================================================================
# Ablehnungen und Guards
# =============================================================================


class TestAblehnungen:
    def test_gaeb_2000_v12_abgelehnt(self):
        alt = (
            b'<?xml version="1.0"?>'
            b"<GAEB><D81.Aufkem><D81.Blatt>1</D81.Blatt></D81.Aufkem></GAEB>"
        )
        with pytest.raises(GaebFormatFehler) as excinfo:
            parse_gaeb(alt, "alt.X81")
        assert "v1.2" in str(excinfo.value)
        assert "DA XML" in str(excinfo.value)

    def test_xml_ohne_boq_abgelehnt(self):
        fremd = b'<?xml version="1.0"?><Rechnung><Betrag>10</Betrag></Rechnung>'
        with pytest.raises(GaebFormatFehler) as excinfo:
            parse_gaeb(fremd, "fremd.X81")
        assert "BoQ" in str(excinfo.value)

    def test_kaputtes_xml_abgelehnt(self):
        with pytest.raises(GaebFormatFehler):
            parse_gaeb(b"<?xml version='1.0'?><BoQ><offen>", "x.X81")

    def test_datei_zu_gross(self):
        with pytest.raises(GaebFormatFehler) as excinfo:
            parse_gaeb(b"x" * (MAX_GAEB_BYTES + 1), "gross.X81")
        assert "5 MB" in str(excinfo.value)

    def test_max_positionen_guard(self):
        items = "".join(
            f'<Item RNoPart="00{i % 10}"><Description/></Item>' for i in range(20001)
        )
        riesig = (
            b'<?xml version="1.0"?><GAEB><BoQ><BoQBody><Itemlist>'
            + items.encode()
            + b"</Itemlist></BoQBody></BoQ></GAEB>"
        )
        with pytest.raises(GaebFormatFehler) as excinfo:
            parse_gaeb(riesig, "riesig.X81")
        assert "20.000" in str(excinfo.value) or "20000" in str(excinfo.value)

    def test_gaeb90_ohne_positionen_abgelehnt(self):
        leer = ("01" + "nichts".ljust(78) + "\r\n").encode("cp850")
        with pytest.raises(GaebFormatFehler):
            parse_gaeb(leer, "leer.D81")


class TestPhaseDetection:
    @pytest.mark.parametrize(
        "dateiname, erwartet",
        [
            ("lv.X81", "81"),
            ("LV.D81", "81"),
            ("angebot.x83", "83"),
            ("ab.X86", "86"),
            ("gaeb90_d81.txt", "unbekannt"),
            ("lv.xml", "unbekannt"),
        ],
    )
    def test_phase_aus_dateiname(self, dateiname, erwartet):
        assert phase_aus_dateiname(dateiname) == erwartet


# =============================================================================
# GAEB 90 Text
# =============================================================================


class TestGaeb90:
    def test_fixture_positionen_preise_titel(self):
        r = parse_gaeb(_lade("gaeb90_d81.txt"), "gaeb90.D81")
        assert r.quelle == "gaeb_90"
        assert r.gaeb_phase == "81"
        z = r.zaehle()
        assert (z.positionen, z.titel) == (3, 2)

        p1 = next(p for p in r.positionen if p.pos_nummer == "01.001")
        assert p1.menge == 150.5
        assert p1.einheit == "m3"
        # EP-Stellen-Fit: 1850/100 * 150.5 == 2784.25 (GP)
        assert p1.einzelpreis == 18.5
        assert p1.gesamtpreis == 2784.25
        assert p1.kurztext == "Aushub fuer Streifenfundamente"

        p2 = next(p for p in r.positionen if p.pos_nummer == "02.001")
        assert p2.menge == 2.5
        assert p2.einzelpreis == 42.0
        assert p2.gesamtpreis == 1050.0

    def test_cp850_umlaut(self):
        r = parse_gaeb(_lade("gaeb90_d81.txt"), "gaeb90.D81")
        p1 = next(p for p in r.positionen if p.pos_nummer == "01.001")
        assert "Wiederverfüllung" in p1.langtext


# =============================================================================
# Zahl-Parsing und Decimal-Caps (Repo)
# =============================================================================


class TestZahlen:
    def test_punkt_dezimal(self):
        assert _parser_dezimal("150.500") == Decimal("150.500")
        assert _parser_dezimal("  18.50 ") == Decimal("18.50")

    def test_deutsches_format_fallback(self):
        assert _parser_dezimal("1.234,56") == Decimal("1234.56")

    def test_garbage_ist_none(self):
        assert _parser_dezimal("") is None
        assert _parser_dezimal("keine-zahl") is None
        assert _parser_dezimal("--5") is None

    def test_caps_pro_spalte(self):
        assert _repo_dezimal("999999999.5", 3, _MAX_MENGE) is None
        assert _repo_dezimal("999999999", 3, _MAX_MENGE) == Decimal("999999999")
        assert _repo_dezimal("99999999.99995", 4, _MAX_PREIS) is None
        assert _repo_dezimal("9999999999.99", 2, _MAX_GESAMT) == Decimal("9999999999.99")
        assert _repo_dezimal("99999999999.99", 2, _MAX_GESAMT) is None


# =============================================================================
# Repo einfuegen (gemockte Session) und Router-Dedup
# =============================================================================


class TestEinfuegen:
    @pytest.mark.asyncio
    async def test_einfuegen_normalisiert_und_filtert(self):
        session = MagicMock()
        session.flush = AsyncMock()
        repo = LeistungRepo(session)
        zeilen = [
            GaebPosition(pos_nummer="01.001", art="position", kurztext="", menge=1.5),
            GaebPosition(pos_nummer="02", art="titel", kurztext="Titel"),
        ]
        n = await repo.einfuegen(
            tenant_id=UUID(int=1),
            auftrag_id=UUID(int=2),
            zeilen=zeilen,
            quelle="gaeb_da_xml",
            gaeb_phase="81",
            import_lauf_id=UUID(int=3),
        )
        assert n == 2
        neu = session.add.call_args_list[0][0][0]
        assert neu.kurztext is None  # "" -> NULL
        assert neu.menge == Decimal("1.5")
        assert neu.import_lauf_id == UUID(int=3)

    @pytest.mark.asyncio
    async def test_fremde_quelle_abgelehnt(self):
        repo = LeistungRepo(MagicMock())
        with pytest.raises(ValueError):
            await repo.einfuegen(
                tenant_id=UUID(int=1),
                auftrag_id=UUID(int=2),
                zeilen=[],
                quelle="excel",
                gaeb_phase=None,
                import_lauf_id=UUID(int=3),
            )


class TestDedupliziere:
    def test_erste_zeile_gewinnt_mit_warning(self):
        zeilen = [
            GaebPosition(pos_nummer="01.001", art="position", kurztext="erst"),
            GaebPosition(pos_nummer="01.001", art="position", kurztext="zweit"),
            GaebPosition(pos_nummer=None, art="position"),
            GaebPosition(pos_nummer=None, art="position"),
        ]
        gefiltert, warnings = _dedupliziere(zeilen)
        assert len(gefiltert) == 3
        assert gefiltert[0].kurztext == "erst"
        assert "01.001" in warnings[0]
