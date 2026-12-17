"""Auswertungs-Portfolio 6: Betriebsstatistik (Produktivitaet, Plan-SOLL vs. Stempel-IST, Rueckstellungen, Kolonnen)."""
from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import TokenPayload
from app.models.kolonne import Kolonne
from app.models.zeitbuchung import Zeitbuchung
from app.services.analytics_auswertung import anzeige_name, werte_mitarbeiter_aus
from app.services.analytics_service import AnalyticsService
from app.services.portfolio_betrieb_plan import (
    berechne_plan_soll,
    lade_konten_rueckstellungen,
)
from app.services.portfolio_common import FINANCE_ROLES, default_zeitraum
from app.services.soll_arbeitszeit_service import SollArbeitszeitService
from app.services.tabellen_export import csv_bytes, pdf_bytes, xlsx_bytes
from app.utils.schichtpaarung import lokales_datum
from app.utils.zeitfenster import tageszeitraum


def _monatsschluessel(von: date, bis: date) -> List[str]:
    monate: List[str] = []
    y, m = von.year, von.month
    while (y, m) <= (bis.year, bis.month):
        monate.append(f"{y:04d}-{m:02d}")
        m += 1
        if m > 12:
            m = 1
            y += 1
    return monate


def _leere_kpi() -> Dict[str, float]:
    return {
        "kalender_soll": 0.0,
        "plan_soll": 0.0,
        "stempel_ist": 0.0,
        "auftrags_ist": 0.0,
        "produktiv": 0.0,
        "unproduktiv": 0.0,
    }


