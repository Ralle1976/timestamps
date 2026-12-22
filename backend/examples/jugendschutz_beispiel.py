"""
Beispiel-Skript für JArbSchG Model Nutzung
Demonstrates how to use the youth protection models
"""
from datetime import date, datetime, timedelta
from uuid import uuid4
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.jugendschutz import (
    JugendschutzProfil, 
    JugendschutzRestriktion, 
    JugendschutzVerstoss,
    Altersgruppe,
    VerstossTyp,
    Schweregrad
)
from app.models.mitarbeiter import Mitarbeiter
from app.models.tenant import Tenant


async def create_jugendschutz_profil_example(db: AsyncSession, tenant_id: str, employee_id: str):
    """
    Beispiel: Erstelle ein JugendschutzProfil für einen jugendlichen Mitarbeiter
    """
    # Berechne Geburtsdatum für 16-jährigen
    heute = date.today()
    geburtsdatum = heute.replace(year=heute.year - 16)
    
    # Erstelle JugendschutzProfil
    profil = JugendschutzProfil(
        tenant_id=tenant_id,
        employee_id=employee_id,
        geburtsdatum=geburtsdatum,
        altersgruppe=Altersgruppe.JUGENDLICH.value,
        vollzeitschulpflicht=False,  # Keine Vollzeitschulpflicht mehr
        berufsschultage=2,  # 2 Berufsschultage pro Woche
        ausbildungsverhaeltnis=True,  # In Ausbildung
        eltern_email="eltern@example.com"
    )
    
    db.add(profil)
    await db.flush()  # Damit wir die ID für die Restriktionen bekommen
    
    # Erstelle Standard-Restriktionen für Jugendliche
    restriktion = JugendschutzRestriktion(
        tenant_id=tenant_id,
        employee_id=employee_id,
        profil_id=profil.id,
        max_tagesarbeitszeit=8,  # Max 8 Stunden pro Tag
        max_wochenarbeitszeit=40,  # Max 40 Stunden pro Woche
        arbeitszeitfenster_start="06:00",  # Nur zwischen 6:00 und 20:00
        arbeitszeitfenster_ende="20:00",
        nachtarbeitsverbot=True,  # Keine Nachtarbeit
        sonntagsarbeitsverbot=True,  # Keine Sonntagsarbeit
        feiertagsarbeitsverbot=True,  # Keine Feiertagsarbeit
        min_destruhezeit_nach_nachtarbeit=14,  # Mindestens 14 Stunden Ruhe
        ersatzruhetag_nach_sonntagsarbeit=True  # Ersatzruhetag nach Sonntagsarbeit
    )
    
    db.add(restriktion)
    
    return profil, restriktion


async def document_verstoss_example(db: AsyncSession, tenant_id: str, employee_id: str, profil_id: str):
    """
    Beispiel: Dokumentiere einen JArbSchG-Verstoß
    """
    verstoss = JugendschutzVerstoss(
        tenant_id=tenant_id,
        employee_id=employee_id,
        profil_id=profil_id,
        datum=date.today(),
        verstoss_typ=VerstossTyp.MAX_TAGESARBEITSZEIT.value,
        schweregrad=Schweregrad.KRITISCH.value,
        beschreibung="Jugendlicher hat 9 Stunden an einem Tag gearbeitet (JArbSchG §8). Max erlaubt: 8 Stunden.",
        gemeldet_an="vorgesetzter@example.com, aufsichtsbehoerde@example.com",
        massnahme="Mitarbeiter wurde sofort nach 8 Stunden befreit. Eltern wurden informiert.",
        blockierung_erfolgt=True,  # Harte Blockierung
        system_benachrichtigung=True
    )
    
    db.add(verstoss)
    return verstoss


async def check_jugendschutz_konformitaet(db: AsyncSession, tenant_id: str, employee_id: str, arbeitsstunden_heute: int, arbeitsstunden_woche: int):
    """
    Beispiel: Prüfe JArbSchG-Konformität
    """
    # Hole Restriktionen für Mitarbeiter
    query = select(JugendschutzRestriktion).where(
        JugendschutzRestriktion.tenant_id == tenant_id,
        JugendschutzRestriktion.employee_id == employee_id
    )
    result = await db.execute(query)
    restriktion = result.scalar_one_or_none()
    
    if not restriktion:
        return {"konform": True, "nachricht": "Keine Jugendschutz-Restriktionen gefunden"}
    
    # Prüfe Tagesarbeitszeit
    if arbeitsstunden_heute > restriktion.max_tagesarbeitszeit:
        return {
            "konform": False, 
            "verstoss_typ": VerstossTyp.MAX_TAGESARBEITSZEIT.value,
            "schweregrad": Schweregrad.BLOCKIERUNG.value,
            "nachricht": f"Tagesarbeitszeit überschritten: {arbeitsstunden_heute}h > {restriktion.max_tagesarbeitszeit}h erlaubt"
        }
    
    # Prüfe Wochenarbeitszeit
    if arbeitsstunden_woche > restriktion.max_wochenarbeitszeit:
        return {
            "konform": False, 
            "verstoss_typ": VerstossTyp.MAX_WOCHENARBEITSZEIT.value,
            "schweregrad": Schweregrad.KRITISCH.value,
            "nachricht": f"Wochenarbeitszeit überschritten: {arbeitsstunden_woche}h > {restriktion.max_wochenarbeitszeit}h erlaubt"
        }
    
    return {"konform": True, "nachricht": "JArbSchG-konform"}


