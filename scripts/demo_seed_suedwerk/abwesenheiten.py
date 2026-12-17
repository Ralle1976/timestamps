"""Demo-Seed SüdWerk: Abwesenheitsarten, NRW-Feiertage, Urlaubskonten & Stundensätze."""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from typing import Dict, List

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.abwesenheit import Abwesenheitsart, Betriebsferien
from app.models.arbeitszeitkalender import Arbeitszeitkalender, Feiertag
from app.models.hinweis import MitarbeiterZertifikat
from app.models.mitarbeiter import Mitarbeiter
from app.models.saetze import MitarbeiterStundensatz
from app.models.tenant import Tenant
from app.models.urlaubskonto import Urlaubskonto

from demo_seed_suedwerk.feiertage_nrw import nrw_holidays
from demo_seed_suedwerk.plan_2y import _det_uuid

_ABWESENHEITSARTEN = (
    ("urlaub", "Erholungsurlaub", "urlaub", True, True, 30, "#10b981"),
    ("krank", "Arbeitsunfähigkeit (mit LFZ bis Tag 42)", "krank", False, True, None, "#ef4444"),
    ("krank_ohne_lfz", "Krankengeld (§44 SGB V, ab Tag 43)", "krank", False, True, None, "#b91c1c"),
    ("kind_krank", "Kinderkrankengeld (§45 SGB V)", "krank", False, True, 10, "#f97316"),
    ("gleitzeit", "Gleitzeitausgleich (FZA)", "ausgleich", True, True, None, "#3b82f6"),
    ("fza", "Freizeitausgleich Schicht/Samstag", "ausgleich", True, True, None, "#06b6d4"),
    ("sonderurlaub", "Sonderurlaub (Tarif §29)", "urlaub", True, True, 5, "#8b5cf6"),
    ("berufsschule", "Berufsschultag (JArbSchG)", "bildung", False, True, None, "#6366f1"),
    ("fortbildung", "Schweiß-/Kran-Zertifizierung", "bildung", True, True, 10, "#0ea5e9"),
    ("mutterschutz", "Mutterschutz (§3 MuSchG)", "schutz", False, True, None, "#ec4899"),
    ("elternzeit", "Elternzeit (unbezahlt)", "schutz", True, False, None, "#a855f7"),
    ("kurzarbeit", "Saison-Kurzarbeitergeld", "ausgleich", True, False, None, "#f59e0b"),
    ("unbezahlt", "Unbezahlte Freistellung", "sonstiges", True, False, None, "#64748b"),
)


