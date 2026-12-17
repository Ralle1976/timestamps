"""
TimeStamps Backend - Planungstafel: Batch-Zuweisung (Planer 2.0)

POST /planungstafel/zuweisung — weist einen Auftrag ueber einen Zeitraum
einem Slot an mehrere Ziele (Mitarbeiter, Fahrzeug-/Maschinen-Ressource,
Kolonne) zu. Kolonnen werden zu einem Einsatz je aktivem Mitglied mit
kolonne_id expandiert. Blockierende Abwesenheit (genehmigt oder angezeigt)
ueberspringt den Tag; alle
uebrigen Konflikte (Doppelbelegung, Maschine, Ruhezeit, Wegezeit) werden
gegenueber den bestehenden Einsaetzen BERICHTET, nicht blockiert —
konsistent mit dem Einzel-Endpunkt POST /planungstafel/einsaetze.
Validierung ist alles-oder-nichts: ein ungueltiges Ziel -> 422, nichts
gespeichert. Der Service flusht nur; Commit + AuditLog macht der Router.
"""
from datetime import timedelta
from types import SimpleNamespace
from typing import Dict, List, Optional, Sequence
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Einsatz
from app.models.planungstafel_schemas import (
    ZuweisungKonfliktOut, ZuweisungRequest, ZuweisungResponse,
    ZuweisungUebersprungenOut,
)
from app.repositories.planungstafel_repo import PlanungstafelRepo
from app.services.planungstafel_ressourcen import (
    PLANBARE_RESSOURCE_TYPEN, TYP_LABELS, PlanungstafelFehler,
)
from app.services.planungstafel_wegezeit import (
    Standorte, pruefe_zeitkonflikt_fuer, ruhezeit_verletzt,
)

MAX_TAGE = 62
MAX_EINSAETZE = 500


