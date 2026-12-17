"""
TimeStamps Backend - Planungstafel: Ersatz-Vorschlag (Planer 2.0, Slice 2)

GET /planungstafel/ersatzvorschlag — freie Mitarbeiter fuer einen Einsatz
mit Konflikt. Dieselbe Regel wie der Ersatz-Vorschlag des Terminplans
(planung_ersatz_service): Kandidat ist, wer den Einsatz ohne blockierenden
Konflikt uebernehmen kann — hier gegen die Tafel-Bestände: Abwesenheit,
Doppelbelegung, Maschine, Ruhezeit und Bedienpflicht. Wegezeit ist ein
Hinweis, kein Ausschluss; mit Standort-Pins beider Auftraege rechnet er
die Fahrzeit dazu (wegezeit_service, wie im Board). Das Umhaengen selbst
laeuft ueber den bestehenden Einsatz-Endpunkt; hier wird nur gelesen.
"""
from datetime import timedelta
from uuid import UUID

from app.models.planungstafel_assistent_schemas import (
    ErsatzKandidatOut,
    ErsatzVorschlagResponse,
)
from app.repositories.planungstafel_assistent_repo import PlanungstafelAssistentRepo
from app.repositories.planungstafel_repo import PlanungstafelRepo
from app.services.gps_service import haversine_distance_m
from app.services.planungstafel_bedienpflicht import (
    bediener_konflikte,
    index_je_auftrag_tag,
    pflichten_index,
)
from app.services.planungstafel_gruende import abwesenheit_text, konflikt_text
from app.services.planungstafel_ressourcen import PlanungstafelFehler
from app.services.planungstafel_wegezeit import Standorte
from app.services.planungstafel_zuweisung import pruefe_konflikte

MAX_VORSCHLAEGE = 20


