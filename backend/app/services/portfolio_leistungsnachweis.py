"""Auswertungs-Portfolio 2: Auftrags-Leistungsnachweis (Kompakt & Detail, VMA/Uebernachtung) mit Export.

Vor dem Laden wird der Zustand der BMF-Pauschalen fuer den Zeitraum bestimmt
(`bmf_aktualitaet`); er steht im JSON und als Fusshinweis in jedem Export.
"""
from __future__ import annotations
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.auth import TokenPayload
from app.models.aussendienst import AussendienstBuchung
from app.models.regiebericht import Regiebericht
from app.models.zeitbuchung import Zeitbuchung
from app.services.analytics_auswertung import anzeige_name
from app.services.bmf_bewertung import export_fussnote
from app.services.bmf_registry import GEWAHRLEISTUNGSHINWEIS
from app.services.bmf_sync import aktualitaet_pruefen
from app.services.portfolio_common import default_zeitraum
from app.services.portfolio_leistungsnachweis_mitarbeiter import (
    export_leistungsnachweis_mitarbeiter,
    lade_leistungs_rohdaten,
    lade_leistungsnachweis_mitarbeiter,
)
from app.services.tabellen_export import csv_bytes, pdf_bytes, xlsx_bytes

async def lade_leistungsnachweis(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    current_user: TokenPayload,
    von_datum: Optional[date] = None,
    bis_datum: Optional[date] = None,
    bereich: str = "laufend",
    auftrag_id: Optional[UUID] = None,
    kolonne_id: Optional[UUID] = None,
    user_id: Optional[UUID] = None,
    modus: str = "detail",
    perspektive: str = "auftrag",
) -> Dict[str, Any]:
    if perspektive == "mitarbeiter":
        return await lade_leistungsnachweis_mitarbeiter(
            db,
            tenant_id=tenant_id,
            current_user=current_user,
            von_datum=von_datum,
            bis_datum=bis_datum,
            bereich=bereich,
            auftrag_id=auftrag_id,
            kolonne_id=kolonne_id,
            user_id=user_id,
            modus=modus,
        )

    von, bis = default_zeitraum(von_datum, bis_datum)
    roh = await lade_leistungs_rohdaten(
        db,
        tenant_id=tenant_id,
        current_user=current_user,
        von=von,
        bis=bis,
        bereich=bereich,
        auftrag_id=auftrag_id,
        kolonne_id=kolonne_id,
        user_id=user_id,
        filter_auftraege_by_kolonne=True,
    )
    svc = roh["svc"]
    emp_by_id = roh["emp_by_id"]
    show_finance = roh["show_finance"]
    auftraege = roh["auftraege"]
    kol_map = roh["kol_map"]
    leist_by_id = roh["leist_by_id"]
    zb_rows = roh["zb_rows"]
    ad_by_zb: Dict[UUID, AussendienstBuchung] = roh["ad_by_zb"]
    regie_rows: List[Regiebericht] = roh["regie_rows"]

    regie_by_auftrag: Dict[UUID, List[Regiebericht]] = {}
    for rg in regie_rows:
        regie_by_auftrag.setdefault(rg.auftrag_id, []).append(rg)

    zb_by_auftrag: Dict[UUID, List[Zeitbuchung]] = {}
    for b in zb_rows:
        zb_by_auftrag.setdefault(b.auftrag_id, []).append(b)

    now_utc = datetime.now(timezone.utc)
    order_items: List[Dict[str, Any]] = []
    sum_ist = 0.0
    sum_prod = 0.0
    sum_unprod = 0.0
    sum_budget = 0.0
    sum_vma = 0.0
    sum_uebernacht = 0.0
    sum_lohn = 0.0

    for a in auftraege:
        bookings = zb_by_auftrag.get(a.id, [])
        if bereich == "laufend" and not bookings and a.typ == "intern":
            continue
        ist_h = 0.0
        prod_h = 0.0
        unprod_h = 0.0
        vma_eur = 0.0
        uebernacht_eur = 0.0
        uebernachtungen = 0
        km_sum = 0.0
        lohn_eur = 0.0
        by_leistung: Dict[str, Dict[str, Any]] = {}
        by_emp: Dict[UUID, Dict[str, Any]] = {}

        for b in bookings:
            end_dt = b.end_zeit or now_utc
            dur_h = max(0.0, (end_dt - b.start_zeit).total_seconds() / 3600.0)
            ist_h += dur_h
            is_prod = bool(getattr(b, "ist_produktiv", True))
            if is_prod:
                prod_h += dur_h
            else:
                unprod_h += dur_h

            emp = emp_by_id.get(b.user_id)
            satz = float(emp.stundenlohn_eur or 0) if emp and emp.stundenlohn_eur is not None else 22.0
            if show_finance:
                lohn_eur += dur_h * satz

            ad = ad_by_zb.get(b.id)
            if ad:
                vma_eur += float(ad.vma_eur or 0)
                if ad.uebernachtung:
                    uebernachtungen += 1
                    uebernacht_eur += float(ad.uebernachtung_pauschale_eur or 0)
                km_sum += float(ad.kilometer or 0)

            l_obj = leist_by_id.get(b.auftrag_leistung_id) if b.auftrag_leistung_id else None
            l_name = (l_obj.kurztext or l_obj.name) if l_obj else "Allgemeine Baustellenzeit"
            l_entry = by_leistung.setdefault(
                l_name,
                {"bezeichnung": l_name, "ist_stunden": 0.0, "produktiv_stunden": 0.0, "buchungen": 0},
            )
            l_entry["ist_stunden"] = round(l_entry["ist_stunden"] + dur_h, 2)
            if is_prod:
                l_entry["produktiv_stunden"] = round(l_entry["produktiv_stunden"] + dur_h, 2)
            l_entry["buchungen"] += 1

            e_entry = by_emp.setdefault(
                b.user_id,
                {"name": anzeige_name(emp) if emp else str(b.user_id), "ist_stunden": 0.0, "buchungen": 0},
            )
            e_entry["ist_stunden"] = round(e_entry["ist_stunden"] + dur_h, 2)
            e_entry["buchungen"] += 1

        budget = float(a.budget_stunden or 0)
        rest = round(budget - ist_h, 2) if budget > 0 else None
        auslastung = round((ist_h / budget) * 100.0, 1) if budget > 0 else None
        if budget > 0 and ist_h > budget:
            ampel = "ueberschritten"
        elif budget > 0 and (ist_h / budget) >= 0.85:
            ampel = "achtung"
        else:
            ampel = "im_plan"

        regies = regie_by_auftrag.get(a.id, [])
        item: Dict[str, Any] = {
            "auftrag_id": str(a.id),
            "nummer": a.nummer,
            "name": a.name,
            "kunde": a.kunde,
            "status": a.status,
            "typ": a.typ,
            "kolonne_name": kol_map.get(a.kolonne_id) if a.kolonne_id else None,
            "budget_stunden": round(budget, 2) if budget > 0 else None,
            "ist_stunden": round(ist_h, 2),
            "produktiv_stunden": round(prod_h, 2),
            "unproduktiv_stunden": round(unprod_h, 2),
            "produktivitaet_prozent": round((prod_h / ist_h) * 100.0, 1) if ist_h > 0 else 100.0,
            "rest_stunden": rest,
            "auslastung_prozent": auslastung,
            "soll_ist_status": ampel,
            "buchungen_anzahl": len(bookings),
            "regieberichte_gesamt": len(regies),
            "regieberichte_signiert": sum(1 for r in regies if r.status == "signiert"),
            "vma_eur": round(vma_eur, 2),
            "uebernachtungen": uebernachtungen,
            "uebernachtung_eur": round(uebernacht_eur, 2),
            "kilometer": round(km_sum, 1),
        }
        if show_finance:
            item["lohnkosten_eur"] = round(lohn_eur, 2)
        if modus == "detail":
            item["leistungen"] = sorted(by_leistung.values(), key=lambda x: x["ist_stunden"], reverse=True)
            item["mitarbeiter"] = sorted(by_emp.values(), key=lambda x: x["ist_stunden"], reverse=True)
            item["bautagesberichte"] = [
                {"nummer": r.bericht_nummer, "titel": r.titel, "status": r.status}
                for r in regies[:5]
            ]

        order_items.append(item)
        sum_ist += ist_h
        sum_prod += prod_h
        sum_unprod += unprod_h
        sum_budget += budget
        sum_vma += vma_eur
        sum_uebernacht += uebernacht_eur
        sum_lohn += lohn_eur

    auswahl = [
        {"user_id": str(m.id), "name": anzeige_name(m), "personalnummer": m.personalnummer}
        for m in await svc.lade_mitarbeiter(tenant_id=tenant_id, current_user=current_user)
    ]

    # vor jeder Auswertung und vor jedem Export: schlimmster Zustand des Zeitraums
    bmf_aktualitaet = await aktualitaet_pruefen(db, tenant_id, von=von, bis=bis)

    return {
        "zeitraum": {"von": von.isoformat(), "bis": bis.isoformat()},
        "perspektive": "auftrag",
        "bereich": bereich,
        "modus": modus,
        "finanzen_sichtbar": show_finance,
        "bmf_aktualitaet": bmf_aktualitaet,
        "auswaehlbare_mitarbeiter": auswahl,
        "auftraege": order_items,
        "summe": {
            "auftraege": len(order_items),
            "budget_stunden": round(sum_budget, 2),
            "ist_stunden": round(sum_ist, 2),
            "produktiv_stunden": round(sum_prod, 2),
            "unproduktiv_stunden": round(sum_unprod, 2),
            "produktivitaet_prozent": round((sum_prod / sum_ist) * 100.0, 1) if sum_ist > 0 else 100.0,
            "vma_eur": round(sum_vma, 2),
            "uebernachtung_eur": round(sum_uebernacht, 2),
            "lohnkosten_eur": round(sum_lohn, 2) if show_finance else None,
        },
    }

