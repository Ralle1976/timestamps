"""
TimeStamps Backend - Planungstafel Schemas (MS 10 Leitstand)

Board- und Monitor-Payloads. Der Monitor-Payload ist eine bewusste
WHITELIST: das Schema kennt Felder wie `grund` oder Satz-/Lohnfelder
nicht. Das DSGVO-Masking entsteht dadurch, dass Monitor-Zeilen nur aus
Whitelist-Feldern gebaut werden — nicht durch Filtern der vollen
Payload. Zusätzlich maskiert der Service jeden Abwesenheitstyp
(incl. 'krank') zu einem neutralen Label.
"""
from datetime import date, time, datetime
from typing import List, Optional, Dict
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

# Max. Zeitraum der Board-Abfrage (Monate/Quartale-Zoom)
BOARD_LIMIT_DAYS = 190


class EinsatzOut(BaseModel):
    """Einsatz-Zelle der Planungstafel (Planer-Sicht, ohne Lohn-/Satzfelder)."""
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    datum: date
    slot: str
    start_zeit: Optional[time] = None
    end_zeit: Optional[time] = None
    status: str
    notiz: Optional[str] = None
    mitarbeiter_id: UUID
    auftrag_id: Optional[UUID] = None
    kolonne_id: Optional[UUID] = None
    maschine_id: Optional[UUID] = None
    auftrag_name: Optional[str] = None
    maschine_name: Optional[str] = None


class AbwesenheitOut(BaseModel):
    """Genehmigte Abwesenheit (Planer-Sicht: mit Typ)."""
    model_config = ConfigDict(from_attributes=True)

    von_datum: date
    bis_datum: date
    typ: str
    typ_label: str


class KonfliktOut(BaseModel):
    """Board-Konflikt (serverseitig erkannt)."""
    typ: str  # doppelbelegung | abwesenheit | maschinenkonflikt | auftrag_inaktiv | ruhezeit
    mitarbeiter_id: UUID
    datum: date
    slot: str
    text: str


class MonitorAbwesenheitOut(BaseModel):
    """DSGVO-maskierte Abwesenheit: neutraler Label, kein Typ, kein Grund."""
    model_config = ConfigDict(from_attributes=True)

    von_datum: date
    bis_datum: date
    label: str  # immer 'Abwesend' / 'Nicht verfügbar'


class MonitorEinsatzOut(BaseModel):
    """Maskierter Einsatz fuer den Zweitmonitor (nur Anzeigefelder)."""
    model_config = ConfigDict(from_attributes=True)

    datum: date
    slot: str
    status: str
    auftrag_name: Optional[str] = None
    maschine_name: Optional[str] = None


class MonitorZeileOut(BaseModel):
    """Maskierte Board-Zeile: Name, Kolonne, Anzeige-Einsaetze/Abwesenheiten."""
    model_config = ConfigDict(from_attributes=True)

    name: str
    kolonne_name: Optional[str] = None
    abteilung: Optional[str] = None
    einsaetze: List[MonitorEinsatzOut] = []
    abwesenheiten: List[MonitorAbwesenheitOut] = []


class ZeileOut(BaseModel):
    """Planner-Board-Zeile (Mitarbeiter mit Einsätzen/Abwesenheiten/Konflikten)."""
    model_config = ConfigDict(from_attributes=True)

    mitarbeiter_id: UUID
    name: str
    abteilung: Optional[str] = None
    kolonne_id: Optional[UUID] = None
    kolonne_name: Optional[str] = None
    qualifikation_id: Optional[UUID] = None
    qualifikation_name: Optional[str] = None
    soll_stunden: float = 0.0
    plan_stunden: float = 0.0
    abwesenheiten: List[AbwesenheitOut] = []
    einsaetze: List[EinsatzOut] = []
    konflikte: List[KonfliktOut] = []


class BoardOptionen(BaseModel):
    """Filter-Optionen der Tafel."""
    abteilungen: List[str] = []
    kolonnen: List[Dict] = []
    auftraege: List[Dict] = []
    maschinen: List[Dict] = []
    qualifikationen: List[Dict] = []


class BoardResponse(BaseModel):
    """Planungstafel-Board (Planer-Sicht)."""
    von: date
    bis: date
    feiertage: Dict[str, str] = {}
    optionen: BoardOptionen
    zeilen: List[ZeileOut] = []


class MonitorBoardResponse(BaseModel):
    """DSGVO-maskierter Zweitmonitor-Payload (Whitelist, kein Grund/Lohn)."""
    von: date
    bis: date
    generiert_am: datetime
    zeilen: List[MonitorZeileOut] = []


class EinsatzRequest(BaseModel):
    mitarbeiter_id: Optional[UUID] = None
    datum: date
    slot: str = Field(default="tag")
    status: str = Field(default="geplant")
    auftrag_id: Optional[UUID] = None
    kolonne_id: Optional[UUID] = None
    maschine_id: Optional[UUID] = None
    start_zeit: Optional[time] = None
    end_zeit: Optional[time] = None
    notiz: Optional[str] = Field(default=None, max_length=500)


class MaschineRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    nummer: Optional[str] = Field(default=None, max_length=100)
    standort: Optional[str] = Field(default=None, max_length=200)


class AnsichtRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    konfig: Optional[Dict] = None


class MonitorTokenResponse(BaseModel):
    token: str
    geraet_id: UUID
    expires_at: Optional[datetime] = None


class MonitorPinRequest(BaseModel):
    pin: str = Field(min_length=4, max_length=12)
