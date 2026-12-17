"""Demo-Seed SüdWerk: Qualifikationen, Tarifsätze, Zuschläge, Aufträge & GPS-Standorte."""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Dict, List, Sequence, Tuple

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.auftrag import Auftrag
from app.models.auftrag_leistung import AuftragLeistung
from app.models.auftrag_standort import AuftragStandort
from app.models.kolonne import Kolonne
from app.models.mitarbeiter import Mitarbeiter
from app.models.qualifikation import Qualifikation, QualifikationSatz
from app.models.saetze import Verrechnungssatz, Zuschlagssatz
from app.models.tenant import Tenant

from demo_seed_suedwerk.plan_2y import _det_uuid

_QUAL_SPECS: Tuple[Tuple[str, str, str, str], ...] = (
    ("Monteur / Facharbeiter Stahlbau", "Fachmontage, Richt- und Schweißarbeiten EN 1090", "22.50", "48.00"),
    ("Meister / Polier Kolonnenleitung", "Verantwortliche Bau- und Kolonnenführung vor Ort", "29.50", "64.00"),
    ("Kran- und Baumaschinenführer", "Mobilkran LTM, Kettenbagger und Hubarbeitsbühnen", "25.80", "56.00"),
    ("Anlagenmechaniker 24/7 Service", "Instandhaltung, Hochdruckleitungen, Störungsdienst", "24.80", "55.00"),
    ("Elektrofachkraft / PV-Monteur", "Niederspannungsanlagen, Wechselrichter und Speicher", "25.50", "58.00"),
    ("CNC-Zerspanungsmechaniker", "5-Achs-Fräsen und Drehen in der Vorfertigung", "23.00", "52.00"),
    ("Berufskraftfahrer C1E / Logistik", "Baustellenlogistik, Tieflader und Ladungssicherung", "20.50", "44.00"),
    ("Kfm. Projektleitung & Disposition", "Kalkulation, Arbeitsvorbereitung, Lohn und Einkauf", "28.00", "68.00"),
    ("Auszubildender Metall/Elektro", "Ausbildungsverhältnis gewerblich-technisch", "14.20", "28.00"),
    ("Vorarbeiter Werk / Lager", "Qualitätsprüfung, Kommissionierung und Sicherheitsunterweisung", "23.80", "50.00"),
)