async def get_jugendschutz_status(db: AsyncSession, tenant_id: str, employee_id: str):
    """
    Beispiel: Hole vollständigen JArbSchG-Status für einen Mitarbeiter
    """
    # Hole Profil und Restriktionen
    profil_query = select(JugendschutzProfil).where(
        JugendschutzProfil.tenant_id == tenant_id,
        JugendschutzProfil.employee_id == employee_id
    )
    restriktion_query = select(JugendschutzRestriktion).where(
        JugendschutzRestriktion.tenant_id == tenant_id,
        JugendschutzRestriktion.employee_id == employee_id
    )
    
    profil_result = await db.execute(profil_query)
    restriktion_result = await db.execute(restriktion_query)
    
    profil = profil_result.scalar_one_or_none()
    restriktion = restriktion_result.scalar_one_or_none()
    
    if not profil or not restriktion:
        return {"status": "UNBEKANNT", "nachricht": "Keine Jugendschutz-Daten gefunden"}
    
    # Zähle offene Verstöße
    verstoss_query = select(JugendschutzVerstoss).where(
        JugendschutzVerstoss.tenant_id == tenant_id,
        JugendschutzVerstoss.employee_id == employee_id,
        JugendschutzVerstoss.abgeschlossen == False
    )
    verstoss_result = await db.execute(verstoss_query)
    offene_verstoesse = len(verstoss_result.scalars().all())
    
    # Bestimme Gesamtstatus
    if offene_verstoesse > 0:
        status = "VERSTOESSIG"
        farbe = "rot"
    elif profil.altersgruppe == Altersgruppe.VOLLJAEHRIG.value:
        status = "VOLLJAEHRIG"
        farbe = "grün"
    else:
        status = "KONFORM"
        farbe = "grün"
    
    return {
        "status": status,
        "farbe": farbe,
        "altersgruppe": profil.altersgruppe,
        "alter_in_jahren": profil.alter_in_jahren,
        "jarbchg_relevant": profil.ist_jarbchg_relevant,
        "offene_verstoesse": offene_verstoesse,
        "arbeitszeit_grenzen": {
            "max_tagesarbeitszeit": restriktion.max_tagesarbeitszeit,
            "max_wochenarbeitszeit": restriktion.max_wochenarbeitszeit,
            "arbeitszeitfenster": f"{restriktion.arbeitszeitfenster_start}-{restriktion.arbeitszeitfenster_ende}"
        }
    }


# Beispiel-Usage-Funktion
async def beispiel_nutzung(db: AsyncSession):
    """
    Komplettes Beispiel für die Nutzung der JArbSchG Models
    """
    # Angenommen, wir haben einen Tenant und Mitarbeiter
    tenant_id = uuid4()
    employee_id = uuid4()
    
    print("=== JArbSchG Beispiel-Nutzung ===")
    
    # 1. Erstelle JugendschutzProfil und Restriktionen
    print("1. Erstelle JugendschutzProfil...")
    profil, restriktion = await create_jugendschutz_profil_example(db, tenant_id, employee_id)
    print(f"   Profil erstellt: {profil.altersgruppe}, Alter: {profil.alter_in_jahren}")
    print(f"   Restriktionen: {restriktion.max_tagesarbeitszeit}h/Tag, {restriktion.max_wochenarbeitszeit}h/Woche")
    
    # 2. Prüfe Konformität
    print("\n2. Prüfe JArbSchG-Konformität...")
    konformitaet = await check_jugendschutz_konformitaet(db, tenant_id, employee_id, 7, 35)
    print(f"   Status: {konformitaet['nachricht']}")
    
    # 3. Dokumentiere Verstoß
    print("\n3. Dokumentiere Verstoß...")
    verstoss = await document_verstoss_example(db, tenant_id, employee_id, profil.id)
    print(f"   Verstoß dokumentiert: {verstoss.verstoss_typ}, Schwere: {verstoss.schweregrad}")
    
    # 4. Hole Gesamtstatus
    print("\n4. Hole JArbSchG-Status...")
    status = await get_jugendschutz_status(db, tenant_id, employee_id)
    print(f"   Status: {status['status']} ({status['farbe']})")
    print(f"   Offene Verstöße: {status['offene_verstoesse']}")
    
    await db.commit()
    print("\n✅ Beispiel abgeschlossen!")


if __name__ == "__main__":
    import asyncio
    from starlette.requests import Request

    from app.db.database import get_db

    async def main():
        # get_db binds the tenant of request.state to every transaction (#282); this example has none
        request = Request({"type": "http", "state": {"tenant_id": None, "user_id": None, "role": None}})
        async for db in get_db(request):
            try:
                await beispiel_nutzung(db)
            except Exception as e:
                print(f"Fehler: {e}")
                await db.rollback()
            finally:
                await db.close()
            break
    
    asyncio.run(main())