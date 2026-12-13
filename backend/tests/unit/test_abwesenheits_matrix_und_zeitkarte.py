"""Unit-Tests fuer Fehlzeiten-Klassifikation (5 Hauptgruppen), krank_ohne_lfz
und Wochen-/Monatszeitkarte inkl. Lohn-Wertung.
"""
from app.models.antrag import Antrag
from app.models.antrag_typen import AntragTyp
from app.services.abwesenheits_klassifikation import klassifiziere_fehlzeit
from app.services.abwesenheitskatalog_service import STANDARD_KATALOG


def test_alle_fuenf_fehlzeit_hauptgruppen_klassifiziert():
    u = klassifiziere_fehlzeit("urlaub")
    assert (u.kuerzel, u.gruppe, u.bezahlt, u.mindert_urlaubskonto) == ("U", "urlaub", True, True)

    k = klassifiziere_fehlzeit("krank")
    assert (k.kuerzel, k.gruppe, k.bezahlt) == ("K", "krank_lfz", True)

    k0 = klassifiziere_fehlzeit("krank_ohne_lfz")
    assert (k0.kuerzel, k0.gruppe, k0.bezahlt) == ("K0", "krank_ohne_lfz", False)
    assert "Krankengeld" in k0.lohn_wertung

    uea = klassifiziere_fehlzeit("fza")
    assert (uea.kuerzel, uea.gruppe, uea.mindert_zeitkonto) == ("ÜA", "ueberstundenabbau", True)

    sf_unbez = klassifiziere_fehlzeit("unbezahlt")
    assert (sf_unbez.kuerzel, sf_unbez.gruppe, sf_unbez.bezahlt) == ("SF", "sonstige_fehlzeit", False)

    sf_bez = klassifiziere_fehlzeit("sonderurlaub")
    assert (sf_bez.kuerzel, sf_bez.gruppe, sf_bez.bezahlt) == ("SF", "sonstige_fehlzeit", True)


def test_krank_ohne_lfz_in_model_enum_und_standardkatalog():
    assert AntragTyp.KRANK_OHNE_LFZ.value == "krank_ohne_lfz"

    constraint = next(
        c for c in Antrag.__table__.constraints if getattr(c, "name", None) == "check_typ_values"
    )
    assert "krank_ohne_lfz" in constraint.sqltext.text

    antrag = Antrag(typ="krank_ohne_lfz", status="angezeigt")
    assert antrag.is_anzeige is True

    codes = {entry["code"]: entry for entry in STANDARD_KATALOG}
    assert "krank_ohne_lfz" in codes
    assert codes["krank_ohne_lfz"]["bezahlt"] is False
    assert codes["krank_ohne_lfz"]["genehmigung_noetig"] is False
