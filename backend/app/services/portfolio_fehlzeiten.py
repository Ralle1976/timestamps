"""Auswertungs-Portfolio 3: Fehlzeitenstatistik (Krank LFZ/ohne LFZ, Urlaub, UA, Zeitreihe) mit Export."""
from __future__ import annotations
from datetime import date, timedelta
from typing import Any, Dict, List, Optional
from uuid import UUID
from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.auth import TokenPayload
from app.models.antrag import Antrag
from app.services.abwesenheits_klassifikation import klassifiziere_fehlzeit
from app.services.analytics_auswertung import (
    anzeige_name,
)
from app.services.analytics_service import AnalyticsService
from app.services.efzg_ueberwachung import lade_efzg_ueberwachung
from app.services.portfolio_common import default_zeitraum
from app.services.tabellen_export import csv_bytes, pdf_bytes, xlsx_bytes

async def lade_fehlzeitenstatistik(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    current_user: TokenPayload,
    von_datum: Optional[date] = None,
    bis_datum: Optional[date] = None,
    user_id: Optional[UUID] = None,
    kolonne_id: Optional[UUID] = None,
    kategorie: str = "alle",
) -> Dict[str, Any]:
    von, bis = default_zeitraum(von_datum, bis_datum)
    svc = AnalyticsService(db)
    mitarbeiter = await svc.lade_mitarbeiter(
        tenant_id=tenant_id, current_user=current_user, user_id=user_id, kolonne_id=kolonne_id
    )
    user_ids = [m.id for m in mitarbeiter]

    antraege = list(
        (
            await db.execute(
                select(Antrag).where(
                    Antrag.tenant_id == tenant_id,
                    Antrag.user_id.in_(user_ids or [UUID(int=0)]),
                    Antrag.von_datum <= bis,
                    Antrag.bis_datum >= von,
                    or_(
                        Antrag.status == "genehmigt",
                        and_(
                            Antrag.typ.in_(("krank", "krank_ohne_lfz", "kind_krank")),
                            Antrag.status.in_(("genehmigt", "angezeigt")),
                        ),
                    ),
                )
            )
        )
        .scalars()
        .all()
    ) if user_ids else []

    at_rows = await svc.lade_zeilen(tenant_id=tenant_id, user_ids=user_ids, von=von, bis=bis)
    soll_by_emp: Dict[UUID, float] = {uid: 0.0 for uid in user_ids}
    for row in at_rows:
        soll_by_emp[row.user_id] = soll_by_emp.get(row.user_id, 0.0) + float(row.soll_stunden or 0)

    # Falls fuer einzelne Mitarbeiter keine Arbeitstag-Aggregate existieren, Werktags-Soll abschaetzen
    werktags_basis = sum(
        1 for i in range((bis - von).days + 1) if (von + timedelta(days=i)).weekday() < 5
    ) * 8.0

    per_emp: Dict[UUID, Dict[str, Any]] = {}
    for m in mitarbeiter:
        per_emp[m.id] = {
            "user_id": str(m.id),
            "name": anzeige_name(m),
            "personalnummer": m.personalnummer,
            "soll_stunden": round(soll_by_emp.get(m.id) or werktags_basis, 2),
            "urlaub_tage": 0,
            "urlaub_stunden": 0.0,
            "krank_lfz_tage": 0,
            "krank_lfz_stunden": 0.0,
            "krank_ohne_lfz_tage": 0,
            "krank_ohne_lfz_stunden": 0.0,
            "fza_tage": 0,
            "fza_stunden": 0.0,
            "sonstige_tage": 0,
            "sonstige_stunden": 0.0,
            "krank_episoden": 0,
            "gesamt_tage": 0,
            "gesamt_stunden": 0.0,
        }

    monats_serie: Dict[str, Dict[str, Any]] = {}

    for a in antraege:
        info = klassifiziere_fehlzeit(a.typ)
        if kategorie == "urlaub" and info.gruppe != "urlaub":
            continue
        if kategorie == "krank" and info.gruppe not in ("krank_lfz", "krank_ohne_lfz"):
            continue
        if kategorie == "ausgleich" and info.gruppe != "ueberstundenabbau":
            continue
        if kategorie == "sonstige" and info.gruppe != "sonstige_fehlzeit":
            continue

        start_c = max(a.von_datum, von)
        end_c = min(a.bis_datum, bis)
        tage = sum(
            1 for d_off in range((end_c - start_c).days + 1)
            if (start_c + timedelta(days=d_off)).weekday() < 5
        )
        if tage <= 0:
            continue
        std = round(tage * 8.0, 2)
        rec = per_emp.get(a.user_id)
        if rec is None:
            continue

        monat_key = start_c.strftime("%Y-%m")
        ms = monats_serie.setdefault(
            monat_key,
            {"label": start_c.strftime("%m/%Y"), "urlaub_tage": 0, "krank_tage": 0, "fza_tage": 0, "sonstige_tage": 0},
        )
        if info.gruppe == "urlaub":
            rec["urlaub_tage"] += tage
            rec["urlaub_stunden"] = round(rec["urlaub_stunden"] + std, 2)
            ms["urlaub_tage"] += tage
        elif info.gruppe == "krank_lfz":
            rec["krank_lfz_tage"] += tage
            rec["krank_lfz_stunden"] = round(rec["krank_lfz_stunden"] + std, 2)
            rec["krank_episoden"] += 1
            ms["krank_tage"] += tage
        elif info.gruppe == "krank_ohne_lfz":
            rec["krank_ohne_lfz_tage"] += tage
            rec["krank_ohne_lfz_stunden"] = round(rec["krank_ohne_lfz_stunden"] + std, 2)
            rec["krank_episoden"] += 1
            ms["krank_tage"] += tage
        elif info.gruppe == "ueberstundenabbau":
            rec["fza_tage"] += tage
            rec["fza_stunden"] = round(rec["fza_stunden"] + std, 2)
            ms["fza_tage"] += tage
        else:
            rec["sonstige_tage"] += tage
            rec["sonstige_stunden"] = round(rec["sonstige_stunden"] + std, 2)
            ms["sonstige_tage"] += tage

        rec["gesamt_tage"] += tage
        rec["gesamt_stunden"] = round(rec["gesamt_stunden"] + std, 2)

    items: List[Dict[str, Any]] = []
    for rec in per_emp.values():
        soll = rec["soll_stunden"] or 1.0
        krank_tage = rec["krank_lfz_tage"] + rec["krank_ohne_lfz_tage"]
        krank_std = rec["krank_lfz_stunden"] + rec["krank_ohne_lfz_stunden"]
        rec["krank_quote_prozent"] = round((krank_std / soll) * 100.0, 2)
        rec["ausfall_quote_prozent"] = round((rec["gesamt_stunden"] / soll) * 100.0, 2)
        rec["bradford_faktor"] = int((rec["krank_episoden"] ** 2) * krank_tage)
        items.append(rec)

    tot_soll = sum(r["soll_stunden"] for r in items) or 1.0
    tot_krank_std = sum(r["krank_lfz_stunden"] + r["krank_ohne_lfz_stunden"] for r in items)
    tot_ges_std = sum(r["gesamt_stunden"] for r in items)
    auswahl = [
        {"user_id": str(m.id), "name": anzeige_name(m), "personalnummer": m.personalnummer}
        for m in await svc.lade_mitarbeiter(tenant_id=tenant_id, current_user=current_user)
    ]
    efzg_ueberwachung = await lade_efzg_ueberwachung(
        db, tenant_id=tenant_id, mitarbeiter=mitarbeiter, stichtag=bis
    )

    return {
        "zeitraum": {"von": von.isoformat(), "bis": bis.isoformat()},
        "kategorie": kategorie,
        "auswaehlbare_mitarbeiter": auswahl,
        "mitarbeiter": items,
        "zeitreihe": [monats_serie[k] for k in sorted(monats_serie)],
        "efzg_ueberwachung": efzg_ueberwachung,
        "summe": {
            "mitarbeiter": len(items),
            "urlaub_tage": sum(r["urlaub_tage"] for r in items),
            "krank_lfz_tage": sum(r["krank_lfz_tage"] for r in items),
            "krank_ohne_lfz_tage": sum(r["krank_ohne_lfz_tage"] for r in items),
            "fza_tage": sum(r["fza_tage"] for r in items),
            "sonstige_tage": sum(r["sonstige_tage"] for r in items),
            "gesamt_tage": sum(r["gesamt_tage"] for r in items),
            "krank_quote_prozent": round((tot_krank_std / tot_soll) * 100.0, 2),
            "ausfall_quote_prozent": round((tot_ges_std / tot_soll) * 100.0, 2),
        },
    }

