"""Unit-Tests für Handwerker-Checklisten & Prüfprotokolle (Service, Router, PDF, RBAC)."""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from app.core.auth import get_current_user
from app.core.limiter import limiter
from app.core.middleware import tenant_context_middleware
from app.db.database import get_db
from app.routers import pruefprotokolle as router_mod
from app.services.auth_service import build_token_pair
from app.services.pruefprotokoll_vorlagen import (
    PruefprotokollPruefRequest,
    PruefprotokollVorlagenService,
    PunktAntwortInput,
    SignaturInput,
)

TENANT = uuid4()


def _konto(rolle: str):
    uid = uuid4()
    return SimpleNamespace(
        user_id=uid,
        tenant_id=TENANT,
        email=f"{rolle}@demo.local",
        mitarbeiter=SimpleNamespace(
            id=uid,
            rolle=rolle,
            is_active=True,
            tenant_id=TENANT,
            email=f"{rolle}@demo.local",
        ),
    )


def _client(rolle: str = "projektleiter"):
    app = FastAPI()
    app.state.limiter = limiter
    app.middleware("http")(tenant_context_middleware)
    app.include_router(router_mod.router, prefix="/api/v1")

    konto = _konto(rolle)

    def _db():
        yield AsyncMock()

    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[get_current_user] = lambda: konto
    auth_pair = build_token_pair(
        SimpleNamespace(
            id=konto.user_id,
            tenant_id=TENANT,
            email=konto.email,
            rolle=rolle,
            token_version=0,
        )
    )
    return TestClient(app, headers={"Authorization": f"Bearer {auth_pair['access_token']}"})


@pytest.fixture(autouse=True)
def _reset_limiter():
    limiter.reset()
    yield
    limiter.reset()


def _alle_punkte_ok(svc: PruefprotokollVorlagenService, schluessel: str) -> list[PunktAntwortInput]:
    vorlage = svc.hole_vorlage(schluessel)
    assert vorlage is not None
    return [PunktAntwortInput(punkt_id=p.punkt_id, status="ok") for p in vorlage.pruefpunkte]


def test_vorlagen_katalog_vollstaendig():
    svc = PruefprotokollVorlagenService()
    alle = svc.liste_vorlagen()
    schluessel = {v.schluessel for v in alle}
    assert schluessel == {
        "geruest_trbs_2121",
        "brandschutz_baustelle",
        "abnahme_bgb_vob",
        "dguv_v3_pruefung",
    }
    geruest = svc.hole_vorlage("geruest_trbs_2121")
    assert geruest is not None
    assert len(geruest.pruefpunkte) == 12


def test_trbs_2121_ersteller_freigabe_vs_taegliche_sichtpruefung():
    svc = PruefprotokollVorlagenService()
    antworten = _alle_punkte_ok(svc, "geruest_trbs_2121")

    # Ersteller-Freigabe ohne Befähigungsnachweis -> unvollständig
    res_ersteller_missing = svc.pruefe_und_exportiere(
        PruefprotokollPruefRequest(
            vorlage_schluessel="geruest_trbs_2121",
            metadaten={
                "pruef_modus": "ersteller_freigabe",
                "standort_abschnitt": "Nordfassade",
                "geruest_art_klasse": "Lastklasse 3 (2,00 kN/m²)",
                "pruefer_name": "Max Mustermann",
                "pruef_datum": "2026-12-17",
            },
            antworten=antworten,
            signaturen=[SignaturInput(rolle_id="pruefer", name="Max Mustermann")],
        )
    )
    assert res_ersteller_missing.gueltig is False
    assert res_ersteller_missing.freigabe_status == "unvollstaendig"
    assert "befaehigte_person_nachweis" in res_ersteller_missing.fehlende_pflichtfelder
    assert "geruest_ersteller_firma" in res_ersteller_missing.fehlende_pflichtfelder

    # Tägliche Sichtprüfung ohne Ersteller-Felder -> freigegeben
    res_taeglich = svc.pruefe_und_exportiere(
        PruefprotokollPruefRequest(
            vorlage_schluessel="geruest_trbs_2121",
            metadaten={
                "pruef_modus": "taegliche_sichtpruefung",
                "standort_abschnitt": "Nordfassade",
                "geruest_art_klasse": "Lastklasse 3 (2,00 kN/m²)",
                "pruefer_name": "Kolonnenführer Otto",
                "pruef_datum": "2026-12-17",
            },
            antworten=antworten,
            signaturen=[SignaturInput(rolle_id="pruefer", name="Kolonnenführer Otto")],
        )
    )
    assert res_taeglich.gueltig is True
    assert res_taeglich.freigabe_status == "freigegeben"
    assert res_taeglich.sperrvermerk_aktiv is False
    assert res_taeglich.exporte is not None
    assert "TRBS 2121 Teil 1" in res_taeglich.exporte.markdown


