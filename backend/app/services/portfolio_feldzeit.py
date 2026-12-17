"""Auswertungs-Portfolio 4: Feldzeit-Statistiken (Baustelle, Fahrtzeit, km, VMA, 3-Monats-Frist, GPS-Compliance)."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Set, Tuple
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import TokenPayload
from app.models.auftrag import Auftrag
from app.models.aussendienst import AussendienstBuchung
from app.models.zeitbuchung import Zeitbuchung
from app.models.zeiteintrag import Zeiteintrag
from app.services.analytics_auswertung import anzeige_name
from app.services.analytics_service import AnalyticsService
from app.services.bmf_bewertung import export_fussnote
from app.services.bmf_registry import GEWAHRLEISTUNGSHINWEIS
from app.services.bmf_sync import aktualitaet_pruefen
from app.services.portfolio_common import default_zeitraum
from app.services.tabellen_export import csv_bytes, pdf_bytes, xlsx_bytes
from app.services.vma import berechne_dreimonatsfrist
from app.utils.schichtpaarung import lokales_datum
from app.utils.zeitfenster import tageszeitraum


def _neue_gps_zaehler() -> Dict[str, int]:
    return {"gruen": 0, "gelb": 0, "rot": 0, "unsicher": 0, "ohne": 0}


def _add_gps(zaehler: Dict[str, int], zone_status: Optional[str]) -> None:
    if zone_status == "green":
        zaehler["gruen"] += 1
    elif zone_status == "yellow":
        zaehler["gelb"] += 1
    elif zone_status == "red":
        zaehler["rot"] += 1
    elif zone_status == "uncertain_accuracy":
        zaehler["unsicher"] += 1
    else:
        zaehler["ohne"] += 1


def _gps_quote(z: Dict[str, int]) -> float:
    bewertet = z["gruen"] + z["gelb"] + z["rot"] + z["unsicher"]
    if bewertet <= 0:
        return 0.0
    return round((z["gruen"] / bewertet) * 100.0, 1)


def _gps_gruen_gelb_quote(z: Dict[str, int]) -> float:
    bewertet = z["gruen"] + z["gelb"] + z["rot"] + z["unsicher"]
    if bewertet <= 0:
        return 0.0
    return round(((z["gruen"] + z["gelb"]) / bewertet) * 100.0, 1)


def _neues_feld_acc() -> Dict[str, Any]:
    return {
        "baustellenzeit_stunden": 0.0,
        "fz_bezahlt_min": 0,
        "fz_unbezahlt_min": 0,
        "fz_offen_min": 0,
        "kilometer": 0.0,
        "vma_tage_8h": 0,
        "vma_tage_24h": 0,
        "vma_eur": 0.0,
        "uebernachtungen": 0,
        "uebernachtung_eur": 0.0,
        "gps": _neue_gps_zaehler(),
    }


def _add_ad_zu_feld(acc: Dict[str, Any], ad: Optional[AussendienstBuchung]) -> None:
    if not ad:
        return
    fz = int(ad.fahrtzeit_minuten or 0)
    if fz > 0:
        if ad.fahrtzeit_bezahlt is True:
            acc["fz_bezahlt_min"] += fz
        elif ad.fahrtzeit_bezahlt is False:
            acc["fz_unbezahlt_min"] += fz
        else:
            acc["fz_offen_min"] += fz
    acc["kilometer"] += float(ad.kilometer or 0)
    if ad.vma_typ == "8h":
        acc["vma_tage_8h"] += 1
    elif ad.vma_typ == "24h":
        acc["vma_tage_24h"] += 1
    acc["vma_eur"] += float(ad.vma_eur or 0)
    if ad.uebernachtung:
        acc["uebernachtungen"] += 1
        acc["uebernachtung_eur"] += float(ad.uebernachtung_pauschale_eur or 0)


async def lade_feldzeitstatistik(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    current_user: TokenPayload,
    von_datum: Optional[date] = None,
    bis_datum: Optional[date] = None,
    user_id: Optional[UUID] = None,
    auftrag_id: Optional[UUID] = None,
    kolonne_id: Optional[UUID] = None,
) -> Dict[str, Any]:
    """Erstellt die Feldzeit-Statistik inkl. Fahrtzeit-Split, 3-Monats-Frist & GPS-Quote."""
    von, bis = default_zeitraum(von_datum, bis_datum)
    start_utc, end_utc = tageszeitraum(von, bis)
    svc = AnalyticsService(db)
    mitarbeiter = await svc.lade_mitarbeiter(
        tenant_id=tenant_id, current_user=current_user, user_id=user_id, kolonne_id=kolonne_id
    )
    allowed_uid_set = {m.id for m in mitarbeiter}
    emp_by_id = {m.id: m for m in mitarbeiter}

    auftraege_stmt = select(Auftrag).where(Auftrag.tenant_id == tenant_id)
    if auftrag_id is not None:
        auftraege_stmt = auftraege_stmt.where(Auftrag.id == auftrag_id)
    auftraege = list((await db.execute(auftraege_stmt.order_by(Auftrag.name.asc()))).scalars().all())
    auftrag_by_id = {a.id: a for a in auftraege}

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
    zb_rows = [
        b for b in zb_rows
        if b.user_id in allowed_uid_set and (auftrag_id is None or b.auftrag_id == auftrag_id)
    ]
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

    # Zusaetzliche Stempel-Checkpoints aus Zeiteintrag (wenn nicht auf 1 Auftrag eingeschraenkt)
    ze_rows: List[Zeiteintrag] = []
    if auftrag_id is None and allowed_uid_set:
        ze_rows = [
            z
            for z in (
                await db.execute(
                    select(Zeiteintrag).where(
                        Zeiteintrag.tenant_id == tenant_id,
                        Zeiteintrag.is_storniert.is_(False),
                        Zeiteintrag.timestamp >= start_utc,
                        Zeiteintrag.timestamp <= end_utc,
                    )
                )
            )
            .scalars()
            .all()
            if z.user_id in allowed_uid_set and (z.gps_zone_status is not None or z.gps_status is not None)
        ]

    # Historische Einsatztage fuer die 3-Monats-Frist (§ 9 Abs. 4a Satz 6 EStG)
    lookback_start_utc, _ = tageszeitraum(bis - timedelta(days=400), bis)
    hist_tage_paare: Dict[Tuple[UUID, UUID], Set[date]] = {}
    aktuelle_paare = {(b.user_id, b.auftrag_id) for b in zb_rows if b.auftrag_id is not None}
    if aktuelle_paare:
        hist_rows = (
            await db.execute(
                select(Zeitbuchung).where(
                    Zeitbuchung.tenant_id == tenant_id,
                    Zeitbuchung.is_storniert.is_(False),
                    Zeitbuchung.start_zeit >= lookback_start_utc,
                    Zeitbuchung.start_zeit <= end_utc,
                )
            )
        ).scalars().all()
        for hb in hist_rows:
            pair = (hb.user_id, hb.auftrag_id)
            if pair in aktuelle_paare:
                hist_tage_paare.setdefault(pair, set()).add(lokales_datum(hb.start_zeit))

    now_utc = datetime.now(timezone.utc)
    per_emp: Dict[UUID, Dict[str, Any]] = {m.id: _neues_feld_acc() for m in mitarbeiter}
    per_order: Dict[UUID, Dict[str, Any]] = {}
    gps_gesamt = _neue_gps_zaehler()

    for b in zb_rows:
        end_dt = b.end_zeit or now_utc
        dur_h = max(0.0, (end_dt - b.start_zeit).total_seconds() / 3600.0)
        ad = ad_by_zb.get(b.id)
        targets = [per_emp[b.user_id]]
        if b.auftrag_id is not None:
            targets.append(per_order.setdefault(b.auftrag_id, _neues_feld_acc()))

        for acc in targets:
            acc["baustellenzeit_stunden"] += dur_h
            _add_ad_zu_feld(acc, ad)
            _add_gps(acc["gps"], b.start_gps_zone_status)
            if b.end_zeit is not None and (b.end_gps_zone_status is not None or b.end_gps_status is not None):
                _add_gps(acc["gps"], b.end_gps_zone_status)

        _add_gps(gps_gesamt, b.start_gps_zone_status)
        if b.end_zeit is not None and (b.end_gps_zone_status is not None or b.end_gps_status is not None):
            _add_gps(gps_gesamt, b.end_gps_zone_status)

    for z in ze_rows:
        _add_gps(per_emp[z.user_id]["gps"], z.gps_zone_status)
        _add_gps(gps_gesamt, z.gps_zone_status)

    warnungen: List[Dict[str, Any]] = []
    warn_pro_emp: Dict[UUID, int] = {}
    for (uid, aid), tage in sorted(hist_tage_paare.items(), key=lambda x: str(x[0])):
        frist = berechne_dreimonatsfrist(sorted(tage), stichtag=bis)
        if frist["warnstufe"] not in ("bald", "ueberschritten"):
            continue
        emp = emp_by_id.get(uid)
        auf = auftrag_by_id.get(aid)
        warn_pro_emp[uid] = warn_pro_emp.get(uid, 0) + 1
        warnungen.append(
            {
                "user_id": str(uid),
                "name": anzeige_name(emp) if emp else str(uid),
                "auftrag_id": str(aid),
                "auftrag_name": auf.name if auf else str(aid),
                "erste_taetigkeit": frist["beginn_datum"],
                "ablauf_datum": frist["frist_ende"],
                "frist_abgelaufen": frist["ueberschritten"],
                "tage_bis_ablauf": frist["verbleibende_tage"],
                "warnstufe": frist["warnstufe"],
                "vma_steuerpflichtig_ab": frist["frist_ende"],
                "hinweis": frist["hinweis"],
            }
        )
    warnungen.sort(key=lambda w: (not w["frist_abgelaufen"], w["tage_bis_ablauf"] or 0, w["name"]))

    emp_items: List[Dict[str, Any]] = []
    for emp in mitarbeiter:
        a = per_emp[emp.id]
        fz_ges_min = a["fz_bezahlt_min"] + a["fz_unbezahlt_min"] + a["fz_offen_min"]
        fz_ges_h = fz_ges_min / 60.0
        bau_h = a["baustellenzeit_stunden"]
        ges_feld_h = bau_h + fz_ges_h
        g = a["gps"]
        emp_items.append(
            {
                "user_id": str(emp.id),
                "name": anzeige_name(emp),
                "personalnummer": emp.personalnummer,
                "baustellenzeit_stunden": round(bau_h, 2),
                "fahrtzeit_bezahlt_minuten": a["fz_bezahlt_min"],
                "fahrtzeit_bezahlt_stunden": round(a["fz_bezahlt_min"] / 60.0, 2),
                "fahrtzeit_unbezahlt_minuten": a["fz_unbezahlt_min"],
                "fahrtzeit_unbezahlt_stunden": round(a["fz_unbezahlt_min"] / 60.0, 2),
                "fahrtzeit_offen_minuten": a["fz_offen_min"],
                "fahrtzeit_gesamt_minuten": fz_ges_min,
                "fahrtzeit_gesamt_stunden": round(fz_ges_h, 2),
                "fahrtanteil_prozent": round((fz_ges_h / ges_feld_h) * 100.0, 1) if ges_feld_h > 0 else 0.0,
                "kilometer": round(a["kilometer"], 1),
                "vma_tage_8h": a["vma_tage_8h"],
                "vma_tage_24h": a["vma_tage_24h"],
                "vma_eur": round(a["vma_eur"], 2),
                "uebernachtungen": a["uebernachtungen"],
                "uebernachtung_eur": round(a["uebernachtung_eur"], 2),
                "dreimonatsfrist_warnungen_anzahl": warn_pro_emp.get(emp.id, 0),
                "gps_gruen": g["gruen"],
                "gps_gelb": g["gelb"],
                "gps_rot": g["rot"],
                "gps_unsicher": g["unsicher"],
                "gps_ohne": g["ohne"],
                "gps_compliance_prozent": _gps_quote(g),
            }
        )

    order_items: List[Dict[str, Any]] = []
    for aid, oacc in per_order.items():
        auf = auftrag_by_id.get(aid)
        order_items.append(
            {
                "auftrag_id": str(aid),
                "nummer": auf.nummer if auf else None,
                "name": auf.name if auf else "Auftrag",
                "baustellenzeit_stunden": round(oacc["baustellenzeit_stunden"], 2),
                "fahrtzeit_bezahlt_minuten": oacc["fz_bezahlt_min"],
                "fahrtzeit_unbezahlt_minuten": oacc["fz_unbezahlt_min"],
                "kilometer": round(oacc["kilometer"], 1),
                "vma_eur": round(oacc["vma_eur"], 2),
                "uebernachtungen": oacc["uebernachtungen"],
                "gps_compliance_prozent": _gps_quote(oacc["gps"]),
            }
        )
    order_items.sort(key=lambda x: x["baustellenzeit_stunden"], reverse=True)

    auswahl = [
        {"user_id": str(m.id), "name": anzeige_name(m), "personalnummer": m.personalnummer}
        for m in await svc.lade_mitarbeiter(tenant_id=tenant_id, current_user=current_user)
    ]
    bmf_aktualitaet = await aktualitaet_pruefen(db, tenant_id, von=von, bis=bis)
    sum_bez_min = sum(x["fahrtzeit_bezahlt_minuten"] for x in emp_items)
    sum_unbez_min = sum(x["fahrtzeit_unbezahlt_minuten"] for x in emp_items)
    sum_offen_min = sum(x["fahrtzeit_offen_minuten"] for x in emp_items)
    sum_fz_min = sum_bez_min + sum_unbez_min + sum_offen_min

    return {
        "zeitraum": {"von": von.isoformat(), "bis": bis.isoformat()},
        "auswaehlbare_mitarbeiter": auswahl,
        "bmf_aktualitaet": bmf_aktualitaet,
        "gps_compliance": {
            "gps_buchungen_gesamt": sum(gps_gesamt.values()),
            "gruen": gps_gesamt["gruen"],
            "gelb": gps_gesamt["gelb"],
            "rot": gps_gesamt["rot"],
            "unsicher": gps_gesamt["unsicher"],
            "ohne_gps": gps_gesamt["ohne"],
            "compliance_quote_prozent": _gps_quote(gps_gesamt),
            "gruen_gelb_quote_prozent": _gps_gruen_gelb_quote(gps_gesamt),
        },
        "dreimonatsfrist_warnungen": warnungen,
        "mitarbeiter": emp_items,
        "auftraege": order_items,
        "summe": {
            "mitarbeiter": len(emp_items),
            "auftraege": len(order_items),
            "baustellenzeit_stunden": round(sum(x["baustellenzeit_stunden"] for x in emp_items), 2),
            "fahrtzeit_bezahlt_minuten": sum_bez_min,
            "fahrtzeit_bezahlt_stunden": round(sum_bez_min / 60.0, 2),
            "fahrtzeit_unbezahlt_minuten": sum_unbez_min,
            "fahrtzeit_unbezahlt_stunden": round(sum_unbez_min / 60.0, 2),
            "fahrtzeit_offen_minuten": sum_offen_min,
            "fahrtzeit_gesamt_minuten": sum_fz_min,
            "kilometer": round(sum(x["kilometer"] for x in emp_items), 1),
            "vma_eur": round(sum(x["vma_eur"] for x in emp_items), 2),
            "uebernachtungen": sum(x["uebernachtungen"] for x in emp_items),
            "uebernachtung_eur": round(sum(x["uebernachtung_eur"] for x in emp_items), 2),
            "dreimonatsfrist_warnungen": len(warnungen),
            "gps_compliance_prozent": _gps_quote(gps_gesamt),
        },
    }


def export_feldzeitstatistik(daten: Dict[str, Any], fmt: str) -> bytes:
    """Exportiert die Feldzeit-Statistik in CSV, XLSX oder PDF."""
    headers = [
        "Mitarbeiter", "Baustelle (h)", "Fahrt bez. (Min)", "Fahrt unb. (Min)",
        "km", "VMA EUR", "Hotel EUR", "3M-Warn.", "GPS Gruen %",
    ]
    rows = [
        [
            r["name"],
            r["baustellenzeit_stunden"],
            r["fahrtzeit_bezahlt_minuten"],
            r["fahrtzeit_unbezahlt_minuten"],
            r["kilometer"],
            r["vma_eur"],
            r["uebernachtung_eur"],
            r["dreimonatsfrist_warnungen_anzahl"],
            r["gps_compliance_prozent"],
        ]
        for r in daten.get("mitarbeiter", [])
    ]
    fussnote = export_fussnote(daten["bmf_aktualitaet"]) if daten.get("bmf_aktualitaet") else GEWAHRLEISTUNGSHINWEIS
    if fmt == "csv":
        return csv_bytes(headers, rows, fussnote)
    if fmt == "xlsx":
        return xlsx_bytes("Feldzeitstatistik", headers, rows, fussnote)
    return pdf_bytes(
        "TimeStamps Feldzeit-Statistik",
        f"Zeitraum: {daten['zeitraum']['von']} bis {daten['zeitraum']['bis']}",
        headers,
        [150, 74, 86, 86, 56, 68, 68, 62, 74],
        rows,
        fussnote,
    )
