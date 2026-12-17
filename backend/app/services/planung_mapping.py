"""
TimeStamps Backend - Planung: model -> API shape (MS 9)

One place decides what the planner answers, so the board, the conflict
guard and the employee view show the same resource and the same entry.
The routers validate the dicts into their response schemas.
"""
from dataclasses import asdict
from typing import Dict, Optional

from app.models.maschinen_zeit import MaschinenZeiteintrag
from app.models.planung_eintrag import PlanEintrag
from app.models.planung_serie import PlanSerie
from app.models.plan_qualifikation import PlanQualifikation as Qualifikation
from app.models.ressource import Ressource
from app.models.ressource_details import (
    RessourceQualifikation,
    RessourceSperrzeit,
    RessourceStundensatz,
)
from app.services.planung_konflikt import Konflikt
from app.services.planung_serie import regel_text
from app.schemas.planung_serie import REGEL_ZU_STRATEGIE


def qualifikation_kurz(qualifikation: Optional[Qualifikation]) -> Optional[Dict]:
    if qualifikation is None:
        return None
    return {
        "id": qualifikation.id,
        "code": qualifikation.code,
        "bezeichnung": qualifikation.bezeichnung,
    }


def nachweis_out(nachweis: RessourceQualifikation) -> Dict:
    return {
        "qualifikation_id": nachweis.qualifikation_id,
        "code": nachweis.qualifikation.code,
        "bezeichnung": nachweis.qualifikation.bezeichnung,
        "ausgestellt_am": nachweis.ausgestellt_am,
        "gueltig_bis": nachweis.gueltig_bis,
    }


def ressource_out(ressource: Ressource) -> Dict:
    return {
        "id": ressource.id,
        "typ": ressource.typ,
        "name": ressource.anzeigename,
        "mitarbeiter_id": ressource.mitarbeiter_id,
        "kennzeichen": ressource.kennzeichen,
        "kategorie": ressource.kategorie,
        "kolonne_id": ressource.plan_kolonne_id,
        "benoetigte_qualifikation": qualifikation_kurz(ressource.benoetigte_qualifikation),
        "arbeitstage": ressource.arbeitstage_liste,
        "tages_soll_stunden": ressource.tages_soll_stunden,
        "ist_aktiv": ressource.ist_aktiv,
        "qualifikationen": [
            nachweis_out(n)
            for n in ressource.qualifikationen
            if getattr(n, "is_active", True)
        ],
    }


def stundensatz_out(satz: RessourceStundensatz) -> Dict:
    return {
        "id": satz.id,
        "satz_eur": satz.satz_eur,
        "gueltig_von": satz.gueltig_von,
        "gueltig_bis": satz.gueltig_bis,
    }


def sperrzeit_out(sperrzeit: RessourceSperrzeit) -> Dict:
    return {
        "id": sperrzeit.id,
        "typ": sperrzeit.typ,
        "von": sperrzeit.von,
        "bis": sperrzeit.bis,
        "bezeichnung": sperrzeit.bezeichnung,
    }


def konflikt_out(konflikt: Konflikt) -> Dict:
    return asdict(konflikt)


def termin_out(eintrag: PlanEintrag) -> Dict:
    auftrag = eintrag.auftrag
    kolonne = eintrag.kolonne
    return {
        "id": eintrag.id,
        "titel": eintrag.titel,
        "start": eintrag.start,
        "ende": eintrag.ende,
        "status": eintrag.status,
        "auftrag_id": eintrag.auftrag_id,
        "auftrag_name": auftrag.name if auftrag else None,
        "auftrag_adresse": auftrag.adresse if auftrag else None,
        "kolonne_id": eintrag.kolonne_id,
        "kolonne_name": kolonne.name if kolonne else None,
        "serie_id": eintrag.serie_id,
        "serie_start": eintrag.serie_start,
        "ausnahme_grund": eintrag.ausnahme_grund,
        "notiz": eintrag.notiz,
        "include_saturdays": eintrag.include_saturdays,
        "include_sundays": eintrag.include_sundays,
        "include_holidays": eintrag.include_holidays,
        "ressourcen": [ressource_out(r) for r in eintrag.ressourcen],
    }


def serie_out(serie: PlanSerie) -> Dict:
    return {
        "id": serie.id,
        "titel": serie.titel,
        "rrule": serie.rrule,
        "start": serie.start,
        "dauer_minuten": serie.dauer_minuten,
        "feiertags_regel": serie.feiertags_regel,
        "feiertags_strategie": REGEL_ZU_STRATEGIE.get(serie.feiertags_regel, "skip"),
        "include_saturdays": serie.include_saturdays,
        "include_sundays": serie.include_sundays,
        "include_holidays": serie.include_holidays,
        "auftrag_id": serie.auftrag_id,
        "kolonne_id": serie.kolonne_id,
        "beschreibung": serie.beschreibung,
        "ressourcen_ids": list(serie.ressourcen_ids or []),
        "ist_aktiv": serie.ist_aktiv,
        "regel_text": regel_text(serie.rrule),
        "generiert_bis": serie.generiert_bis,
    }


def maschinenzeit_out(eintrag: MaschinenZeiteintrag) -> Dict:
    return {
        "id": eintrag.id,
        "ressource_id": eintrag.ressource_id,
        "auftrag_id": eintrag.auftrag_id,
        "plan_eintrag_id": eintrag.plan_eintrag_id,
        "mitarbeiter_id": eintrag.mitarbeiter_id,
        "start": eintrag.start,
        "ende": eintrag.ende,
        "pause_minuten": eintrag.pause_minuten,
        "notiz": eintrag.notiz,
        "dauer_stunden": eintrag.dauer_stunden,
        "storniert": eintrag.storniert,
        "storno_grund": eintrag.storno_grund,
        "storno_am": eintrag.storno_am,
    }
