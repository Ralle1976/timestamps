"""Auswertungs-Portfolio 2b: Mitarbeiterbezogener Leistungsnachweis (inkl. Auftraege, Fahrt, VMA, Ueberstunden, Lohnkosten)."""
from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import TokenPayload
from app.models.auftrag import Auftrag
from app.models.auftrag_leistung import AuftragLeistung
from app.models.aussendienst import AussendienstBuchung
from app.models.kolonne import Kolonne
from app.models.regiebericht import Regiebericht
from app.models.zeitbuchung import Zeitbuchung
from app.services.analytics_auswertung import anzeige_name, werte_mitarbeiter_aus
from app.services.analytics_service import AnalyticsService
from app.services.bmf_bewertung import export_fussnote
from app.services.bmf_registry import GEWAHRLEISTUNGSHINWEIS
from app.services.bmf_sync import aktualitaet_pruefen
from app.services.portfolio_common import FINANCE_ROLES, default_zeitraum
from app.services.soll_arbeitszeit_service import SollArbeitszeitService
from app.services.tabellen_export import csv_bytes, pdf_bytes, xlsx_bytes
from app.utils.zeitfenster import tageszeitraum


async def lade_leistungs_rohdaten(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    current_user: TokenPayload,
    von: date,
    bis: date,
    bereich: str,
    auftrag_id: Optional[UUID],
    kolonne_id: Optional[UUID],
    user_id: Optional[UUID],
    filter_auftraege_by_kolonne: bool = True,
) -> Dict[str, Any]:
    """Laedt berechtigte Mitarbeiter, Auftraege, Zeitbuchungen, Aussendienst & Regieberichte."""
    start_utc, end_utc = tageszeitraum(von, bis)
    svc = AnalyticsService(db)
    mitarbeiter = await svc.lade_mitarbeiter(
        tenant_id=tenant_id, current_user=current_user, user_id=user_id, kolonne_id=kolonne_id
    )
    allowed_uid_set = {m.id for m in mitarbeiter}
    emp_by_id = {m.id: m for m in mitarbeiter}
    show_finance = svc._rolle(current_user) in FINANCE_ROLES

    auftraege_stmt = select(Auftrag).where(Auftrag.tenant_id == tenant_id)
    if auftrag_id is not None:
        auftraege_stmt = auftraege_stmt.where(Auftrag.id == auftrag_id)
    elif bereich == "laufend":
        auftraege_stmt = auftraege_stmt.where(Auftrag.status == "aktiv")
    elif bereich == "abgeschlossen":
        auftraege_stmt = auftraege_stmt.where(Auftrag.status == "abgeschlossen")
    if filter_auftraege_by_kolonne and kolonne_id is not None:
        auftraege_stmt = auftraege_stmt.where(Auftrag.kolonne_id == kolonne_id)

    auftraege = list((await db.execute(auftraege_stmt.order_by(Auftrag.typ.asc(), Auftrag.name.asc()))).scalars().all())
    auftrag_ids = {a.id for a in auftraege}
    kol_map = {
        k.id: k.name
        for k in (await db.execute(select(Kolonne).where(Kolonne.tenant_id == tenant_id))).scalars().all()
    }
    leist_by_id = {
        leistung.id: leistung
        for leistung in (await db.execute(select(AuftragLeistung).where(AuftragLeistung.tenant_id == tenant_id))).scalars().all()
    }

    zb_rows = list(
        (
            await db.execute(
                select(Zeitbuchung).where(
                    Zeitbuchung.tenant_id == tenant_id,
                    Zeitbuchung.is_storniert.is_(False),
                    Zeitbuchung.start_zeit >= start_utc,
                    Zeitbuchung.start_zeit <= end_utc,
                )
            )
        )
        .scalars()
        .all()
    )
    zb_rows = [b for b in zb_rows if b.user_id in allowed_uid_set and b.auftrag_id in auftrag_ids]
    zb_ids = [b.id for b in zb_rows]

    ad_by_zb: Dict[UUID, AussendienstBuchung] = {}
    if zb_ids:
        for ad in (
            await db.execute(
                select(AussendienstBuchung).where(
                    AussendienstBuchung.tenant_id == tenant_id,
                    AussendienstBuchung.zeitbuchung_id.in_(zb_ids),
                )
            )
        ).scalars().all():
            ad_by_zb[ad.zeitbuchung_id] = ad

    regie_rows = (
        list(
            (
                await db.execute(
                    select(Regiebericht).where(
                        Regiebericht.tenant_id == tenant_id,
                        Regiebericht.auftrag_id.in_(auftrag_ids or [UUID(int=0)]),
                    )
                )
            )
            .scalars()
            .all()
        )
        if auftrag_ids
        else []
    )
    return {
        "svc": svc,
        "mitarbeiter": mitarbeiter,
        "emp_by_id": emp_by_id,
        "show_finance": show_finance,
        "auftraege": auftraege,
        "kol_map": kol_map,
        "leist_by_id": leist_by_id,
        "zb_rows": zb_rows,
        "ad_by_zb": ad_by_zb,
        "regie_rows": regie_rows,
    }