async def zuweisung_anlegen(
    session: AsyncSession,
    repo: PlanungstafelRepo,
    *,
    tenant_id: UUID,
    data: ZuweisungRequest,
) -> ZuweisungResponse:
    if data.bis < data.von:
        raise PlanungstafelFehler("bis muss auf oder hinter von liegen", 422)
    if (data.bis - data.von).days > MAX_TAGE:
        raise PlanungstafelFehler(f"Zeitraum auf {MAX_TAGE} Tage begrenzt", 422)

    wochentage = set(data.wochentage or ())
    tage = [
        data.von + timedelta(days=i)
        for i in range((data.bis - data.von).days + 1)
        if not wochentage or (data.von + timedelta(days=i)).weekday() in wochentage
    ]

    # Ziele validieren (alles-oder-nichts, bevor irgendwas gespeichert wird)
    hauptziele: List[tuple] = []  # ("mitarbeiter", m) | ("ressource", r) | ("kolonne", k)
    for ziel in data.ziele:
        if ziel.mitarbeiter_id is not None:
            mitarbeiter = await repo.get_mitarbeiter(
                tenant_id=tenant_id, mitarbeiter_id=ziel.mitarbeiter_id,
            )
            if mitarbeiter is None:
                raise PlanungstafelFehler("Mitarbeiter existiert nicht im Mandanten", 422)
            if not mitarbeiter.is_active:
                raise PlanungstafelFehler("Mitarbeiter ist deaktiviert", 422)
            hauptziele.append(("mitarbeiter", mitarbeiter))
        elif ziel.ressource_id is not None:
            ressource = await repo.get_ressource(
                tenant_id=tenant_id, ressource_id=ziel.ressource_id,
            )
            if ressource is None or ressource.typ not in PLANBARE_RESSOURCE_TYPEN:
                raise PlanungstafelFehler("Ressource existiert nicht oder ist nicht planbar", 422)
            if not ressource.ist_aktiv:
                raise PlanungstafelFehler("Ressource ist deaktiviert", 422)
            hauptziele.append(("ressource", ressource))
        else:
            kolonne = await repo.get_kolonne(
                tenant_id=tenant_id, kolonne_id=ziel.kolonne_id,
            )
            if kolonne is None:
                raise PlanungstafelFehler("Kolonne existiert nicht im Mandanten", 422)
            if not kolonne.is_active:
                raise PlanungstafelFehler("Kolonne ist deaktiviert", 422)
            hauptziele.append(("kolonne", kolonne))

    # Auftrag und Maschine muessen im Mandanten existieren — sonst haengen
    # die neuen Einsaetze an einem fremden Satz.
    auftrag = await repo.get_auftrag(tenant_id=tenant_id, auftrag_id=data.auftrag_id)
    if auftrag is None:
        raise PlanungstafelFehler("Auftrag existiert nicht im Mandanten", 422)
    if not getattr(auftrag, "is_active", True):
        raise PlanungstafelFehler("Auftrag ist deaktiviert", 422)
    if data.maschine_id is not None:
        maschine = await repo.get_maschine(tenant_id=tenant_id, maschine_id=data.maschine_id)
        if maschine is None:
            raise PlanungstafelFehler("Maschine existiert nicht im Mandanten", 422)
        if not maschine.is_active:
            raise PlanungstafelFehler("Maschine ist deaktiviert", 422)

    # Expansion: Kolonne -> ein Einsatz je aktivem Mitglied (kolonne_id gesetzt).
    # Wer mehrfach getroffen wird — direkt und ueber seine Kolonne — bekommt je
    # Tag genau einen Einsatz; die Kolonne wird nachgetragen.
    termine: Dict[tuple, tuple] = {}  # (ziel_typ, objekt.id, datum) -> (ziel_typ, objekt, datum, kolonne_id)
    for ziel_typ, objekt in hauptziele:
        if ziel_typ == "kolonne":
            mitglieder = await repo.list_kolonne_mitglieder(
                tenant_id=tenant_id, kolonne_id=objekt.id,
            )
            for mitglied in mitglieder:
                for tag in tage:
                    termine[("mitarbeiter", mitglied.id, tag)] = (
                        "mitarbeiter", mitglied, tag, objekt.id,
                    )
        else:
            for tag in tage:
                termine.setdefault(
                    (ziel_typ, objekt.id, tag), (ziel_typ, objekt, tag, None),
                )
    if len(termine) > MAX_EINSAETZE:
        raise PlanungstafelFehler(
            f"Zuweisung würde {len(termine)} Einsätze erzeugen "
            f"(Obergrenze {MAX_EINSAETZE})",
            422,
        )

    ma_ids = list({
        objekt.id for (typ, objekt, _, _) in termine.values() if typ == "mitarbeiter"
    })
    abwesenheiten = await repo.list_genehmigte_abwesenheiten(
        tenant_id=tenant_id, von=data.von, bis=data.bis, mitarbeiter_ids=ma_ids,
    )
    abwesenheiten_je_ma: Dict[UUID, list] = {}
    for abwesenheit in abwesenheiten:
        abwesenheiten_je_ma.setdefault(abwesenheit.user_id, []).append(abwesenheit)

    # Bestand fuer Konflikt-Pruefung (inkl. Vortag fuer Ruhe-/Wegezeit);
    # abgesagte Einsaetze belegen nichts.
    bestand = await repo.list_einsaetze(
        tenant_id=tenant_id, von=data.von - timedelta(days=1), bis=data.bis,
    )
    # Standort-Pins fuer den Wegezeit-Hinweis: der neue Auftrag und die
    # Auftraege der Einsaetze, mit denen er verglichen wird.
    standorte_fn = getattr(repo, "list_primare_standorte", None)
    standorte: Standorte = (
        await standorte_fn(
            tenant_id=tenant_id,
            auftrag_ids=[data.auftrag_id, *(e.auftrag_id for e in bestand if e.auftrag_id)],
        )
        if callable(standorte_fn) else {}
    )
    bestand_je_ma: Dict[Optional[UUID], list] = {}
    bestand_je_ressource: Dict[Optional[UUID], list] = {}
    maschinen_belegung = set()
    for e in bestand:
        if e.status == "abgesagt":
            continue
        bestand_je_ma.setdefault(e.mitarbeiter_id, []).append(e)
        if e.ressource_id is not None:
            bestand_je_ressource.setdefault(e.ressource_id, []).append(e)
        if e.maschine_id is not None:
            maschinen_belegung.add((e.maschine_id, e.datum, e.slot))

    erstellt = 0
    uebersprungen: List[ZuweisungUebersprungenOut] = []
    konflikte: List[ZuweisungKonfliktOut] = []

    for ziel_typ, objekt, datum, kolonne_id in termine.values():
        if ziel_typ == "mitarbeiter":
            abwesenheit = next(
                (a for a in abwesenheiten_je_ma.get(objekt.id, [])
                 if a.von_datum <= datum <= a.bis_datum),
                None,
            )
            if abwesenheit is not None:
                uebersprungen.append(ZuweisungUebersprungenOut(
                    name=objekt.name,
                    grund=TYP_LABELS.get(abwesenheit.typ, abwesenheit.typ),
                    datum=datum,
                ))
                continue
            andere = [
                e for e in bestand_je_ma.get(objekt.id, [])
                if e.datum in (datum, datum - timedelta(days=1))
            ]
        else:
            andere = [
                e for e in bestand_je_ressource.get(objekt.id, [])
                if e.datum in (datum, datum - timedelta(days=1))
            ]

        konflikte.extend(pruefe_konflikte(
            ziel_typ=ziel_typ, objekt=objekt, datum=datum, slot=data.slot,
            auftrag_id=data.auftrag_id, maschine_id=data.maschine_id,
            andere=andere, maschinen_belegung=maschinen_belegung, standorte=standorte,
        ))
        # Die eben gepruefte Maschine ist ab jetzt belegt — weitere Ziele
        # desselben Tags melden die Doppelbelegung, die danach im Board steht.
        if data.maschine_id is not None:
            maschinen_belegung.add((data.maschine_id, datum, data.slot))

        einsatz = Einsatz(
            tenant_id=tenant_id,
            mitarbeiter_id=objekt.id if ziel_typ == "mitarbeiter" else None,
            ressource_id=objekt.id if ziel_typ == "ressource" else None,
            auftrag_id=data.auftrag_id,
            kolonne_id=kolonne_id,
            maschine_id=data.maschine_id,
            datum=datum,
            slot=data.slot,
            status="geplant",
            notiz=(data.notiz or "").strip() or None,
        )
        session.add(einsatz)
        erstellt += 1

    await session.flush()
    return ZuweisungResponse(
        erstellt=erstellt,
        uebersprungen=uebersprungen,
        konflikte=konflikte,
    )


