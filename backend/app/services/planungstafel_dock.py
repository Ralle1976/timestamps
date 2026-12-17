"""
TimeStamps Backend - Planungstafel: Auftrags-Dock (Planer 2.0)

Baut die Dock-Liste offener/laufender Auftraege (status aktiv/pausiert
und is_active). Ist-Stunden kommen als gruppierte Aggregation aus dem
Repo (nicht stornierte Zeiteintraege), Plan-Stunden entsprechend aus
den nicht abgesagten/stornierten Einsaetzen. Qualifikationen und Geraete
sind ABGELEITET aus den Einsaetzen des Auftrags ("bisher eingeplant"),
keine Soll-Vorgabe. Reiner Assembler, kein DB-Zugriff.
"""
from datetime import date
from typing import Dict, Optional, Sequence
from uuid import UUID

from app.models.planungstafel_schemas import AuftragDockOut

OFFENE_STATUS = ("aktiv", "pausiert")


async def lade_auftrags_dock(
    repo,
    *,
    tenant_id: UUID,
    auftraege: Sequence,
    maschinen: Sequence,
    qualifikationen: Sequence,
    mitarbeiter: Sequence,
    ressourcen: Sequence,
) -> Sequence[AuftragDockOut]:
    """Laedt die Dock-Aggregate (je ein gruppiertes Query, tenant-gefiltert)
    und baut die Zeilen; die Stammdaten kommen aus dem Board mit. Repos
    ohne Dock-Aggregate (alte Test-Stubs) liefern ein leeres Dock."""
    if not callable(getattr(repo, "auftrag_ist_stunden", None)):
        return []
    offene_ids = [
        a.id for a in auftraege
        if a.status in OFFENE_STATUS and a.is_active
    ]
    # Nur die offenen Auftraege aggregieren — nicht die ganze Historie des Mandanten.
    ist_map = await repo.auftrag_ist_stunden(tenant_id=tenant_id, auftrag_ids=offene_ids)
    plan_map = await repo.auftrag_plan_stunden(tenant_id=tenant_id, auftrag_ids=offene_ids)
    einsatz_ressourcen = await repo.auftrag_einsatz_ressourcen(
        tenant_id=tenant_id, auftrag_ids=offene_ids,
    )
    standort_name = await repo.auftrag_standort_namen(tenant_id=tenant_id)
    return baue_auftrags_dock(
        auftraege=auftraege,
        ist_map=ist_map,
        plan_map=plan_map,
        einsatz_ressourcen=einsatz_ressourcen,
        standort_name=standort_name,
        maschine_name={m.id: m.name for m in maschinen},
        qualifikation_name={q.id: q.name for q in qualifikationen},
        mitarbeiter_quali={m.id: m.qualifikation_id for m in mitarbeiter},
        ressourcen=ressourcen,
    )


def baue_auftrags_dock(
    *,
    auftraege: Sequence,
    ist_map: Dict[UUID, float],
    plan_map: Dict[UUID, float],
    einsatz_ressourcen: Sequence,
    standort_name: Dict[UUID, str],
    maschine_name: Dict[UUID, str],
    qualifikation_name: Dict[UUID, str],
    mitarbeiter_quali: Dict[UUID, Optional[UUID]],
    ressourcen: Sequence,
) -> Sequence[AuftragDockOut]:
    """Dock-Zeilen: Kunden vor internen Auftraegen, dann ende_datum (None
    zuletzt), dann Name."""
    ressource_map = {r.id: r for r in ressourcen}

    einsaetze_je_auftrag: Dict[UUID, list] = {}
    for auftrag_id, mitarbeiter_id, maschine_id, ressource_id in einsatz_ressourcen:
        einsaetze_je_auftrag.setdefault(auftrag_id, []).append(
            (mitarbeiter_id, maschine_id, ressource_id)
        )

    dock: list = []
    for auftrag in auftraege:
        if auftrag.status not in OFFENE_STATUS or not auftrag.is_active:
            continue
        ableitungen = einsaetze_je_auftrag.get(auftrag.id, [])

        qualifikationen = set()
        geraete = set()
        mitarbeiter_ids = set()
        for mitarbeiter_id, maschine_id, ressource_id in ableitungen:
            if mitarbeiter_id is not None:
                mitarbeiter_ids.add(mitarbeiter_id)
                quali_id = mitarbeiter_quali.get(mitarbeiter_id)
                if quali_id is not None:
                    name = qualifikation_name.get(quali_id)
                    if name:
                        qualifikationen.add(name)
            if maschine_id is not None:
                name = maschine_name.get(maschine_id)
                if name:
                    geraete.add(name)
            if ressource_id is not None:
                ressource = ressource_map.get(ressource_id)
                if ressource is not None:
                    geraete.add(ressource.anzeigename)
                    if ressource.benoetigte_qualifikation_id is not None:
                        name = qualifikation_name.get(ressource.benoetigte_qualifikation_id)
                        if name:
                            qualifikationen.add(name)

        soll = (
            float(auftrag.budget_stunden)
            if getattr(auftrag, "budget_stunden", None) is not None else None
        )
        ist = round(ist_map.get(auftrag.id, 0.0), 2)
        dock.append(AuftragDockOut(
            id=auftrag.id,
            nummer=auftrag.nummer,
            name=auftrag.name,
            ort=auftrag.adresse or standort_name.get(auftrag.id),
            kunde=auftrag.kunde,
            status=auftrag.status,
            intern=(getattr(auftrag, "typ", "kunde") == "intern"),
            start_datum=auftrag.start_datum,
            ende_datum=auftrag.ende_datum,
            soll_stunden=soll,
            ist_stunden=ist,
            plan_stunden=round(plan_map.get(auftrag.id, 0.0), 2),
            rest_stunden=(round(max(soll - ist, 0.0), 2) if soll is not None else None),
            qualifikationen=sorted(qualifikationen),
            geraete=sorted(geraete),
            mitarbeiter_zaehler=len(mitarbeiter_ids),
        ))

    dock.sort(key=lambda d: _sortierung(d))
    return dock


def _sortierung(dock: AuftragDockOut):
    ende = dock.ende_datum or date.max
    return (1 if dock.intern else 0, ende, dock.name.lower())