def export_leistungsnachweis(daten: Dict[str, Any], fmt: str) -> bytes:
    if daten.get("perspektive") == "mitarbeiter":
        return export_leistungsnachweis_mitarbeiter(daten, fmt)
    headers = ["Nr.", "Auftrag", "Kunde", "Status", "Budget (h)", "Ist (h)", "Produktiv (h)", "Unprod (h)", "Auslastung %", "VMA EUR", "Hotel EUR", "Regieberichte"]
    rows = [
        [
            o["nummer"] or "-",
            o["name"],
            o["kunde"] or "-",
            o["status"],
            o["budget_stunden"] if o["budget_stunden"] is not None else "-",
            o["ist_stunden"],
            o["produktiv_stunden"],
            o["unproduktiv_stunden"],
            o["auslastung_prozent"] if o["auslastung_prozent"] is not None else "-",
            o["vma_eur"],
            o["uebernachtung_eur"],
            o["regieberichte_gesamt"],
        ]
        for o in daten["auftraege"]
    ]
    # steht immer in der Datei, auch im bestaetigten Fall - so ist die Zeile fuer Auswerter auffindbar
    fussnote = export_fussnote(daten["bmf_aktualitaet"]) if daten.get("bmf_aktualitaet") else GEWAHRLEISTUNGSHINWEIS
    if fmt == "csv":
        return csv_bytes(headers, rows, fussnote)
    if fmt == "xlsx":
        return xlsx_bytes("Leistungsnachweis", headers, rows, fussnote)
    return pdf_bytes(
        "TimeStamps Auftrags-Leistungsnachweis",
        f"Zeitraum: {daten['zeitraum']['von']} bis {daten['zeitraum']['bis']} | Bereich: {daten['bereich']}",
        headers,
        [58, 130, 92, 54, 54, 48, 56, 52, 60, 52, 52, 56],
        rows,
        fussnote,
    )
