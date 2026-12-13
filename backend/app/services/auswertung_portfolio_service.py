"""Auswertungs-Portfolio-Service: Arbeitsnachweis, Auftrags-Leistungsnachweis, Fehlzeitenstatistik & Exporte.

Strikte Wiederverwendung bestehender Kernbausteine (AnalyticsService RBAC,
analytics_auswertung, klassifiziere_fehlzeit, vma.pruefe_bmf_aktualitaet)
fuer konsistente Kennzahlen ueber alle Zielgruppen (Personal/Lohn, Planung/
Bauleitung, Controlling/GF, Betriebsrat/Pruefer) mit JSON/CSV/XLSX/PDF-Export.
"""
from __future__ import annotations

import csv
import io
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional, Sequence
from uuid import UUID
from zoneinfo import ZoneInfo

from openpyxl import Workbook
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfgen import canvas
from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import TokenPayload
from app.models.antrag import Antrag
from app.models.auftrag import Auftrag
from app.models.auftrag_leistung import AuftragLeistung
from app.models.aussendienst import AussendienstBuchung
from app.models.kolonne import Kolonne
from app.models.mitarbeiter import Mitarbeiter
from app.models.regiebericht import Regiebericht
from app.models.zeitbuchung import Zeitbuchung
from app.services.abwesenheits_klassifikation import klassifiziere_fehlzeit
from app.services.analytics_auswertung import (
    anzeige_name,
    summen,
    werte_mitarbeiter_aus,
)
from app.services.analytics_service import AnalyticsService
from app.services.export_generators import sanitize_csv_value
from app.services.schutz_status_service import SchutzStatusService
from app.services.soll_arbeitszeit_service import SollArbeitszeitService
from app.services.vma import pruefe_bmf_aktualitaet
from app.utils.zeitfenster import tageszeitraum

BERLIN_TZ = ZoneInfo("Europe/Berlin")
FINANCE_ROLES = {"admin", "projektleiter", "sachbearbeiter_lohn", "pruefer_readonly"}


def default_zeitraum(
    von_datum: Optional[date], bis_datum: Optional[date]
) -> tuple[date, date]:
    heute = datetime.now(BERLIN_TZ).date()
    von = von_datum or date(heute.year, heute.month, 1)
    bis = bis_datum or heute
    if bis < von:
        raise ValueError("bis_datum darf nicht vor von_datum liegen.")
    if (bis - von).days > 366:
        raise ValueError("Maximaler Auswertungszeitraum betraegt 366 Tage.")
    return von, bis


def _safe_float(val: Any, ndigits: int = 2) -> float:
    return round(float(val or 0), ndigits)


def _csv_bytes(headers: Sequence[str], rows: Sequence[Sequence[Any]]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=";", lineterminator="\r\n", quoting=csv.QUOTE_MINIMAL)
    writer.writerow(headers)
    for row in rows:
        safe: List[Any] = []
        for cell in row:
            if cell is None:
                safe.append("")
            elif isinstance(cell, (int, float)):
                safe.append(cell)
            else:
                safe.append(sanitize_csv_value(str(cell)))
        writer.writerow(safe)
    return buf.getvalue().encode("utf-8-sig")


def _xlsx_bytes(sheet_title: str, headers: Sequence[str], rows: Sequence[Sequence[Any]]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = sheet_title[:31]
    ws.append([str(h) for h in headers])
    for row in rows:
        out_row: List[Any] = []
        for cell in row:
            if cell is None:
                out_row.append("")
            elif isinstance(cell, (int, float)):
                out_row.append(cell)
            else:
                out_row.append(sanitize_csv_value(str(cell)))
        ws.append(out_row)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _pdf_bytes(
    titel: str,
    untertitel: str,
    headers: Sequence[str],
    widths: Sequence[int],
    rows: Sequence[Sequence[Any]],
) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=landscape(A4), pageCompression=0, invariant=1)
    page_w, page_h = landscape(A4)
    rand = 32

    def _draw_header(y_start: float) -> float:
        c.setFont("Helvetica-Bold", 13)
        c.drawString(rand, y_start, titel.encode("latin-1", "replace").decode("latin-1"))
        c.setFont("Helvetica", 8.5)
        c.drawString(rand, y_start - 14, untertitel.encode("latin-1", "replace").decode("latin-1"))
        y = y_start - 32
        c.setFillColor(colors.HexColor("#e5e7eb"))
        c.rect(rand, y - 4, sum(widths), 16, stroke=0, fill=1)
        c.setFillColor(colors.black)
        c.setFont("Helvetica-Bold", 8)
        x = rand
        for h, w in zip(headers, widths):
            c.drawString(x + 2, y, str(h)[:22].encode("latin-1", "replace").decode("latin-1"))
            x += w
        return y - 16

    y = _draw_header(page_h - 40)
    c.setFont("Helvetica", 7.8)
    for row in rows:
        if y < 38:
            c.showPage()
            y = _draw_header(page_h - 40)
            c.setFont("Helvetica", 7.8)
        x = rand
        for cell, w in zip(row, widths):
            txt = ("" if cell is None else str(cell))[:34]
            c.drawString(x + 2, y, txt.encode("latin-1", "replace").decode("latin-1"))
            x += w
        y -= 14
    c.save()
    return buf.getvalue()


