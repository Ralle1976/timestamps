"""
TimeStamps Backend - Planung: gemeinsame Router-Helfer (MS 9)

Domain errors become HTTP answers only here, the request window becomes a
bounded calendar-day range, and audit context comes from one place.
"""
from datetime import date, datetime, timedelta

from fastapi import HTTPException, Request, status

from app.services.planung_fehler import (
    KonfliktBlockiert,
    NichtGefunden,
    RegelVerletzt,
    Ungueltig,
)
from app.services.planung_konflikt import lokales_datum
from app.services.planung_mapping import konflikt_out
from app.services.planung_serie import SerienRegelUngueltig

# a planning window is bounded: more only hides errors behind slow answers
MAX_FENSTER_TAGE = 93

# domain errors the routers translate; everything else is a real server error
PLANUNG_FEHLER = (Ungueltig, NichtGefunden, RegelVerletzt, KonfliktBlockiert, SerienRegelUngueltig)


def als_http_fehler(fehler: Exception) -> HTTPException:
    if isinstance(fehler, KonfliktBlockiert):
        return HTTPException(
            status.HTTP_409_CONFLICT,
            detail={
                "message": fehler.meldung,
                "konflikte": [konflikt_out(k) for k in fehler.konflikte],
            },
        )
    if isinstance(fehler, NichtGefunden):
        return HTTPException(status.HTTP_404_NOT_FOUND, detail=str(fehler))
    if isinstance(fehler, SerienRegelUngueltig):
        return HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(fehler))
    if isinstance(fehler, Ungueltig):
        return HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(fehler))
    if isinstance(fehler, RegelVerletzt):
        return HTTPException(status.HTTP_409_CONFLICT, detail=str(fehler))
    raise fehler


def fenster(
    von: datetime,
    bis: datetime,
    *,
    begrenzt: bool = True,
) -> tuple[date, date]:
    """Inclusive local calendar days of the request window.

    Timestamps arrive as ISO 8601 (frontend sends toISOString()); they are
    read in local time, so the last calendar day is not cut off.
    """
    von_tag = lokales_datum(von)
    bis_tag = lokales_datum(bis)
    return _fenster_pruefen(von_tag, bis_tag, begrenzt=begrenzt)


def standard_fenster(
    von: datetime | None, bis: datetime | None, *, tage: int = 30
) -> tuple[date, date]:
    """Optional window for lists; a missing edge is `tage` away from the other."""
    heute = date.today()
    von_tag = lokales_datum(von) if von is not None else None
    bis_tag = lokales_datum(bis) if bis is not None else None
    if von_tag is None and bis_tag is None:
        von_tag, bis_tag = heute, heute + timedelta(days=tage)
    elif von_tag is None:
        von_tag = bis_tag - timedelta(days=tage)
    elif bis_tag is None:
        bis_tag = von_tag + timedelta(days=tage)
    return _fenster_pruefen(von_tag, bis_tag)


def _fenster_pruefen(von_tag: date, bis_tag: date, *, begrenzt: bool = True) -> tuple[date, date]:
    if bis_tag < von_tag:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, detail="bis liegt vor von"
        )
    if begrenzt and (bis_tag - von_tag).days + 1 > MAX_FENSTER_TAGE:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Zeitfenster ist auf {MAX_FENSTER_TAGE} Tage begrenzt",
        )
    return von_tag, bis_tag


def audit_kontext(request: Request) -> dict:
    return {
        "ip_adresse": request.client.host if request.client else None,
        "user_agent": request.headers.get("User-Agent"),
    }
