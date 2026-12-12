"""
TimeStamps Backend - Planung: domain errors (MS 9)

The planner services raise these; only the routers turn them into HTTP
answers (same split as the other routers: no HTTPException below them).
"""
from typing import Sequence


class Ungueltig(ValueError):
    """A reference or value the planner cannot accept (answered as 422)."""


class NichtGefunden(Exception):
    """An id from the path does not belong to the caller's tenant (404)."""


class RegelVerletzt(Exception):
    """A rule nobody may override, e.g. overlapping rates (answered as 409
    with the message as detail)."""


class KonfliktBlockiert(Exception):
    """The change hits a blocking conflict and was not saved (answered as 409)."""

    def __init__(self, meldung: str, konflikte: Sequence):
        super().__init__(meldung)
        self.meldung = meldung
        self.konflikte = list(konflikte)
