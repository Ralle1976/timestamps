"""
TimeStamps Backend - Planungstafel: Ressourcen-Zeilen & Haupt-Ressource

Fahrzeuge und Maschinen (Tabellen ressourcen) sind eigene Board-Zeilen und
koennen statt eines Mitarbeiters die Haupt-Ressource eines Einsatzes sein.
Hier leben die Board-Zeilen-Assembler (Mitarbeiter und Ressourcen), die
Validierung der Haupt-Ressource und die Schnellanlage aus der Tafel; der
Domain-Fehler PlanungstafelFehler liegt hier, damit das Service-Modul ihn
weiter re-exportieren kann, ohne einen Import-Zyklus zu bauen.
"""
from datetime import timedelta
from decimal import Decimal
from typing import Dict, List, Optional, Sequence
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ressource import Ressource
from app.models.planungstafel_schemas import (
    AbwesenheitOut, BoardOptionen, EinsatzOut, KonfliktOut, PlanerRessourceRequest, ZeileOut,
)
from app.schemas.planung_ressource import RessourceIn, RessourceTyp
from app.services.planung_fehler import NichtGefunden, RegelVerletzt, Ungueltig
from app.services.planung_stammdaten_service import PlanungStammdatenService
from app.services.planungstafel_wegezeit import Standorte, pruefe_zeitkonflikte

# Typen, die als Einsatz-Haupt-Ressource planbar sind
PLANBARE_RESSOURCE_TYPEN = ("fahrzeug", "maschine")

TYP_LABELS = {
    "urlaub": "Urlaub",
    "krank": "Krank mit LFZ",
    "krank_ohne_lfz": "Krank ohne LFZ (> 6 W.)",
    "fza": "Überstundenabbau",
    "gleitzeit": "Gleitzeit",
    "sonderurlaub": "Sonderurlaub",
    "unbezahlt": "Sonstige Fehlzeit (unbezahlt)",
    "kind_krank": "Kind-Krank",
    "berufsschule": "Berufsschule",
    "fortbildung": "Fortbildung",
    "mutterschutz": "Mutterschutz",
    "elternzeit": "Elternzeit",
    "kurzarbeit": "Kurzarbeit",
    "saison_kug": "Saison-KUG",
}

SLOT_STUNDEN = {
    "tag": Decimal(8),
    "frueh": Decimal(8),
    "spaet": Decimal(8),
    "nacht": Decimal(8),
}


class PlanungstafelFehler(Exception):
    """Domain-Fehler mit HTTP-Mapping im Router."""
    def __init__(self, text: str, status_code: int = 400):
        self.text = text
        self.status_code = status_code
        super().__init__(text)


def einsatz_dauer_stunden(e) -> float:
    if getattr(e, "start_zeit", None) and getattr(e, "end_zeit", None):
        sh = e.start_zeit.hour + e.start_zeit.minute / 60.0
        eh = e.end_zeit.hour + e.end_zeit.minute / 60.0
        diff = eh - sh if eh > sh else (eh + 24.0) - sh
        return round(diff, 2)
    return float(SLOT_STUNDEN.get(e.slot, Decimal(8)))


def _einsatz_out(e, maschine_name: Dict[UUID, str], auftrag_name: Dict[UUID, str]) -> EinsatzOut:
    """EinsatzOut-Bau fuer sichtbare und Vortags-Einsaetze (Mitarbeiter-Zeilen)."""
    return EinsatzOut(
        id=e.id,
        mitarbeiter_id=e.mitarbeiter_id,
        datum=e.datum,
        slot=e.slot,
        start_zeit=e.start_zeit,
        end_zeit=e.end_zeit,
        status=e.status,
        notiz=e.notiz,
        auftrag_id=e.auftrag_id,
        kolonne_id=e.kolonne_id,
        maschine_id=e.maschine_id,
        maschine_name=(maschine_name.get(e.maschine_id) if e.maschine_id else None),
        auftrag_name=(auftrag_name.get(e.auftrag_id) if e.auftrag_id else None),
    )


