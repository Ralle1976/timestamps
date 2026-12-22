"""
TimeStamps Backend - Planungstafel Service (MS 10 Leitstand)

Board-Assembly fuer Planer-Sicht und DSGVO-maskierte Monitor-Sicht.
Das Masking ist eine WHITELIST im Monitor-Pfad: der Monitor-Builder
kennt keine Grund-/Typ-/Lohnfelder und schreibt Abwesenheiten immer
als 'Abwesend'. Konflikte (Doppelbelegung, Abwesenheit,
Maschinen-Kollision, inaktiver Auftrag, Wegezeit) werden serverseitig
erkannt. Die Zeilen-Assembler (Mitarbeiter + Fahrzeug-/Maschinen-
Ressourcen) und der Domain-Fehler liegen in planungstafel_ressourcen.py,
die Tafel-Filter in planungstafel_regeln.py.

Sick-Guard: Ein Einsatz auf einen Tag mit genehmigter oder angezeigter
Abwesenheit (Krankmeldung, § 5 EFZG) wird beim Anlegen, Verschieben und
Umplanen abgelehnt - ausser er ist oder wird abgesagt.
"""
from datetime import date, datetime, timedelta, timezone
from typing import Dict, List, Optional
from uuid import UUID, uuid4

import bcrypt
import hashlib

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Einsatz, Maschine, PlanungsAnsicht, MonitorGeraet,
)
from app.models.planungstafel_schemas import (
    BOARD_LIMIT_DAYS,
    BoardResponse, EinsatzRequest, MaschineRequest,
    MonitorAbwesenheitOut, MonitorBoardResponse, MonitorEinsatzOut,
    MonitorZeileOut, PlanerRessourceRequest, AnsichtRequest,
)
from app.repositories.planungstafel_repo import PlanungstafelRepo
from app.services.planungstafel_dock import lade_auftrags_dock
from app.services.planungstafel_regeln import BoardFilter, apply_filter
from app.services.planungstafel_ressourcen import (
    PlanungstafelFehler,  # noqa: F401 - Re-Export fuer Router und Tests
    TYP_LABELS,  # noqa: F401 - Re-Export
    baue_mitarbeiter_zeilen,
    baue_ressourcen_zeilen,
    board_optionen,
    create_ressource as create_planer_ressource,
    pruefe_haupt_ressource,
)

logger = structlog.get_logger()

