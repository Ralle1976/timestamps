"""
TimeStamps Backend - Abwesenheitskatalog-Service (MS 12)

Pro Mandant pflegbarer DACH-Abwesenheitskatalog (Antragstypen mit
Rechtshinweisen) und Betriebsferien. Der Standardkatalog wird beim
ersten Zugriff lazily eingesät (get_or_create je Code, gegen die
UNIQUE(tenant, code)-Race absicherte Insert-Reihenfolge).

Antrag-Anbindung: die Codes hier sind dieselben wie im AntragTyp-Enum
und im DB-Constraint check_typ_values auf antrag.typ — der Katalog
steuert Anzeige/Genehmigungs-Workflow (genehmigung_noetig), Farben und
Rechtshinweise der Oberfläche.
"""
import re
from datetime import date
from typing import List, Optional, Sequence
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.abwesenheit import Abwesenheitsart, Betriebsferien
from app.models.antrag import Antrag

# codes must match AntragTyp values + DB check_typ_values
_CODE_RE = re.compile(r"^[a-z][a-z0-9_]{1,39}$")
_KATEGORIEN = ("urlaub", "krank", "bildung", "schutz", "ausgleich", "sonstiges")

# Standardkatalog (12 Einträge): genehmigung_noetig=False = Anzeige-
# Workflow (wie krank §5 EFZG). Rechtshinweise bewusst kurz — Details
# (Tarifverträge, Kinderzahl, Fristen) bleiben Mandant-Sache.
STANDARD_KATALOG: tuple[dict, ...] = (
    {
        "code": "urlaub", "bezeichnung": "Erholungsurlaub", "kategorie": "urlaub",
        "genehmigung_noetig": True, "bezahlt": True, "max_tage_jahr": None,
        "hinweis": "Gesetzlicher Mindesturlaub (§3 BUrlG); Resturlaub verfällt grds. zum 31.03. des Folgejahres (§7 BUrlG).",
    },
    {
        "code": "sonderurlaub", "bezeichnung": "Sonderurlaub", "kategorie": "urlaub",
        "genehmigung_noetig": True, "bezahlt": True, "max_tage_jahr": None,
        "hinweis": "Bezahlte Freistellung aus persönlichen Gründen (§616 BGB); Umfang tarif-/vertraglich geregelt.",
    },
    {
        "code": "krank", "bezeichnung": "Krankheit mit LFZ (≤ 6 W.)", "kategorie": "krank",
        "genehmigung_noetig": False, "bezahlt": True, "max_tage_jahr": None,
        "hinweis": "Arbeitsunfähigkeit mit Lohnfortzahlung bis 6 Wochen (§3/§5 EFZG, eAU ab 3. Kalendertag) — Anzeige, keine Genehmigung.",
    },
    {
        "code": "krank_ohne_lfz", "bezeichnung": "Krank ohne LFZ (> 6 W. / Krankengeld)", "kategorie": "krank",
        "genehmigung_noetig": False, "bezahlt": False, "max_tage_jahr": None,
        "hinweis": "Arbeitsunfähigkeit nach 6 Wochen ohne Arbeitgeber-Lohnfortzahlung (§44 SGB V Krankengeld) — separat für Lohnbüro ausgewertet.",
    },
    {
        "code": "kind_krank", "bezeichnung": "Kind-Krank", "kategorie": "krank",
        "genehmigung_noetig": False, "bezahlt": True, "max_tage_jahr": 15,
        "hinweis": "Freistellung bei Erkrankung des Kindes (§25 BEsGG); je Kind bis 15 Arbeitstage/Jahr, Nachweis nötig.",
    },
    {
        "code": "berufsschule", "bezeichnung": "Berufsschule", "kategorie": "bildung",
        "genehmigung_noetig": True, "bezahlt": True, "max_tage_jahr": None,
        "hinweis": "Berufsschulbesuch während der Ausbildung (BBiG) — Freistellung mit Lohnfortzahlung.",
    },
    {
        "code": "fortbildung", "bezeichnung": "Fortbildung", "kategorie": "bildung",
        "genehmigung_noetig": True, "bezahlt": True, "max_tage_jahr": None,
        "hinweis": "Fort-/Weiterbildung; Freistellung und Kosten nach Tarif-/Betriebsvereinbarung.",
    },
    {
        "code": "mutterschutz", "bezeichnung": "Mutterschutz", "kategorie": "schutz",
        "genehmigung_noetig": False, "bezahlt": True, "max_tage_jahr": None,
        "hinweis": "Mutterschutzfristen und Beschäftigungsverbote (MuSchG) — Anzeige/Verwaltung, kein Antrag.",
    },
    {
        "code": "elternzeit", "bezeichnung": "Elternzeit", "kategorie": "schutz",
        "genehmigung_noetig": True, "bezahlt": False, "max_tage_jahr": None,
        "hinweis": "Elternzeit (BEEG) bis zur Vollendung des 3. Lebensjahres, fristgebundene Beantragung.",
    },
    {
        "code": "fza", "bezeichnung": "Überstundenabbau (Freizeitausgleich)", "kategorie": "ausgleich",
        "genehmigung_noetig": True, "bezahlt": True, "max_tage_jahr": None,
        "hinweis": "Freizeitausgleich für geleistete Überstunden — mindert das Überstundenkonto.",
    },
    {
        "code": "unbezahlt", "bezeichnung": "Unbezahlte Freistellung", "kategorie": "sonstiges",
        "genehmigung_noetig": True, "bezahlt": False, "max_tage_jahr": None,
        "hinweis": "Unbezahlte Freistellung auf Vereinbarung (kein Urlaubsanspruch).",
    },
    {
        "code": "kurzarbeit", "bezeichnung": "Kurzarbeit", "kategorie": "ausgleich",
        "genehmigung_noetig": True, "bezahlt": False, "max_tage_jahr": None,
        "hinweis": "Kurzarbeitergeld (KUG, SGB III): reduzierte Arbeitszeit, Lohnausfall teilweise durch KUG abgefedert.",
    },
    {
        "code": "saison_kug", "bezeichnung": "Saison-Kurzarbeitergeld", "kategorie": "ausgleich",
        "genehmigung_noetig": True, "bezahlt": False, "max_tage_jahr": None,
        "hinweis": "Saison-Kurzarbeitergeld (§96 SGB III) für saisonale Beschäftigungsausfälle im Baugewerbe u.a.",
    },
)


