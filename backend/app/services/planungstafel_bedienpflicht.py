"""
TimeStamps Backend - Planungstafel: Bedienpflicht (Planer 2.0, Slice 2)

Die MS-9-Regel (planung_konflikt.bediener_pruefen) prueft einen Termin
gegen seine Ressourcen-Liste. Die Tafel kennt keine Liste, sondern
einzelne Einsaetze — "derselbe Termin" heisst hier derselbe Auftrag am
selben Tag: Eine Maschinen-Ressource mit Bedienpflicht braucht an
(Auftrag, Tag) mindestens einen Mitarbeiter-Einsatz mit gueltigem
Nachweis. Reine Funktionen ohne DB; entschieden wird weiter in
planung_konflikt.
"""
from collections.abc import Sequence
from datetime import date
from uuid import UUID

from app.models.ressource import Ressource
from app.services.planung_konflikt import (
    Konflikt,
    Nachweis,
    RessourcePruefung,
    bediener_pruefen,
)

Schluessel = tuple[UUID, date]


def pruefung(ressource) -> RessourcePruefung:
    """RessourcePruefung (MS 9) einer Tafel-Ressource — nur die Felder der
    Bedienpflicht. Nachweise zaehlen unabhaengig von is_active wie im Terminplan."""
    pflicht = ressource.benoetigte_qualifikation
    return RessourcePruefung(
        ressource_id=ressource.id,
        name=ressource.anzeigename,
        typ=ressource.typ,
        benoetigte_qualifikation=(
            (pflicht.id, pflicht.code) if pflicht is not None else None
        ),
        qualifikationen=tuple(
            Nachweis(n.qualifikation_id, n.qualifikation.code, n.gueltig_bis)
            for n in ressource.qualifikationen
            if n.qualifikation is not None
        ),
    )


def index_je_auftrag_tag(einsaetze) -> dict[Schluessel, list]:
    """Einsaetze mit Auftrag je (Auftrag, Tag) — alle Typen, denn Bediener
    und Maschine sind getrennte Einsaetze."""
    index: dict[Schluessel, list] = {}
    for einsatz in einsaetze:
        if einsatz.auftrag_id is not None:
            index.setdefault((einsatz.auftrag_id, einsatz.datum), []).append(einsatz)
    return index


def pflichten_index(ressourcen) -> dict[UUID, Ressource]:
    """Maschinen-Ressourcen mit Bedienpflicht, nach ID."""
    return {
        r.id: r for r in ressourcen
        if r.typ == "maschine" and r.benoetigte_qualifikation is not None
    }


def bediener_konflikte(
    pflichten: Sequence, operatoren: Sequence, stichtag: date,
) -> list[Konflikt]:
    """Bedienpflicht-Konflikte (MS 9) der Maschinen gegen die Bediener am Stichtag."""
    return bediener_pruefen(
        [*(pruefung(r) for r in pflichten), *(pruefung(r) for r in operatoren)],
        stichtag,
    )