def test_trbs_2121_sperrvermerk_bei_kritischem_mangel_und_vorbehalt_bei_nicht_kritischem():
    svc = PruefprotokollVorlagenService()
    basis_meta = {
        "pruef_modus": "taegliche_sichtpruefung",
        "standort_abschnitt": "Westgiebel",
        "geruest_art_klasse": "Lastklasse 3 (2,00 kN/m²)",
        "pruefer_name": "Kolonnenführer Otto",
        "pruef_datum": "2026-12-17",
    }

    # Kritischer Mangel: fehlender Seitenschutz -> Sperrvermerk aktiv
    antworten_kritisch = _alle_punkte_ok(svc, "geruest_trbs_2121")
    antworten_kritisch[5] = PunktAntwortInput(
        punkt_id="trbs_06_seitenschutz",
        status="mangel",
        notiz="Zwischenholm in Ebene 3 fehlt auf 4m Breite",
    )
    res_sperre = svc.pruefe_und_exportiere(
        PruefprotokollPruefRequest(
            vorlage_schluessel="geruest_trbs_2121",
            metadaten=basis_meta,
            antworten=antworten_kritisch,
            signaturen=[SignaturInput(rolle_id="pruefer", name="Kolonnenführer Otto")],
        )
    )
    assert res_sperre.sperrvermerk_aktiv is True
    assert res_sperre.freigabe_status == "gesperrt"
    assert res_sperre.sperrvermerk_text and "GERÜST GESPERRT" in res_sperre.sperrvermerk_text
    assert len(res_sperre.sperrvermerk_gruende) == 1
    assert res_sperre.exporte is not None
    assert "SPERRVERMERK AKTIV" in res_sperre.exporte.markdown

    # Nicht-kritischer Mangel: Punkt 11 Witterung -> freigabe_unter_vorbehalt
    antworten_hinweis = _alle_punkte_ok(svc, "geruest_trbs_2121")
    antworten_hinweis[10] = PunktAntwortInput(
        punkt_id="trbs_11_witterung_verkehr",
        status="mangel",
        notiz="Leichter Reif auf Belag, vor Arbeitsbeginn abstreuen",
    )
    res_vorbehalt = svc.pruefe_und_exportiere(
        PruefprotokollPruefRequest(
            vorlage_schluessel="geruest_trbs_2121",
            metadaten=basis_meta,
            antworten=antworten_hinweis,
            signaturen=[SignaturInput(rolle_id="pruefer", name="Kolonnenführer Otto")],
        )
    )
    assert res_vorbehalt.sperrvermerk_aktiv is False
    assert res_vorbehalt.freigabe_status == "freigabe_unter_vorbehalt"


def test_brandschutz_heissarbeiten_bedingte_pflichtfelder_und_nachkontrolle():
    svc = PruefprotokollVorlagenService()
    antworten = _alle_punkte_ok(svc, "brandschutz_baustelle")

    res_missing = svc.pruefe_und_exportiere(
        PruefprotokollPruefRequest(
            vorlage_schluessel="brandschutz_baustelle",
            metadaten={
                "arbeitsbereich": "Dachstuhl OG 2",
                "pruefer_name": "Polier Meier",
                "pruef_datum": "2026-12-17",
                "heissarbeiten_durchgefuehrt": True,
            },
            antworten=antworten,
            signaturen=[SignaturInput(rolle_id="pruefer", name="Polier Meier")],
        )
    )
    assert res_missing.gueltig is False
    assert "heissarbeit_erlaubnisschein_nr" in res_missing.fehlende_pflichtfelder
    assert "brandwache_name" in res_missing.fehlende_pflichtfelder
    assert "brandwache_nachkontrolle_min" in res_missing.fehlende_pflichtfelder

    res_kurz = svc.pruefe_und_exportiere(
        PruefprotokollPruefRequest(
            vorlage_schluessel="brandschutz_baustelle",
            metadaten={
                "arbeitsbereich": "Dachstuhl OG 2",
                "pruefer_name": "Polier Meier",
                "pruef_datum": "2026-12-17",
                "heissarbeiten_durchgefuehrt": True,
                "heissarbeit_erlaubnisschein_nr": "HAS-2026-09",
                "brandwache_name": "Azubi Klein",
                "brandwache_nachkontrolle_min": 30,
            },
            antworten=antworten,
            signaturen=[SignaturInput(rolle_id="pruefer", name="Polier Meier")],
        )
    )
    assert res_kurz.gueltig is True
    assert res_kurz.freigabe_status == "freigegeben"
    assert any("60" in w for w in res_kurz.warnungen)