def _validiere_code(code: str) -> str:
    if not _CODE_RE.match(code or ""):
        raise ValueError(
            "Code muss dem Format ^[a-z][a-z0-9_]{1,39}$ entsprechen"
        )
    return code


async def seed_standardkatalog(db: AsyncSession, tenant_id: UUID) -> int:
    """Sät fehlende Standard-Einträge; gibt die Anzahl neuer Zeilen zurück."""
    result = await db.execute(
        select(Abwesenheitsart.code).where(Abwesenheitsart.tenant_id == tenant_id)
    )
    vorhanden = set(result.scalars().all())
    neu = 0
    for entry in STANDARD_KATALOG:
        if entry["code"] in vorhanden:
            continue
        db.add(Abwesenheitsart(tenant_id=tenant_id, **entry))
        neu += 1
    if neu:
        await db.flush()
    return neu


async def katalog_lesen(
    db: AsyncSession, tenant_id: UUID, nur_aktiv: bool = True
) -> List[Abwesenheitsart]:
    """Katalog lesen; säät beim ersten Zugriff automatisch den Standardkatalog."""
    await seed_standardkatalog(db, tenant_id)
    query = select(Abwesenheitsart).where(Abwesenheitsart.tenant_id == tenant_id)
    if nur_aktiv:
        query = query.where(Abwesenheitsart.aktiv == True)  # noqa: E712
    query = query.order_by(Abwesenheitsart.kategorie, Abwesenheitsart.code)
    result = await db.execute(query)
    return list(result.scalars().all())


async def eintrag_erstellen(
    db: AsyncSession, tenant_id: UUID, **felder
) -> Abwesenheitsart:
    code = _validiere_code(felder["code"])
    if felder.get("kategorie") not in _KATEGORIEN:
        raise ValueError(f"Unbekannte Kategorie: {felder.get('kategorie')!r}")
    result = await db.execute(
        select(Abwesenheitsart).where(
            Abwesenheitsart.tenant_id == tenant_id,
            Abwesenheitsart.code == code,
        )
    )
    if result.scalar_one_or_none() is not None:
        raise ValueError(f"Code bereits belegt: {code}")
    eintrag = Abwesenheitsart(tenant_id=tenant_id, **felder)
    db.add(eintrag)
    await db.flush()
    return eintrag


