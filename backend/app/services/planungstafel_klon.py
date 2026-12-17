"""
TimeStamps Backend - Planungstafel: Woche kopieren (Planer 2.0, Slice 2)

POST /planungstafel/woche-kopieren — uebertraegt die aktiven Einsaetze
einer Woche auf dieselben Wochentage einer anderen Woche. Jeder Klon
wird gegen den Bestand der Zielwoche geprueft; Abwesenheit, Feiertag,
Doppelbelegung, Maschine, Ruhezeit und Bedienpflicht blockieren, Wegezeit
bleibt wie im Board ein Hinweis. Es entstehen nur konfliktfreie Einsaetze
als Entwurf ("geplant"), der Rest kommt mit Grund zurueck. Die Vorschau
(dry_run) prueft, ohne zu schreiben. Der Service flusht nur; Commit und
AuditLog macht der Router — ein Kopiervorgang ist eine Transaktion.
"""
from datetime import date, timedelta
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Einsatz
from app.models.planungstafel_assistent_schemas import (
    WocheKopierenEintragOut,
    WocheKopierenRequest,
    WocheKopierenResponse,
    WocheKopierenUebersprungenOut,
)
from app.repositories.planungstafel_assistent_repo import PlanungstafelAssistentRepo
from app.repositories.planungstafel_repo import PlanungstafelRepo
from app.services.planungstafel_bedienpflicht import (
    bediener_konflikte,
    index_je_auftrag_tag,
    pflichten_index,
)
from app.services.planungstafel_gruende import abwesenheit_text, konflikt_text
from app.services.planungstafel_ressourcen import PlanungstafelFehler
from app.services.planungstafel_wegezeit import SLOT_ZEITEN, Standorte
from app.services.planungstafel_zuweisung import pruefe_konflikte

MAX_QUELL_EINSAETZE = 1000

# Reihenfolge der Slots am Tag (alphabetisch waeren frueh, nacht, spaet, tag)
SLOT_FOLGE = {slot: i for i, slot in enumerate(SLOT_ZEITEN)}

Grund = tuple[str, str]


def _montag(tag: date) -> date:
    return tag - timedelta(days=tag.weekday())


def _auftrag_aktiv(auftrag) -> bool:
    return auftrag is not None and auftrag.status == "aktiv" and auftrag.is_active