async def ersatzvorschlag(
    repo: PlanungstafelRepo,
    ass: PlanungstafelAssistentRepo,
    *,
    tenant_id: UUID,
    einsatz_id: UUID,
) -> ErsatzVorschlagResponse:
    einsatz = await repo.get_einsatz(tenant_id=tenant_id, einsatz_id=einsatz_id)
    if einsatz is None or einsatz.is_storniert:
        raise PlanungstafelFehler("Einsatz existiert nicht im Mandanten", 404)
    if einsatz.status == "abgesagt":
        raise PlanungstafelFehler("Abgesagte Einsätze brauchen keinen Ersatz", 422)
    if einsatz.mitarbeiter_id is None:
        raise PlanungstafelFehler("Ersatz gibt es nur für Einsätze mit Mitarbeiter", 422)
    aktueller = await repo.get_mitarbeiter(
        tenant_id=tenant_id, mitarbeiter_id=einsatz.mitarbeiter_id,
    )
    if aktueller is None:
        raise PlanungstafelFehler("Mitarbeiter des Einsatzes existiert nicht mehr", 404)

    tag = einsatz.datum
    vortag = tag - timedelta(days=1)
    mitarbeiter = await repo.list_mitarbeiter(tenant_id=tenant_id)
    abwesenheiten = await repo.list_abwesenheiten(tenant_id=tenant_id, von=tag, bis=tag)
    # Der Einsatz selbst zaehlt nicht als Belegung — er soll ja umziehen.
    bestand = [
        e for e in await repo.list_einsaetze(tenant_id=tenant_id, von=vortag, bis=tag)
        if e.status != "abgesagt" and e.id != einsatz.id
    ]
    # Standort-Pins wie im Board: fuer den Wegezeit-Hinweis (Fahrzeit dazu, sobald
    # beide Auftraege einen Pin haben) und die Luftlinie zum naechsten Einsatz.
    auftrag_ids = list({einsatz.auftrag_id, *(e.auftrag_id for e in bestand)} - {None})
    standorte: Standorte = await repo.list_primare_standorte(
        tenant_id=tenant_id, auftrag_ids=auftrag_ids,
    )
    ziel_pin = standorte.get(einsatz.auftrag_id)

    abwesend = {
        a.user_id: a for a in abwesenheiten if a.von_datum <= tag <= a.bis_datum
    }
    je_ma: dict[UUID, list] = {}
    maschinen_belegung = set()
    for e in bestand:
        if e.mitarbeiter_id is not None:
            je_ma.setdefault(e.mitarbeiter_id, []).append(e)
        if e.maschine_id is not None:
            maschinen_belegung.add((e.maschine_id, e.datum, e.slot))

    # Maschinen mit Bedienpflicht am selben Auftrag und Tag
    pflichten = pflichten_index(await ass.list_bedienerpflichten(tenant_id=tenant_id))
    am_auftrag = (
        index_je_auftrag_tag(bestand).get((einsatz.auftrag_id, tag), [])
        if einsatz.auftrag_id is not None else []
    )
    anforderungen = [pflichten[e.ressource_id] for e in am_auftrag if e.ressource_id in pflichten]
    nachweise = {}
    verbleibend: list = []
    if anforderungen:
        bediener_ids = [e.mitarbeiter_id for e in am_auftrag if e.mitarbeiter_id is not None]
        ids = list({*bediener_ids, *(m.id for m in mitarbeiter)})
        nachweise = {
            r.mitarbeiter_id: r
            for r in await ass.list_mitarbeiter_ressourcen(
                tenant_id=tenant_id, mitarbeiter_ids=ids,
            )
            if r.mitarbeiter_id is not None
        }
        # Bediener, die auch nach dem Umhaengen noch da sind
        verbleibend = [
            nachweise[i] for i in bediener_ids
            if i != einsatz.mitarbeiter_id and i in nachweise
        ]

    def bewerten(m) -> tuple[str | None, list[str]]:
        """(Grund, warum m den Einsatz nicht uebernehmen kann, weiche Hinweise)."""
        if m.id in abwesend:
            return abwesenheit_text(abwesend[m.id], m.name), []
        andere = [e for e in je_ma.get(m.id, []) if e.datum in (tag, vortag)]
        konflikte = pruefe_konflikte(
            ziel_typ="mitarbeiter", objekt=m, datum=tag, slot=einsatz.slot,
            auftrag_id=einsatz.auftrag_id, maschine_id=einsatz.maschine_id,
            andere=andere, maschinen_belegung=maschinen_belegung,
            start_zeit=einsatz.start_zeit, end_zeit=einsatz.end_zeit,
            standorte=standorte,
        )
        hart = next((k for k in konflikte if k.hart), None)
        if hart is not None:
            return konflikt_text(hart.typ, name=m.name, tag=tag), []
        if anforderungen:
            kandidat = nachweise.get(m.id)
            pruefungen = bediener_konflikte(
                anforderungen, [*verbleibend, *([kandidat] if kandidat else [])], tag,
            )
            if pruefungen:
                return f"Bedienpflicht: {pruefungen[0].meldung}", []
        return None, [k.text for k in konflikte if not k.hart]

    kolonnen = {k.id: k.name for k in await repo.list_kolonnen(tenant_id=tenant_id)}

    def entfernung(m) -> int | None:
        """Luftlinie zum naechsten anderen Einsatz am selben Tag — nur mit
        Koordinaten beider Auftraege, sonst leer statt geschaetzt."""
        if ziel_pin is None:
            return None
        meter = [
            haversine_distance_m(*ziel_pin, *standorte[e.auftrag_id])
            for e in je_ma.get(m.id, [])
            if e.datum == tag
            and e.auftrag_id != einsatz.auftrag_id
            and e.auftrag_id in standorte
        ]
        return round(min(meter)) if meter else None

    grund, _ = bewerten(aktueller)
    vorschlaege = []
    for m in mitarbeiter:
        if m.id == einsatz.mitarbeiter_id:
            continue
        block, hinweise = bewerten(m)
        if block is not None:
            continue
        vorschlaege.append(ErsatzKandidatOut(
            mitarbeiter_id=m.id, name=m.name,
            kolonne_id=m.kolonne_id, kolonne_name=kolonnen.get(m.kolonne_id),
            gleiche_kolonne=(m.kolonne_id is not None and m.kolonne_id == aktueller.kolonne_id),
            entfernung_m=entfernung(m), hinweise=hinweise,
        ))
    # gleiche Kolonne, dann ohne Hinweise, dann der kuerzeste Weg; ohne
    # Messung (kein weiterer Einsatz) steht vorn — dort muss niemand fahren.
    vorschlaege.sort(key=lambda v: (
        not v.gleiche_kolonne, bool(v.hinweise),
        v.entfernung_m if v.entfernung_m is not None else -1, v.name,
    ))
    return ErsatzVorschlagResponse(
        einsatz_id=einsatz.id,
        konflikte=[grund] if grund else [],
        vorschlaege=vorschlaege[:MAX_VORSCHLAEGE],
    )
