"""
TimeStamps Backend - GoBD Verfahrensdokumentation & BetrVG §87 Generator (Wave 8A).

Erzeugt auf Knopfdruck eine strukturierte, datengetriebene Verfahrensdokumentation
aus der tatsaechlichen Mandanten-Konfiguration (keine Rechtsberatung, keine pauschalen
Zertifizierungs-Versprechen: offene betriebliche/rechtliche Klaerungspunkte werden
explizit als Checkliste ausgegeben).
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List
from uuid import UUID

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.arbeitszeitkalender import Arbeitszeitkalender
from app.models.mitarbeiter import Mitarbeiter
from app.models.tenant import Tenant, TenantSettings
from app.services.bmf_sync import aktualitaet_pruefen
from app.services.milog_service import pruefe_mindestlohn_aktualitaet

OPEN_SOURCE_CONTRIBUTION_URL = "https://github.com/Ralle1976/timestamps"


def _fmt_interval_min(val: Any) -> int:
    if val is None:
        return 30
    total = getattr(val, "total_seconds", None)
    if callable(total):
        return int(total() // 60)
    return 30


def _fmt_time(val: Any) -> str:
    if val is None:
        return "12:30"
    fmt = getattr(val, "strftime", None)
    return fmt("%H:%M") if callable(fmt) else str(val)


def _fmt_bmf_stand(bmf: Dict[str, Any]) -> str:
    """Tabellenstand mit Zustand; ist keiner geladen, bleibt nur der Hinweis."""
    if not bmf["stand_jahr"]:
        return f"kein Tabellenstand geladen - {bmf['hinweis']}"
    text = (
        f"Stand vom {bmf['bmf_schreiben_datum']} (gültig ab {bmf['gueltig_ab']}), "
        f"Zustand `{bmf['status']}` - {bmf['hinweis']}"
    )
    if bmf.get("fallback"):
        # fuer den Pruefer kein gewoehlicher unbestaetigter Stand: die Bestaetigungen waren nicht lesbar
        text += " Registry nicht lesbar - Bestätigungen konnten nicht geprüft werden."
    return text


async def _audit_health_snapshot(db: AsyncSession, tenant_id: UUID) -> Dict[str, Any]:
    try:
        res = await db.execute(
            text(
                """
                SELECT total_entries, valid_entries, invalid_entries, integrity_percentage
                FROM audit_log_health_check(:tenant_id)
                """
            ),
            {"tenant_id": tenant_id},
        )
        row = res.mappings().first()
        if row:
            return {
                "status": "ok" if int(row["invalid_entries"]) == 0 else "abweichung",
                "total_entries": int(row["total_entries"]),
                "valid_entries": int(row["valid_entries"]),
                "invalid_entries": int(row["invalid_entries"]),
                "integrity_percentage": float(row["integrity_percentage"]),
            }
    except Exception:
        pass
    return {
        "status": "nicht_geprueft",
        "total_entries": 0,
        "valid_entries": 0,
        "invalid_entries": 0,
        "integrity_percentage": None,
    }


async def erstelle_verfahrensdokumentation(
    db: AsyncSession, tenant_id: UUID
) -> Dict[str, Any]:
    """Erstellt eine nachvollziehbare GoBD-/DSGVO-/BetrVG-Systembeschreibung fuer den Mandanten."""
    tenant = (
        await db.execute(select(Tenant).where(Tenant.id == tenant_id))
    ).scalar_one_or_none()
    ts = (
        await db.execute(select(TenantSettings).where(TenantSettings.tenant_id == tenant_id))
    ).scalar_one_or_none()
    kalender = (
        await db.execute(
            select(Arbeitszeitkalender).where(Arbeitszeitkalender.tenant_id == tenant_id)
        )
    ).scalar_one_or_none()
    rollen_rows = (
        await db.execute(
            select(Mitarbeiter.rolle, func.count(Mitarbeiter.id))
            .where(Mitarbeiter.tenant_id == tenant_id, Mitarbeiter.is_active.is_(True))
            .group_by(Mitarbeiter.rolle)
        )
    ).all()
    rollen_zaehler = {str(r): int(cnt) for r, cnt in rollen_rows}

    audit_health = await _audit_health_snapshot(db, tenant_id)
    mindestlohn_wert = (
        ts.mindestlohn_eur
        if ts is not None and ts.mindestlohn_eur is not None
        else settings.DEFAULT_MINDESTLOHN_EUR
    )
    milog_check = pruefe_mindestlohn_aktualitaet(Decimal(str(mindestlohn_wert)))
    bmf_check = await aktualitaet_pruefen(db, tenant_id)

    pause_auto = bool(ts.pause_automatisch) if ts is not None else False
    rundung = ts.rundung if ts is not None else "5_min"
    zeitzone = ts.arbzg_zeitzone if ts is not None else "Europe/Berlin"
    drift_warn = ts.clock_drift_warn_sec if ts is not None else 120
    drift_block = ts.clock_drift_block_sec if ts is not None else 600
    gps_modus = ts.gps_modus if ts is not None else "optional"
    gps_aktiv = bool(ts.gps_addon_aktiv) if ts is not None else False
    gps_retention = ts.gps_retention_days if ts is not None else 90

    offene_punkte: List[str] = [
        "Betriebsrat / Mitbestimmung (§ 87 Abs. 1 Nr. 6 BetrVG): Technische Parameter dieser Dokumentation in eine betriebliche Vereinbarung uebernehmen.",
        "Automatischer Pausenabzug (BAG, Urt. v. 12.02.2025 - 5 AZR 51/24): Ein automatischer Systemabzug beweist gerichtlich nicht, dass eine Pause tatsaechlich gewaehrt wurde. Arbeitsorganisation und Korrekturantraege bei durchgearbeiteten Pausen muessen gelebt werden.",
        "DATEV / Lohn-Schnittstellen: Lokale Generatoren (LODAS/LuG/DACH-CSV) liegen vor; eine formale DATEV-Systempartner-Zertifizierung bzw. automatisierte eAU-Rueckmeldung der Krankenkassen ist derzeit noch nicht abgeschlossen.",
        "BMAS-Arbeitszeitgesetz-Reform (§ 16 ArbZG Entwurfsstand): Politische Uebergangsfristen, Ausnahmen fuer leitende Angestellte und moegliche Woechentliche-Hoechstarbeitszeit-Modelle koennen zukuenftige Anpassungen erfordern.",
        "Aufbewahrung & Datensicherung (GoBD / § 147 AO / § 257 HGB): Bei Self-Hosting liegt die 10-jaehrige revisionssichere Archivierung und regelmaessige Restore-Probe in Verantwortung des Betreibers.",
    ]

    return {
        "dokument_typ": "GoBD-Verfahrensdokumentation & BetrVG-Systembeschreibung",
        "generiert_am_utc": datetime.now(timezone.utc).isoformat(),
        "keine_rechtsberatung": (
            "Diese automatisch aus den Live-Mandantendaten generierte technische Dokumentation "
            "ersetzt keine individuelle Steuer-, Arbeitsrechts- oder Datenschutzberatung."
        ),
        "mandant": {
            "id": str(tenant_id),
            "name": tenant.name if tenant else "Unbekannt",
            "slug": tenant.slug if tenant else "unbekannt",
            "branche_preset": ts.branche_preset if ts else "bau_handwerk",
            "aktive_mitarbeiter_nach_rolle": rollen_zaehler,
        },
        "revisionssicherheit_gobd": {
            "prinzip": "Append-Only mit Storno/Gegenbuchung und serverseitigem Zeitstempel (kein stilles Loeschen).",
            "hash_kette": "SHA-256 ueber audit_log (Vorwert + Sequenznummer + Zeitstempel).",
            "aenderungshistorie": "audit_change_history (PostgreSQL append-only Trigger + Valid-From Zeitscheiben).",
            "export_formate": ["GoBD Z1/Z2/Z3 ZIP (index.xml + CSV)", "DATEV LODAS / LuG", "DACH-CSV-Profile"],
            "audit_integritaet_live": audit_health,
            "korrektur_frist_tage": ts.erlaubte_edit_tage if ts is not None else 7,
        },
        "arbeitszeit_und_compliance": {
            "arbzg_auswertungszeitzone": zeitzone,
            "beginntag_prinzip": ts.beginntag_prinzip if ts is not None else "schichtbeginn",
            "rundungsregel": rundung,
            "soll_kalender": {
                "arbeitstage": kalender.arbeitstage if kalender else "mo,di,mi,do,fr",
                "soll_wochenstunden": str(kalender.soll_wochenstunden) if kalender else "40.00",
            },
            "pausen_automatik": {
                "aktiv": pause_auto,
                "dauer_minuten": _fmt_interval_min(ts.pause_dauer if ts else None),
                "platzierung": ts.pause_automatik_platzierung if ts else "mitte",
                "feste_uhrzeit": _fmt_time(ts.pause_automatik_uhrzeit if ts else None),
                "rechtsprechung_hinweis": (
                    "BAG 5 AZR 51/24 (12.02.2025): Ein automatischer Pausenabzug belegt nicht die "
                    "tatsaechliche Pausengewaehrung; Korrekturen/Overrides muessen im System jederzeit moeglich bleiben."
                ),
            },
            "clock_drift_policy": {
                "warn_sekunden": drift_warn,
                "block_sekunden": drift_block,
            },
            "milog_schwelle": milog_check,
            "bmf_vma_stand": bmf_check,
        },
        "datenschutz_dsgvo_betrvg": {
            "biometrie_kiosk": "Deaktiviert (Art. 9 DSGVO): Terminal nutzt PIN oder QR-Badge ohne Biometrie-Speicherung.",
            "gps_erfassung": {
                "addon_aktiv": gps_aktiv,
                "modus": gps_modus,
                "speicherdauer_tage": gps_retention,
                "prinzip": "Ausschliesslich punktuell beim Stempeln (kein dauerhaftes Bewegungs- oder Hintergrundtracking).",
            },
            "mfa_policy": {
                "pflicht_aktiv": bool(ts.mfa_pflicht_aktiv) if ts is not None else False,
                "alle_rollen": bool(ts.mfa_pflicht_alle_rollen) if ts is not None else False,
            },
            "dsgvo_loeschung": "Art.-17-Antrags- und Freigabeprozess mit GoBD-Aufbewahrungspruefung (/gdpr).",
        },
        "offene_klaerungspunkte": offene_punkte,
        "open_source_mitarbeit": {
            "projekt_url": OPEN_SOURCE_CONTRIBUTION_URL,
            "hinweis": (
                "Hinweise zu neuer Rechtsprechung, Tarifvertraegen oder Schnittstellen-Abweichungen "
                "koennen direkt per Issue oder Pull Request beigetragen werden."
            ),
        },
    }


def rendere_markdown(doku: Dict[str, Any]) -> str:
    """Rendert die strukturierte Verfahrensdokumentation als prueferlesbares Markdown."""
    m = doku["mandant"]
    gobd = doku["revisionssicherheit_gobd"]
    arb = doku["arbeitszeit_und_compliance"]
    dsgvo = doku["datenschutz_dsgvo_betrvg"]
    audit = gobd["audit_integritaet_live"]
    rollen = ", ".join(f"{k}: {v}" for k, v in sorted(m["aktive_mitarbeiter_nach_rolle"].items())) or "Keine"

    lines = [
        f"# {doku['dokument_typ']}",
        "",
        f"- **Mandant:** {m['name']} (`{m['slug']}` · Branchen-Preset: `{m['branche_preset']}`)",
        f"- **Generiert (UTC):** `{doku['generiert_am_utc']}`",
        f"- **Aktive Konten nach Rolle:** {rollen}",
        "",
        f"> **Transparenz-Hinweis:** {doku['keine_rechtsberatung']}",
        "",
        "## 1. Revisionssicherheit & GoBD (HGB § 257 / AO § 147)",
        f"- **Buchungsprinzip:** {gobd['prinzip']}",
        f"- **Hash-Verkettung:** {gobd['hash_kette']}",
        f"- **Änderungshistorie:** {gobd['aenderungshistorie']}",
        f"- **Prüfer- & Lohnexporte:** {', '.join(gobd['export_formate'])}",
        f"- **Live-Integrität Audit-Log:** Status `{audit['status']}` "
        f"({audit['valid_entries']}/{audit['total_entries']} gültig, ungültig: {audit['invalid_entries']})",
        "",
        "## 2. Arbeitszeitrecht, Pausen & Compliance-Parameter",
        f"- **ArbZG-Auswertungszeitzone:** `{arb['arbzg_auswertungszeitzone']}` (Beginntag-Prinzip: `{arb['beginntag_prinzip']}`)",
        f"- **Rundung:** `{arb['rundungsregel']}` · **Korrektur-Frist:** {gobd['korrektur_frist_tage']} Tage",
        f"- **Soll-Kalender:** `{arb['soll_kalender']['arbeitstage']}` · {arb['soll_kalender']['soll_wochenstunden']} h/Woche",
        f"- **Pausenautomatik:** `{'Aktiv' if arb['pausen_automatik']['aktiv'] else 'Aus'}` "
        f"({arb['pausen_automatik']['dauer_minuten']} Min., Platzierung `{arb['pausen_automatik']['platzierung']}`)",
        f"  - *{arb['pausen_automatik']['rechtsprechung_hinweis']}*",
        f"- **Clock-Drift-Policy:** Warnung ab `{arb['clock_drift_policy']['warn_sekunden']}` s, Block ab `{arb['clock_drift_policy']['block_sekunden']}` s",
        f"- **MiLoG-Prüfschwelle:** {arb['milog_schwelle']['konfiguriert_eur']} EUR/h "
        f"(DE-Referenz {arb['milog_schwelle']['gesetzliche_referenz_de_eur']} EUR/h)",
        f"- **BMF-VMA-Tabellenstand:** {_fmt_bmf_stand(arb['bmf_vma_stand'])}",
        "",
        "## 3. Datenschutz (DSGVO) & Mitbestimmung (BetrVG § 87)",
        f"- **Kiosk / Biometrie:** {dsgvo['biometrie_kiosk']}",
        f"- **GPS-Erfassung:** Add-on `{'Aktiv' if dsgvo['gps_erfassung']['addon_aktiv'] else 'Aus'}` "
        f"(Modus `{dsgvo['gps_erfassung']['modus']}`, Aufbewahrung {dsgvo['gps_erfassung']['speicherdauer_tage']} Tage) — {dsgvo['gps_erfassung']['prinzip']}",
        f"- **2FA/MFA-Policy:** Pflicht `{'Aktiv' if dsgvo['mfa_policy']['pflicht_aktiv'] else 'Optional'}`",
        f"- **Löschkonzept:** {dsgvo['dsgvo_loeschung']}",
        "",
        "## 4. Offene Klärungspunkte & ehrliche Systemgrenzen",
    ]
    for punkt in doku["offene_klaerungspunkte"]:
        lines.append(f"- {punkt}")
    lines.extend([
        "",
        "## 5. Open-Source-Mitarbeit & Wissensbeiträge",
        f"- {doku['open_source_mitarbeit']['hinweis']}",
        f"- Repository: {doku['open_source_mitarbeit']['projekt_url']}",
        "",
    ])
    return "\n".join(lines)
