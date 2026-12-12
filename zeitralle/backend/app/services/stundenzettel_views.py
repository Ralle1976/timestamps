"""
TimeStamps Backend - Projekt-Stundenzettel Abbildung (MS 13)

Turns the row of a sheet into the API models: the head of the list view and
the detail with its matrix sums. Employee names are resolved in one batch
per response, never per row.
"""
from decimal import Decimal
from typing import Mapping, Sequence
from uuid import UUID

from app.models.stundenzettel import Stundenzettel
from app.schemas.stundenzettel import (
    StundenzettelAuftragSumme,
    StundenzettelDetail,
    StundenzettelKopf,
    StundenzettelPosition,
)
from app.services.stundenzettel_regeln import (
    auftrag_summen,
    stunden_text,
    tages_summen,
)
from app.utils.schichtpaarung import aware


def _zeit(wert):
    return aware(wert) if wert else None


def kopf(bogen: Stundenzettel, *, user_name: str, namen: Mapping[UUID, str]) -> StundenzettelKopf:
    """Head of a sheet. The stored gesamt_stunden is the sum at submission and
    stays the GoBD snapshot - for a draft the caller keeps it current."""
    return StundenzettelKopf(
        id=bogen.id,
        user_id=bogen.user_id,
        user_name=user_name,
        kw_start=bogen.kw_start,
        status=bogen.status,
        gesamt_stunden=stunden_text(bogen.gesamt_stunden or Decimal("0")),
        notiz=bogen.notiz,
        abgegeben_am=_zeit(bogen.abgegeben_am),
        abgegeben_von_name=namen.get(bogen.abgegeben_von) if bogen.abgegeben_von else None,
        freigegeben_am=_zeit(bogen.freigegeben_am),
        freigegeben_von_name=namen.get(bogen.freigegeben_von) if bogen.freigegeben_von else None,
        freigegeben_notiz=bogen.freigegeben_notiz,
        zurueckgegeben_am=_zeit(bogen.zurueckgegeben_am),
        zurueckgegeben_von_name=(
            namen.get(bogen.zurueckgegeben_von) if bogen.zurueckgegeben_von else None
        ),
        zurueckgabe_grund=bogen.zurueckgabe_grund,
        storniert_am=_zeit(bogen.storniert_am),
        storniert_von_name=namen.get(bogen.storniert_von) if bogen.storniert_von else None,
        storno_grund=bogen.storno_grund,
        erstellt_am=_zeit(bogen.created_at),
        aktualisiert_am=_zeit(bogen.updated_at),
    )


def detail(
    bogen: Stundenzettel,
    positionen: Sequence,
    *,
    user_name: str,
    namen: Mapping[UUID, str],
    auftraege: Mapping[UUID, object],
) -> StundenzettelDetail:
    """Sheet with its matrix: positions (with order labels), day and order sums."""
    basis = kopf(bogen, user_name=user_name, namen=namen)
    zeilen = []
    for position in positionen:
        auftrag = auftraege.get(position.auftrag_id)
        zeilen.append(
            StundenzettelPosition(
                id=position.id,
                auftrag_id=position.auftrag_id,
                auftrag_nummer=getattr(auftrag, "nummer", None),
                # An order of the tenant that is gone cannot happen (RESTRICT);
                # an unknown id still yields a readable row instead of a 500.
                auftrag_name=getattr(auftrag, "name", None) or "Unbekannter Auftrag",
                wochentag=position.wochentag,
                stunden=stunden_text(position.stunden),
                notiz=position.notiz,
            )
        )
    summen = auftrag_summen(positionen)
    return StundenzettelDetail(
        **basis.model_dump(),
        positionen=zeilen,
        tages_summen=[stunden_text(wert) for wert in tages_summen(positionen)],
        auftrag_summen=[
            StundenzettelAuftragSumme(auftrag_id=auftrag_id, stunden=stunden_text(wert))
            for auftrag_id, wert in sorted(summen.items(), key=lambda paar: str(paar[0]))
        ],
    )
