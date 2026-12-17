"""Demo-Seed Wave 5: Erweiterte Stammdaten, Custom-Merkmale, Historie & Konto-Bewegungen (+/-)."""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from typing import Dict, List

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.auftrag import Auftrag
from app.models.mitarbeiter import Mitarbeiter
from app.models.tenant import Tenant
from app.models.wave5 import (
    KontoBewegung,
    MerkmalDefinition,
    MerkmalWert,
    MitarbeiterHistorie,
)


async def seed_wave5_daten(
    db: AsyncSession,
    *,
    tenant: Tenant,
    employees: List[Mitarbeiter],
    auftraege: List[Auftrag],
    today: date,
) -> Dict[str, int]:
    """Befuellt Stammdaten, Merkmale (Konfektion/Schuhgroesse/Kranzugang), Historie & Konto-Ledger."""
    if not employees:
        return {
            "wave5_merkmal_defs": 0,
            "wave5_merkmal_werte": 0,
            "wave5_historie": 0,
            "wave5_bewegungen": 0,
        }

    admin = employees[0]

    # 1. Stammdaten-Anreicherung auf Demo-Mitarbeitern (fiktiv)
    for idx, emp in enumerate(employees):
        vor = (emp.vorname or "M").strip()
        nach = (emp.nachname or "M").strip()
        if hasattr(Mitarbeiter, "namenskuerzel"):
            emp.namenskuerzel = f"{vor[:1]}{nach[:1]}".upper()
        if hasattr(Mitarbeiter, "stammabteilung"):
            emp.stammabteilung = emp.abteilung or "Bau"
        if hasattr(Mitarbeiter, "telefon"):
            emp.telefon = f"+49 30 5550{10 + idx:02d}"
        if hasattr(Mitarbeiter, "eintrittsdatum"):
            if emp.eintrittsdatum is None or emp.eintrittsdatum > today:
                anchor_start = date(2024, 1, 15)
                span_days = max(60, (today - anchor_start).days - 14)
                emp.eintrittsdatum = anchor_start + timedelta(days=(idx * 30) % span_days)
        if hasattr(Mitarbeiter, "email_privat"):
            emp.email_privat = f"{vor.lower()}.{nach.lower()}@privat-demo.example"
        if hasattr(Mitarbeiter, "telefon_privat"):
            emp.telefon_privat = f"+49 170 9000{10 + idx:02d}"

    # Ein Beispiel fuer abteilungsbezogene Berechtigungs-Ueberschreibung bei Projektleitung
    projektleiter = next((e for e in employees if e.rolle == "projektleiter"), None)
    if projektleiter is not None and hasattr(Mitarbeiter, "berechtigungen_json"):
        projektleiter.berechtigungen_json = {
            "mitarbeiter_lesen": "abteilung",
            "auftraege_sichtbarkeit": "abteilung",
            "auswertung_sichtbarkeit": "abteilung",
            "konten_historie_sehen": True,
        }

    # 2. Flexible Merkmale (2x Mitarbeiter, 1x Auftrag)
    def_konfektion = MerkmalDefinition(
        tenant_id=tenant.id,
        ziel_typ="mitarbeiter",
        schluessel="konfektionsgroesse",
        bezeichnung="Konfektionsgröße",
        datentyp="select",
        optionen_json=["S", "M", "L", "XL", "XXL"],
        ist_filterrelevant=True,
        vorne_anzeigen=True,
        sichtbarkeit="backoffice",
        dsgvo_relevant=False,
        sortierung=10,
        is_active=True,
    )
    def_schuh = MerkmalDefinition(
        tenant_id=tenant.id,
        ziel_typ="mitarbeiter",
        schluessel="arbeitsschuhgroesse",
        bezeichnung="Arbeitsschuhgröße",
        datentyp="text",
        optionen_json=None,
        ist_filterrelevant=True,
        vorne_anzeigen=True,
        sichtbarkeit="backoffice",
        dsgvo_relevant=True,
        sortierung=20,
        is_active=True,
    )
    def_kran = MerkmalDefinition(
        tenant_id=tenant.id,
        ziel_typ="auftrag",
        schluessel="kranzugang",
        bezeichnung="Kranzugang vorhanden",
        datentyp="boolean",
        optionen_json=None,
        ist_filterrelevant=True,
        vorne_anzeigen=True,
        sichtbarkeit="team",
        dsgvo_relevant=False,
        sortierung=10,
        is_active=True,
    )
    db.add_all([def_konfektion, def_schuh, def_kran])
    await db.flush()

    werte_count = 0
    konfektions = ["M", "L", "M", "S", "XL", "L", "M", "S", "L"]
    schuhgroessen = ["41", "44", "43", "38", "45", "42", "39", "38", "43"]
    for idx, emp in enumerate(employees):
        db.add(
            MerkmalWert(
                tenant_id=tenant.id,
                definition_id=def_konfektion.id,
                entitaet_typ="mitarbeiter",
                entitaet_id=emp.id,
                wert_text=konfektions[idx % len(konfektions)],
                wert_bool=None,
            )
        )
        db.add(
            MerkmalWert(
                tenant_id=tenant.id,
                definition_id=def_schuh.id,
                entitaet_typ="mitarbeiter",
                entitaet_id=emp.id,
                wert_text=schuhgroessen[idx % len(schuhgroessen)],
                wert_bool=None,
            )
        )
        werte_count += 2

    for idx, auftrag in enumerate(auftraege):
        db.add(
            MerkmalWert(
                tenant_id=tenant.id,
                definition_id=def_kran.id,
                entitaet_typ="auftrag",
                entitaet_id=auftrag.id,
                wert_text=None,
                wert_bool=(idx % 2 == 0),
            )
        )
        werte_count += 1

    # 3. Lebenszyklus-Historie
    historie_count = 0
    for emp in employees[:6]:
        db.add(
            MitarbeiterHistorie(
                tenant_id=tenant.id,
                mitarbeiter_id=emp.id,
                kategorie="beschaeftigung",
                aktion="eintritt",
                alter_wert=None,
                neuer_wert=emp.name,
                gueltig_ab=emp.eintrittsdatum or date(2024, 1, 15),
                grund="Demo-Stammdatenanlage",
                actor_user_id=admin.id,
            )
        )
        historie_count += 1
    if len(employees) > 2:
        lukas = employees[2]
        db.add(
            MitarbeiterHistorie(
                tenant_id=tenant.id,
                mitarbeiter_id=lukas.id,
                kategorie="abteilung",
                aktion="wechsel",
                alter_wert="Tiefbau",
                neuer_wert="Hochbau",
                gueltig_ab=today - timedelta(days=90),
                grund="Verstärkung Kolonne Nord",
                actor_user_id=admin.id,
            )
        )
        historie_count += 1

    # 4. Konto-Bewegungen (+/- Ueberstunden & Urlaub)
    bew_count = 0
    if len(employees) > 2:
        lukas = employees[2]
        markus = employees[1]
        bewegungen = [
            KontoBewegung(
                tenant_id=tenant.id,
                user_id=lukas.id,
                konto_typ="ueberstunden",
                vorgangsart="auszahlung",
                betrag=Decimal("-8.00"),
                periode_jahr=today.year,
                periode_monat=max(1, today.month - 1),
                gueltig_am=today - timedelta(days=14),
                grund="Überstunden-Auszahlung (Lohnabrechnung Vormonat)",
                actor_user_id=admin.id,
            ),
            KontoBewegung(
                tenant_id=tenant.id,
                user_id=lukas.id,
                konto_typ="ueberstunden",
                vorgangsart="korrektur",
                betrag=Decimal("2.50"),
                periode_jahr=today.year,
                periode_monat=today.month,
                gueltig_am=today - timedelta(days=5),
                grund="Gutschrift Materialbeschaffung außerhalb Regelarbeitszeit",
                actor_user_id=admin.id,
            ),
            KontoBewegung(
                tenant_id=tenant.id,
                user_id=markus.id,
                konto_typ="urlaub",
                vorgangsart="uebertrag",
                betrag=Decimal("3.00"),
                periode_jahr=today.year,
                periode_monat=None,
                gueltig_am=date(today.year, 1, 2),
                grund="Resturlaub-Übertrag aus Vorjahr",
                actor_user_id=admin.id,
            ),
        ]
        db.add_all(bewegungen)
        bew_count = len(bewegungen)

    await db.flush()
    return {
        "wave5_merkmal_defs": 3,
        "wave5_merkmal_werte": werte_count,
        "wave5_historie": historie_count,
        "wave5_bewegungen": bew_count,
    }