def baue_mitarbeiter_zeilen(
    *,
    mitarbeiter_liste: Sequence,
    einsaetze: Sequence,
    abwesenheiten: Sequence,
    soll_map: Dict[UUID, float],
    kolonne_name: Dict[UUID, str],
    auftrag_name: Dict[UUID, str],
    auftrag_aktiv: Dict[UUID, bool],
    maschine_name: Dict[UUID, str],
    qualifikation_name: Dict[UUID, str],
    soll_pro_tag: Optional[Dict[UUID, Dict[str, float]]] = None,
    vortag_einsaetze: Optional[Sequence] = None,
    standorte: Optional[Standorte] = None,
) -> List[ZeileOut]:
    """Mitarbeiter-Zeilen des Boards — nur einsaetze mit mitarbeiter_id.
    vortag_einsaetze (Tag vor von) dient nur der Ruhe-/Wegezeit-Pruefung
    am ersten Sichttag; plan_stunden und einsaetze bleiben unberuehrt."""
    ma_einsaetze = [e for e in einsaetze if e.mitarbeiter_id is not None]
    soll_pro_tag = soll_pro_tag or {}
    vortag_je_ma: Dict[UUID, List] = {}
    for e in (vortag_einsaetze or []):
        if e.mitarbeiter_id is not None:
            vortag_je_ma.setdefault(e.mitarbeiter_id, []).append(e)

    # Konflikt-Index: (mitarbeiter_id, datum, slot) -> Anzahl aktiver Einsaetze
    slot_count: Dict[tuple, int] = {}
    for e in ma_einsaetze:
        key = (e.mitarbeiter_id, e.datum, e.slot)
        slot_count[key] = slot_count.get(key, 0) + 1
    maschine_slot_count: Dict[tuple, int] = {}
    for e in einsaetze:
        if e.maschine_id:
            mkey = (e.maschine_id, e.datum, e.slot)
            maschine_slot_count[mkey] = maschine_slot_count.get(mkey, 0) + 1

    # Abwesenheits-Index je Mitarbeiter: Liste (von, bis)
    abw_index: Dict[UUID, list] = {}
    for a in abwesenheiten:
        abw_index.setdefault(a.user_id, []).append((a.von_datum, a.bis_datum))

    einsaetze_je_ma: Dict[UUID, List] = {}
    for e in ma_einsaetze:
        einsaetze_je_ma.setdefault(e.mitarbeiter_id, []).append(e)

    zeilen: List[ZeileOut] = []
    for m in mitarbeiter_liste:
        meine = einsaetze_je_ma.get(m.id, [])
        vortag_meine = vortag_je_ma.get(m.id, [])
        konflikte: List[KonfliktOut] = []
        for e in meine:
            if slot_count[(e.mitarbeiter_id, e.datum, e.slot)] > 1:
                konflikte.append(KonfliktOut(
                    typ="doppelbelegung",
                    mitarbeiter_id=m.id,
                    datum=e.datum,
                    slot=e.slot,
                    text="Mitarbeiter ist im selben Slot doppelt eingeteilt",
                ))
            if e.maschine_id and maschine_slot_count[(e.maschine_id, e.datum, e.slot)] > 1:
                konflikte.append(KonfliktOut(
                    typ="maschinenkonflikt",
                    mitarbeiter_id=m.id,
                    datum=e.datum,
                    slot=e.slot,
                    text="Maschine ist im selben Slot doppelt belegt",
                ))
            if e.auftrag_id and auftrag_aktiv.get(e.auftrag_id) is False:
                konflikte.append(KonfliktOut(
                    typ="auftrag_inaktiv",
                    mitarbeiter_id=m.id,
                    datum=e.datum,
                    slot=e.slot,
                    text="Einsatz auf pausiertem/abgeschlossenem Auftrag",
                ))
            for (avon, abis) in abw_index.get(m.id, []):
                if avon <= e.datum <= abis:
                    konflikte.append(KonfliktOut(
                        typ="abwesenheit",
                        mitarbeiter_id=m.id,
                        datum=e.datum,
                        slot=e.slot,
                        text="Einsatz überschneidet sich mit genehmigter Abwesenheit",
                    ))
                    break

        # ArbZG § 5 Ruhezeit (< 11h): Nachtschicht am Tag D -> Früh-/Tagschicht am Tag D+1.
        # Vortag-Nachtschichten zaehlen mit, damit der erste Sichttag geprueft ist.
        nacht_daten = {
            e.datum for e in [*meine, *vortag_meine]
            if e.slot == "nacht" and e.status != "abgesagt"
        }
        for e in meine:
            if e.status != "abgesagt" and e.slot in ("frueh", "tag"):
                prev_day = e.datum - timedelta(days=1)
                if prev_day in nacht_daten:
                    konflikte.append(KonfliktOut(
                        typ="ruhezeit",
                        mitarbeiter_id=m.id,
                        datum=e.datum,
                        slot=e.slot,
                        text="Ruhezeit-Verstoß (§ 5 ArbZG): Weniger als 11 h zwischen Nacht- und Folgeschicht",
                    ))

        # Wegezeit (weich) und slot-uebergreifende Ueberlappung (hart) gegen
        # heute und die Vortags-Nachtschicht (endet 06:00 am ersten Sichttag)
        vortag_nacht = [e for e in vortag_meine if e.slot == "nacht"]
        for konflikt_einsatz, typ, text in pruefe_zeitkonflikte([*vortag_nacht, *meine], standorte):
            konflikte.append(KonfliktOut(
                typ=typ,
                mitarbeiter_id=m.id,
                datum=konflikt_einsatz.datum,
                slot=konflikt_einsatz.slot,
                text=text,
                hart=(typ != "wegezeit"),
            ))

        plan_sum = sum(
            einsatz_dauer_stunden(e) for e in meine if e.status != "abgesagt"
        )

        zeilen.append(ZeileOut(
            zeile_id=m.id,
            ressource_typ="mitarbeiter",
            kennzeichen=None,
            kategorie=None,
            mitarbeiter_id=m.id,
            name=m.name,
            abteilung=m.abteilung,
            kolonne_id=m.kolonne_id,
            kolonne_name=kolonne_name.get(m.kolonne_id) if m.kolonne_id else None,
            qualifikation_id=m.qualifikation_id,
            qualifikation_name=(
                qualifikation_name.get(m.qualifikation_id)
                if m.qualifikation_id else None
            ),
            soll_stunden=round(soll_map.get(m.id, 0.0), 2),
            plan_stunden=round(plan_sum, 2),
            soll_pro_tag=soll_pro_tag.get(m.id, {}),
            abwesenheiten=[
                AbwesenheitOut(
                    von_datum=a.von_datum,
                    bis_datum=a.bis_datum,
                    typ=a.typ,
                    typ_label=TYP_LABELS.get(a.typ, a.typ.title()),
                    genehmigt=a.status == "genehmigt",
                )
                for a in abwesenheiten if a.user_id == m.id
            ],
            einsaetze=[
                EinsatzOut(
                    id=e.id,
                    mitarbeiter_id=e.mitarbeiter_id,
                    datum=e.datum,
                    slot=e.slot,
                    start_zeit=e.start_zeit,
                    end_zeit=e.end_zeit,
                    status=e.status,
                    notiz=e.notiz,
                    auftrag_id=e.auftrag_id,
                    kolonne_id=e.kolonne_id,
                    maschine_id=e.maschine_id,
                    maschine_name=(maschine_name.get(e.maschine_id) if e.maschine_id else None),
                    auftrag_name=(auftrag_name.get(e.auftrag_id) if e.auftrag_id else None),
                )
                for e in meine
            ],
            vortag_einsaetze=[_einsatz_out(e, maschine_name, auftrag_name) for e in vortag_meine],
            konflikte=konflikte,
        ))
    return zeilen


