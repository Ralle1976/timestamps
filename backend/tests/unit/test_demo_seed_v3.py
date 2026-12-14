"""TimeStamps v2 (MS 11): Demo-Seed v3 deckt die Fachdaten ab.

Akzeptanz: der Demo-Mandant befuellt Qualifikationen, Saetze, Auftraege,
Leistungen, Fehlzeiten, Korrektur, Vier-Augen, Exportlauf und Audit-Chain.

Die Pruefung laeuft ohne DB, ist aber kein Textvergleich: jeder
Model-Aufruf im Seed wird geparst und gegen die echten ORM-Spalten
geprueft. Ein Tippfehler im Feldnamen (gesamtpreis_netto statt
gesamtpreis) oder ein nicht existentes Feld faellt damit sofort auf.
Zusaetzlich wird geprueft, welche Modelle der Seed ueberhaupt anlegt.
"""
import ast
import sys
from pathlib import Path

from app.models.abwesenheit import Abwesenheitsart, Betriebsferien
from app.models.auftrag_leistung import AuftragLeistung
from app.models.auftrag_standort import AuftragStandort
from app.models.audit_change_history import AuditChangeHistory, TarifRateSliceModel
from app.models.export_models import ExportJob
from app.models.korrektur_antrag import KorrekturAntrag
from app.models.mitarbeiter import Mitarbeiter
from app.models.qualifikation import Qualifikation, QualifikationSatz
from app.models.saetze import MitarbeiterStundensatz, Verrechnungssatz
from app.models.tenant import Tenant
from app.models.urlaubskonto import Urlaubskonto
from app.models.vier_augen import VierAugenFreigabe
from app.models.wave2a import AutoPauseKonflikt, NachbearbeitungAntrag
from app.models.wave3a import AuftragAkteEintrag, AuftragDokument, MonatsRetroDelta
from app.models.zeiteintrag import Zeiteintrag
from app.models.zeitmodell import MitarbeiterZeitmodell, Zeitmodell

_TIMESTAMPS_ROOT = Path(__file__).resolve().parents[3]
_SCRIPTS = _TIMESTAMPS_ROOT / "scripts"
_SEED = _SCRIPTS / "seed_demo.py"
_COMPOSE = _TIMESTAMPS_ROOT / "docker-compose.demo.yml"
_DEMO_SEED = _SCRIPTS / "demo_seed"

if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

# Alle Modelle, die der Demo-Seed anlegen soll.
ERWARTETE_MODELLE = {
    "Qualifikation": Qualifikation,
    "QualifikationSatz": QualifikationSatz,
    "MitarbeiterStundensatz": MitarbeiterStundensatz,
    "AuftragLeistung": AuftragLeistung,
    "AuftragStandort": AuftragStandort,
    "Abwesenheitsart": Abwesenheitsart,
    "Urlaubskonto": Urlaubskonto,
    "Betriebsferien": Betriebsferien,
    "KorrekturAntrag": KorrekturAntrag,
    "VierAugenFreigabe": VierAugenFreigabe,
    "ExportJob": ExportJob,
    "Zeitmodell": Zeitmodell,
    "MitarbeiterZeitmodell": MitarbeiterZeitmodell,
    "TarifRateSliceModel": TarifRateSliceModel,
    "AutoPauseKonflikt": AutoPauseKonflikt,
    "NachbearbeitungAntrag": NachbearbeitungAntrag,
    "AuditChangeHistory": AuditChangeHistory,
    "MonatsRetroDelta": MonatsRetroDelta,
    "AuftragDokument": AuftragDokument,
    "AuftragAkteEintrag": AuftragAkteEintrag,
}


def _seed_dateien() -> list[Path]:
    return sorted(_DEMO_SEED.glob("*.py"))


def _modell_aufrufe(pfad: Path) -> dict[str, list[set[str]]]:
    """Je ModelName die Mengen der gesetzten Feldnamen."""
    baum = ast.parse(pfad.read_text(encoding="utf-8"), filename=str(pfad))
    aufrufe: dict[str, list[set[str]]] = {}
    for knoten in ast.walk(baum):
        if not isinstance(knoten, ast.Call) or not isinstance(knoten.func, ast.Name):
            continue
        if knoten.func.id not in ERWARTETE_MODELLE:
            continue
        felder = {kw.arg for kw in knoten.keywords if kw.arg}
        aufrufe.setdefault(knoten.func.id, []).append(felder)
    return aufrufe


def test_alle_fachmodule_vorhanden():
    dateien = {p.name for p in _seed_dateien()}
    assert {
        "__init__.py",
        "qualifikation_saetze.py",
        "auftraege_leistungen.py",
        "abwesenheiten.py",
        "korrektur_vier_augen.py",
        "export_audit.py",
    } <= dateien


def test_alle_erwarteten_modelle_werden_angelegt():
    gefunden: set[str] = set()
    for datei in _seed_dateien():
        gefunden |= set(_modell_aufrufe(datei))
    fehlend = set(ERWARTETE_MODELLE) - gefunden
    assert not fehlend, f"im Demo-Seed fehlen diese Modelle: {sorted(fehlend)}"


def test_gesetzte_felder_existieren_im_orm():
    """Jedes gesetzte Feld muss eine echte ORM-Spalte sein."""
    for datei in _seed_dateien():
        for modell, aufrufe in _modell_aufrufe(datei).items():
            spalten = set(ERWARTETE_MODELLE[modell].__table__.columns.keys())
            for felder in aufrufe:
                unbekannt = felder - spalten
                assert not unbekannt, (
                    f"{datei.name}: {modell} kennt die Felder {sorted(unbekannt)} nicht"
                )