async def lade_betriebsstatistik(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    current_user: TokenPayload,
    von_datum: Optional[date] = None,
    bis_datum: Optional[date] = None,
    kolonne_id: Optional[UUID] = None,
    user_id: Optional[UUID] = None,
) -> Dict[str, Any]:
    """Erstellt Unternehmens-KPIs, Plan-SOLL vs. Stempel-IST, Rueckstellungen, Kolonnen & Monatsverlauf.

    Contract bei fehlenden Plandaten: Liegen im Zeitraum keine Plan-SOLL-Stunden vor
    (`plan_soll_stunden <= 0`), liefert `plan_erfuellung_prozent` explizit `None`
    (sowohl in `uebersicht` als auch pro Kolonne), statt 0/0 bzw. irrefuehrende 0 % auszugeben.
    """
    von, bis = default_zeitraum(von_datum, bis_datum)
    start_utc, end_utc = tageszeitraum(von, bis)
    svc = AnalyticsService(db)
    mitarbeiter = await svc.lade_mitarbeiter(
        tenant_id=tenant_id, current_user=current_user, user_id=user_id, kolonne_id=kolonne_id
    )
    user_ids = [m.id for m in mitarbeiter]
    allowed_uid_set = set(user_ids)
    show_finance = svc._rolle(current_user) in FINANCE_ROLES

    kol_map = {
        k.id: k.name
        for k in (await db.execute(select(Kolonne).where(Kolonne.tenant_id == tenant_id))).scalars().all()
    }
    zeilen = await svc.lade_zeilen(tenant_id=tenant_id, user_ids=user_ids, von=von, bis=bis)
    vortraege = await svc.lade_vortraege(tenant_id=tenant_id, user_ids=user_ids, von=von)
    feiertage = await SollArbeitszeitService(db).lade_feiertage(tenant_id=tenant_id)
    plan = await berechne_plan_soll(db, tenant_id=tenant_id, mitarbeiter=mitarbeiter, von=von, bis=bis)
    konten = await lade_konten_rueckstellungen(db, tenant_id=tenant_id, user_ids=user_ids, bis=bis)

    zb_rows = [
        b
        for b in (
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
        if b.user_id in allowed_uid_set
    ]

    at_by_user: Dict[UUID, list] = {uid: [] for uid in user_ids}
    at_by_user_month: Dict[tuple[UUID, str], Dict[str, float]] = {}
    for z in zeilen:
        at_by_user.setdefault(z.user_id, []).append(z)
        mk = z.tag.strftime("%Y-%m")
        bucket = at_by_user_month.setdefault((z.user_id, mk), {"soll": 0.0, "ist": 0.0})
        bucket["soll"] += float(z.soll_stunden or 0)
        bucket["ist"] += float(getattr(z, "netto_gerundet_sek", 0) or 0) / 3600.0

    zb_by_user: Dict[UUID, Dict[str, float]] = {}
    zb_by_user_month: Dict[tuple[UUID, str], Dict[str, float]] = {}
    now_utc = datetime.now(timezone.utc)
    for b in zb_rows:
        end_dt = b.end_zeit or now_utc
        dur_h = max(0.0, (end_dt - b.start_zeit).total_seconds() / 3600.0)
        key_p = "produktiv" if bool(getattr(b, "ist_produktiv", True)) else "unproduktiv"
        for target in (
            zb_by_user.setdefault(b.user_id, {"auftrags_ist": 0.0, "produktiv": 0.0, "unproduktiv": 0.0}),
            zb_by_user_month.setdefault(
                (b.user_id, lokales_datum(b.start_zeit).strftime("%Y-%m")),
                {"auftrags_ist": 0.0, "produktiv": 0.0, "unproduktiv": 0.0},
            ),
        ):
            target["auftrags_ist"] += dur_h
            target[key_p] += dur_h

    monate = _monatsschluessel(von, bis)
    monat_acc: Dict[str, Dict[str, float]] = {mk: _leere_kpi() for mk in monate}
    kol_acc: Dict[Optional[UUID], Dict[str, Any]] = {}
    emp_items: List[Dict[str, Any]] = []

    tot_kal = tot_ist = tot_auf = tot_prod = tot_unprod = 0.0
    tot_zk_h = tot_zk_eur = tot_url_tage = tot_url_eur = 0.0

    for emp in mitarbeiter:
        emp_zeilen = at_by_user.get(emp.id, [])
        kz = werte_mitarbeiter_aus(
            zeilen=emp_zeilen,
            mitarbeiter=emp,
            feiertage=feiertage,
            vortrag_stunden=vortraege.get(emp.id, Decimal("0.00")),
            schutz=None,
        ).kennzahlen

        kal_h = float(kz.soll_stunden)
        ist_h = float(kz.ist_stunden)
        plan_h = plan["user_total"][emp.id]["plan"]
        zb_emp = zb_by_user.get(emp.id, {"auftrags_ist": 0.0, "produktiv": 0.0, "unproduktiv": 0.0})
        auf_h = zb_emp["auftrags_ist"]
        prod_h = zb_emp["produktiv"]
        unprod_h = zb_emp["unproduktiv"]

        korr = float(konten["ueberstunden_korrektur"].get(emp.id, Decimal("0.00")))
        zk_saldo = round(float(kz.kumulativ_saldo_stunden) + korr, 2)
        url_tage = konten["urlaub_rest_tage"].get(emp.id, 0.0)
        satz = float(emp.stundenlohn_eur or 0) if emp.stundenlohn_eur is not None else 22.0
        soll_tage = [float(z.soll_stunden) for z in emp_zeilen if float(z.soll_stunden or 0) > 0]
        tages_h = (sum(soll_tage) / len(soll_tage)) if soll_tage else 8.0
        zk_eur = round(max(0.0, zk_saldo) * satz, 2) if show_finance else None
        url_eur = round(max(0.0, url_tage) * tages_h * satz, 2) if show_finance else None

        emp_items.append(
            {
                "user_id": str(emp.id),
                "name": anzeige_name(emp),
                "personalnummer": emp.personalnummer,
                "kolonne_name": kol_map.get(emp.kolonne_id) if emp.kolonne_id else None,
                "kalender_soll_stunden": round(kal_h, 2),
                "plan_soll_stunden": round(plan_h, 2),
                "stempel_ist_stunden": round(ist_h, 2),
                "plan_ist_abweichung_stunden": round(ist_h - plan_h, 2),
                "produktiv_stunden": round(prod_h, 2),
                "unproduktiv_stunden": round(unprod_h, 2),
                "produktivitaets_quote_prozent": round((prod_h / auf_h) * 100.0, 1) if auf_h > 0 else 100.0,
                "zeitkonto_saldo_stunden": zk_saldo,
                "zeitkonto_rueckstellung_eur": zk_eur,
                "urlaub_rest_tage": url_tage,
                "urlaub_rueckstellung_eur": url_eur,
            }
        )

        tot_kal += kal_h
        tot_ist += ist_h
        tot_auf += auf_h
        tot_prod += prod_h
        tot_unprod += unprod_h
        tot_zk_h += zk_saldo
        tot_url_tage += url_tage
        if show_finance:
            tot_zk_eur += zk_eur or 0.0
            tot_url_eur += url_eur or 0.0

        kid = emp.kolonne_id
        ka = kol_acc.setdefault(
            kid,
            {"name": kol_map.get(kid) if kid else "Ohne Kolonne", "ma": 0, **_leere_kpi()},
        )
        ka["ma"] += 1
        ka["kalender_soll"] += kal_h
        ka["plan_soll"] += plan_h
        ka["stempel_ist"] += ist_h
        ka["auftrags_ist"] += auf_h
        ka["produktiv"] += prod_h
        ka["unproduktiv"] += unprod_h

        for mk in monate:
            ma = monat_acc[mk]
            at_m = at_by_user_month.get((emp.id, mk), {"soll": 0.0, "ist": 0.0})
            zb_m = zb_by_user_month.get((emp.id, mk), {"auftrags_ist": 0.0, "produktiv": 0.0, "unproduktiv": 0.0})
            ma["kalender_soll"] += at_m["soll"]
            ma["stempel_ist"] += at_m["ist"]
            ma["plan_soll"] += plan["user_month"].get((emp.id, mk), {}).get("plan", 0.0)
            ma["auftrags_ist"] += zb_m["auftrags_ist"]
            ma["produktiv"] += zb_m["produktiv"]
            ma["unproduktiv"] += zb_m["unproduktiv"]

    kolonnen_liste = [
        {
            "kolonne_id": str(kid) if kid else None,
            "name": ka["name"],
            "mitarbeiter_anzahl": ka["ma"],
            "kalender_soll_stunden": round(ka["kalender_soll"], 2),
            "plan_soll_stunden": round(ka["plan_soll"], 2),
            "stempel_ist_stunden": round(ka["stempel_ist"], 2),
            "plan_ist_abweichung_stunden": round(ka["stempel_ist"] - ka["plan_soll"], 2),
            "plan_erfuellung_prozent": round((ka["stempel_ist"] / ka["plan_soll"]) * 100.0, 1) if ka["plan_soll"] > 0 else None,
            "auftrags_ist_stunden": round(ka["auftrags_ist"], 2),
            "produktiv_stunden": round(ka["produktiv"], 2),
            "unproduktiv_stunden": round(ka["unproduktiv"], 2),
            "produktivitaets_quote_prozent": round((ka["produktiv"] / ka["auftrags_ist"]) * 100.0, 1) if ka["auftrags_ist"] > 0 else 100.0,
        }
        for kid, ka in sorted(kol_acc.items(), key=lambda x: x[1]["name"])
    ]

    monatsverlauf = [
        {
            "monat": mk,
            "kalender_soll_stunden": round(ma["kalender_soll"], 2),
            "plan_soll_stunden": round(ma["plan_soll"], 2),
            "stempel_ist_stunden": round(ma["stempel_ist"], 2),
            "plan_ist_abweichung_stunden": round(ma["stempel_ist"] - ma["plan_soll"], 2),
            "produktiv_stunden": round(ma["produktiv"], 2),
            "unproduktiv_stunden": round(ma["unproduktiv"], 2),
            "produktivitaets_quote_prozent": round((ma["produktiv"] / ma["auftrags_ist"]) * 100.0, 1) if ma["auftrags_ist"] > 0 else 100.0,
        }
        for mk, ma in sorted(monat_acc.items())
    ]

    auswahl = [
        {"user_id": str(m.id), "name": anzeige_name(m), "personalnummer": m.personalnummer}
        for m in await svc.lade_mitarbeiter(tenant_id=tenant_id, current_user=current_user)
    ]
    plan_ges = plan["plan_gesamt"]
    return {
        "zeitraum": {"von": von.isoformat(), "bis": bis.isoformat()},
        "finanzen_sichtbar": show_finance,
        "auswaehlbare_mitarbeiter": auswahl,
        "uebersicht": {
            "mitarbeiter_anzahl": len(mitarbeiter),
            "mitarbeiter_aktiv": sum(1 for m in mitarbeiter if m.is_active),
            "kalender_soll_stunden": round(tot_kal, 2),
            "plan_soll_stunden": plan_ges,
            "einsatz_plan_stunden": plan["einsatz_gesamt"],
            "schicht_plan_stunden": plan["schicht_gesamt"],
            "stempel_ist_stunden": round(tot_ist, 2),
            "plan_ist_abweichung_stunden": round(tot_ist - plan_ges, 2),
            "plan_erfuellung_prozent": round((tot_ist / plan_ges) * 100.0, 1) if plan_ges > 0 else None,
            "auftrags_ist_stunden": round(tot_auf, 2),
            "produktiv_stunden": round(tot_prod, 2),
            "unproduktiv_stunden": round(tot_unprod, 2),
            "produktivitaets_quote_prozent": round((tot_prod / tot_auf) * 100.0, 1) if tot_auf > 0 else 100.0,
            "zeitkonto_saldo_stunden": round(tot_zk_h, 2),
            "zeitkonto_rueckstellung_eur": round(tot_zk_eur, 2) if show_finance else None,
            "urlaub_rest_tage": round(tot_url_tage, 1),
            "urlaub_rueckstellung_eur": round(tot_url_eur, 2) if show_finance else None,
            "rueckstellung_gesamt_eur": round(tot_zk_eur + tot_url_eur, 2) if show_finance else None,
        },
        "kolonnen": kolonnen_liste,
        "monatsverlauf": monatsverlauf,
        "mitarbeiter": emp_items,
    }


def export_betriebsstatistik(daten: Dict[str, Any], fmt: str) -> bytes:
    """Exportiert die Betriebsstatistik in CSV, XLSX oder PDF."""
    show_finance = bool(daten.get("finanzen_sichtbar"))
    headers = [
        "Mitarbeiter", "Kolonne", "Kal.-Soll", "Plan-Soll", "Stempel-Ist",
        "Abweichung", "Produktiv %", "Zeitkonto (h)", "Urlaub (T)",
    ]
    widths = [120, 88, 62, 62, 66, 66, 66, 70, 62]
    if show_finance:
        headers.append("Rueckstellung EUR")
        widths = [108, 78, 56, 56, 60, 60, 60, 64, 56, 86]

    rows: List[List[Any]] = []
    for r in daten.get("mitarbeiter", []):
        row: List[Any] = [
            r["name"],
            r["kolonne_name"] or "-",
            r["kalender_soll_stunden"],
            r["plan_soll_stunden"],
            r["stempel_ist_stunden"],
            r["plan_ist_abweichung_stunden"],
            r["produktivitaets_quote_prozent"],
            r["zeitkonto_saldo_stunden"],
            r["urlaub_rest_tage"],
        ]
        if show_finance:
            row.append(round((r["zeitkonto_rueckstellung_eur"] or 0.0) + (r["urlaub_rueckstellung_eur"] or 0.0), 2))
        rows.append(row)

    u = daten.get("uebersicht") or {}
    fussnote = (
        f"Gesamt Plan-SOLL: {u.get('plan_soll_stunden', 0)}h vs. Stempel-IST: {u.get('stempel_ist_stunden', 0)}h "
        f"| Produktivitaet: {u.get('produktivitaets_quote_prozent', 100.0)}%"
    )
    if fmt == "csv":
        return csv_bytes(headers, rows, fussnote)
    if fmt == "xlsx":
        return xlsx_bytes("Betriebsstatistik", headers, rows, fussnote)
    return pdf_bytes(
        "TimeStamps Betriebsstatistik",
        f"Zeitraum: {daten['zeitraum']['von']} bis {daten['zeitraum']['bis']}",
        headers,
        widths,
        rows,
        fussnote,
    )
