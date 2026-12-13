"""Demo-Seed v3: Nachkorrekturen und Vier-Augen-Freigaben (MS 3, MS 4).

Ohne diese Faelle bleiben die Korrekturen-Inbox, die Team-Matrix
(offene Korrektur sperrt den Export fuer den Tag) und das
Vier-Augen-Prinzip im Demo ohne Inhalt.
"""
from datetime import date, datetime, timedelta, timezone
from typing import List, Tuple

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.korrektur_antrag import KorrekturAntrag
from app.models.mitarbeiter import Mitarbeiter
from app.models.tenant import Tenant
from app.models.vier_augen import VierAugenFreigabe


async def seed_korrektur_vier_augen(
    db: AsyncSession,
    *,
    tenant: Tenant,
    employees: List[Mitarbeiter],
    zeiteintraege: List,
    today: date,
) -> Tuple[int, int]:
    """Legt offene und in Rueckfrage befindliche Korrekturen an.

    Vier-Augen: der Anforderer darf nicht selbst freigeben. Deshalb
    fordert der Kolonnenfuehrer an, die Sachbearbeitung gibt frei.
    """
    if len(employees) < 3:
        return 0, 0

    admin, kolonnenfuehrer, mitarbeiter = employees[0], employees[1], employees[2]
    jetzt = datetime.now(timezone.utc)

    # Ein Korrekturantrag ohne Zeiteintrag ist nicht freigebbar (409) — die
    # Korrekturen verweisen deshalb auf echte Stempel-Zeiteintraege.
    ziel_eintrag = zeiteintraege[0].id if zeiteintraege else None

    korrekturen = [
        KorrekturAntrag(
            tenant_id=tenant.id,
            zeiteintrag_id=ziel_eintrag,
            user_id=mitarbeiter.id,
            entschieden_von=None,
            feld="timestamp",
            alt_wert={"timestamp": "2026-01-01T07:00:00Z"},
            neu_wert={"timestamp": "2026-01-01T07:30:00Z"},
            grund="Demo: Stempelbeginn wurde falsch erfasst (Demo-Korrektur)",
            status="offen",
        ),
        KorrekturAntrag(
            tenant_id=tenant.id,
            zeiteintrag_id=ziel_eintrag,
            user_id=mitarbeiter.id,
            entschieden_von=None,
            feld="notiz",
            alt_wert={"notiz": ""},
            neu_wert={"notiz": "Materialtransport auf die Baustelle (Demo)"},
            grund="Demo: Notiz zur fehlenden Materialfreigabe (Rueckfrage)",
            status="rueckfrage",
            rueckfrage="Belegt das Material den Tag? Bitte um Bestaetigung.",
        ),
    ]
    for antrag in korrekturen:
        db.add(antrag)
    await db.flush()

    freigaben = [
        # Offen: wartet auf die zweite Person.
        VierAugenFreigabe(
            tenant_id=tenant.id,
            aktion="satz_aenderung",
            ziel_referenz={"typ": "mitarbeiter_stundensatz", "mitarbeiter_id": str(mitarbeiter.id)},
            payload={
                "satz_typ": "mitarbeiter_stundensatz",
                "felder": {"lohnsatz_eur": "27.80"},
            },
            grund="Demo: Stundensatz anpassen, zweite Freigabe noetig",
            angefordert_von=kolonnenfuehrer.id,
            freigegeben_von=None,
            status="offen",
            angefordert_am=jetzt,
            entschieden_am=None,
            ablauf_am=jetzt + timedelta(days=7),
        ),
        # Freigegeben: von einer anderen Person als der Anforderer.
        VierAugenFreigabe(
            tenant_id=tenant.id,
            aktion="export_wiedereroeffnung",
            ziel_referenz={"jahr": today.year, "monat": today.month},
            payload={"grund": "Demo: Export nach Korrektur erneut freigeben"},
            grund="Demo: Exportlauf nach gepruefter Korrektur wieder oeffnen",
            angefordert_von=kolonnenfuehrer.id,
            freigegeben_von=admin.id,
            status="freigegeben",
            entschieden_am=jetzt + timedelta(hours=2),
            angefordert_am=jetzt + timedelta(hours=1),
            ablauf_am=jetzt + timedelta(days=7),
        ),
    ]
    for freigabe in freigaben:
        db.add(freigabe)
    await db.flush()

    return len(korrekturen), len(freigaben)
