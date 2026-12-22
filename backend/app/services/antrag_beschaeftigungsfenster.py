"""Requests need an employment: no leave outside the employment window (GitHub #116).

Creation, approval and the counter-proposal routes share one rule; the approval
context reports the same sentence beforehand, so the panel locks the button
instead of offering a "nevertheless". An employment that ended blocks every
period, inside the window too: what is left is rejecting the request, the
account itself is corrected through its movements. Sick notes are displays
(§ 5 EFZG) and are never blocked, as in antrag_ueberlappung.
"""
from datetime import date
from typing import Optional
import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.mitarbeiter import Mitarbeiter
from app.services import antrag_ueberlappung


def _fmt_de(d: date) -> str:
    return d.strftime("%d.%m.%Y")


def beschaeftigungs_sperre(
    typ: str,
    ma: Optional[Mitarbeiter],
    von_datum: date,
    bis_datum: date,
    *,
    heute: Optional[date] = None,
) -> Optional[str]:
    """Why `typ` cannot be filed or approved for this employee and period; None when it can."""
    if typ in antrag_ueberlappung.ANZEIGE_TYPEN:
        return None
    heute = heute or date.today()
    is_active = bool(getattr(ma, "is_active", False))
    eintrittsdatum = getattr(ma, "eintrittsdatum", None)
    austrittsdatum = getattr(ma, "austrittsdatum", None)
    zeitraum = f"Antragszeitraum ({_fmt_de(von_datum)} – {_fmt_de(bis_datum)})"
    if austrittsdatum is not None and austrittsdatum <= heute:
        return f"Mitarbeiter zum {_fmt_de(austrittsdatum)} ausgeschieden."
    if not is_active:
        return "Mitarbeiterkonto ist deaktiviert (inaktiv)."
    if austrittsdatum is not None and bis_datum > austrittsdatum:
        return f"{zeitraum} reicht über das Austrittsdatum ({_fmt_de(austrittsdatum)}) hinaus."
    if eintrittsdatum is not None and von_datum < eintrittsdatum:
        return f"{zeitraum} liegt vor dem Eintrittsdatum ({_fmt_de(eintrittsdatum)})."
    return None


async def assert_antrag_im_beschaeftigungsfenster(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    user_id: uuid.UUID,
    typ: str,
    von_datum: date,
    bis_datum: date,
) -> None:
    """Refuse a request outside the employee's employment with 409."""
    if typ in antrag_ueberlappung.ANZEIGE_TYPEN:
        return
    ma = (
        await db.execute(
            select(Mitarbeiter).where(
                Mitarbeiter.tenant_id == tenant_id,
                Mitarbeiter.id == user_id,
            )
        )
    ).scalar_one_or_none()
    grund = beschaeftigungs_sperre(typ, ma, von_datum, bis_datum)
    if grund is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=grund)