async def woche_kopieren(
    session: AsyncSession,
    repo: PlanungstafelRepo,
    ass: PlanungstafelAssistentRepo,
    *,
    tenant_id: UUID,
    data: WocheKopierenRequest,
) -> WocheKopierenResponse:
    quelle = _montag(data.quell_von)
    ziel = _montag(data.ziel_von)
    if quelle == ziel:
        raise PlanungstafelFehler("Quellwoche und Zielwoche sind dieselbe Woche", 422)
    versatz = ziel - quelle

    quell_einsaetze = [
        e for e in await repo.list_einsaetze(
            tenant_id=tenant_id, von=quelle, bis=quelle + timedelta(days=6),
        )
        if e.status != "abgesagt"
    ]
    if len(quell_einsaetze) > MAX_QUELL_EINSAETZE:
        raise PlanungstafelFehler(
            f"Quellwoche hat {len(quell_einsaetze)} Einsätze "
            f"(Obergrenze {MAX_QUELL_EINSAETZE})", 422,
        )
    if not quell_einsaetze:
        return WocheKopierenResponse(dry_run=data.dry_run, quell_von=quelle, ziel_von=ziel)

    ziel_bis = ziel + timedelta(days=6)
    # Bestand der Zielwoche inkl. Vortag (Ruhe-/Wegezeit); abgesagte belegen nichts.
    bestand = [
        e for e in await repo.list_einsaetze(
            tenant_id=tenant_id, von=ziel - timedelta(days=1), bis=ziel_bis,
        )
        if e.status != "abgesagt"
    ]
    # Auch deaktivierte Mitarbeiter: ihr Name steht im Grund, wenn sie rausfallen.
    mitarbeiter = {m.id: m for m in await repo.list_mitarbeiter_alle(tenant_id=tenant_id)}
    maschinen = {m.id for m in await repo.list_maschinen(tenant_id=tenant_id)}
    auftraege = {a.id: a for a in await repo.list_auftraege(tenant_id=tenant_id)}
    ressourcen = {r.id: r for r in await repo.list_planbare_ressourcen(tenant_id=tenant_id)}
    abwesenheiten = await repo.list_abwesenheiten(tenant_id=tenant_id, von=ziel, bis=ziel_bis)
    feiertage = await ass.list_feiertage(tenant_id=tenant_id, von=ziel, bis=ziel_bis)
    # Standort-Pins wie im Board: der Wegezeit-Hinweis rechnet die Fahrzeit dazu,
    # sobald beide Auftraege einen Pin haben.
    auftrag_ids = list({
        e.auftrag_id for e in [*bestand, *quell_einsaetze] if e.auftrag_id is not None
    })
    standorte: Standorte = await repo.list_primare_standorte(
        tenant_id=tenant_id, auftrag_ids=auftrag_ids,
    )
    pflichten = pflichten_index(ressourcen.values())
    nachweise = {}
    if pflichten:
        # Nachweise liegen an der Ressource des Mitarbeiters; Bestand und
        # Quellwoche koennen beide Bediener stellen.
        ids = list({
            e.mitarbeiter_id for e in [*bestand, *quell_einsaetze]
            if e.mitarbeiter_id is not None
        })
        nachweise = {
            r.mitarbeiter_id: r
            for r in await ass.list_mitarbeiter_ressourcen(
                tenant_id=tenant_id, mitarbeiter_ids=ids,
            )
            if r.mitarbeiter_id is not None
        }

    bestand_je_ma: dict[UUID, list] = {}
    bestand_je_ressource: dict[UUID, list] = {}
    maschinen_belegung = set()
    for e in bestand:
        if e.mitarbeiter_id is not None:
            bestand_je_ma.setdefault(e.mitarbeiter_id, []).append(e)
        if e.ressource_id is not None:
            bestand_je_ressource.setdefault(e.ressource_id, []).append(e)
        if e.maschine_id is not None:
            maschinen_belegung.add((e.maschine_id, e.datum, e.slot))
    abwesenheiten_je_ma: dict[UUID, list] = {}
    for abwesenheit in abwesenheiten:
        abwesenheiten_je_ma.setdefault(abwesenheit.user_id, []).append(abwesenheit)
    einsaetze_am = index_je_auftrag_tag(bestand)

    def reihenfolge(einsatz):
        return (einsatz.datum, SLOT_FOLGE.get(einsatz.slot, len(SLOT_FOLGE)), einsatz.id)

    # Mitarbeiter zuerst: ihre Klone sind die Bediener der Maschinen-Klone.
    mitarbeiter_klone = sorted(
        (e for e in quell_einsaetze if e.mitarbeiter_id is not None), key=reihenfolge,
    )
    ressourcen_klone = sorted(
        (e for e in quell_einsaetze
         if e.mitarbeiter_id is None and e.ressource_id is not None),
        key=reihenfolge,
    )

    uebernommen: list[WocheKopierenEintragOut] = []
    uebersprungen: list[WocheKopierenUebersprungenOut] = []
    klone: list[tuple] = []  # (Einsatz, quell_einsatz_id, name, auftrag_name)

    for einsatz in [*mitarbeiter_klone, *ressourcen_klone]:
        ziel_datum = einsatz.datum + versatz
        auftrag = auftraege.get(einsatz.auftrag_id) if einsatz.auftrag_id is not None else None
        auftrag_name = auftrag.name if auftrag is not None else None
        grund: Grund | None = None
        name = ""
        vortag = ziel_datum - timedelta(days=1)

        if einsatz.mitarbeiter_id is not None:
            ziel_typ, schluessel = "mitarbeiter", einsatz.mitarbeiter_id
            index = bestand_je_ma
            objekt = mitarbeiter.get(schluessel)
            if objekt is None:
                grund = ("deaktiviert", "Mitarbeiter existiert nicht mehr")
            else:
                name = objekt.name
                if not objekt.is_active:
                    grund = ("deaktiviert", f"Mitarbeiter {name} ist deaktiviert")
        else:
            ziel_typ, schluessel = "ressource", einsatz.ressource_id
            index = bestand_je_ressource
            objekt = ressourcen.get(schluessel)
            if objekt is None:
                grund = ("deaktiviert", "Ressource existiert nicht oder ist nicht planbar")
            else:
                name = objekt.anzeigename
                if not objekt.ist_aktiv:
                    grund = ("deaktiviert", f"Ressource {name} ist deaktiviert")

        if grund is None and einsatz.maschine_id is not None and einsatz.maschine_id not in maschinen:
            grund = ("deaktiviert", "Maschine ist deaktiviert")
        if grund is None and einsatz.auftrag_id is not None and not _auftrag_aktiv(auftrag):
            grund = ("auftrag_inaktiv", "Auftrag ist pausiert, abgeschlossen oder deaktiviert")
        if grund is None and ziel_datum.isoformat() in feiertage:
            grund = (
                "feiertag",
                f"Feiertag: {feiertage[ziel_datum.isoformat()]} am {ziel_datum:%d.%m.%Y}",
            )
        if grund is None and ziel_typ == "mitarbeiter":
            abwesenheit = next(
                (a for a in abwesenheiten_je_ma.get(schluessel, [])
                 if a.von_datum <= ziel_datum <= a.bis_datum),
                None,
            )
            if abwesenheit is not None:
                grund = ("abwesenheit", abwesenheit_text(abwesenheit, name))

        if grund is None:
            andere = [
                e for e in index.get(schluessel, []) if e.datum in (ziel_datum, vortag)
            ]
            hart = next(
                (k for k in pruefe_konflikte(
                    ziel_typ=ziel_typ, objekt=objekt, datum=ziel_datum, slot=einsatz.slot,
                    auftrag_id=einsatz.auftrag_id, maschine_id=einsatz.maschine_id,
                    andere=andere, maschinen_belegung=maschinen_belegung,
                    start_zeit=einsatz.start_zeit, end_zeit=einsatz.end_zeit,
                    standorte=standorte,
                ) if k.hart),
                None,
            )
            if hart is not None:
                grund = (hart.typ, konflikt_text(hart.typ, name=name, tag=ziel_datum))

        if grund is None and schluessel in pflichten and einsatz.auftrag_id is not None:
            bediener = [
                nachweise[e.mitarbeiter_id]
                for e in einsaetze_am.get((einsatz.auftrag_id, ziel_datum), [])
                if e.mitarbeiter_id in nachweise
            ]
            konflikte = bediener_konflikte([pflichten[schluessel]], bediener, ziel_datum)
            if konflikte:
                grund = ("qualifikation", f"Bedienpflicht: {konflikte[0].meldung}")

        if grund is not None:
            uebersprungen.append(WocheKopierenUebersprungenOut(
                quell_einsatz_id=einsatz.id, name=name, datum=ziel_datum, slot=einsatz.slot,
                auftrag_name=auftrag_name, typ=grund[0], grund=grund[1],
            ))
            continue

        klon = Einsatz(
            tenant_id=tenant_id,
            mitarbeiter_id=einsatz.mitarbeiter_id,
            ressource_id=einsatz.ressource_id,
            auftrag_id=einsatz.auftrag_id,
            kolonne_id=einsatz.kolonne_id,
            maschine_id=einsatz.maschine_id,
            datum=ziel_datum,
            slot=einsatz.slot,
            start_zeit=einsatz.start_zeit,
            end_zeit=einsatz.end_zeit,
            status="geplant",
            notiz=einsatz.notiz,
        )
        klone.append((klon, einsatz.id, name, auftrag_name))
        # Angenommene Klone zaehlen fuer die folgenden Pruefungen als Bestand.
        index.setdefault(schluessel, []).append(klon)
        if klon.maschine_id is not None:
            maschinen_belegung.add((klon.maschine_id, ziel_datum, klon.slot))
        if klon.auftrag_id is not None:
            einsaetze_am.setdefault((klon.auftrag_id, ziel_datum), []).append(klon)

    if not data.dry_run:
        for klon, _, _, _ in klone:
            session.add(klon)
        await session.flush()

    for klon, quell_id, name, auftrag_name in klone:
        uebernommen.append(WocheKopierenEintragOut(
            quell_einsatz_id=quell_id, name=name, datum=klon.datum, slot=klon.slot,
            auftrag_name=auftrag_name, einsatz_id=klon.id,
        ))
    return WocheKopierenResponse(
        dry_run=data.dry_run, quell_von=quelle, ziel_von=ziel,
        uebernommen=uebernommen, uebersprungen=uebersprungen,
    )
