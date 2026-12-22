"""Pruef-Kontext fuer die Antragsgenehmigung (Resturlaub, Austritt, Team-Kollisionen)."""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any, List, Optional
import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import TokenPayload
from app.models.antrag import Antrag
from app.models.mitarbeiter import Mitarbeiter
from app.models.schemas import (
    AntragKollisionItem,
    AntragPruefKontextResponse,
    AntragTyp,
)
from app.repositories.arbeitszeitkalender_repo import ArbeitszeitkalenderRepo
from app.services import antrag_beschaeftigungsfenster, antrag_ueberlappung, urlaubskonto_service
from app.services.antrag_service import berechne_abwesenheit


_KONTEXT_LESE_ROLLEN = frozenset(
    {"admin", "disponent", "projektleiter", "kolonnenführer", "sachbearbeiter_lohn", "pruefer_readonly"}
)


async def assert_antrag_kontext_zugriff(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    current_user: TokenPayload,
    antrag: Antrag,
) -> None:
    """Enforce tenant-scoped role/crew access before returning leave approval context."""
    if antrag.user_id == current_user.user_id:
        return
    actor_role = current_user.mitarbeiter.rolle if current_user.mitarbeiter else None
    if actor_role not in _KONTEXT_LESE_ROLLEN:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Access denied")
    ma_kolonne_id = getattr(current_user.mitarbeiter, "kolonne_id", None) if current_user.mitarbeiter else None
    if actor_role == "kolonnenführer" and ma_kolonne_id is not None:
        target_kolonne = (
            await db.execute(
                select(Mitarbeiter.kolonne_id).where(
                    Mitarbeiter.tenant_id == tenant_id,
                    Mitarbeiter.id == antrag.user_id,
                )
            )
        ).scalar_one_or_none()
        if target_kolonne != ma_kolonne_id:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Access denied")


def _fmt_de(d: date) -> str:
    return d.strftime("%d.%m.%Y")