async def seed_suedwerk_abwesenheiten_und_saetze(
    db: AsyncSession,
    *,
    tenant: Tenant,
    employees: List[Mitarbeiter],
    today: date,
) -> Dict[str, int]:
    """Erzeugt Kalender, NRW-Feiertage 2025–2026, 13 Abwesenheitsarten, Urlaubskonten & Sätze."""
    admin = next((e for e in employees if e.rolle == "admin"), employees[0])

    db.add(
        Arbeitszeitkalender(
            id=_det_uuid("kalender-suedwerk"),
            tenant_id=tenant.id,
            arbeitstage="mo,di,mi,do,fr",
            soll_wochenstunden=Decimal("40.00"),
            gueltig_ab=date(2025, 1, 1),
        )
    )

    for code, bez, kat, gen, bezahlt, max_t, farbe in _ABWESENHEITSARTEN:
        db.add(
            Abwesenheitsart(
                id=_det_uuid(f"abwart-{code}"),
                tenant_id=tenant.id,
                code=code,
                bezeichnung=bez,
                kategorie=kat,
                genehmigung_noetig=gen,
                aktiv=True,
                max_tage_jahr=max_t,
                bezahlt=bezahlt,
                farbe=farbe,
            )
        )

    feiertage_count = 0
    for yr in (2025, 2026):
        for h_day in sorted(nrw_holidays(yr)):
            db.add(
                Feiertag(
                    id=_det_uuid(f"feiertag-nrw-{h_day.isoformat()}"),
                    tenant_id=tenant.id,
                    datum=h_day,
                    bezeichnung=f"Gesetzlicher Feiertag NRW ({h_day.strftime('%d.%m.%Y')})",
                    halber_tag=False,
                )
            )
            feiertage_count += 1

    for yr, von, bis, title in (
        (2025, date(2025, 12, 24), date(2025, 12, 31), "Betriebsferien Jahreswechsel 2025/2026"),
        (2026, date(2026, 5, 15), date(2026, 5, 15), "Brückentag Christi Himmelfahrt 2026"),
        (2026, date(2026, 12, 24), date(2026, 12, 31), "Betriebsferien Jahreswechsel 2026/2027"),
    ):
        db.add(
            Betriebsferien(
                id=_det_uuid(f"betriebsferien-{von.isoformat()}"),
                tenant_id=tenant.id,
                von_datum=von,
                bis_datum=bis,
                bezeichnung=title,
                jahr=yr,
            )
        )

    urlaubskonten_count = 0
    stundensaetze_count = 0
    zertifikate_count = 0

    for idx, emp in enumerate(employees):
        vertreter = employees[(idx + 1) % len(employees)] if len(employees) > 1 else None
        for yr in (2025, 2026):
            anspruch = Decimal("26.0") if emp.employment_type == "APPRENTICE" else Decimal("30.0")
            uebertrag = Decimal("2.5") if (yr == 2026 and idx % 4 == 0) else Decimal("0.0")
            db.add(
                Urlaubskonto(
                    id=_det_uuid(f"urlaub-{emp.id}-{yr}"),
                    tenant_id=tenant.id,
                    user_id=emp.id,
                    vertreter_id=vertreter.id if vertreter else None,
                    jahr=yr,
                    jahresanspruch_tage=anspruch,
                    uebertrag_tage=uebertrag,
                    eintrittsdatum=emp.eintrittsdatum,
                    verfallen_am=date(yr + 1, 3, 31),
                )
            )
            urlaubskonten_count += 1

        base_lohn = emp.stundenlohn_eur or Decimal("22.00")
        db.add(
            MitarbeiterStundensatz(
                id=_det_uuid(f"msatz-2025-{emp.id}"),
                tenant_id=tenant.id,
                mitarbeiter_id=emp.id,
                lohnsatz_eur=base_lohn,
                kostensatz_eur=(base_lohn * Decimal("1.95")).quantize(Decimal("0.01")),
                gueltig_von=date(2025, 1, 1),
                gueltig_bis=date(2025, 12, 31),
                erstellt_von=admin.id,
                grund="Tarifeinstufung SüdWerk 2025",
            )
        )
        db.add(
            MitarbeiterStundensatz(
                id=_det_uuid(f"msatz-2026-{emp.id}"),
                tenant_id=tenant.id,
                mitarbeiter_id=emp.id,
                lohnsatz_eur=(base_lohn * Decimal("1.035")).quantize(Decimal("0.01")),
                kostensatz_eur=(base_lohn * Decimal("2.02")).quantize(Decimal("0.01")),
                gueltig_von=date(2026, 1, 1),
                gueltig_bis=None,
                erstellt_von=admin.id,
                grund="Tarifrunde Bau/Metall 2026 (+3,5%)",
            )
        )
        stundensaetze_count += 2

        if emp.erfasst_eigene_zeit and idx % 3 == 0:
            zert_typ = ("ersthelfer", "uvv", "tuev", "schulung")[idx % 4]
            ausgestellt = date(2025, 2, 1) + timedelta(days=(idx * 7) % 180)
            ablauf = today + timedelta(days=18) if idx % 15 == 0 else ausgestellt + timedelta(days=730)
            db.add(
                MitarbeiterZertifikat(
                    id=_det_uuid(f"zert-{emp.id}-{zert_typ}"),
                    tenant_id=tenant.id,
                    mitarbeiter_id=emp.id,
                    typ=zert_typ,
                    bezeichnung={
                        "ersthelfer": "Betrieblicher Ersthelfer (DGUV)",
                        "uvv": "UVV-Jahresunterweisung Kran & Absturz",
                        "tuev": "TÜV Schweißerprüfung EN ISO 9606-1",
                        "schulung": "Elektrofachkraft Schaltberechtigung",
                    }[zert_typ],
                    ausgestellt_am=ausgestellt,
                    gueltig_bis=ablauf,
                    is_active=True,
                )
            )
            zertifikate_count += 1

    await db.flush()
    return {
        "abwesenheitsarten": len(_ABWESENHEITSARTEN),
        "feiertage": feiertage_count,
        "urlaubskonten": urlaubskonten_count,
        "mitarbeiter_stundensaetze": stundensaetze_count,
        "mitarbeiter_zertifikate": zertifikate_count,
    }