def _agg_fahrt_und_spesen(acc: Dict[str, Any], ad: Optional[AussendienstBuchung]) -> None:
    if not ad:
        return
    fz = int(ad.fahrtzeit_minuten or 0)
    acc["fahrtzeit_minuten"] += fz
    if ad.fahrtzeit_bezahlt is True:
        acc["fahrtzeit_bezahlt_minuten"] += fz
    elif ad.fahrtzeit_bezahlt is False:
        acc["fahrtzeit_unbezahlt_minuten"] += fz
    acc["kilometer"] += float(ad.kilometer or 0)
    acc["vma_eur"] += float(ad.vma_eur or 0)
    if ad.uebernachtung:
        acc["uebernachtungen"] += 1
        acc["uebernachtung_eur"] += float(ad.uebernachtung_pauschale_eur or 0)


def _leere_acc() -> Dict[str, Any]:
    return {
        "ist_stunden": 0.0,
        "produktiv_stunden": 0.0,
        "unproduktiv_stunden": 0.0,
        "fahrtzeit_minuten": 0,
        "fahrtzeit_bezahlt_minuten": 0,
        "fahrtzeit_unbezahlt_minuten": 0,
        "kilometer": 0.0,
        "vma_eur": 0.0,
        "uebernachtungen": 0,
        "uebernachtung_eur": 0.0,
        "lohnkosten_eur": 0.0,
        "buchungen_anzahl": 0,
    }


