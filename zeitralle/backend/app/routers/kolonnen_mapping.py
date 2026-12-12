"""
TimeStamps Backend - Kolonnen Response-Mapping

ORM -> API-Schema-Mapping für Kolonnen und Mitgliedschaften. Eigenes
Modul, um den Router unter der File-Size-Governance (<500 Zeilen) zu
halten. Löest explizit das Umlaut-Mapping: API-Feld `kolonnenführer_id`
(Schema) vs. ORM-Spalte `kolonnenfuehrer_id` — kein stiller Feldverlust.
"""
from typing import List, Optional

from app.models.kolonne import Kolonne
from app.models.kolonne_mitglied import KolonneMitglied
from app.models.schemas import KolonneMitgliedResponse, KolonneResponse


def mitglied_response(mitglied: KolonneMitglied, name: str) -> KolonneMitgliedResponse:
    """Map ORM KolonneMitglied (+ Mitarbeiter-Name aus dem Join) to schema."""
    return KolonneMitgliedResponse(
        id=mitglied.id,
        kolonne_id=mitglied.kolonne_id,
        user_id=mitglied.user_id,
        name=name,
        rolle=mitglied.rolle,
        ist_haupt=mitglied.ist_haupt,
        gueltig_von=mitglied.gueltig_von,
        gueltig_bis=mitglied.gueltig_bis,
        created_at=mitglied.created_at,
    )


def kolonne_response(
    kolonne: Kolonne, mitglieder: Optional[List[KolonneMitgliedResponse]] = None
) -> KolonneResponse:
    """Map ORM Kolonne to schema — kolonnenführer_id <- kolonnenfuehrer_id."""
    return KolonneResponse(
        id=kolonne.id,
        name=kolonne.name,
        beschreibung=kolonne.beschreibung,
        kolonnenführer_id=kolonne.kolonnenfuehrer_id,
        is_active=kolonne.is_active,
        created_at=kolonne.created_at,
        mitglieder=mitglieder,
    )