# ---------------------------------------------------------------------------
# 1. Arbeitsnachweis (freier Zeitraum, 1 oder alle Mitarbeiter)
# ---------------------------------------------------------------------------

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
        return _csv_bytes(headers, rows)
    if fmt == "xlsx":
        return _xlsx_bytes("Arbeitsnachweis", headers, rows)
    return _pdf_bytes(
        "TimeStamps Arbeitsnachweis",
        f"Zeitraum: {daten['zeitraum']['von']} bis {daten['zeitraum']['bis']}",
        headers,
        [150, 62, 42, 58, 58, 60, 66, 62, 62, 76, 66],
        rows,
    )


# ---------------------------------------------------------------------------
# 2. Auftragsbezogener Leistungsnachweis (Kompakt & Detail + Bautagesbericht/VMA)
# ---------------------------------------------------------------------------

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
) -> Dict[str, Any]:
    von, bis = default_zeitraum(von_datum, bis_datum)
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
    if kolonne_id is not None:
        auftraege_stmt = auftraege_stmt.where(Auftrag.kolonne_id == kolonne_id)
    auftraege = list((await db.execute(auftraege_stmt.order_by(Auftrag.typ.asc(), Auftrag.name.asc()))).scalars().all())
    auftrag_ids = {a.id for a in auftraege}

    kol_map = {
        k.id: k.name
        for k in (await db.execute(select(Kolonne).where(Kolonne.tenant_id == tenant_id))).scalars().all()
    }
    leistungen = list(
        (await db.execute(select(AuftragLeistung).where(AuftragLeistung.tenant_id == tenant_id))).scalars().all()
    )
    leist_by_id = {l.id: l for l in leistungen}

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

    regie_rows = list(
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
    ) if auftrag_ids else []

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

    return {
        "zeitraum": {"von": von.isoformat(), "bis": bis.isoformat()},
        "bereich": bereich,
        "modus": modus,
        "finanzen_sichtbar": show_finance,
        "bmf_aktualitaet": pruefe_bmf_aktualitaet(bis),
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
    if fmt == "csv":
        return _csv_bytes(headers, rows)
    if fmt == "xlsx":
        return _xlsx_bytes("Leistungsnachweis", headers, rows)
    return _pdf_bytes(
        "TimeStamps Auftrags-Leistungsnachweis",
        f"Zeitraum: {daten['zeitraum']['von']} bis {daten['zeitraum']['bis']} | Bereich: {daten['bereich']}",
        headers,
        [58, 130, 92, 54, 54, 48, 56, 52, 60, 52, 52, 56],
        rows,
    )


# ---------------------------------------------------------------------------
# 3. Fehlzeitenstatistik (Krank LFZ/ohne LFZ, Urlaub, ÜA, Zeitreihe, Diagrammdaten)
# ---------------------------------------------------------------------------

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

    return {
        "zeitraum": {"von": von.isoformat(), "bis": bis.isoformat()},
        "kategorie": kategorie,
        "auswaehlbare_mitarbeiter": auswahl,
        "mitarbeiter": items,
        "zeitreihe": [monats_serie[k] for k in sorted(monats_serie)],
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
    if fmt == "csv":
        return _csv_bytes(headers, rows)
    if fmt == "xlsx":
        return _xlsx_bytes("Fehlzeitenstatistik", headers, rows)
    return _pdf_bytes(
        "TimeStamps Fehlzeitenstatistik",
        f"Zeitraum: {daten['zeitraum']['von']} bis {daten['zeitraum']['bis']} | Kategorie: {daten['kategorie']}",
        headers,
        [150, 58, 66, 72, 58, 62, 62, 74, 62, 58],
        rows,
    )