async def lade_leistungsnachweis_mitarbeiter(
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
) -> Dict[str, Any]:
    """Mitarbeiterbezogener Leistungsnachweis mit Auftragsaufschluesselung."""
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
        filter_auftraege_by_kolonne=False,
    )
    svc: AnalyticsService = roh["svc"]
    mitarbeiter = roh["mitarbeiter"]
    show_finance: bool = roh["show_finance"]
    kol_map: Dict[UUID, str] = roh["kol_map"]
    auftrag_by_id = {a.id: a for a in roh["auftraege"]}
    ad_by_zb: Dict[UUID, AussendienstBuchung] = roh["ad_by_zb"]

    user_ids = [m.id for m in mitarbeiter]
    zeilen = await svc.lade_zeilen(tenant_id=tenant_id, user_ids=user_ids, von=von, bis=bis)
    nach_user: Dict[UUID, list] = {uid: [] for uid in user_ids}
    for z in zeilen:
        nach_user.setdefault(z.user_id, []).append(z)
    feiertage = await SollArbeitszeitService(db).lade_feiertage(tenant_id=tenant_id)
    az_kennzahlen: Dict[UUID, Any] = {}
    for m in mitarbeiter:
        az_kennzahlen[m.id] = werte_mitarbeiter_aus(
            zeilen=nach_user.get(m.id, []),
            mitarbeiter=m,
            feiertage=feiertage,
            vortrag_stunden=Decimal("0.00"),
            schutz=None,
        ).kennzahlen

    zb_by_emp: Dict[UUID, List[Zeitbuchung]] = {}
    for b in roh["zb_rows"]:
        zb_by_emp.setdefault(b.user_id, []).append(b)

    now_utc = datetime.now(timezone.utc)
    emp_items: List[Dict[str, Any]] = []
    totals = _leere_acc()
    tot_ueberstunden = 0.0
    tot_auftraege_zuordnungen = 0

    for emp in mitarbeiter:
        bookings = zb_by_emp.get(emp.id, [])
        if auftrag_id is not None and not bookings:
            continue
        emp_acc = _leere_acc()
        by_order: Dict[UUID, Dict[str, Any]] = {}
        satz = float(emp.stundenlohn_eur or 0) if emp.stundenlohn_eur is not None else 22.0

        for b in bookings:
            end_dt = b.end_zeit or now_utc
            dur_h = max(0.0, (end_dt - b.start_zeit).total_seconds() / 3600.0)
            is_prod = bool(getattr(b, "ist_produktiv", True))
            lohn = dur_h * satz if show_finance else 0.0
            ad = ad_by_zb.get(b.id)

            ord_acc = by_order.setdefault(b.auftrag_id, _leere_acc())
            for target in (emp_acc, ord_acc):
                target["ist_stunden"] += dur_h
                target["produktiv_stunden" if is_prod else "unproduktiv_stunden"] += dur_h
                target["lohnkosten_eur"] += lohn
                target["buchungen_anzahl"] += 1
                _agg_fahrt_und_spesen(target, ad)

        kz = az_kennzahlen[emp.id]
        soll_h = round(float(kz.soll_stunden), 2)
        az_ist_h = round(float(kz.ist_stunden), 2)
        saldo_h = round(float(kz.saldo_stunden), 2)
        ueber_h = max(0.0, saldo_h)

        order_breakdown: List[Dict[str, Any]] = []
        for aid, oacc in by_order.items():
            auf = auftrag_by_id.get(aid)
            order_breakdown.append(
                {
                    "auftrag_id": str(aid),
                    "nummer": auf.nummer if auf else None,
                    "name": auf.name if auf else "Auftrag",
                    "kunde": auf.kunde if auf else None,
                    "ist_stunden": round(oacc["ist_stunden"], 2),
                    "produktiv_stunden": round(oacc["produktiv_stunden"], 2),
                    "unproduktiv_stunden": round(oacc["unproduktiv_stunden"], 2),
                    "fahrtzeit_minuten": oacc["fahrtzeit_minuten"],
                    "fahrtzeit_stunden": round(oacc["fahrtzeit_minuten"] / 60.0, 2),
                    "fahrtzeit_bezahlt_minuten": oacc["fahrtzeit_bezahlt_minuten"],
                    "fahrtzeit_unbezahlt_minuten": oacc["fahrtzeit_unbezahlt_minuten"],
                    "kilometer": round(oacc["kilometer"], 1),
                    "vma_eur": round(oacc["vma_eur"], 2),
                    "uebernachtungen": oacc["uebernachtungen"],
                    "uebernachtung_eur": round(oacc["uebernachtung_eur"], 2),
                    "lohnkosten_eur": round(oacc["lohnkosten_eur"], 2) if show_finance else None,
                    "buchungen_anzahl": oacc["buchungen_anzahl"],
                }
            )
        order_breakdown.sort(key=lambda x: x["ist_stunden"], reverse=True)

        ist_r = round(emp_acc["ist_stunden"], 2)
        prod_r = round(emp_acc["produktiv_stunden"], 2)
        item: Dict[str, Any] = {
            "user_id": str(emp.id),
            "name": anzeige_name(emp),
            "personalnummer": emp.personalnummer,
            "kolonne_name": kol_map.get(emp.kolonne_id) if emp.kolonne_id else None,
            "auftraege_anzahl": len(by_order),
            "buchungen_anzahl": emp_acc["buchungen_anzahl"],
            "ist_stunden": ist_r,
            "produktiv_stunden": prod_r,
            "unproduktiv_stunden": round(emp_acc["unproduktiv_stunden"], 2),
            "produktivitaet_prozent": round((prod_r / ist_r) * 100.0, 1) if ist_r > 0 else 100.0,
            "fahrtzeit_minuten": emp_acc["fahrtzeit_minuten"],
            "fahrtzeit_stunden": round(emp_acc["fahrtzeit_minuten"] / 60.0, 2),
            "fahrtzeit_bezahlt_minuten": emp_acc["fahrtzeit_bezahlt_minuten"],
            "fahrtzeit_unbezahlt_minuten": emp_acc["fahrtzeit_unbezahlt_minuten"],
            "kilometer": round(emp_acc["kilometer"], 1),
            "vma_eur": round(emp_acc["vma_eur"], 2),
            "uebernachtungen": emp_acc["uebernachtungen"],
            "uebernachtung_eur": round(emp_acc["uebernachtung_eur"], 2),
            "soll_stunden": soll_h,
            "arbeitszeit_ist_stunden": az_ist_h,
            "saldo_stunden": saldo_h,
            "ueberstunden_stunden": ueber_h,
            "lohnkosten_eur": round(emp_acc["lohnkosten_eur"], 2) if show_finance else None,
            "auftraege": order_breakdown if modus == "detail" else [],
        }
        emp_items.append(item)
        for k in (
            "ist_stunden", "produktiv_stunden", "unproduktiv_stunden",
            "fahrtzeit_minuten", "fahrtzeit_bezahlt_minuten", "fahrtzeit_unbezahlt_minuten",
            "kilometer", "vma_eur", "uebernachtungen", "uebernachtung_eur", "lohnkosten_eur",
        ):
            totals[k] += emp_acc[k]
        tot_ueberstunden += ueber_h
        tot_auftraege_zuordnungen += len(by_order)

    auswahl = [
        {"user_id": str(m.id), "name": anzeige_name(m), "personalnummer": m.personalnummer}
        for m in await svc.lade_mitarbeiter(tenant_id=tenant_id, current_user=current_user)
    ]
    bmf_aktualitaet = await aktualitaet_pruefen(db, tenant_id, von=von, bis=bis)
    sum_ist = totals["ist_stunden"]
    return {
        "zeitraum": {"von": von.isoformat(), "bis": bis.isoformat()},
        "perspektive": "mitarbeiter",
        "bereich": bereich,
        "modus": modus,
        "finanzen_sichtbar": show_finance,
        "bmf_aktualitaet": bmf_aktualitaet,
        "auswaehlbare_mitarbeiter": auswahl,
        "mitarbeiter": emp_items,
        "summe": {
            "mitarbeiter": len(emp_items),
            "auftraege_zuordnungen": tot_auftraege_zuordnungen,
            "ist_stunden": round(sum_ist, 2),
            "produktiv_stunden": round(totals["produktiv_stunden"], 2),
            "unproduktiv_stunden": round(totals["unproduktiv_stunden"], 2),
            "produktivitaet_prozent": round((totals["produktiv_stunden"] / sum_ist) * 100.0, 1) if sum_ist > 0 else 100.0,
            "fahrtzeit_minuten": totals["fahrtzeit_minuten"],
            "fahrtzeit_stunden": round(totals["fahrtzeit_minuten"] / 60.0, 2),
            "fahrtzeit_bezahlt_minuten": totals["fahrtzeit_bezahlt_minuten"],
            "fahrtzeit_unbezahlt_minuten": totals["fahrtzeit_unbezahlt_minuten"],
            "kilometer": round(totals["kilometer"], 1),
            "vma_eur": round(totals["vma_eur"], 2),
            "uebernachtungen": totals["uebernachtungen"],
            "uebernachtung_eur": round(totals["uebernachtung_eur"], 2),
            "ueberstunden_stunden": round(tot_ueberstunden, 2),
            "lohnkosten_eur": round(totals["lohnkosten_eur"], 2) if show_finance else None,
        },
    }


