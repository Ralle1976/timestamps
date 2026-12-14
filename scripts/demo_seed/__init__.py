"""Demo-Seed v3 (MS 11) — fachliche Stammdaten und Prozessdaten.

Der Basis-Seed (scripts/seed_demo.py) legt Mandant, Kolonnen, Mitarbeiter,
Auftraege, Zeiten und Antraege an. Dieses Paket ergaenzt die Bausteine, die
ein Verwaltungs-Cockpit und ein Nachkalkulations-Demo ausmachen:

- Qualifikationen, Qualifikations- und Mitarbeiteraetze (temporale Preise)
- Auftragspositionen (Leistungen)
- Abwesenheitsarten, Urlaubskonten und Betriebsferien (MS 12)
- Nachkorrektur-Antraege und Vier-Augen-Freigaben (MS 3, MS 4)
- Exportlauf und Audit-Chain (MS 5, GoBD)

Alle Daten sind fiktiv und mandantenbezogen (Mandant "Mustermann Bau GmbH").

Aufteilung nach Fachgebiet statt einer Datei: jede Datei bleibt unter der
Groessen-Grenze des Repos und hat genau eine Aufgabe.
"""
from datetime import date
from typing import Any, Dict, List, Optional, Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.arbeitstag import Arbeitstag
from app.models.kolonne import Kolonne
from app.models.mitarbeiter import Mitarbeiter
from app.models.tenant import Tenant

from demo_seed.abwesenheiten import seed_abwesenheiten
from demo_seed.auftraege_leistungen import seed_auftraege_leistungen
from demo_seed.export_audit import seed_export_audit
from demo_seed.jahres_daten import seed_jahres_daten
from demo_seed.korrektur_vier_augen import seed_korrektur_vier_augen
from demo_seed.qualifikation_saetze import seed_qualifikation_saetze
from demo_seed.wave2a_daten import seed_wave2a_daten
from demo_seed.wave3a_daten import seed_wave3a_daten
from demo_seed.wave3c_daten import seed_wave3c_daten
from demo_seed.gps_osm_daten import seed_gps_osm_daten
from demo_seed.leistungs_buchungen import seed_leistungs_buchungen
from demo_seed.wave5_daten import seed_wave5_daten


async def seed_demo_fachdaten(
    db: AsyncSession,
    *,
    tenant: Tenant,
    employees: List[Mitarbeiter],
    kolonnen: List[Kolonne],
    auftraege,
    zeiteintraege,
    today: date,
    recent_days: Optional[Sequence[date]] = None,
    recent_arbeitstage: Optional[Sequence[Arbeitstag]] = None,
) -> Dict[str, Any]:
    """Legt die fachlichen Demo-Daten an und liefert eine Zusammenfassung."""
    zusammenfassung: Dict[str, Any] = {}

    qualifikationen, saetze = await seed_qualifikation_saetze(
        db, tenant=tenant, employees=employees, today=today
    )
    zusammenfassung["qualifikationen"] = len(qualifikationen)
    zusammenfassung["saetze"] = saetze

    leistungen = await seed_auftraege_leistungen(db, tenant=tenant, auftraege=auftraege)
    zusammenfassung["leistungen"] = leistungen

    abwesenheiten, konten = await seed_abwesenheiten(
        db, tenant=tenant, employees=employees, today=today
    )
    zusammenfassung["abwesenheitsarten"] = abwesenheiten
    zusammenfassung["urlaubskonten"] = konten

    korrekturen, freigaben = await seed_korrektur_vier_augen(
        db, tenant=tenant, employees=employees, zeiteintraege=zeiteintraege, today=today
    )
    zusammenfassung["korrekturen"] = korrekturen
    zusammenfassung["vier_augen"] = freigaben

    export, audit = await seed_export_audit(
        db, tenant=tenant, employees=employees, today=today
    )
    zusammenfassung["exportlauf"] = export
    zusammenfassung["audit_eintraege"] = audit

    wave2a = await seed_wave2a_daten(
        db,
        tenant=tenant,
        employees=employees,
        auftraege=auftraege,
        qualifikationen=qualifikationen,
        zeiteintraege=zeiteintraege,
        today=today,
    )
    zusammenfassung.update(wave2a)

    wave3a = await seed_wave3a_daten(
        db,
        tenant=tenant,
        employees=employees,
        auftraege=auftraege,
        zeiteintraege=zeiteintraege,
        today=today,
    )
    zusammenfassung.update(wave3a)

    wave3c = await seed_wave3c_daten(
        db,
        tenant=tenant,
        employees=employees,
        auftraege=auftraege,
        zeiteintraege=zeiteintraege,
        today=today,
    )
    zusammenfassung.update(wave3c)

    gps_osm = await seed_gps_osm_daten(
        db,
        tenant=tenant,
        employees=employees,
        auftraege=auftraege,
        today=today,
    )
    zusammenfassung.update(gps_osm)

    jahres = await seed_jahres_daten(
        db,
        tenant=tenant,
        employees=employees,
        kolonnen=kolonnen,
        auftraege=auftraege,
        recent_days=recent_days,
        recent_arbeitstage=recent_arbeitstage,
        today=today,
    )
    zusammenfassung.update(jahres)

    leistungs = await seed_leistungs_buchungen(
        db,
        tenant=tenant,
        employees=employees,
        auftraege=auftraege,
        today=today,
    )
    zusammenfassung.update(leistungs)

    wave5 = await seed_wave5_daten(
        db,
        tenant=tenant,
        employees=employees,
        auftraege=auftraege,
        today=today,
    )
    zusammenfassung.update(wave5)

    return zusammenfassung


__all__ = ["seed_demo_fachdaten"]