async def ermittle_antrag_pruef_kontext(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    antrag: Antrag,
    *,
    stichtag: Optional[date] = None,
    urlaubskonto_svc: Any = urlaubskonto_service,
    kalender_repo_cls: Any = ArbeitszeitkalenderRepo,
) -> AntragPruefKontextResponse:
    """Build complete approval context for a leave/absence request."""
    heute = stichtag or date.today()
    ma = (
        await db.execute(
            select(Mitarbeiter).where(
                Mitarbeiter.tenant_id == tenant_id,
                Mitarbeiter.id == antrag.user_id,
            )
        )
    ).scalar_one_or_none()

    ma_name = getattr(ma, "name", None) or "Mitarbeiter"
    is_active = bool(getattr(ma, "is_active", False)) if ma is not None else False
    eintrittsdatum: Optional[date] = getattr(ma, "eintrittsdatum", None) if ma is not None else None
    austrittsdatum: Optional[date] = getattr(ma, "austrittsdatum", None) if ma is not None else None

    ausgeschieden_am_stichtag = austrittsdatum is not None and austrittsdatum <= heute
    ausgeschieden = (not is_active) or ausgeschieden_am_stichtag
    antrag_nach_austritt = austrittsdatum is not None and antrag.bis_datum > austrittsdatum

    if ausgeschieden_am_stichtag:
        beschaeftigungsstatus = "ausgeschieden"
    elif not is_active:
        beschaeftigungsstatus = "inaktiv"
    elif austrittsdatum is not None:
        beschaeftigungsstatus = "austritt_geplant"
    else:
        beschaeftigungsstatus = "aktiv"

    berechnung = await berechne_abwesenheit(
        db,
        tenant_id,
        antrag.von_datum,
        antrag.bis_datum,
        mitarbeiter_id=antrag.user_id,
        urlaubskonto_svc=urlaubskonto_svc,
        kalender_repo_cls=kalender_repo_cls,
    )
    beantragte_arbeitstage = float(berechnung["arbeitstage_netto"])
    geschaetzte_stunden = float(berechnung["geschaetzte_stunden"])

    jahr = antrag.von_datum.year
    konto = await urlaubskonto_svc.konto_holen(db, tenant_id, antrag.user_id, jahr)
    urlaubskonto_vorhanden = (
        konto is not None
        and isinstance(getattr(konto, "jahr", None), int)
        and not isinstance(getattr(konto, "jahr", None), bool)
    )

    jahresanspruch_tage: Optional[float] = None
    verbraucht_tage: Optional[float] = None
    resturlaub_tage: Optional[float] = None
    resturlaub_nach_genehmigung: Optional[float] = None
    resturlaub_ueberschritten = False
    abzug_jahr = float(berechnung["tage_je_jahr"].get(jahr, Decimal("0")))

    if urlaubskonto_vorhanden:
        stand = await urlaubskonto_svc.konto_stand(db, tenant_id, konto, stichtag=heute)
        jahresanspruch_tage = float(stand["jahresanspruch_tage"])
        verbraucht_tage = float(stand["verbraucht_tage"])
        resturlaub_tage = float(stand["verbleibend_tage"])
        if antrag.typ == AntragTyp.URLAUB.value:
            resturlaub_nach_genehmigung = round(resturlaub_tage - abzug_jahr, 1)
            resturlaub_ueberschritten = resturlaub_nach_genehmigung < 0

    zeitraum_umgekehrt = False
    try:
        kollisionen_raw = await urlaubskonto_svc.kollisionen_pruefen(
            db, tenant_id, antrag.user_id, antrag.von_datum, antrag.bis_datum
        )
    except ValueError as exc:
        if str(exc) != urlaubskonto_service.ZEITRAUM_UMGEKEHRT:
            raise
        # Altdaten mit Bis vor Von: Hinweis statt Fehler 500, die Kollisionen bleiben leer.
        kollisionen_raw = []
        zeitraum_umgekehrt = True
    kollisionen = [
        AntragKollisionItem(
            user_id=uuid.UUID(str(k["user_id"])),
            name=k["name"],
            typ=k["typ"],
            von_datum=k["von_datum"],
            bis_datum=k["bis_datum"],
            ist_vertreter=bool(k.get("ist_vertreter")),
        )
        for k in kollisionen_raw
    ]

    warnungen: List[str] = []
    if ausgeschieden_am_stichtag and austrittsdatum is not None:
        warnungen.append(f"Mitarbeiter zum {_fmt_de(austrittsdatum)} ausgeschieden.")
    elif not is_active:
        warnungen.append("Mitarbeiterkonto ist deaktiviert (inaktiv).")
    elif austrittsdatum is not None:
        warnungen.append(f"Austritt geplant zum {_fmt_de(austrittsdatum)}.")

    if zeitraum_umgekehrt:
        warnungen.append(
            f"Antragszeitraum ist umgekehrt (Bis {_fmt_de(antrag.bis_datum)} liegt vor "
            f"Von {_fmt_de(antrag.von_datum)}), Kollisionen wurden nicht geprüft."
        )

    if antrag_nach_austritt and austrittsdatum is not None:
        warnungen.append(
            f"Antragszeitraum ({_fmt_de(antrag.von_datum)} – {_fmt_de(antrag.bis_datum)}) "
            f"reicht über das Austrittsdatum ({_fmt_de(austrittsdatum)}) hinaus."
        )

    if resturlaub_ueberschritten and resturlaub_tage is not None:
        warnungen.append(
            f"Resturlaub überschritten ({resturlaub_tage:.1f} Tage verfügbar, "
            f"{abzug_jahr:.1f} Tage beantragt)."
        )

    if any(k.ist_vertreter for k in kollisionen):
        warnungen.append("Eingetragener Vertreter ist im Zeitraum bereits abwesend.")
    elif kollisionen:
        warnungen.append(
            f"{len(kollisionen)} Team-Kollision(en) in der Kolonne im beantragten Zeitraum."
        )

    eigene = await antrag_ueberlappung.eigene_abwesenheiten_im_zeitraum(
        db, tenant_id, antrag.user_id, antrag.von_datum, antrag.bis_datum, ausgeschlossen_id=antrag.id
    )
    warnungen.extend(antrag_ueberlappung.ueberlappung_warnungen(antrag.typ, eigene))

    return AntragPruefKontextResponse(
        antrag_id=antrag.id,
        mitarbeiter_id=antrag.user_id,
        mitarbeiter_name=ma_name,
        mitarbeiter_aktiv=is_active,
        eintrittsdatum=eintrittsdatum,
        austrittsdatum=austrittsdatum,
        ausgeschieden=ausgeschieden,
        beschaeftigungsstatus=beschaeftigungsstatus,
        antrag_nach_austritt=antrag_nach_austritt,
        urlaubskonto_vorhanden=urlaubskonto_vorhanden,
        jahr=jahr,
        jahresanspruch_tage=jahresanspruch_tage,
        verbraucht_tage=verbraucht_tage,
        resturlaub_tage=resturlaub_tage,
        beantragte_arbeitstage=beantragte_arbeitstage,
        geschaetzte_stunden=geschaetzte_stunden,
        resturlaub_nach_genehmigung=resturlaub_nach_genehmigung,
        resturlaub_ueberschritten=resturlaub_ueberschritten,
        genehmigung_geblockt=antrag_ueberlappung.blockt_genehmigung(antrag.typ, eigene),
        # Same sentence the routes refuse with (409): the panel locks the button on it.
        beschaeftigungs_sperre_grund=antrag_beschaeftigungsfenster.beschaeftigungs_sperre(
            antrag.typ, ma, antrag.von_datum, antrag.bis_datum, heute=heute
        ),
        kollisionen=kollisionen,
        warnungen=warnungen,
    )