def test_abnahme_bgb_vob_vorbehalt_verweigerung_und_dguv_v3():
    svc = PruefprotokollVorlagenService()
    abn_antworten = _alle_punkte_ok(svc, "abnahme_bgb_vob")

    res_verweigert = svc.pruefe_und_exportiere(
        PruefprotokollPruefRequest(
            vorlage_schluessel="abnahme_bgb_vob",
            metadaten={
                "auftraggeber_name": "Bauherren GmbH",
                "auftragnehmer_name": "Meisterbetrieb Schulz",
                "bauvorhaben_objekt": "Halle Süd Fassade",
                "abnahme_art": "foermlich",
                "abnahme_ergebnis": "verweigert",
                "abnahme_datum": "2026-12-17",
            },
            antworten=abn_antworten,
            signaturen=[
                SignaturInput(rolle_id="auftragnehmer", name="Meister Schulz"),
                SignaturInput(rolle_id="auftraggeber", name="Bauherr Weber"),
            ],
        )
    )
    assert res_verweigert.sperrvermerk_aktiv is True
    assert res_verweigert.freigabe_status == "gesperrt"

    v3_antworten = _alle_punkte_ok(svc, "dguv_v3_pruefung")
    v3_antworten[1] = PunktAntwortInput(punkt_id="v3_02_schutzleiter", status="nicht_zutreffend")
    res_v3 = svc.pruefe_und_exportiere(
        PruefprotokollPruefRequest(
            vorlage_schluessel="dguv_v3_pruefung",
            metadaten={
                "betriebsmittel_bezeichnung": "Bohrhammer GBH 2-28",
                "inventar_nummer": "EL-2026-014",
                "schutzklasse": "SK_II",
                "messgeraet_typ": "Fluke 6500-2",
                "pruefer_elektrofachkraft": "EFK Bauer",
                "pruef_datum": "2026-12-17",
                "naechste_pruefung_datum": "2027-06-17",
            },
            antworten=v3_antworten,
            signaturen=[SignaturInput(rolle_id="elektrofachkraft", name="EFK Bauer")],
        )
    )
    assert res_v3.gueltig is True
    assert res_v3.freigabe_status == "freigegeben"


def test_router_vorlagen_pruefen_pdf_und_rbac():
    client = _client("projektleiter")

    res_list = client.get("/api/v1/pruefprotokolle/vorlagen")
    assert res_list.status_code == 200
    assert len(res_list.json()) == 4

    res_filter = client.get("/api/v1/pruefprotokolle/vorlagen", params={"kategorie": "brandschutz"})
    assert res_filter.status_code == 200
    assert [v["schluessel"] for v in res_filter.json()] == ["brandschutz_baustelle"]

    res_404 = client.get("/api/v1/pruefprotokolle/vorlagen/unbekannt")
    assert res_404.status_code == 404

    # Leerer Body muss 422 liefern (OpenAPI-Sweep-Vertrag)
    assert client.post("/api/v1/pruefprotokolle/pruefen", json={}).status_code == 422

    svc = PruefprotokollVorlagenService()
    payload = {
        "vorlage_schluessel": "geruest_trbs_2121",
        "auftrag_bezeichnung": "Neubau Kita Nord",
        "metadaten": {
            "pruef_modus": "taegliche_sichtpruefung",
            "standort_abschnitt": "Ostseite",
            "geruest_art_klasse": "Lastklasse 3 (2,00 kN/m²)",
            "pruefer_name": "Max Bau",
            "pruef_datum": "2026-12-17",
        },
        "antworten": [a.model_dump() for a in _alle_punkte_ok(svc, "geruest_trbs_2121")],
        "signaturen": [{"rolle_id": "pruefer", "name": "Max Bau"}],
        "include_export": True,
    }
    res_check = client.post("/api/v1/pruefprotokolle/pruefen", json=payload)
    assert res_check.status_code == 200
    body = res_check.json()
    assert body["freigabe_status"] == "freigegeben"
    assert body["exporte"]["pdf_struktur"]["dokument_titel"].startswith("Gerüstbau")

    res_pdf = client.post("/api/v1/pruefprotokolle/export/pdf", json=payload)
    assert res_pdf.status_code == 200
    assert res_pdf.headers["content-type"].startswith("application/pdf")
    assert res_pdf.content.startswith(b"%PDF-")

    # pruefer_readonly wird bei Schreibendpunkten geblockt (403)
    readonly_client = _client("pruefer_readonly")
    assert readonly_client.post("/api/v1/pruefprotokolle/pruefen", json=payload).status_code == 403