def baue_ressourcen_zeilen(
    *,
    ressourcen: Sequence[Ressource],
    einsaetze: Sequence,
    kolonne_name: Dict[UUID, str],
    auftrag_name: Dict[UUID, str],
    maschine_name: Dict[UUID, str],
    vortag_einsaetze: Optional[Sequence] = None,
    standorte: Optional[Standorte] = None,
) -> List[ZeileOut]:
    """Fahrzeug-/Maschinen-Zeilen des Boards: aktiv ODER mit Einsatz im
    Zeitraum; Konflikte als Doppelbelegung sowie Wegezeit/Ueberlappung
    (inkl. Vortags-Nachtschicht), kein ArbZG, keine Abwesenheit."""
    einsaetze_je_ressource: Dict[UUID, List] = {}
    for e in einsaetze:
        ressource_id = getattr(e, "ressource_id", None)
        if ressource_id is not None:
            einsaetze_je_ressource.setdefault(ressource_id, []).append(e)
    vortag_je_ressource: Dict[UUID, List] = {}
    for e in (vortag_einsaetze or []):
        ressource_id = getattr(e, "ressource_id", None)
        if ressource_id is not None:
            vortag_je_ressource.setdefault(ressource_id, []).append(e)

    belegte = set(einsaetze_je_ressource)
    sichtbare = [
        r for r in ressourcen
        if getattr(r, "ist_aktiv", True) or r.id in belegte
    ]
    sichtbare.sort(key=lambda r: (r.typ, (r.anzeigename or "").lower()))

    zeilen: List[ZeileOut] = []
    for r in sichtbare:
        meine = einsaetze_je_ressource.get(r.id, [])
        vortag_meine = vortag_je_ressource.get(r.id, [])
        slot_count: Dict[tuple, int] = {}
        for e in meine:
            key = (e.datum, e.slot)
            slot_count[key] = slot_count.get(key, 0) + 1
        konflikte = [
            KonfliktOut(
                typ="doppelbelegung",
                mitarbeiter_id=None,
                datum=e.datum,
                slot=e.slot,
                text="Ressource ist im selben Slot doppelt eingeteilt",
            )
            for e in meine if slot_count[(e.datum, e.slot)] > 1
        ]
        vortag_nacht = [e for e in vortag_meine if e.slot == "nacht"]
        for konflikt_einsatz, typ, text in pruefe_zeitkonflikte([*vortag_nacht, *meine], standorte):
            konflikte.append(KonfliktOut(
                typ=typ,
                mitarbeiter_id=None,
                datum=konflikt_einsatz.datum,
                slot=konflikt_einsatz.slot,
                text=text,
                hart=(typ != "wegezeit"),
            ))

        kolonne_id = getattr(r, "plan_kolonne_id", None) or r.kolonne_id
        name = r.anzeigename
        zeilen.append(ZeileOut(
            zeile_id=r.id,
            ressource_typ=r.typ,
            kennzeichen=r.kennzeichen,
            kategorie=getattr(r, "kategorie", None),
            mitarbeiter_id=None,
            name=name,
            abteilung=None,
            kolonne_id=kolonne_id,
            kolonne_name=kolonne_name.get(kolonne_id) if kolonne_id else None,
            qualifikation_id=None,
            qualifikation_name=None,
            soll_stunden=0.0,
            plan_stunden=round(
                sum(einsatz_dauer_stunden(e) for e in meine if e.status != "abgesagt"), 2
            ),
            abwesenheiten=[],
            einsaetze=[
                EinsatzOut(
                    id=e.id,
                    mitarbeiter_id=None,
                    ressource_id=r.id,
                    ressource_name=name,
                    datum=e.datum,
                    slot=e.slot,
                    start_zeit=e.start_zeit,
                    end_zeit=e.end_zeit,
                    status=e.status,
                    notiz=e.notiz,
                    auftrag_id=e.auftrag_id,
                    kolonne_id=e.kolonne_id,
                    maschine_id=e.maschine_id,
                    maschine_name=(maschine_name.get(e.maschine_id) if e.maschine_id else None),
                    auftrag_name=(auftrag_name.get(e.auftrag_id) if e.auftrag_id else None),
                )
                for e in meine
            ],
            vortag_einsaetze=[
                EinsatzOut(
                    id=e.id,
                    mitarbeiter_id=None,
                    ressource_id=r.id,
                    ressource_name=name,
                    datum=e.datum,
                    slot=e.slot,
                    start_zeit=e.start_zeit,
                    end_zeit=e.end_zeit,
                    status=e.status,
                    notiz=e.notiz,
                    auftrag_id=e.auftrag_id,
                    kolonne_id=e.kolonne_id,
                    maschine_id=e.maschine_id,
                    maschine_name=(maschine_name.get(e.maschine_id) if e.maschine_id else None),
                    auftrag_name=(auftrag_name.get(e.auftrag_id) if e.auftrag_id else None),
                )
                for e in vortag_meine
            ],
            konflikte=konflikte,
        ))
    return zeilen