_AUFTRAG_SPECS: Tuple[Dict[str, object], ...] = (
    {
        "nr": "SW-2025-101", "name": "Logistikhalle Nord — Stahlbau & Kranmontage",
        "kunde": "RheinCargo Logistik AG", "typ": "kunde", "status": "aktiv",
        "kol": "MHB Team", "budget": Decimal("4800.00"),
        "start": date(2025, 1, 15), "ende": date(2026, 11, 30),
        "adresse": "Hafenstraße 42, 47119 Duisburg", "lat": Decimal("51.4521000"), "lng": Decimal("6.7318000"),
    },
    {
        "nr": "SW-2025-102", "name": "Chemiepark West — 24/7 Anlagenservice",
        "kunde": "RuhrChemie Werke GmbH", "typ": "kunde", "status": "aktiv",
        "kol": "ANS Team", "budget": Decimal("6200.00"),
        "start": date(2025, 1, 1), "ende": date(2026, 12, 31),
        "adresse": "Werksring 8, 45772 Marl", "lat": Decimal("51.6762000"), "lng": Decimal("7.1084000"),
    },
    {
        "nr": "SW-2025-103", "name": "Solarpark Niederrhein 4 MWp — PV-Montage",
        "kunde": "Niederrhein Energie eG", "typ": "kunde", "status": "aktiv",
        "kol": "ELS Team", "budget": Decimal("3200.00"),
        "start": date(2025, 3, 1), "ende": date(2026, 9, 30),
        "adresse": "Am Solarpark 3, 46485 Wesel", "lat": Decimal("51.6584000"), "lng": Decimal("6.6371000"),
    },
    {
        "nr": "SW-2025-104", "name": "Brückensanierung A46 — Stahlträger-Vorfertigung",
        "kunde": "Straßenbau NRW Nord", "typ": "kunde", "status": "abgeschlossen",
        "kol": "WVF Team", "budget": Decimal("2400.00"),
        "start": date(2025, 2, 1), "ende": date(2025, 11, 30),
        "adresse": "Werkstraße 14, 44147 Dortmund", "lat": Decimal("51.5318000"), "lng": Decimal("7.4389000"),
    },
    {
        "nr": "SW-2025-105", "name": "Hochregallager Dortmund — Schwertransport & Kranhub",
        "kunde": "Westfalen Trade GmbH", "typ": "kunde", "status": "aktiv",
        "kol": "MHB Team 2", "budget": Decimal("3600.00"),
        "start": date(2025, 5, 1), "ende": date(2026, 10, 31),
        "adresse": "Logistikring 19, 44319 Dortmund", "lat": Decimal("51.5442000"), "lng": Decimal("7.5612000"),
    },
    {
        "nr": "SW-2026-201", "name": "Rechenzentrum Rhein-Main — Kühl- & Schalttechnik",
        "kunde": "DataCore Infrastruktur GmbH", "typ": "kunde", "status": "aktiv",
        "kol": "ANS Team 2", "budget": Decimal("4100.00"),
        "start": date(2026, 1, 10), "ende": date(2026, 12, 31),
        "adresse": "Industrieallee 7, 40472 Düsseldorf", "lat": Decimal("51.2784000"), "lng": Decimal("6.8091000"),
    },
    {
        "nr": "SW-2026-202", "name": "Photovoltaik-Carportflotte Werk Ost",
        "kunde": "SüdWest Automobilzulieferer AG", "typ": "kunde", "status": "aktiv",
        "kol": "ELS Team 2", "budget": Decimal("2800.00"),
        "start": date(2026, 2, 15), "ende": date(2026, 12, 15),
        "adresse": "Karl-Benz-Platz 12, 44809 Bochum", "lat": Decimal("51.4956000"), "lng": Decimal("7.1842000"),
    },
    {
        "nr": "SW-2026-203", "name": "Baustellenlogistik & Schwerlast-Shuttle Ruhr",
        "kunde": "RuhrBau Konsortium", "typ": "kunde", "status": "aktiv",
        "kol": "FUL Team", "budget": Decimal("2100.00"),
        "start": date(2025, 1, 15), "ende": date(2026, 12, 31),
        "adresse": "Gewerbegebiet Nord 5, 45141 Essen", "lat": Decimal("51.4712000"), "lng": Decimal("7.0124000"),
    },
    {
        "nr": "SW-INT-001", "name": "CNC-Vorfertigung, Werkstatt & Fuhrpark-Wartung",
        "kunde": None, "typ": "intern", "status": "aktiv",
        "kol": "WVF Team", "budget": Decimal("1800.00"),
        "start": date(2025, 1, 1), "ende": date(2026, 12, 31),
        "adresse": "SüdWerk Betriebshof 1, 44147 Dortmund", "lat": Decimal("51.5315000"), "lng": Decimal("7.4385000"),
    },
    {
        "nr": "SW-INT-002", "name": "Arbeitsvorbereitung, Sicherheit & Disposition",
        "kunde": None, "typ": "intern", "status": "aktiv",
        "kol": "BDL Team", "budget": Decimal("1200.00"),
        "start": date(2025, 1, 1), "ende": date(2026, 12, 31),
        "adresse": "SüdWerk Zentrale, 44147 Dortmund", "lat": Decimal("51.5310000"), "lng": Decimal("7.4380000"),
    },
)


async def seed_suedwerk_qualifikationen(
    db: AsyncSession,
    *,
    tenant: Tenant,
) -> List[Qualifikation]:
    """Erzeugt 10 branchenspezifische Qualifikationen (ohne Tarif-FK auf Mitarbeiter)."""
    quals: List[Qualifikation] = []
    for name, beschr, lohn, kost in _QUAL_SPECS:
        q = Qualifikation(
            id=_det_uuid(f"qual-{name}"),
            tenant_id=tenant.id,
            name=name,
            beschreibung=beschr,
            is_active=True,
        )
        quals.append(q)
        db.add(q)
        db.add(
            QualifikationSatz(
                id=_det_uuid(f"q Satz-{name}-2025"),
                tenant_id=tenant.id,
                qualifikation_id=q.id,
                lohnsatz_eur=Decimal(lohn),
                kostensatz_eur=Decimal(kost),
                gueltig_von=date(2025, 1, 1),
                grund="Tarif-Qualifikationssatz SüdWerk 2025/2026",
            )
        )

    for typ, pct, grund in (
        ("ueberstunden", Decimal("25.00"), "Tarifzuschlag Überstunden +25%"),
        ("nacht", Decimal("25.00"), "Nachtschichtzuschlag §3b EStG +25%"),
        ("sonntag", Decimal("50.00"), "Sonntagszuschlag 24/7 Anlagenservice +50%"),
        ("feiertag", Decimal("125.00"), "Feiertagszuschlag NRW +125%"),
    ):
        db.add(
            Zuschlagssatz(
                id=_det_uuid(f"zuschlag-{typ}"),
                tenant_id=tenant.id,
                typ=typ,
                qualifikation_id=None,
                prozent=pct,
                fix_eur=None,
                gueltig_von=date(2025, 1, 1),
                grund=grund,
            )
        )

    await db.flush()
    return quals