ABWESEND_LABEL = "Abwesend"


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
        vortag = von - timedelta(days=1)
        vortag_einsaetze = await self.repo.list_einsaetze(
            tenant_id=tenant_id, von=vortag, bis=vortag,
        )
        abwesenheiten = await self.repo.list_abwesenheiten(
            tenant_id=tenant_id, von=von, bis=bis,
        )
        kolonnen = await self.repo.list_kolonnen(tenant_id=tenant_id)
        auftraege = await self.repo.list_auftraege(tenant_id=tenant_id)
        maschinen = await self.repo.list_maschinen(tenant_id=tenant_id)
        qualifikationen = await self.repo.list_qualifikationen(tenant_id=tenant_id)
        ressourcen = await self.repo.list_planbare_ressourcen(tenant_id=tenant_id)
        # Standort-Pins nur der Auftraege, deren Einsaetze die Wegezeit-Regel vergleicht
        gepruefte_auftraege = dict.fromkeys(
            e.auftrag_id for e in [*einsaetze, *vortag_einsaetze] if e.auftrag_id
        )
        standorte_fn = getattr(self.repo, "list_primare_standorte", None)
        standorte = (
            await standorte_fn(tenant_id=tenant_id, auftrag_ids=list(gepruefte_auftraege))
            if callable(standorte_fn) else {}
        )

        soll_map: Dict[UUID, float] = {}
        feiertage_map: Dict[str, str] = {}
        soll_pro_tag: Dict[UUID, Dict[str, float]] = {}
        soll_fn = getattr(self.repo, "soll_stunden_und_feiertage", None)
        if callable(soll_fn):
            soll_map, feiertage_map, soll_pro_tag = await soll_fn(
                tenant_id=tenant_id, von=von, bis=bis,
                mitarbeiter_ids=[m.id for m in mitarbeiter_liste],
            )

        optionen = await board_optionen(
            self.repo, tenant_id=tenant_id, mitarbeiter=mitarbeiter_liste, kolonnen=kolonnen,
            auftraege=auftraege, maschinen=maschinen, qualifikationen=qualifikationen,
        )

        # Lookup-Maps
        auftrag_name = {a.id: a.name for a in auftraege}
        auftrag_aktiv = {a.id: (a.status == "aktiv" and a.is_active) for a in auftraege}
        maschine_name = {m.id: m.name for m in maschinen}
        kolonne_name = {k.id: k.name for k in kolonnen}
        qualifikation_name = {q.id: q.name for q in qualifikationen}

        zeilen = baue_mitarbeiter_zeilen(
            mitarbeiter_liste=mitarbeiter_liste,
            einsaetze=einsaetze,
            abwesenheiten=abwesenheiten,
            soll_map=soll_map,
            kolonne_name=kolonne_name,
            auftrag_name=auftrag_name,
            auftrag_aktiv=auftrag_aktiv,
            maschine_name=maschine_name,
            qualifikation_name=qualifikation_name,
            soll_pro_tag=soll_pro_tag,
            vortag_einsaetze=vortag_einsaetze,
            standorte=standorte,
        )
        zeilen = apply_filter(zeilen, filter)

        ressourcen_zeilen = baue_ressourcen_zeilen(
            ressourcen=ressourcen,
            einsaetze=einsaetze,
            kolonne_name=kolonne_name,
            auftrag_name=auftrag_name,
            maschine_name=maschine_name,
            vortag_einsaetze=vortag_einsaetze,
            standorte=standorte,
        )

        auftrags_dock = await lade_auftrags_dock(
            self.repo, tenant_id=tenant_id, auftraege=auftraege,
            maschinen=maschinen, qualifikationen=qualifikationen,
            mitarbeiter=mitarbeiter_liste, ressourcen=ressourcen,
        )
        return BoardResponse(
            von=von, bis=bis, feiertage=feiertage_map, optionen=optionen,
            zeilen=zeilen, ressourcen_zeilen=ressourcen_zeilen,
            auftrags_dock=auftrags_dock,
        )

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

        # Ressourcen-gefuehrte Einsaetze (mitarbeiter_id NULL) landen unter
        # dem Schluessel None und treffen keine Mitarbeiter-Zeile.
        einsaetze_je_ma: Dict[UUID, List[Einsatz]] = {}
        for e in einsaetze:
            einsaetze_je_ma.setdefault(e.mitarbeiter_id, []).append(e)

        abw_index: Dict[UUID, list] = {}
        for a in abwesenheiten:
            abw_index.setdefault(a.user_id, []).append((a.von_datum, a.bis_datum))

        zeilen = []
        for m in mitarbeiter_liste:
            zeilen.append(_monitor_zeile(
                m,
                einsaetze=einsaetze_je_ma.get(m.id, []),
                abwesenheiten=abw_index.get(m.id, []),
                kolonne_name=kolonne_name,
                auftrag_name=auftrag_name,
                maschine_name=maschine_name,
            ))
        return MonitorBoardResponse(von=von, bis=bis, generiert_am=datetime.now(timezone.utc), zeilen=zeilen)

    # --- Einsatz-CRUD -------------------------------------------------------

    async def _blockiere_bei_abwesenheit(
        self, *, tenant_id: UUID, mitarbeiter, datum: date,
    ) -> None:
        """Tag mit genehmigter oder angezeigter Abwesenheit (§ 5 EFZG): fuer
        diesen Mitarbeiter wird kein Einsatz geplant oder verschoben."""
        abw_fn = getattr(self.repo, "has_approved_absence", None)
        abw = (
            await abw_fn(tenant_id=tenant_id, mitarbeiter_id=mitarbeiter.id, datum=datum)
            if callable(abw_fn) else None
        )
        if abw is None:
            return
        art = (
            "eine angezeigte Abwesenheit" if abw.status == "angezeigt"
            else "eine genehmigte Abwesenheit"
        )
        raise PlanungstafelFehler(
            f"Einsatz blockiert: Für {mitarbeiter.name} liegt am {datum.isoformat()} "
            f"{art} ({TYP_LABELS.get(abw.typ, abw.typ)}) vor.",
            422,
        )

    async def create_einsatz(self, *, tenant_id: UUID, user_id: UUID, data: EinsatzRequest) -> Einsatz:
        if data.mitarbeiter_id is not None and data.ressource_id is not None:
            raise PlanungstafelFehler(
                "genau eine Haupt-Ressource angeben: mitarbeiter_id oder ressource_id", 422,
            )
        if data.mitarbeiter_id is None and data.ressource_id is None:
            raise PlanungstafelFehler("mitarbeiter_id oder ressource_id erforderlich", 422)

        if data.ressource_id is not None:
            await pruefe_haupt_ressource(
                self.repo, tenant_id=tenant_id, ressource_id=data.ressource_id,
            )
            einsatz = Einsatz(
                tenant_id=tenant_id,
                mitarbeiter_id=None,
                ressource_id=data.ressource_id,
                auftrag_id=data.auftrag_id,
                kolonne_id=data.kolonne_id,
                maschine_id=None,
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

        mitarbeiter = await self.repo.get_mitarbeiter(tenant_id=tenant_id, mitarbeiter_id=data.mitarbeiter_id)
        if mitarbeiter is None:
            raise PlanungstafelFehler("Mitarbeiter existiert nicht im Mandanten", 404)
        if not mitarbeiter.is_active:
            raise PlanungstafelFehler("Mitarbeiter ist deaktiviert", 422)
        if data.status != "abgesagt":
            await self._blockiere_bei_abwesenheit(
                tenant_id=tenant_id, mitarbeiter=mitarbeiter, datum=data.datum,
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
        if data.mitarbeiter_id is not None and data.ressource_id is not None:
            raise PlanungstafelFehler(
                "genau eine Haupt-Ressource angeben: mitarbeiter_id oder ressource_id", 422,
            )

        # Status nur anfassen, wenn der Client ihn nennt: ein reines Verschieben
        # darf einen abgesagten Einsatz nicht still reaktivieren.
        status_gesendet = "status" in data.model_fields_set
        status = data.status if status_gesendet else einsatz.status

        felder = {
            "auftrag_id": data.auftrag_id,
            "kolonne_id": data.kolonne_id,
            "maschine_id": data.maschine_id,
            "datum": data.datum,
            "slot": data.slot,
            "start_zeit": data.start_zeit,
            "end_zeit": data.end_zeit,
        }
        felder = {k: v for k, v in felder.items() if v is not None}
        if status_gesendet:
            felder["status"] = data.status

        if data.ressource_id is not None:
            await pruefe_haupt_ressource(
                self.repo, tenant_id=tenant_id, ressource_id=data.ressource_id,
            )
            felder.update({
                "ressource_id": data.ressource_id,
                "mitarbeiter_id": None,
                "maschine_id": data.maschine_id,
            })
        else:
            # Ohne neue ID zaehlt der gespeicherte Mitarbeiter: auch ein neues
            # Datum allein kann den Einsatz auf einen Abwesenheitstag schieben.
            mitarbeiter_id = data.mitarbeiter_id or einsatz.mitarbeiter_id
            if mitarbeiter_id is not None:
                mitarbeiter = await self.repo.get_mitarbeiter(
                    tenant_id=tenant_id, mitarbeiter_id=mitarbeiter_id,
                )
                if mitarbeiter is None:
                    raise PlanungstafelFehler("Mitarbeiter existiert nicht im Mandanten", 404)
                if data.mitarbeiter_id is not None and not mitarbeiter.is_active:
                    raise PlanungstafelFehler("Mitarbeiter ist deaktiviert", 422)
                if status != "abgesagt":
                    await self._blockiere_bei_abwesenheit(
                        tenant_id=tenant_id, mitarbeiter=mitarbeiter,
                        datum=data.datum or einsatz.datum,
                    )
                if data.mitarbeiter_id is not None:
                    felder.update({
                        "mitarbeiter_id": data.mitarbeiter_id,
                        "ressource_id": None,
                    })
        # Weder noch: Haupt-Ressource unangetastet lassen (aeltere Caller).

        einsatz = await self.repo.update_einsatz(einsatz, fields=felder)
        return einsatz

    async def storno_einsatz(self, *, tenant_id: UUID, einsatz_id: UUID) -> Einsatz:
        einsatz = await self.repo.get_einsatz(tenant_id=tenant_id, einsatz_id=einsatz_id)
        if einsatz is None:
            raise PlanungstafelFehler("Einsatz nicht gefunden", 404)
        return await self.repo.storno_einsatz(einsatz)

    # --- Ressourcen-Schnellanlage (Planer) ---------------------------------

    async def create_ressource(
        self, *, tenant_id: UUID, user_id: UUID, data: PlanerRessourceRequest,
        ip_adresse: Optional[str] = None, user_agent: Optional[str] = None,
    ):
        return await create_planer_ressource(
            self.session,
            tenant_id=tenant_id, user_id=user_id, data=data,
            ip_adresse=ip_adresse, user_agent=user_agent,
        )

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
            expires_at=datetime.now(timezone.utc) + timedelta(days=gueltig_tage),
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
        if geraet.expires_at and geraet.expires_at < datetime.now(timezone.utc):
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


def _monitor_zeile(m, *, einsaetze, abwesenheiten, kolonne_name, auftrag_name, maschine_name):
    return MonitorZeileOut(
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
            for e in einsaetze
        ],
        abwesenheiten=[
            MonitorAbwesenheitOut(von_datum=avon, bis_datum=abis, label=ABWESEND_LABEL)
            for (avon, abis) in abwesenheiten
        ],
    )


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
