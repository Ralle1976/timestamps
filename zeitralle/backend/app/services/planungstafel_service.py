"""
TimeStamps Backend - Planungstafel Service (MS 10 Leitstand)

Board-Assembly fuer Planer-Sicht und DSGVO-maskierte Monitor-Sicht.
Das Masking ist eine WHITELIST im Monitor-Pfad: der Monitor-Builder
kennt keine Grund-/Typ-/Lohnfelder und schreibt Abwesenheiten immer
als 'Abwesend'. Konflikte (Doppelbelegung, Abwesenheit,
Maschinen-Kollision, inaktiver Auftrag) werden serverseitig erkannt.
"""
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Dict, List, Optional
from uuid import UUID, uuid4

import bcrypt
import hashlib

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Einsatz, Maschine, PlanungsAnsicht, MonitorGeraet, Mitarbeiter, Antrag,
)
from app.models.planungstafel_schemas import (
    BOARD_LIMIT_DAYS,
    AbwesenheitOut, BoardOptionen, BoardResponse, EinsatzOut, KonfliktOut,
    MonitorAbwesenheitOut, MonitorBoardResponse, MonitorEinsatzOut, MonitorZeileOut,
    EinsatzRequest, MaschineRequest, AnsichtRequest,
    ZeileOut,
)
from app.repositories.planungstafel_repo import PlanungstafelRepo

logger = structlog.get_logger()

ABWESEND_LABEL = "Abwesend"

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


@dataclass
class BoardFilter:
    abteilung: Optional[str] = None
    kolonne_id: Optional[UUID] = None
    qualifikation_id: Optional[UUID] = None
    maschine_id: Optional[UUID] = None
    auftrag_id: Optional[UUID] = None
    status: Optional[str] = None
    nur_konflikte: bool = False

    def is_empty(self) -> bool:
        return all(
            getattr(self, f) is None or getattr(self, f) is False
            for f in ("abteilung", "kolonne_id", "qualifikation_id", "maschine_id", "auftrag_id", "status", "nur_konflikte")
        )


class PlanungstafelFehler(Exception):
    """Domain-Fehler mit HTTP-Mapping im Router."""
    def __init__(self, text: str, status_code: int = 400):
        self.text = text
        self.status_code = status_code
        super().__init__(text)


