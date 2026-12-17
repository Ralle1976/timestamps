"""Auswertungs-Portfolio 1: Arbeitsnachweis (freier Zeitraum, 1 oder alle Mitarbeiter) mit Export."""
from __future__ import annotations
from datetime import date
from decimal import Decimal
from typing import Any, Dict, Optional
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.auth import TokenPayload
from app.services.analytics_auswertung import (
    anzeige_name,
    summen,
    werte_mitarbeiter_aus,
)
from app.services.analytics_service import AnalyticsService
from app.services.efzg_ueberwachung import lade_efzg_ueberwachung
from app.services.portfolio_common import default_zeitraum
from app.services.schutz_status_service import SchutzStatusService
from app.services.soll_arbeitszeit_service import SollArbeitszeitService
from app.services.tabellen_export import csv_bytes, pdf_bytes, xlsx_bytes

async def lade_arbeitsnachweis(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    current_user: TokenPayload,
    von_datum: Optional[date] = None,
    bis_datum: Optional[date] = None,
    user_id: Optional[UUID] = None,
    kolonne_id: Optional[UUID] = None,
) -> Dict[str, Any]:
    von, bis = default_zeitraum(von_datum, bis_datum)
    svc = AnalyticsService(db)
    mitarbeiter = await svc.lade_mitarbeiter(
        tenant_id=tenant_id, current_user=current_user, user_id=user_id, kolonne_id=kolonne_id
    )
    user_ids = [m.id for m in mitarbeiter]
    zeilen = await svc.lade_zeilen(tenant_id=tenant_id, user_ids=user_ids, von=von, bis=bis)
    nach_user: Dict[UUID, list] = {m.id: [] for m in mitarbeiter}
    for z in zeilen:
        nach_user.setdefault(z.user_id, []).append(z)

    feiertage = await SollArbeitszeitService(db).lade_feiertage(tenant_id=tenant_id)
    vortraege = await svc.lade_vortraege(tenant_id=tenant_id, user_ids=user_ids, von=von)
    schutz_status = await SchutzStatusService(db).lade(
        tenant_id=tenant_id,
        user_ids=user_ids,
        von=von,
        bis=bis,
        mit_muschg=svc._rolle(current_user) == "admin",
    )

    auswertungen = [
        werte_mitarbeiter_aus(
            zeilen=nach_user.get(m.id, []),
            mitarbeiter=m,
            feiertage=feiertage,
            vortrag_stunden=vortraege.get(m.id, Decimal("0.00")),
            schutz=schutz_status.get(m.id),
        )
        for m in mitarbeiter
    ]
    kennzahlen = [a.kennzahlen for a in auswertungen]
    gesamt = summen(kennzahlen)
    rolle = svc._rolle(current_user)
    auswahl = [
        {"user_id": str(m.id), "name": anzeige_name(m), "personalnummer": m.personalnummer}
        for m in await svc.lade_mitarbeiter(tenant_id=tenant_id, current_user=current_user)
    ]

    pausen_map: Dict[UUID, int] = {}
    for uid, rows in nach_user.items():
        pausen_map[uid] = sum(int((getattr(r, "pausen_sek", 0) or 0) // 60) for r in rows)

    efzg = await lade_efzg_ueberwachung(
        db, tenant_id=tenant_id, mitarbeiter=mitarbeiter, stichtag=bis
    )
    efzg_hinweise = [
        {
            "user_id": item["user_id"],
            "name": item["name"],
            "krank_kalendertage": item["massgebliche_tage"],
            "ueber_42_tage": bool(item["lfz_ueberschritten"]),
            "hinweis": item["hinweis"],
        }
        for item in efzg.get("mitarbeiter", [])
        if item.get("lfz_ueberschritten")
    ]

    return {
        "zeitraum": {"von": von.isoformat(), "bis": bis.isoformat()},
        "rolle_hinweis": rolle,
        "auswaehlbare_mitarbeiter": auswahl,
        "mitarbeiter": [
            {
                "user_id": str(k.user_id),
                "name": k.name,
                "personalnummer": k.personalnummer,
                "kolonne_id": str(k.kolonne_id) if k.kolonne_id else None,
                "tage": k.tage,
                "soll_stunden": k.soll_stunden,
                "ist_stunden": k.ist_stunden,
                "saldo_stunden": k.saldo_stunden,
                "pause_minuten": pausen_map.get(k.user_id, 0),
                "urlaub_stunden": k.urlaub_stunden,
                "krank_stunden": k.krank_stunden,
                "nacht_stunden": k.nacht_stunden,
                "sonntag_stunden": k.sonntag_stunden,
                "feiertag_stunden": k.feiertag_stunden,
                "pausen_verstoesse": k.pausen_verstoesse,
                "tages_verstoesse": k.tages_verstoesse,
                "ruhezeit_verstoesse": k.ruhezeit_verstoesse,
                "compliance_status": k.compliance_status,
            }
            for k in kennzahlen
        ],
        "summe": {
            "mitarbeiter": gesamt.mitarbeiter,
            "soll_stunden": gesamt.soll_stunden,
            "ist_stunden": gesamt.ist_stunden,
            "saldo_stunden": gesamt.saldo_stunden,
            "urlaub_stunden": gesamt.urlaub_stunden,
            "krank_stunden": gesamt.krank_stunden,
            "nacht_stunden": gesamt.nacht_stunden,
            "sonntag_stunden": gesamt.sonntag_stunden,
            "feiertag_stunden": gesamt.feiertag_stunden,
            "arbzg_verstoesse": gesamt.pausen_verstoesse + gesamt.tages_verstoesse + gesamt.ruhezeit_verstoesse,
            "compliance_status": gesamt.compliance_status,
        },
        "efzg_hinweise": efzg_hinweise,
    }

def export_arbeitsnachweis(daten: Dict[str, Any], fmt: str) -> bytes:
    headers = ["Mitarbeiter", "Pers.-Nr.", "Tage", "Soll (h)", "Ist (h)", "Saldo (h)", "Pause (Min)", "Urlaub (h)", "Krank (h)", "Zuschlaege (h)", "ArbZG"]
    rows = [
        [
            r["name"],
            r["personalnummer"] or "-",
            r["tage"],
            r["soll_stunden"],
            r["ist_stunden"],
            r["saldo_stunden"],
            r["pause_minuten"],
            r["urlaub_stunden"],
            r["krank_stunden"],
            round(r["nacht_stunden"] + r["sonntag_stunden"] + r["feiertag_stunden"], 2),
            r["compliance_status"],
        ]
        for r in daten["mitarbeiter"]
    ]
    if fmt == "csv":
        return csv_bytes(headers, rows)
    if fmt == "xlsx":
        return xlsx_bytes("Arbeitsnachweis", headers, rows)
    return pdf_bytes(
        "TimeStamps Arbeitsnachweis",
        f"Zeitraum: {daten['zeitraum']['von']} bis {daten['zeitraum']['bis']}",
        headers,
        [150, 62, 42, 58, 58, 60, 66, 62, 62, 76, 66],
        rows,
    )