def export_leistungsnachweis_mitarbeiter(daten: Dict[str, Any], fmt: str) -> bytes:
    """Exportiert den mitarbeiterbezogenen Leistungsnachweis in CSV, XLSX oder PDF."""
    show_finance = bool(daten.get("finanzen_sichtbar"))
    headers = [
        "Mitarbeiter", "Auftrag", "Ist (h)", "Produktiv (h)", "Unprod (h)",
        "Fahrt (Min)", "km", "VMA EUR", "Hotel EUR", "Ueberstd (h)",
    ]
    widths = [110, 130, 52, 62, 58, 58, 46, 56, 58, 66]
    if show_finance:
        headers.append("Lohn EUR")
        widths = [102, 118, 48, 56, 54, 54, 42, 52, 52, 60, 62]

    rows: List[List[Any]] = []
    for emp in daten.get("mitarbeiter", []):
        auftraege = emp.get("auftraege") or []
        if auftraege:
            for idx, auf in enumerate(auftraege):
                row = [
                    emp["name"],
                    f"{auf['nummer'] + ' ' if auf.get('nummer') else ''}{auf['name']}",
                    auf["ist_stunden"],
                    auf["produktiv_stunden"],
                    auf["unproduktiv_stunden"],
                    auf["fahrtzeit_minuten"],
                    auf["kilometer"],
                    auf["vma_eur"],
                    auf["uebernachtung_eur"],
                    emp["ueberstunden_stunden"] if idx == 0 else "-",
                ]
                if show_finance:
                    row.append(auf["lohnkosten_eur"] if auf["lohnkosten_eur"] is not None else "-")
                rows.append(row)
        else:
            row = [
                emp["name"],
                f"{emp['auftraege_anzahl']} Auftraege",
                emp["ist_stunden"],
                emp["produktiv_stunden"],
                emp["unproduktiv_stunden"],
                emp["fahrtzeit_minuten"],
                emp["kilometer"],
                emp["vma_eur"],
                emp["uebernachtung_eur"],
                emp["ueberstunden_stunden"],
            ]
            if show_finance:
                row.append(emp["lohnkosten_eur"] if emp["lohnkosten_eur"] is not None else "-")
            rows.append(row)

    fussnote = export_fussnote(daten["bmf_aktualitaet"]) if daten.get("bmf_aktualitaet") else GEWAHRLEISTUNGSHINWEIS
    if fmt == "csv":
        return csv_bytes(headers, rows, fussnote)
    if fmt == "xlsx":
        return xlsx_bytes("Leistungsnachweis_MA", headers, rows, fussnote)
    return pdf_bytes(
        "TimeStamps Mitarbeiter-Leistungsnachweis",
        f"Zeitraum: {daten['zeitraum']['von']} bis {daten['zeitraum']['bis']} | Bereich: {daten['bereich']}",
        headers,
        widths,
        rows,
        fussnote,
    )
