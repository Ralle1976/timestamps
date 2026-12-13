"""Demo-Seed v3: Qualifikationen und Saetze (MS 4 — temporale Preise).

Qualifikationen tragen die Qualifikation der Mitarbeiter; die Saetze geben
Lohn- und Kostensatz zeitlich begrenzt an. Ein aelterer Satz mit
frueherem gueltig_von zeigt im UI, dass eine Nachkalkulation mit dem
historischen Satz rechnet.
"""
from datetime import date, timedelta
from decimal import Decimal
from typing import List, Tuple

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.mitarbeiter import Mitarbeiter
from app.models.qualifikation import Qualifikation, QualifikationSatz
from app.models.saetze import MitarbeiterStundensatz
from app.models.tenant import Tenant

# (Bezeichnung, Beschreibung, Lohnsatz EUR/h, Kostensatz EUR/h)
QUALIFIKATIONEN = (
    ("Maurer/in", "Mauerwerk, Rohbau und Ausbauarbeiten", "26.50", "21.00"),
    ("Betonierer/in", "Bewehrung, Einbau und Betonierarbeiten", "27.80", "22.50"),
    ("Polier/in", "Baustellenleitung, Ausfuehrung und Disposition", "31.40", "24.00"),
    ("Bauleiter/in", "Bauleitung, Aufmaß und Bauherrenbetreuung", "38.00", "29.50"),
)

# Wer welche Qualifikation fuehrt (Index in QUALIFIKATIONEN).
MITARBEITER_QUALIFIKATION = {
    "admin": None,
    "kolonnenführer": 2,
    "mitarbeiter": 0,
    "projektleiter": 3,
    "sachbearbeiter_lohn": None,
    "pruefer_readonly": None,
}


async def seed_qualifikation_saetze(
    db: AsyncSession,
    *,
    tenant: Tenant,
    employees: List[Mitarbeiter],
    today: date,
) -> Tuple[List[Qualifikation], int]:
    """Legt Qualifikationen, Qualifikationssaetze und Mitarbeitersaetze an."""
    jahr_start = date(today.year, 1, 1)

    qualifikationen: List[Qualifikation] = []
    for name, beschreibung, _lohn, _kosten in QUALIFIKATIONEN:
        qualifikation = Qualifikation(
            tenant_id=tenant.id,
            name=name,
            beschreibung=beschreibung,
            is_active=True,
        )
        db.add(qualifikation)
        qualifikationen.append(qualifikation)
    await db.flush()

    # Qualifikationssatz je Qualifikation: aktueller Satz plus ein
    # aelterer Satz (Vorjahr) — die Nachkalkulation braucht Historie.
    saetze_anzahl = 0
    for qualifikation, (_n, _b, lohn, kosten) in zip(qualifikationen, QUALIFIKATIONEN):
        db.add(
            QualifikationSatz(
                tenant_id=tenant.id,
                qualifikation_id=qualifikation.id,
                lohnsatz_eur=Decimal(lohn),
                kostensatz_eur=Decimal(kosten),
                gueltig_von=jahr_start,
                gueltig_bis=None,
                erstellt_von=None,
                grund="Demo-Satz aktuelles Jahr",
            )
        )
        db.add(
            QualifikationSatz(
                tenant_id=tenant.id,
                qualifikation_id=qualifikation.id,
                lohnsatz_eur=Decimal(lohn) - Decimal("1.20"),
                kostensatz_eur=Decimal(kosten) - Decimal("0.90"),
                gueltig_von=date(today.year - 1, 1, 1),
                gueltig_bis=date(today.year - 1, 12, 31),
                erstellt_von=None,
                grund="Demo-Satz Vorjahr (historische Nachkalkulation)",
            )
        )
        saetze_anzahl += 2
    await db.flush()

    for mitarbeiter in employees:
        index = MITARBEITER_QUALIFIKATION.get(mitarbeiter.rolle)
        if mitarbeiter.personalnummer == "1006":
            index = 1  # Betonierer/in (Tiefbau Team Sued)
        if index is not None:
            mitarbeiter.qualifikation_id = qualifikationen[index].id

    # Mitarbeitersaetze: je Mitarbeiter ein historischer und ein aktueller
    # Satz. Der aktuelle Satz entspricht dem Stundenlohn aus dem Seed.
    lohn = Decimal("0.00")
    for mitarbeiter in employees:
        if mitarbeiter.stundenlohn_eur is None:
            continue
        lohn = mitarbeiter.stundenlohn_eur
        db.add(
            MitarbeiterStundensatz(
                tenant_id=tenant.id,
                mitarbeiter_id=mitarbeiter.id,
                lohnsatz_eur=lohn - Decimal("0.80"),
                kostensatz_eur=lohn - Decimal("1.60"),
                gueltig_von=date(today.year - 1, 1, 1),
                gueltig_bis=date(today.year - 1, 12, 31),
                erstellt_von=None,
                grund="Demo-Satz Vorjahr",
            )
        )
        db.add(
            MitarbeiterStundensatz(
                tenant_id=tenant.id,
                mitarbeiter_id=mitarbeiter.id,
                lohnsatz_eur=lohn,
                kostensatz_eur=lohn - Decimal("0.80"),
                gueltig_von=jahr_start,
                gueltig_bis=None,
                erstellt_von=None,
                grund="Demo-Satz aktuelles Jahr",
            )
        )
        saetze_anzahl += 2

    await db.flush()
    return qualifikationen, saetze_anzahl