async def board_optionen(repo, *, tenant_id, mitarbeiter, kolonnen, auftraege, maschinen, qualifikationen):
    """Filter-Optionen der Tafel. Kolonnen tragen die Zahl ihrer aktiven
    Mitglieder — so viele setzt der Batch-Endpunkt ein; der Client erkennt
    daran Mitglieder, die der Tafel-Filter ausblendet."""
    zaehler_fn = getattr(repo, "kolonne_mitglieder_zaehler", None)
    zaehler = await zaehler_fn(tenant_id=tenant_id) if callable(zaehler_fn) else {}
    return BoardOptionen(
        abteilungen=sorted({m.abteilung for m in mitarbeiter if m.abteilung}),
        kolonnen=[
            {"id": str(k.id), "name": k.name, "mitglieder_zaehler": zaehler.get(k.id, 0)}
            for k in kolonnen
        ],
        auftraege=[{"id": str(a.id), "name": a.name, "status": a.status} for a in auftraege],
        maschinen=[{"id": str(m.id), "name": m.name, "nummer": m.nummer} for m in maschinen],
        qualifikationen=[{"id": str(q.id), "name": q.name} for q in qualifikationen],
    )


async def pruefe_haupt_ressource(repo, *, tenant_id: UUID, ressource_id: UUID) -> Ressource:
    """Haupt-Ressource eines Einsatzes: Mandant + planbarer Typ + aktiv."""
    ressource = await repo.get_ressource(tenant_id=tenant_id, ressource_id=ressource_id)
    if ressource is None or ressource.typ not in PLANBARE_RESSOURCE_TYPEN:
        raise PlanungstafelFehler("Ressource existiert nicht oder ist nicht planbar", 404)
    if not ressource.ist_aktiv:
        raise PlanungstafelFehler("Ressource ist deaktiviert", 422)
    return ressource


async def create_ressource(
    session: AsyncSession,
    *,
    tenant_id: UUID,
    user_id: UUID,
    data: PlanerRessourceRequest,
    ip_adresse: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> Ressource:
    """Schnellanlage durch Planer: delegiert an den Stammdaten-Service,
    dessen AuditLog-Eintrag in derselben Transaktion mitkommit."""
    try:
        return await PlanungStammdatenService(session).ressource_anlegen(
            tenant_id=tenant_id,
            data=RessourceIn(
                typ=RessourceTyp(data.typ),
                name=data.name,
                kennzeichen=data.kennzeichen,
                kategorie=data.kategorie,
            ),
            user_id=user_id,
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )
    except (Ungueltig, NichtGefunden, RegelVerletzt) as fehler:
        status_code = 409 if isinstance(fehler, RegelVerletzt) else 422
        raise PlanungstafelFehler(str(fehler), status_code) from fehler