async def seed_suedwerk_auftraege(
    db: AsyncSession,
    *,
    tenant: Tenant,
    kolonnen: Sequence[Kolonne],
    employees: Sequence[Mitarbeiter],
) -> Tuple[List[Auftrag], Dict[str, int]]:
    """Erzeugt 10 SüdWerk-Aufträge über alle 6 Abteilungen inkl. GPS-Standorte & Leistungen."""
    kol_by_name = {k.name: k for k in kolonnen}
    admin = next((e for e in employees if e.rolle == "admin"), employees[0] if employees else None)
    auftraege: List[Auftrag] = []
    standorte_count = 0
    leistungen_count = 0

    for spec in _AUFTRAG_SPECS:
        kol = kol_by_name.get(str(spec["kol"]))
        auftrag = Auftrag(
            id=_det_uuid(f"auftrag-{spec['nr']}"),
            tenant_id=tenant.id,
            kolonne_id=kol.id if kol else None,
            nummer=str(spec["nr"]),
            name=str(spec["name"]),
            beschreibung=f"SüdWerk Projekt ({spec['kol']}): {spec['name']}",
            typ=str(spec["typ"]),
            kunde=spec["kunde"],  # type: ignore[arg-type]
            adresse=str(spec["adresse"]),
            start_datum=spec["start"],  # type: ignore[arg-type]
            ende_datum=spec["ende"],  # type: ignore[arg-type]
            status=str(spec["status"]),
            budget_stunden=spec["budget"],  # type: ignore[arg-type]
            is_active=True,
            arbzg_zeitzone="Europe/Berlin",
        )
        auftraege.append(auftrag)
        db.add(auftrag)

        db.add(
            AuftragStandort(
                id=_det_uuid(f"standort-{spec['nr']}"),
                tenant_id=tenant.id,
                auftrag_id=auftrag.id,
                name=f"Baustelle / Werk {spec['nr']}",
                adresse=str(spec["adresse"]),
                lat=spec["lat"],  # type: ignore[arg-type]
                lng=spec["lng"],  # type: ignore[arg-type]
                radius_green_m=120,
                radius_yellow_m=350,
                is_primary=True,
                is_active=True,
            )
        )
        standorte_count += 1

        pos_defs = (
            ("01.01", "Fachmontage & Ausführung", Decimal("72.50"), True, True),
            ("01.02", "Kran-/Maschineneinsatz inkl. Bediener", Decimal("115.00"), True, True),
            ("01.90", "An- & Abfahrt / Baustelleneinrichtung", Decimal("54.00"), False, True),
        )
        for idx_p, (pos_nr, kurz, satz, prod, std_flag) in enumerate(pos_defs):
            db.add(
                AuftragLeistung(
                    id=_det_uuid(f"leistung-{spec['nr']}-{pos_nr}"),
                    tenant_id=tenant.id,
                    auftrag_id=auftrag.id,
                    pos_nummer=pos_nr,
                    art="stundenlohn",
                    kurztext=kurz,
                    langtext=f"{kurz} — {spec['name']}",
                    einheit="Std",
                    einzelpreis=satz,
                    quelle="manuell",
                    name=kurz,
                    code=f"SW-{pos_nr}",
                    stundensatz=satz,
                    ist_produktiv=prod,
                    ist_bezahlt=True,
                    ist_standard=idx_p == 0,
                    is_active=True,
                )
            )
            leistungen_count += 1

        db.add(
            Verrechnungssatz(
                id=_det_uuid(f"vsatz-{spec['nr']}"),
                tenant_id=tenant.id,
                auftrag_id=auftrag.id,
                leistung="Regie-Stundensatz Fachpersonal",
                satz_eur=Decimal("74.00"),
                gueltig_von=date(2025, 1, 1),
                erstellt_von=admin.id if admin else None,
                grund=f"Rahmenvertrag {spec['nr']}",
            )
        )

    await db.flush()
    return auftraege, {
        "auftraege": len(auftraege),
        "auftrag_standorte": standorte_count,
        "auftrag_leistungen": leistungen_count,
    }
