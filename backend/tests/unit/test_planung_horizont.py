"""Visibility horizon and conflict de-duplication of the planner (MS 9)."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import uuid4

from app.services.planung_abfrage_service import PlanungAbfrageService
from app.services.planung_einstellung_service import sichtbar_bis_iso
from app.services.planung_konflikt import Konflikt
from app.services.planung_serie_service import PlanungSerieService

CET = timezone(timedelta(hours=1))


def test_sichtbar_bis_addiert_den_horizont():
    jetzt = datetime(2026, 12, 8, 9, 0, tzinfo=timezone.utc)
    assert sichtbar_bis_iso(28, jetzt) == "2027-01-05T09:00:00+00:00"


def test_doppelbuchung_zaehlt_einmal_fuer_beide_seiten():
    service = PlanungAbfrageService(None)  # the key logic needs no session
    links = SimpleNamespace(id=uuid4())
    rechts = SimpleNamespace(id=uuid4())
    ressource_id = uuid4()
    konflikt = Konflikt(
        "doppelt_gebucht", "blockiert", "Überschneidung",
        ressource_id=ressource_id, eintrag_id=rechts.id,
    )
    assert service._schluessel(links, konflikt) == service._schluessel(
        rechts,
        Konflikt(
            "doppelt_gebucht", "blockiert", "Überschneidung",
            ressource_id=ressource_id, eintrag_id=links.id,
        ),
    )


def test_warnungen_bleiben_je_termin_getrennt():
    service = PlanungAbfrageService(None)
    erster, zweiter = SimpleNamespace(id=uuid4()), SimpleNamespace(id=uuid4())
    konflikt = Konflikt("freier_tag", "warnung", "Feiertag", datum=None)
    assert service._schluessel(erster, konflikt) != service._schluessel(zweiter, konflikt)


def test_serie_startet_nie_in_der_vergangenheit():
    service = PlanungSerieService(None)
    serie = SimpleNamespace(
        start=datetime(2020, 1, 6, 7, 0, tzinfo=CET),
        generiert_bis=None,
    )
    assert service._start_ab(serie, None) == datetime.now(CET).date()


def test_serie_respektiert_ein_spaeteres_ab():
    service = PlanungSerieService(None)
    serie = SimpleNamespace(
        start=datetime(2020, 1, 6, 7, 0, tzinfo=CET),
        generiert_bis=None,
    )
    assert service._start_ab(serie, datetime(2027, 3, 1).date()).isoformat() == "2027-03-01"


def test_generiert_bis_waechst_nur_vorwaerts():
    service = PlanungSerieService(None)
    weit = datetime(2027, 6, 1, tzinfo=timezone.utc)
    serie = SimpleNamespace(generiert_bis=weit)
    assert service._generiert_bis(serie, datetime(2026, 1, 1).date()) == weit