class PlanungstafelService:
    """Planungstafel: Board, Konflikte, Masking, Monitor-Geraete, PIN."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = PlanungstafelRepo(session)

    # --- Board ------------------------------------------------------------

    async def board(
        self, *, tenant_id: UUID, von: date, bis: date,
        filter: BoardFilter,
    ) -> BoardResponse:
        if von > bis:
            von, bis = bis, von
        if (bis - von).days > BOARD_LIMIT_DAYS:
            raise PlanungstafelFehler(
                f"Zeitraum auf {BOARD_LIMIT_DAYS} Tage begrenzt", 422,
            )
        mitarbeiter_liste = await self.repo.list_mitarbeiter(tenant_id=tenant_id)
        einsaetze = await self.repo.list_einsaetze(
            tenant_id=tenant_id, von=von, bis=bis,
        )
        abwesenheiten = await self.repo.list_abwesenheiten(
            tenant_id=tenant_id, von=von, bis=bis,
        )
        kolonnen = await self.repo.list_kolonnen(tenant_id=tenant_id)
        auftraege = await self.repo.list_auftraege(tenant_id=tenant_id)
        maschinen = await self.repo.list_maschinen(tenant_id=tenant_id)
        qualifikationen = await self.repo.list_qualifikationen(tenant_id=tenant_id)

        soll_map: Dict[UUID, float] = {}
        feiertage_map: Dict[str, str] = {}
        soll_fn = getattr(self.repo, "soll_stunden_und_feiertage", None)
        if callable(soll_fn):
            soll_map, feiertage_map = await soll_fn(
                tenant_id=tenant_id,
                mitarbeiter_ids=[m.id for m in mitarbeiter_liste],
                von=von,
                bis=bis,
            )

        optionen = BoardOptionen(
            abteilungen=sorted({
                m.abteilung for m in mitarbeiter_liste if m.abteilung
            }),
            kolonnen=[{"id": str(k.id), "name": k.name} for k in kolonnen],
            auftraege=[{"id": str(a.id), "name": a.name, "status": a.status} for a in auftraege],
            maschinen=[{"id": str(m.id), "name": m.name, "nummer": m.nummer} for m in maschinen],
            qualifikationen=[{"id": str(q.id), "name": q.name} for q in qualifikationen],
        )

        # Lookup-Maps
        auftrag_name = {a.id: a.name for a in auftraege}
        auftrag_aktiv = {a.id: (a.status == "aktiv" and a.is_active) for a in auftraege}
        maschine_name = {m.id: m.name for m in maschinen}
        kolonne_name = {k.id: k.name for k in kolonnen}
        qualifikation_name = {q.id: q.name for q in qualifikationen}

        # Konflikt-Index: (mitarbeiter_id, datum, slot) -> Anzahl aktiver Einsaetze
        slot_count: Dict[tuple, int] = {}
        for e in einsaetze:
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

        einsaetze_je_ma: Dict[UUID, List[Einsatz]] = {}
        for e in einsaetze:
            einsaetze_je_ma.setdefault(e.mitarbeiter_id, []).append(e)

        zeilen: List[ZeileOut] = []
        for m in mitarbeiter_liste:
            meine = einsaetze_je_ma.get(m.id, [])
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

            # ArbZG § 5 Ruhezeit (< 11h): Nachtschicht am Tag D -> Früh-/Tagschicht am Tag D+1
            nacht_daten = {e.datum for e in meine if e.slot == "nacht" and e.status != "abgesagt"}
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

            plan_sum = sum(
                _einsatz_dauer_stunden(e) for e in meine if e.status != "abgesagt"
            )

            zeile = ZeileOut(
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
                abwesenheiten=[
                    AbwesenheitOut(
                        von_datum=a.von_datum,
                        bis_datum=a.bis_datum,
                        typ=a.typ,
                        typ_label=TYP_LABELS.get(a.typ, a.typ.title()),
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
                konflikte=konflikte,
            )
            zeilen.append(zeile)

        zeilen = apply_filter(zeilen, filter)
        return BoardResponse(von=von, bis=bis, feiertage=feiertage_map, optionen=optionen, zeilen=zeilen)

    # --- Monitor (DSGVO-Whitelist) ----------------------------------------

    async def monitor_board(self, *, tenant_id: UUID, von: date, bis: date) -> MonitorBoardResponse:
        """DSGVO-maskierter Board-Payload: nur Whitelist-Felder, Abwesenheiten
        immer als 'Abwesend' — ohne Typ, ohne Grund, ohne Lohn-/Satzfelder."""
        if (bis - von).days > BOARD_LIMIT_DAYS:
            raise PlanungstafelFehler(
                f"Zeitraum auf {BOARD_LIMIT_DAYS} Tage begrenzt", 422,
            )
        if von > bis:
            von, bis = bis, von

        einsaetze = await self.repo.list_einsaetze(tenant_id=tenant_id, von=von, bis=bis)
        abwesenheiten = await self.repo.list_abwesenheiten(tenant_id=tenant_id, von=von, bis=bis)
        kolonnen = await self.repo.list_kolonnen(tenant_id=tenant_id)
        auftraege = await self.repo.list_auftraege(tenant_id=tenant_id)
        maschinen = await self.repo.list_maschinen(tenant_id=tenant_id)
        mitarbeiter_liste = await self.repo.list_mitarbeiter(tenant_id=tenant_id)

        auftrag_name = {a.id: a.name for a in auftraege}
        maschine_name = {m.id: m.name for m in maschinen}
        kolonne_name = {k.id: k.name for k in kolonnen}

        einsaetze_je_ma: Dict[UUID, List[Einsatz]] = {}
        for e in einsaetze:
            einsaetze_je_ma.setdefault(e.mitarbeiter_id, []).append(e)

        abw_index: Dict[UUID, list] = {}
        for a in abwesenheiten:
            abw_index.setdefault(a.user_id, []).append((a.von_datum, a.bis_datum))

        zeilen: List[MonitorZeileOut] = []
        for m in mitarbeiter_liste:
            zeilen.append(MonitorZeileOut(
                name=m.name,
                kolonne_name=(kolonne_name.get(m.kolonne_id) if m.kolonne_id else None),
                abteilung=m.abteilung,
                einsaetze=[
                    MonitorEinsatzOut(
                        datum=e.datum,
                        slot=e.slot,
                        status=e.status,
                        auftrag_name=(auftrag_name.get(e.auftrag_id) if e.auftrag_id else None),
                        maschine_name=(maschine_name.get(e.maschine_id) if e.maschine_id else None),
                    )
                    for e in einsaetze_je_ma.get(m.id, [])
                ],
                abwesenheiten=[
                    MonitorAbwesenheitOut(von_datum=avon, bis_datum=abis, label=ABWESEND_LABEL)
                    for (avon, abis) in abw_index.get(m.id, [])
                ],
            ))
        return MonitorBoardResponse(von=von, bis=bis, generiert_am=datetime.utcnow(), zeilen=zeilen)

    # --- Einsatz-CRUD -------------------------------------------------------

    async def create_einsatz(self, *, tenant_id: UUID, user_id: UUID, data: EinsatzRequest) -> Einsatz:
        if data.mitarbeiter_id is None:
            raise PlanungstafelFehler("mitarbeiter_id erforderlich", 422)
        mitarbeiter = await self.repo.get_mitarbeiter(tenant_id=tenant_id, mitarbeiter_id=data.mitarbeiter_id)
        if mitarbeiter is None:
            raise PlanungstafelFehler("Mitarbeiter existiert nicht im Mandanten", 404)
        if not mitarbeiter.is_active:
            raise PlanungstafelFehler("Mitarbeiter ist deaktiviert", 422)
        abw_fn = getattr(self.repo, "has_approved_absence", None)
        if callable(abw_fn):
            abw = await abw_fn(
                tenant_id=tenant_id, mitarbeiter_id=data.mitarbeiter_id, datum=data.datum,
            )
            if abw is not None:
                raise PlanungstafelFehler(
                    f"Einsatz blockiert: Für {mitarbeiter.name} liegt am {data.datum.isoformat()} "
                    f"eine genehmigte Abwesenheit ({TYP_LABELS.get(abw.typ, abw.typ)}) vor.",
                    422,
                )
        einsatz = Einsatz(
            tenant_id=tenant_id,
            mitarbeiter_id=data.mitarbeiter_id,
            auftrag_id=data.auftrag_id,
            kolonne_id=data.kolonne_id,
            maschine_id=data.maschine_id,
            datum=data.datum,
            slot=data.slot,
            start_zeit=data.start_zeit,
            end_zeit=data.end_zeit,
            status=data.status,
            notiz=data.notiz,
        )
        self.session.add(einsatz)
        await self.session.flush()
        await self.session.refresh(einsatz)
        return einsatz

    async def update_einsatz(
        self, *, tenant_id: UUID, einsatz_id: UUID, data: EinsatzRequest,
    ) -> Einsatz:
        einsatz = await self.repo.get_einsatz(tenant_id=tenant_id, einsatz_id=einsatz_id)
        if einsatz is None or einsatz.is_storniert:
            raise PlanungstafelFehler("Einsatz nicht gefunden", 404)
        if data.mitarbeiter_id:
            mitarbeiter = await self.repo.get_mitarbeiter(
                tenant_id=tenant_id, mitarbeiter_id=data.mitarbeiter_id,
            )
            if mitarbeiter is None:
                raise PlanungstafelFehler("Mitarbeiter existiert nicht im Mandanten", 404)
            ziel_datum = data.datum or einsatz.datum
            abw_fn = getattr(self.repo, "has_approved_absence", None)
            if callable(abw_fn):
                abw = await abw_fn(
                    tenant_id=tenant_id, mitarbeiter_id=data.mitarbeiter_id, datum=ziel_datum,
                )
                if abw is not None:
                    raise PlanungstafelFehler(
                        f"Einsatz blockiert: Für {mitarbeiter.name} liegt am {ziel_datum.isoformat()} "
                        f"eine genehmigte Abwesenheit ({TYP_LABELS.get(abw.typ, abw.typ)}) vor.",
                        422,
                    )
        fields = {
            "mitarbeiter_id": data.mitarbeiter_id,
            "auftrag_id": data.auftrag_id,
            "kolonne_id": data.kolonne_id,
            "maschine_id": data.maschine_id,
            "datum": data.datum,
            "slot": data.slot,
            "start_zeit": data.start_zeit,
            "end_zeit": data.end_zeit,
            "status": data.status,
        }
        fields = {k: v for k, v in fields.items() if v is not None}
        einsatz = await self.repo.update_einsatz(einsatz, fields=fields)
        return einsatz

    async def storno_einsatz(self, *, tenant_id: UUID, einsatz_id: UUID) -> Einsatz:
        einsatz = await self.repo.get_einsatz(tenant_id=tenant_id, einsatz_id=einsatz_id)
        if einsatz is None:
            raise PlanungstafelFehler("Einsatz nicht gefunden", 404)
        return await self.repo.storno_einsatz(einsatz)

    # --- Maschinen-CRUD -----------------------------------------------------

    async def create_maschine(self, *, tenant_id: UUID, data: MaschineRequest) -> Maschine:
        maschine = Maschine(
            tenant_id=tenant_id,
            name=data.name,
            nummer=data.nummer,
            standort=data.standort,
        )
        return await self.repo.create_maschine(maschine)

    async def update_maschine(self, *, tenant_id: UUID, maschine_id: UUID, data: MaschineRequest) -> Maschine:
        maschine = await self.repo.get_maschine(tenant_id=tenant_id, maschine_id=maschine_id)
        if maschine is None or not maschine.is_active:
            raise PlanungstafelFehler("Maschine nicht gefunden", 404)
        return await self.repo.update_maschine(maschine, fields={
            "name": data.name,
            "nummer": data.nummer,
            "standort": data.standort,
        })

    async def deaktiviere_maschine(self, *, tenant_id: UUID, maschine_id: UUID) -> Maschine:
        maschine = await self.repo.get_maschine(tenant_id=tenant_id, maschine_id=maschine_id)
        if maschine is None:
            raise PlanungstafelFehler("Maschine nicht gefunden", 404)
        return await self.repo.deaktiviere_maschine(maschine)

    # --- Ansichten ----------------------------------------------------------

    async def list_ansichten(self, *, tenant_id: UUID, user_id: UUID) -> List[PlanungsAnsicht]:
        return await self.repo.list_ansichten(tenant_id=tenant_id, user_id=user_id)

    async def create_ansicht(self, *, tenant_id: UUID, user_id: UUID, data: AnsichtRequest) -> PlanungsAnsicht:
        ansicht = PlanungsAnsicht(
            tenant_id=tenant_id,
            user_id=user_id,
            name=data.name,
            konfig=data.konfig or {},
        )
        return await self.repo.create_ansicht(ansicht)

    async def update_ansicht(self, *, tenant_id: UUID, user_id: UUID, ansicht_id: UUID, data: AnsichtRequest) -> PlanungsAnsicht:
        ansicht = await self.repo.get_ansicht(tenant_id=tenant_id, user_id=user_id, ansicht_id=ansicht_id)
        if ansicht is None:
            raise PlanungstafelFehler("Ansicht nicht gefunden", 404)
        ansicht.name = data.name
        ansicht.konfig = data.konfig or {}
        await self.session.flush()
        await self.session.refresh(ansicht)
        return ansicht

    async def delete_ansicht(self, *, tenant_id: UUID, user_id: UUID, ansicht_id: UUID) -> None:
        ansicht = await self.repo.get_ansicht(tenant_id=tenant_id, user_id=user_id, ansicht_id=ansicht_id)
        if ansicht is None:
            raise PlanungstafelFehler("Ansicht nicht gefunden", 404)
        await self.repo.delete_ansicht(ansicht)

    # --- Monitor-Geraete-Token + PIN ----------------------------------------

    async def issue_monitor_token(
        self, *, tenant_id: UUID, name: str, gueltig_tage: int = 365,
    ) -> tuple:
        """Geraete-Token erzeugen: nur der Klartext geht einmalig heraus."""
        token = uuid4().hex + uuid4().hex  # 64 hex chars
        token_hash = _hash_token(token)
        geraet = MonitorGeraet(
            tenant_id=tenant_id,
            name=name,
            token_hash=token_hash,
            token_pruefpraefix=token[:8],
            expires_at=datetime.utcnow() + timedelta(days=gueltig_tage),
        )
        geraet = await self.repo.create_monitor_geraet(geraet)
        return token, geraet

    async def resolve_monitor_token(self, token: str) -> tuple:
        """Token pruefen -> (tenant_id, geraet). Fehler: ungueltig/abgelaufen/revoked."""
        if not token or len(token) < 32:
            raise PlanungstafelFehler("Monitor-Token ungueltig", 401)
        geraet = await self.repo.get_monitor_geraet_by_token(token_hash=_hash_token(token))
        if geraet is None or not geraet.is_active:
            raise PlanungstafelFehler("Monitor-Token ungueltig", 401)
        if geraet.expires_at and geraet.expires_at < datetime.utcnow():
            raise PlanungstafelFehler("Monitor-Token abgelaufen", 401)
        return geraet.tenant_id, geraet

    async def set_monitor_pin(self, *, tenant_id: UUID, pin: str) -> None:
        settings_row = await self.repo.get_tenant_settings(tenant_id=tenant_id)
        if settings_row is None:
            raise PlanungstafelFehler("Tenant-Einstellungen nicht gefunden", 404)
        settings_row.monitor_pin_hash = bcrypt.hashpw(
            pin.encode("utf-8"), bcrypt.gensalt()
        ).decode("utf-8")
        await self.session.flush()

    async def verify_monitor_pin(self, *, tenant_id: UUID, pin: str) -> bool:
        settings_row = await self.repo.get_tenant_settings(tenant_id=tenant_id)
        if settings_row is None or not settings_row.monitor_pin_hash:
            raise PlanungstafelFehler("Keine Monitor-PIN eingerichtet", 404)
        return bcrypt.checkpw(pin.encode("utf-8"), settings_row.monitor_pin_hash.encode("utf-8"))


def apply_filter(zeilen, filter: "BoardFilter"):
    """Filtert Board-Zeilen nach den Tafel-Filtern (OR-Logik je Kategorie)."""
    out = list(zeilen)
    if filter.abteilung:
        out = [z for z in out if z.abteilung == filter.abteilung]
    if filter.kolonne_id:
        out = [z for z in out if z.kolonne_id == filter.kolonne_id]
    if filter.qualifikation_id:
        out = [z for z in out if z.qualifikation_id == filter.qualifikation_id]
    if filter.maschine_id:
        out = [z for z in out if any(e.maschine_id == filter.maschine_id for e in z.einsaetze)]
    if filter.auftrag_id:
        out = [z for z in out if any(e.auftrag_id == filter.auftrag_id for e in z.einsaetze)]
    if filter.status:
        if filter.status == "abwesend":
            out = [z for z in out if z.abwesenheiten]
        else:
            out = [z for z in out if any(e.status == filter.status for e in z.einsaetze)]
    if filter.nur_konflikte:
        out = [z for z in out if z.konflikte]
    return out


def _einsatz_dauer_stunden(e: Einsatz) -> float:
    if getattr(e, "start_zeit", None) and getattr(e, "end_zeit", None):
        sh = e.start_zeit.hour + e.start_zeit.minute / 60.0
        eh = e.end_zeit.hour + e.end_zeit.minute / 60.0
        diff = eh - sh if eh > sh else (eh + 24.0) - sh
        return round(diff, 2)
    return float(SLOT_STUNDEN.get(e.slot, Decimal(8)))


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
