"""
Unit Tests: MS 4 Schema-Validatoren (temporale Versionierung, Vier-Augen,
Nachkalkulation) - ohne DB, nur Pydantic-Regeln.
"""
from datetime import date
from decimal import Decimal
from uuid import UUID

import pytest
from pydantic import ValidationError

from app.schemas.saetze import (
    QualifikationSatzCreate,
    SatzBasisRequest,
    ZuschlagssatzCreate,
)
from app.schemas.nachkalkulation import (
    NachkalkulationAnfrage,
    NachkalkulationExportAnfrage,
)
from app.schemas.vier_augen import FreigabeEntscheidung

QUALI_ID = UUID("00000000-0000-0000-0000-00000000aa01")
BASIS = {"gueltig_von": date(2026, 1, 1), "grund": "Tarifrunde 2026"}


class TestZuschlagssatzCreate:
    """'Genau eines von prozent oder fix_eur' - DB-CHECK-Spiegel."""

    def test_nur_prozent_ok(self):
        satz = ZuschlagssatzCreate(typ="nacht", prozent=Decimal("25.00"), **BASIS)
        assert satz.prozent == Decimal("25.00")
        assert satz.fix_eur is None

    def test_nur_fix_ok(self):
        satz = ZuschlagssatzCreate(typ="feiertag", fix_eur=Decimal("2.50"), **BASIS)
        assert satz.fix_eur == Decimal("2.50")
        assert satz.prozent is None

    def test_beide_gesetzt_verboten(self):
        with pytest.raises(ValidationError) as exc_info:
            ZuschlagssatzCreate(
                typ="nacht", prozent=Decimal("25.00"),
                fix_eur=Decimal("2.50"), **BASIS,
            )
        assert any(
            "genau eines" in str(error) for error in exc_info.value.errors()
        )

    def test_keins_gesetzt_verboten(self):
        with pytest.raises(ValidationError) as exc_info:
            ZuschlagssatzCreate(typ="nacht", **BASIS)
        assert any(
            "genau eines" in str(error) for error in exc_info.value.errors()
        )

    def test_prozent_ueber_200_verboten(self):
        with pytest.raises(ValidationError):
            ZuschlagssatzCreate(typ="nacht", prozent=Decimal("201.00"), **BASIS)

    def test_unbekannter_typ_verboten(self):
        with pytest.raises(ValidationError):
            ZuschlagssatzCreate(
                typ="sonntagszuschlag", prozent=Decimal("10.00"), **BASIS
            )


class TestSatzBasisRequest:
    """Zeitraum-Ordnung und GoBD-Grund (SatzBasisRequest als Stub)."""

    def test_zeitraum_offen_nach_ok(self):
        basis = SatzBasisRequest(
            gueltig_von=date(2026, 1, 1), gueltig_bis=None, grund="Start"
        )
        assert basis.gueltig_bis is None

    def test_zeitraum_umgedreht_verboten(self):
        with pytest.raises(ValidationError) as exc_info:
            SatzBasisRequest(
                gueltig_von=date(2026, 2, 1), gueltig_bis=date(2026, 1, 31),
                grund="Falschrum",
            )
        assert any(
            "gueltig_bis darf nicht vor" in str(error)
            for error in exc_info.value.errors()
        )

    def test_grund_nur_leerzeichen_verboten(self):
        with pytest.raises(ValidationError):
            SatzBasisRequest(gueltig_von=date(2026, 1, 1), grund="   ")


class TestQualifikationSatzCreate:
    """Mindestens einer von lohnsatz_eur / kostensatz_eur."""

    def test_ohne_saetze_verboten(self):
        with pytest.raises(ValidationError) as exc_info:
            QualifikationSatzCreate(qualifikation_id=QUALI_ID, **BASIS)
        assert any(
            "muss gesetzt sein" in str(error)
            for error in exc_info.value.errors()
        )

    def test_nur_kostensatz_ok(self):
        satz = QualifikationSatzCreate(
            qualifikation_id=QUALI_ID,
            kostensatz_eur=Decimal("15.00"),
            **BASIS,
        )
        assert satz.kostensatz_eur == Decimal("15.00")
        assert satz.lohnsatz_eur is None


class TestFreigabeEntscheidung:
    """Vier-Augen-Entscheidung: Ablehnung braucht Grund, Freigabe ohne."""

    def test_abgelehnt_ohne_grund_verboten(self):
        with pytest.raises(ValidationError) as exc_info:
            FreigabeEntscheidung(entscheidung="abgelehnt")
        assert any(
            "ablehnungsgrund ist bei einer Ablehnung Pflicht" in str(error)
            for error in exc_info.value.errors()
        )

    def test_abgelehnt_mit_grund_ok(self):
        e = FreigabeEntscheidung(
            entscheidung="abgelehnt",
            ablehnungsgrund="Zeitraum unklar",
        )
        assert e.ablehnungsgrund == "Zeitraum unklar"

    def test_freigabe_mit_grund_verboten(self):
        with pytest.raises(ValidationError) as exc_info:
            FreigabeEntscheidung(
                entscheidung="freigegeben", ablehnungsgrund="Schnulli"
            )
        assert any(
            "gehoert nicht zu einer Freigabe" in str(error)
            for error in exc_info.value.errors()
        )

    def test_freigabe_ok(self):
        assert FreigabeEntscheidung(entscheidung="freigegeben").ablehnungsgrund is None


class TestNachkalkulationSchemas:
    """Zeitraum-Pflicht, Ordnung und Export-Format-Restriktion."""

    def test_anfrage_zeitraum_umgedreht_verboten(self):
        with pytest.raises(ValidationError):
            NachkalkulationAnfrage(
                zeitraum_von=date(2026, 2, 1), zeitraum_bis=date(2026, 1, 1)
            )

    def test_anfrage_auftrag_filter_ok(self):
        a = NachkalkulationAnfrage(
            zeitraum_von=date(2026, 1, 1), zeitraum_bis=date(2026, 1, 31)
        )
        assert a.auftrag_id is None
        assert a.kolonne_id is None

    def test_export_format_csv_und_pdf_ok(self):
        for fmt in ("csv", "pdf"):
            e = NachkalkulationExportAnfrage(
                zeitraum_von=date(2026, 1, 1),
                zeitraum_bis=date(2026, 1, 31),
                format=fmt,
            )
            assert e.format == fmt

    def test_export_format_xlsx_verboten(self):
        with pytest.raises(ValidationError):
            NachkalkulationExportAnfrage(
                zeitraum_von=date(2026, 1, 1),
                zeitraum_bis=date(2026, 1, 31),
                format="xlsx",
            )