async def eintrag_aktualisieren(
    db: AsyncSession, tenant_id: UUID, code: str, **felder
) -> Optional[Abwesenheitsart]:
    result = await db.execute(
        select(Abwesenheitsart).where(
            Abwesenheitsart.tenant_id == tenant_id,
            Abwesenheitsart.code == code,
        )
    )
    eintrag = result.scalar_one_or_none()
    if eintrag is None:
        return None
    if "kategorie" in felder and felder["kategorie"] not in _KATEGORIEN:
        raise ValueError(f"Unbekannte Kategorie: {felder['kategorie']!r}")
    for name, wert in felder.items():
        if wert is not None:
            setattr(eintrag, name, wert)
    await db.flush()
    return eintrag


# =============================================================================
# Betriebsferien
# =============================================================================


async def betriebsferien_lesen(
    db: AsyncSession, tenant_id: UUID, jahr: Optional[int] = None
) -> List[Betriebsferien]:
    query = select(Betriebsferien).where(Betriebsferien.tenant_id == tenant_id)
    if jahr is not None:
        query = query.where(Betriebsferien.jahr == jahr)
    query = query.order_by(Betriebsferien.von_datum)
    result = await db.execute(query)
    return list(result.scalars().all())


async def betriebsferien_erstellen(
    db: AsyncSession,
    tenant_id: UUID,
    von_datum: date,
    bis_datum: date,
    bezeichnung: str,
) -> Betriebsferien:
    if bis_datum < von_datum:
        raise ValueError("bis_datum liegt vor von_datum")
    result = await db.execute(
        select(Betriebsferien).where(
            Betriebsferien.tenant_id == tenant_id,
            Betriebsferien.von_datum <= bis_datum,
            Betriebsferien.bis_datum >= von_datum,
        )
    )
    ueberlappend = result.scalars().first()
    if ueberlappend is not None:
        raise ValueError(
            "Überlappt mit bestehenden Betriebsferien "
            f"({ueberlappend.von_datum.isoformat()}–{ueberlappend.bis_datum.isoformat()})"
        )
    ferien = Betriebsferien(
        tenant_id=tenant_id,
        von_datum=von_datum,
        bis_datum=bis_datum,
        bezeichnung=bezeichnung,
        jahr=von_datum.year,
    )
    db.add(ferien)
    await db.flush()
    return ferien


async def betriebsferien_loeschen(
    db: AsyncSession, tenant_id: UUID, ferien_id: UUID
) -> Optional[Betriebsferien]:
    result = await db.execute(
        select(Betriebsferien).where(
            Betriebsferien.tenant_id == tenant_id,
            Betriebsferien.id == ferien_id,
        )
    )
    ferien = result.scalar_one_or_none()
    if ferien is None:
        return None
    await db.delete(ferien)
    await db.flush()
    return ferien


async def zeitraum_gesperrt(
    db: AsyncSession, tenant_id: UUID, von_datum: date, bis_datum: date
) -> Optional[Betriebsferien]:
    """Erste Betriebsferien, die den Zeitraum schneiden (Antrags-Gate)."""
    result = await db.execute(
        select(Betriebsferien).where(
            Betriebsferien.tenant_id == tenant_id,
            Betriebsferien.von_datum <= bis_datum,
            Betriebsferien.bis_datum >= von_datum,
        )
    )
    return result.scalars().first()


async def genehmigte_urlaubs_antraege_im_zeitraum(
    db: AsyncSession,
    tenant_id: UUID,
    von_datum: date,
    bis_datum: date,
    user_ids: Optional[Sequence[UUID]] = None,
) -> List[Antrag]:
    """Genehmigte Abwesenheits-Anträge im Zeitraum (Kollisions-/Blocker-Grundlage).
    gleitzeit ist kein Abwesenheitstag."""
    query = select(Antrag).where(
        Antrag.tenant_id == tenant_id,
        Antrag.status == "genehmigt",
        Antrag.typ != "gleitzeit",
        Antrag.von_datum <= bis_datum,
        Antrag.bis_datum >= von_datum,
    )
    if user_ids is not None:
        query = query.where(Antrag.user_id.in_(user_ids))
    result = await db.execute(query)
    return list(result.scalars().all())
