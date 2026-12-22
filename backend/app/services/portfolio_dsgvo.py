"""Auswertungs-Portfolio 5: DSGVO-Konformitaetsauswertung (Art. 7, 17, 33/34, Fotos, PIN, Aufbewahrung)."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from typing import Any, Dict, List, Optional, Sequence
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import TokenPayload
from app.models.data_breach import DataBreach
from app.models.gps_consent import GPSConsent
from app.models.mitarbeiter import Mitarbeiter
from app.models.monitor_geraet import MonitorGeraet
from app.models.tenant_settings import TenantSettings
from app.services.analytics_auswertung import anzeige_name
from app.services.portfolio_common import BERLIN_TZ
from app.services.tabellen_export import csv_bytes, pdf_bytes

ART17_FRIST_TAGE = 30
ART33_FRIST_STUNDEN = 72
RETENTION_HINWEIS_TAGE = 1095  # 3 Jahre Regelverjaehrung (§ 195 BGB) als Pruefschwelle


def _utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _eval_gps(
    aktive: List[Mitarbeiter], consents: List[GPSConsent], settings: Optional[TenantSettings]
) -> Dict[str, Any]:
    addon = bool(getattr(settings, "gps_addon_aktiv", False))
    modus = str(getattr(settings, "gps_modus", "optional") or "optional")
    latest_by_user: Dict[UUID, GPSConsent] = {}
    for c in sorted(consents, key=lambda x: _utc(x.gegeben_am) or datetime.min.replace(tzinfo=timezone.utc), reverse=True):
        latest_by_user.setdefault(c.user_id, c)

    erteilt = widerrufen = verweigert = ohne = 0
    fehlende: List[Dict[str, Any]] = []
    for emp in aktive:
        c = latest_by_user.get(emp.id)
        if c is None:
            ohne += 1
            fehlende.append({"user_id": str(emp.id), "name": anzeige_name(emp)})
        elif c.widerrufen_am is not None:
            widerrufen += 1
        elif not c.consent_given:
            verweigert += 1
        else:
            erteilt += 1

    total = len(aktive)
    quote = round((erteilt / total) * 100.0, 1) if total > 0 else 100.0
    if not addon:
        status = "gruen"
        hinweis = "GPS-Add-on deaktiviert; keine aktive GPS-Einwilligungspflicht."
    elif modus == "pflicht" and (ohne + widerrufen + verweigert) > 0:
        status = "rot"
        hinweis = f"{ohne + widerrufen + verweigert} aktive Mitarbeiter ohne gueltige GPS-Einwilligung bei Pflicht-Modus."
    elif ohne > 0 or widerrufen > 0:
        status = "gelb"
        hinweis = f"{ohne} ohne Einwilligung, {widerrufen} widerrufen (GPS-Modus: {modus})."
    else:
        status = "gruen"
        hinweis = "Alle aktiven Mitarbeiter haben eine gueltige GPS-Einwilligung."

    return {
        "data": {
            "aktive_mitarbeiter": total,
            "gps_addon_aktiv": addon,
            "gps_modus": modus,
            "erteilt_aktiv": erteilt,
            "widerrufen": widerrufen,
            "verweigert": verweigert,
            "ohne_einwilligung": ohne,
            "quote_prozent": quote,
            "fehlende_mitarbeiter": fehlende[:50],
        },
        "kat": {
            "kategorie": "GPS-Einwilligungen",
            "artikel": "Art. 7 DSGVO",
            "status": status,
            "kennzahl": f"{erteilt}/{total} ({quote}%)" if addon else "Add-on aus",
            "zielwert": "100%" if addon else "n/a",
            "problem_anzahl": (ohne + widerrufen + verweigert) if addon else 0,
            "hinweis": hinweis,
        },
    }


def _eval_art17(rows: Sequence[Any], ref_dt: datetime) -> Dict[str, Any]:
    gesamt = len(rows)
    abgeschlossen = offen = ueberfaellig = 0
    offene_details: List[Dict[str, Any]] = []
    for r in rows:
        st = str(r.status or "").lower()
        req_dt = _utc(r.requested_at) or ref_dt
        tage_offen = max(0, (ref_dt - req_dt).days)
        ist_offen = st == "pending" or (st == "approved" and r.executed_at is None)
        if ist_offen:
            offen += 1
            overdue = tage_offen > ART17_FRIST_TAGE
            if overdue:
                ueberfaellig += 1
            offene_details.append(
                {
                    "id": str(r.id),
                    "user_id": str(r.user_id) if r.user_id else None,
                    "status": r.status,
                    "requested_at": req_dt.isoformat(),
                    "tage_offen": tage_offen,
                    "rest_tage": max(0, ART17_FRIST_TAGE - tage_offen),
                    "ueberfaellig": overdue,
                }
            )
        else:
            abgeschlossen += 1

    status = "rot" if ueberfaellig > 0 else ("gelb" if offen > 0 else "gruen")
    hinweis = (
        f"{ueberfaellig} Loeschantrag/Loeschantraege ueber 30-Tage-Frist!"
        if ueberfaellig > 0
        else (f"{offen} offene(r) Loeschantrag/Loeschantraege in Frist." if offen > 0 else "Keine offenen Loeschantraege.")
    )
    return {
        "data": {
            "gesamt": gesamt,
            "offen": offen,
            "ueberfaellig_30_tage": ueberfaellig,
            "abgeschlossen": abgeschlossen,
            "frist_tage": ART17_FRIST_TAGE,
            "offene_details": offene_details[:50],
        },
        "kat": {
            "kategorie": "Loeschantraege (Art. 17)",
            "artikel": "Art. 17 / 12 Abs. 3 DSGVO",
            "status": status,
            "kennzahl": f"{offen} offen, {ueberfaellig} ueberfaellig",
            "zielwert": "<= 30 Tage",
            "problem_anzahl": ueberfaellig,
            "hinweis": hinweis,
        },
    }


def _eval_breaches(breaches: Sequence[DataBreach], ref_dt: datetime) -> Dict[str, Any]:
    gesamt = len(breaches)
    offen = frist_72h = high_no_subj = 0
    offene_details: List[Dict[str, Any]] = []
    for b in breaches:
        st_l = str(b.status or "").lower()
        risk_l = str(b.risk_level or "unknown").lower()
        if st_l in ("closed", "remediated", "documented"):
            continue
        offen += 1
        rep_dt = _utc(b.reported_at) or ref_dt
        deadline = _utc(b.notification_deadline) or (rep_dt + timedelta(hours=ART33_FRIST_STUNDEN))
        auth_done = b.authority_notified_at is not None or st_l in (
            "authority_notified", "subjects_notified", "notification_done"
        )
        overdue = risk_l != "low" and not auth_done and ref_dt > deadline
        if overdue:
            frist_72h += 1
        # Eine gescheiterte Zustellung ist keine Information der Betroffenen
        subj_done = st_l == "subjects_notified" or any(
            str(n.get("notified_entity", "")).lower() in ("user", "data_subjects", "subjects")
            and str(n.get("status", "")).upper() != "FAILED"
            for n in (b.notifications or [])
            if isinstance(n, dict)
        )
        if risk_l in ("high", "critical") and not subj_done:
            high_no_subj += 1
        offene_details.append(
            {
                "id": str(b.id),
                "status": b.status,
                "risk_level": b.risk_level,
                "reported_at": rep_dt.isoformat(),
                "notification_deadline": deadline.isoformat(),
                "stunden_bis_frist": round((deadline - ref_dt).total_seconds() / 3600.0, 1),
                "frist_ueberschritten": overdue,
            }
        )

    status = "rot" if (frist_72h > 0 or high_no_subj > 0) else ("gelb" if offen > 0 else "gruen")
    hinweis = (
        f"{frist_72h}x 72h-Meldefrist ueberschritten, {high_no_subj}x Art.-34-Betroffeneninfo offen."
        if status == "rot"
        else (f"{offen} offene(r) Vorfall/Vorfaelle in Bearbeitung." if offen > 0 else "Keine offenen Datenschutzvorfaelle.")
    )
    return {
        "data": {
            "gesamt": gesamt,
            "offen": offen,
            "frist_72h_ueberschritten": frist_72h,
            "hohes_risiko_ohne_betroffenen_info": high_no_subj,
            "frist_stunden": ART33_FRIST_STUNDEN,
            "offene_details": offene_details[:50],
        },
        "kat": {
            "kategorie": "Datenpannen (Art. 33/34)",
            "artikel": "Art. 33 / 34 DSGVO",
            "status": status,
            "kennzahl": f"{offen} offen, {frist_72h} >72h",
            "zielwert": "<= 72h Meldung",
            "problem_anzahl": frist_72h + high_no_subj,
            "hinweis": hinweis,
        },
    }


def _eval_fotos(aktive: List[Mitarbeiter]) -> Dict[str, Any]:
    mit_foto = [m for m in aktive if getattr(m, "foto_storage_key", None)]
    mit_consent = [m for m in mit_foto if getattr(m, "foto_einwilligung_am", None) is not None]
    ohne = [m for m in mit_foto if getattr(m, "foto_einwilligung_am", None) is None]
    total = len(mit_foto)
    quote = round((len(mit_consent) / total) * 100.0, 1) if total > 0 else 100.0
    status = "rot" if ohne else "gruen"
    return {
        "data": {
            "mitarbeiter_mit_foto": total,
            "mit_einwilligung": len(mit_consent),
            "ohne_einwilligung": len(ohne),
            "quote_prozent": quote,
            "fehlende_nachweise": [{"user_id": str(m.id), "name": anzeige_name(m)} for m in ohne[:50]],
        },
        "kat": {
            "kategorie": "Foto-Einwilligungen",
            "artikel": "Art. 6 Abs. 1 lit. a DSGVO",
            "status": status,
            "kennzahl": f"{len(mit_consent)}/{total} ({quote}%)" if total else "Keine Fotos",
            "zielwert": "100%",
            "problem_anzahl": len(ohne),
            "hinweis": f"{len(ohne)} Profilfoto(s) ohne dokumentierte Einwilligung." if ohne else "Alle Profilfotos durch Einwilligung gedeckt.",
        },
    }


def _eval_monitor_pin(
    geraete: Sequence[MonitorGeraet], settings: Optional[TenantSettings], ref_dt: datetime
) -> Dict[str, Any]:
    pin_gesetzt = bool(getattr(settings, "monitor_pin_hash", None))
    aktiv = abgelaufen = ohne_ablauf = ungenutzt_90 = 0
    for g in geraete:
        if not g.is_active:
            continue
        exp = _utc(g.expires_at)
        if exp is None:
            ohne_ablauf += 1
            aktiv += 1
        elif exp <= ref_dt:
            abgelaufen += 1
        else:
            aktiv += 1
        last = _utc(g.letzter_zugriff) or _utc(g.created_at) or ref_dt
        if (ref_dt - last).days > 90:
            ungenutzt_90 += 1

    if aktiv > 0 and not pin_gesetzt:
        status = "rot"
        hinweis = f"{aktiv} aktive(r) Zweitmonitor(e) ohne Mandanten-Entsperr-PIN!"
    elif abgelaufen > 0 or ungenutzt_90 > 0 or ohne_ablauf > 0:
        status = "gelb"
        hinweis = f"Hygiene pruefen: {abgelaufen} abgelaufen, {ohne_ablauf} ohne Ablaufdatum, {ungenutzt_90} >90 Tage ungenutzt."
    else:
        status = "gruen"
        hinweis = "Zweitmonitor-PIN und Geraete-Laufzeiten sauber." if geraete else "Kein Zweitmonitor registriert."

    return {
        "data": {
            "pin_gesetzt": pin_gesetzt,
            "geraete_gesamt": len(geraete),
            "geraete_aktiv": aktiv,
            "geraete_abgelaufen": abgelaufen,
            "geraete_ohne_ablaufdatum": ohne_ablauf,
            "ungenutzt_ueber_90_tage": ungenutzt_90,
            "hinweis": hinweis,
        },
        "kat": {
            "kategorie": "Zweitmonitor-PIN & Geraete",
            "artikel": "Art. 32 DSGVO (TOM)",
            "status": status,
            "kennzahl": f"PIN {'ja' if pin_gesetzt else 'nein'} | {aktiv} aktiv",
            "zielwert": "PIN + Ablaufdatum",
            "problem_anzahl": (aktiv if not pin_gesetzt else 0) + abgelaufen + ungenutzt_90,
            "hinweis": hinweis,
        },
    }


def _eval_aufbewahrung(
    alle_ma: Sequence[Mitarbeiter], settings: Optional[TenantSettings], ref_date: date
) -> Dict[str, Any]:
    gps_ret = int(getattr(settings, "gps_retention_days", 90) or 90)
    addon = bool(getattr(settings, "gps_addon_aktiv", False))
    ausgetretene = [m for m in alle_ma if m.austrittsdatum is not None and m.austrittsdatum <= ref_date]
    prueffaelle: List[Dict[str, Any]] = []
    fehler = 0
    for m in ausgetretene:
        pseudonym = str(m.email or "").startswith(("gelöscht_", "geloescht_", "deleted_"))
        tage = (ref_date - m.austrittsdatum).days
        if m.is_active and m.austrittsdatum < ref_date:
            fehler += 1
            prueffaelle.append(
                {
                    "user_id": str(m.id),
                    "name": anzeige_name(m),
                    "austrittsdatum": m.austrittsdatum.isoformat(),
                    "tage_seit_austritt": tage,
                    "grund": "Ausgeschiedener Mitarbeiter noch aktiv",
                }
            )
        elif tage > RETENTION_HINWEIS_TAGE and not pseudonym:
            fehler += 1
            prueffaelle.append(
                {
                    "user_id": str(m.id),
                    "name": anzeige_name(m),
                    "austrittsdatum": m.austrittsdatum.isoformat(),
                    "tage_seit_austritt": tage,
                    "grund": "Austritt > 3 Jahre ohne Pseudonymisierung/Pruefung",
                }
            )

    gps_hinweis = addon and gps_ret > 180
    status = "rot" if any(m.is_active and m.austrittsdatum < ref_date for m in ausgetretene) else (
        "gelb" if (fehler > 0 or gps_hinweis) else "gruen"
    )
    return {
        "data": {
            "gps_retention_days": gps_ret,
            "ausgetretene_gesamt": len(ausgetretene),
            "ausgetreten_ueber_3_jahre_aktiv_oder_unpseudonymisiert": fehler,
            "prueffaelle": prueffaelle[:50],
        },
        "kat": {
            "kategorie": "Aufbewahrungsfristen",
            "artikel": "Art. 5 Abs. 1 lit. e DSGVO",
            "status": status,
            "kennzahl": f"{fehler} Prueffaelle | GPS {gps_ret}d",
            "zielwert": "0 Altlasten",
            "problem_anzahl": fehler + (1 if gps_hinweis else 0),
            "hinweis": f"{fehler} ausgeschiedene Mitarbeiter zu pruefen; GPS-Speicherdauer {gps_ret} Tage.",
        },
    }


async def lade_dsgvo_konformitaet(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    current_user: TokenPayload,
    stichtag: Optional[date] = None,
) -> Dict[str, Any]:
    """Erstellt die vollstaendige DSGVO-Konformitaetsauswertung fuer den Mandanten."""
    _ = current_user
    heute = datetime.now(BERLIN_TZ).date()
    ref_date = stichtag or heute
    ref_dt = datetime.now(timezone.utc) if stichtag is None else datetime.combine(stichtag, time(23, 59, 59), tzinfo=timezone.utc)

    alle_ma = list((await db.execute(select(Mitarbeiter).where(Mitarbeiter.tenant_id == tenant_id))).scalars().all())
    aktive_ma = [m for m in alle_ma if m.is_active]
    settings = (await db.execute(select(TenantSettings).where(TenantSettings.tenant_id == tenant_id))).scalars().first()
    consents = list((await db.execute(select(GPSConsent).where(GPSConsent.tenant_id == tenant_id))).scalars().all())
    del_rows = (
        await db.execute(
            text(
                "SELECT id, user_id, requested_at, status, admin_decision_at, executed_at "
                "FROM deletion_requests WHERE tenant_id = :tenant_id"
            ),
            {"tenant_id": str(tenant_id)},
        )
    ).fetchall()
    breaches = list((await db.execute(select(DataBreach).where(DataBreach.tenant_id == tenant_id))).scalars().all())
    geraete = list((await db.execute(select(MonitorGeraet).where(MonitorGeraet.tenant_id == tenant_id))).scalars().all())

    b_gps = _eval_gps(aktive_ma, consents, settings)
    b_art17 = _eval_art17(del_rows, ref_dt)
    b_art33 = _eval_breaches(breaches, ref_dt)
    b_foto = _eval_fotos(aktive_ma)
    b_pin = _eval_monitor_pin(geraete, settings, ref_dt)
    b_ret = _eval_aufbewahrung(alle_ma, settings, ref_date)

    kategorien = [b["kat"] for b in (b_gps, b_art17, b_art33, b_foto, b_pin, b_ret)]
    n_gruen = sum(1 for k in kategorien if k["status"] == "gruen")
    n_gelb = sum(1 for k in kategorien if k["status"] == "gelb")
    n_rot = sum(1 for k in kategorien if k["status"] == "rot")
    ampel = "rot" if n_rot > 0 else ("gelb" if n_gelb > 0 else "gruen")
    score = round(((n_gruen + 0.5 * n_gelb) / len(kategorien)) * 100.0, 1)

    return {
        "stichtag": ref_date.isoformat(),
        "ampel": ampel,
        "score_prozent": score,
        "gps_einwilligungen": b_gps["data"],
        "loeschantraege_art17": b_art17["data"],
        "vorfaelle_art33_34": b_art33["data"],
        "foto_einwilligungen": b_foto["data"],
        "zweitmonitor_pin_hygiene": b_pin["data"],
        "aufbewahrungsfristen": b_ret["data"],
        "kategorien": kategorien,
        "summe": {
            "kategorien_gesamt": len(kategorien),
            "gruen": n_gruen,
            "gelb": n_gelb,
            "rot": n_rot,
            "offene_risiken": sum(k["problem_anzahl"] for k in kategorien),
        },
    }


def export_dsgvo_konformitaet(daten: Dict[str, Any], fmt: str) -> bytes:
    """Exportiert den DSGVO-Konformitaetsbericht in CSV oder PDF."""
    headers = ["Pruefbereich", "DSGVO-Artikel", "Status", "Kennzahl", "Zielwert", "Offene Probleme", "Hinweis"]
    rows = [
        [k["kategorie"], k["artikel"], k["status"].upper(), k["kennzahl"], k["zielwert"], k["problem_anzahl"], k["hinweis"]]
        for k in daten.get("kategorien", [])
    ]
    fussnote = f"Stichtag: {daten['stichtag']} | Gesamt-Ampel: {daten['ampel'].upper()} ({daten['score_prozent']}%)."
    if fmt == "csv":
        return csv_bytes(headers, rows, fussnote)
    return pdf_bytes(
        "TimeStamps DSGVO-Konformitaetsbericht",
        f"Stichtag: {daten['stichtag']} | Ampel: {daten['ampel'].upper()} | Score: {daten['score_prozent']}%",
        headers,
        [118, 108, 52, 110, 78, 62, 240],
        rows,
        fussnote,
    )