async def einsaetze_bestaetigen(
    session: AsyncSession,
    repo: PlanungstafelRepo,
    *,
    tenant_id: UUID,
    ids: Sequence[UUID],
) -> int:
    """Setzt geplante Einsaetze auf "bestaetigt" und liefert die Zahl der
    Aenderungen. Alles-oder-nichts: fehlt eine ID im Mandanten oder ist
    storniert, passiert nichts. Abgesagte bleiben abgesagt."""
    gewuenscht = set(ids)
    einsaetze = await repo.list_einsaetze_nach_ids(tenant_id=tenant_id, ids=gewuenscht)
    if len(einsaetze) != len(gewuenscht):
        raise PlanungstafelFehler("Ein Einsatz existiert nicht im Mandanten", 422)
    geaendert = 0
    for einsatz in einsaetze:
        if einsatz.status == "geplant":
            einsatz.status = "bestaetigt"
            geaendert += 1
    await session.flush()
    return geaendert


def pruefe_konflikte(
    *, ziel_typ: str, objekt, datum, slot: str, auftrag_id: UUID,
    maschine_id: Optional[UUID], andere: Sequence, maschinen_belegung: set,
    start_zeit=None, end_zeit=None, standorte: Optional[Standorte] = None,
) -> List[ZuweisungKonfliktOut]:
    """Konflikte EINES Kandidaten gegen die bestehenden Einsaetze (Batch-Zuweisung,
    Woche kopieren, Ersatz-Vorschlag). Ohne Zeiten gelten die Slot-Standardzeiten."""
    konflikte: List[ZuweisungKonfliktOut] = []
    name = getattr(objekt, "name", None) or getattr(objekt, "anzeigename", "")

    if any(e.datum == datum and e.slot == slot for e in andere):
        konflikte.append(ZuweisungKonfliktOut(
            typ="doppelbelegung",
            text=f"{name} ist am {datum.isoformat()} im Slot {slot} doppelt eingeteilt",
            hart=True, datum=datum, slot=slot,
        ))
    # Maschinen-Kollisionen laufen ueber alle Mitarbeiter des Mandants
    if maschine_id is not None and (maschine_id, datum, slot) in maschinen_belegung:
        konflikte.append(ZuweisungKonfliktOut(
            typ="maschinenkonflikt",
            text=f"Maschine ist am {datum.isoformat()} im Slot {slot} doppelt belegt",
            hart=True, datum=datum, slot=slot,
        ))
    if ziel_typ == "mitarbeiter" and ruhezeit_verletzt(datum, slot, andere, start_zeit):
        konflikte.append(ZuweisungKonfliktOut(
            typ="ruhezeit",
            text=f"Ruhezeit unter 11 h für {name}: Einsatz am Vortag",
            hart=True, datum=datum, slot=slot,
        ))

    kandidat = SimpleNamespace(
        auftrag_id=auftrag_id, datum=datum, slot=slot,
        start_zeit=start_zeit, end_zeit=end_zeit, status="geplant", is_storniert=False,
    )
    paar = pruefe_zeitkonflikt_fuer(kandidat, andere, standorte)
    if paar is not None:
        typ, text = paar
        konflikte.append(ZuweisungKonfliktOut(
            typ=typ, text=text, hart=(typ != "wegezeit"), datum=datum, slot=slot,
        ))
    return konflikte
