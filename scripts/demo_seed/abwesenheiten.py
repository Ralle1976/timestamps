"""Demo-Seed v3: Abwesenheitsarten, Urlaubskonten und Betriebsferien (MS 12).

Der Basis-Seed legt nur drei Antraege an. Ohne Abwesenheitskatalog,
Urlaubskonten und Betriebsferien bleibt die Urlaubsabrechnung im Demo
leer und der Monatsabschluss rechnet mit Null-Salden.
"""
from datetime import date, timedelta
from decimal import Decimal
from typing import List, Tuple

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.abwesenheit import Abwesenheitsart, Betriebsferien
from app.models.arbeitszeitkalender import Feiertag
from app.models.mitarbeiter import Mitarbeiter
from app.models.tenant import Tenant
from app.models.urlaubskonto import Urlaubskonto
from app.services.feiertagskalender import feiertage_fuer_jahr

# Der Katalog muss den Codes von AntragTyp (app/models/antrag_typen.py) und
# dem DB-CHECK check_typ_values entsprechen — ein Antrag mit einem anderen
# Code wuerde abgewiesen. Werte wie in STANDARD_KATALOG
# (app/services/abwesenheitskatalog_service.py).
# (code, bezeichnung, kategorie, genehmigung_noetig, bezahlt, max_tage_jahr)
ABWESENHEITSARTEN = (
    ("urlaub", "Erholungsurlaub", "urlaub", True, True, None),
    ("sonderurlaub", "Sonderurlaub", "urlaub", True, True, None),
    ("krank", "Krankheit mit LFZ (≤ 6 W.)", "krank", False, True, None),
    ("krank_ohne_lfz", "Krank ohne LFZ (> 6 W. / Krankengeld)", "krank", False, False, None),
    ("kind_krank", "Kind-Krank", "krank", False, True, 15),
    ("berufsschule", "Berufsschule", "bildung", True, True, None),
    ("fortbildung", "Fortbildung", "bildung", True, True, None),
    ("mutterschutz", "Mutterschutz", "schutz", False, True, None),
    ("elternzeit", "Elternzeit", "schutz", True, False, None),
    ("fza", "Überstundenabbau (Freizeitausgleich)", "ausgleich", True, True, None),
    ("unbezahlt", "Unbezahlte Freistellung", "sonstiges", True, False, None),
    ("kurzarbeit", "Kurzarbeit", "ausgleich", True, False, None),
    ("saison_kug", "Saison-Kurzarbeitergeld", "ausgleich", True, False, None),
)

# Jahresanspruch in Tagen je Rolle (30 Tage Urlaub im Baugewerbe).
JAHRESANSPRUCH = {
    "mitarbeiter": Decimal("28.0"),
    "kolonnenfuehrer": Decimal("30.0"),
    "admin": Decimal("30.0"),
    "projektleiter": Decimal("30.0"),
    "sachbearbeiter_lohn": Decimal("30.0"),
    "pruefer_readonly": Decimal("30.0"),
}


async def seed_abwesenheiten(
    db: AsyncSession,
    *,
    tenant: Tenant,
    employees: List[Mitarbeiter],
    today: date,
) -> Tuple[int, int]:
    """Legt Abwesenheitsarten, Urlaubskonten und Betriebsferien an."""
    arten: List[Abwesenheitsart] = []
    for code, bezeichnung, kategorie, genehmigung, bezahlt, max_tage in ABWESENHEITSARTEN:
        art = Abwesenheitsart(
            tenant_id=tenant.id,
            code=code,
            bezeichnung=bezeichnung,
            kategorie=kategorie,
            genehmigung_noetig=genehmigung,
            aktiv=True,
            max_tage_jahr=max_tage,
            bezahlt=bezahlt,
            farbe=None,
            hinweis=None,
        )
        db.add(art)
        arten.append(art)
    await db.flush()

    konten = 0
    for mitarbeiter in employees:
        anspruch = JAHRESANSPRUCH.get(mitarbeiter.rolle, Decimal("28.0"))
        # Ein Teil des Anspruchs ist bereits verreicht (Urlaub im Demo).
        verreicht = Decimal("5.0") if mitarbeiter.rolle == "mitarbeiter" else Decimal("0.0")
        db.add(
            Urlaubskonto(
                tenant_id=tenant.id,
                user_id=mitarbeiter.id,
                vertreter_id=None,
                jahr=today.year,
                jahresanspruch_tage=anspruch,
                uebertrag_tage=Decimal("0.0"),
                eintrittsdatum=None,
                austrittsdatum=None,
                verfallen_am=date(today.year + 1, 3, 31),
                verreichte_tage_snapshot=verreicht,
                notiz="Demo-Konto",
            )
        )
        konten += 1
    await db.flush()

    # Betriebsferien: eine Baustellenpause im laufenden Quartal. Das Jahr
    # muss zum Zeitraum passen (der Service setzt jahr = von_datum.year).
    von_datum = date(today.year, today.month, 1) + timedelta(days=60)
    db.add(
        Betriebsferien(
            tenant_id=tenant.id,
            von_datum=von_datum,
            bis_datum=von_datum + timedelta(days=7),
            bezeichnung="Baustellenpause (Demo)",
            jahr=von_datum.year,
        )
    )
    for jahr in (today.year, today.year + 1):
        for ft in feiertage_fuer_jahr("de-nw", jahr):
            db.add(
                Feiertag(
                    tenant_id=tenant.id,
                    datum=ft.datum,
                    bezeichnung=ft.bezeichnung,
                    halber_tag=ft.halber_tag,
                )
            )
    await db.flush()

    return len(arten), konten