def test_kein_feld_wird_leer_gesetzt_wo_pflicht():
    """Pflichtfelder ohne Default duerfen im Seed nicht fehlen."""
    for datei in _seed_dateien():
        for modell, aufrufe in _modell_aufrufe(datei).items():
            tabellen = ERWARTETE_MODELLE[modell].__table__
            for felder in aufrufe:
                for spalte in tabellen.columns:
                    if spalte.default is not None or spalte.server_default is not None:
                        continue
                    if spalte.nullable:
                        continue
                    # id/tenant_id werden ueber den Tenant gesetzt bzw. default.
                    if spalte.name in ("id", "tenant_id"):
                        continue
                    assert spalte.name in felder, (
                        f"{datei.name}: {modell}.{spalte.name} ist Pflicht und wird nicht gesetzt"
                    )


def test_abwesenheitsarten_codes_sind_antrag_typen():
    """Die Katalog-Codes muessen gueltige AntragTypen sein."""
    from app.models.antrag_typen import AntragTyp

    from demo_seed.abwesenheiten import ABWESENHEITSARTEN

    gueltig = {typ.value for typ in AntragTyp}
    codes = {code for code, *_rest in ABWESENHEITSARTEN}
    ungueltig = codes - gueltig
    assert not ungueltig, f"ungueltige AntragTyp-Codes im Seed: {sorted(ungueltig)}"


def test_vier_augen_kein_selbstfreigabe_verstoss():
    """Freigegebene Freigaben muessen von einer anderen Person stammen."""
    quelle = (_DEMO_SEED / "korrektur_vier_augen.py").read_text(encoding="utf-8")
    assert "angefordert_von=kolonnenfuehrer.id" in quelle
    assert "freigegeben_von=admin.id" in quelle
    assert "freigegeben_von=kolonnenfuehrer.id" not in quelle


def test_reset_leert_vier_augen_vor_mandantenloeschung():
    """C1: freigegeben_von hat ON DELETE SET NULL — der CHECK waere verletzt."""
    seed = _SEED.read_text(encoding="utf-8")
    loeschung = seed.index("DELETE FROM vier_augen_freigaben")
    mandantenloeschung = seed.index("delete(Tenant)")
    assert loeschung < mandantenloeschung


def test_reset_leert_wave2a_restrict_tabellen_mit_trigger_schutz():
    """audit_change_history & policy_risk_acknowledgements haben RESTRICT und Append-Only-Trigger."""
    seed = _SEED.read_text(encoding="utf-8")
    mandantenloeschung = seed.index("delete(Tenant)")
    assert seed.index("DELETE FROM policy_risk_acknowledgements") < mandantenloeschung
    disable_idx = seed.index("DISABLE TRIGGER audit_change_history_append_only_trg")
    del_idx = seed.index("DELETE FROM audit_change_history")
    enable_idx = seed.index("ENABLE TRIGGER audit_change_history_append_only_trg")
    assert disable_idx < del_idx < enable_idx < mandantenloeschung


def test_exportdatei_liegt_unter_export_dir():
    """M5: der Download-Endpoint verlangt einen Pfad unter EXPORT_DIR."""
    quelle = (_DEMO_SEED / "export_audit.py").read_text(encoding="utf-8")
    assert "settings.EXPORT_DIR" in quelle
    assert "datei_pfad=str(dateipfad)" in quelle


def test_korrektur_antrag_verweist_auf_zeiteintrag():
    """M8: ein Antrag ohne Zeiteintrag ist nicht freigebbar (409)."""
    quelle = (_DEMO_SEED / "korrektur_vier_augen.py").read_text(encoding="utf-8")
    assert "zeiteintrag_id=ziel_eintrag" in quelle
    assert "zeiteintrag_id=None" not in quelle


def test_basis_seed_ruft_fachdaten():
    seed = _SEED.read_text(encoding="utf-8")
    assert "from demo_seed import seed_demo_fachdaten" in seed
    assert "await seed_demo_fachdaten(" in seed


def test_compose_mountet_demopaket():
    compose = _COMPOSE.read_text(encoding="utf-8")
    assert "./scripts/demo_seed:/app/scripts/demo_seed:ro" in compose


def test_demo_admin_hat_strikte_stempelsperre():
    """Strikte Rollentrennung: der Demo-Admin stempelt nicht im Admin-Konto."""
    seed = _SEED.read_text(encoding="utf-8")
    admin_zeile = [z for z in seed.splitlines() if '"admin"' in z and "admin@demo" in z]
    assert admin_zeile, "Demo-Seed muss einen Admin anlegen"
    assert admin_zeile[0].rstrip().endswith("False),")


def test_basis_seed_setzt_kein_stempel_flag_fuer_readonly():
    """D-R3: pruefer_readonly darf im Seed niemals ein Stempel-Flag bekommen."""
    seed = _SEED.read_text(encoding="utf-8")
    for zeile in seed.splitlines():
        if "@demo.timestamps.local" not in zeile or '"pruefer_readonly"' not in zeile:
            continue
        assert zeile.rstrip().endswith("False),"), (
            f"pruefer_readonly darf kein Stempel-Flag bekommen: {zeile.strip()}"
        )
