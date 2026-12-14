"""Demo-Seed v3: Auftragspositionen (Leistungen).

Ohne Positionen hat ein Auftrag keine Nachkalkulationsbasis — der
Projekt-Stundenzettel und die Nachkalkulation blieben im Demo leer.
"""
from decimal import Decimal
from typing import List

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.auftrag_leistung import AuftragLeistung
from app.models.tenant import Tenant

# (pos_nummer, art, kurztext, einheit, menge, einzelpreis, stundensatz, ist_produktiv, ist_bezahlt)
LEISTUNGEN = (
    ("10", "position", "Erdaushub und Baugrubensicherung", "m2", "820.000", "12.40", "46.50", True, True),
    ("20", "position", "Maurerwerk Kalksandstein", "m2", "540.000", "38.90", "44.00", True, True),
    ("30", "position", "Bewehrung und Betonierarbeiten", "m³", "310.000", "112.00", "48.00", True, True),
    ("40", "position", "Gerüstaufbau und Abbau", "m2", "760.000", "9.80", "41.50", True, True),
    ("50", "position", "Hinfahrt Baustelle (produktiv)", "h", "40.000", "42.00", "42.00", True, True),
    ("60", "position", "Nacharbeit Gewährleistung (Kulanz)", "h", "12.000", "0.00", "0.00", True, False),
    ("70", "position", "Wartezeit Material/Kran (vergütet)", "h", "16.000", "38.00", "38.00", False, True),
    ("80", "position", "Rückfahrt unbezahlt", "h", "24.000", "0.00", "0.00", False, False),
)


async def seed_auftraege_leistungen(
    db: AsyncSession, *, tenant: Tenant, auftraege: List
) -> int:
    """Legt je Auftrag die Positionsliste (inkl. 4-Quadranten) an."""
    anzahl = 0
    for auftrag in auftraege:
        for (
            pos_nummer,
            art,
            kurztext,
            einheit,
            menge,
            einzelpreis,
            stundensatz,
            ist_produktiv,
            ist_bezahlt,
        ) in LEISTUNGEN:
            menge_wert = Decimal(menge)
            einzelpreis_wert = Decimal(einzelpreis)
            db.add(
                AuftragLeistung(
                    tenant_id=tenant.id,
                    auftrag_id=auftrag.id,
                    pos_nummer=pos_nummer,
                    art=art,
                    kurztext=kurztext,
                    langtext=f"{kurztext} — Demo-Position für den Mandanten {tenant.name}",
                    menge=menge_wert,
                    einheit=einheit,
                    einzelpreis=einzelpreis_wert,
                    gesamtpreis_netto=menge_wert * einzelpreis_wert,
                    quelle="manuell",
                    gaeb_phase=None,
                    import_lauf_id=None,
                    name=kurztext,
                    code=f"POS-{pos_nummer}",
                    beschreibung="Demo-Position aus dem Demo-Seed (4-Quadranten-Katalog)",
                    stundensatz=Decimal(stundensatz),
                    ist_produktiv=ist_produktiv,
                    ist_bezahlt=ist_bezahlt,
                    ist_standard=pos_nummer == "10",
                    is_active=True,
                )
            )
            anzahl += 1
    await db.flush()
    return anzahl