def export_fehlzeitenstatistik(daten: Dict[str, Any], fmt: str) -> bytes:
    headers = ["Mitarbeiter", "Urlaub (T)", "Krank LFZ (T)", "Krank o. LFZ (T)", "ÜA/FZA (T)", "Sonstige (T)", "Gesamt (T)", "Krankenquote %", "Ausfall %", "Bradford"]
    rows = [
        [
            r["name"],
            r["urlaub_tage"],
            r["krank_lfz_tage"],
            r["krank_ohne_lfz_tage"],
            r["fza_tage"],
            r["sonstige_tage"],
            r["gesamt_tage"],
            r["krank_quote_prozent"],
            r["ausfall_quote_prozent"],
            r["bradford_faktor"],
        ]
        for r in daten["mitarbeiter"]
    ]
    efzg_sum = (daten.get("efzg_ueberwachung") or {}).get("summe") or {}
    fussnote = ""
    if efzg_sum.get("ueberschritten") or efzg_sum.get("kritisch"):
        fussnote = (
            f"EFZG >42 Kalendertage: {efzg_sum.get('ueberschritten', 0)} ueberschritten, "
            f"{efzg_sum.get('kritisch', 0)} kritisch, "
            f"{efzg_sum.get('umstellung_noetig', 0)} offene K->K0-Umstellung(en)."
        )
    if fmt == "csv":
        return csv_bytes(headers, rows, fussnote)
    if fmt == "xlsx":
        return xlsx_bytes("Fehlzeitenstatistik", headers, rows, fussnote)
    return pdf_bytes(
        "TimeStamps Fehlzeitenstatistik",
        f"Zeitraum: {daten['zeitraum']['von']} bis {daten['zeitraum']['bis']} | Kategorie: {daten['kategorie']}",
        headers,
        [150, 58, 66, 72, 58, 62, 62, 74, 62, 58],
        rows,
        fussnote,
    )
