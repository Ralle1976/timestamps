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
from typing import Annotated, List, Literal, Optional, Dict
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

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
    mitarbeiter_id: Optional[UUID] = None
    ressource_id: Optional[UUID] = None
    ressource_name: Optional[str] = None
    auftrag_id: Optional[UUID] = None
    kolonne_id: Optional[UUID] = None
    maschine_id: Optional[UUID] = None
    auftrag_name: Optional[str] = None
    maschine_name: Optional[str] = None


class AbwesenheitOut(BaseModel):
    """Abwesenheit der Planer-Sicht (mit Typ). `genehmigt` ist False bei nur
    angezeigten Antraegen — sie blockieren im Batch-Endpunkt nicht."""
    model_config = ConfigDict(from_attributes=True)

    von_datum: date
    bis_datum: date
    typ: str
    typ_label: str
    genehmigt: bool = True


class KonfliktOut(BaseModel):
    """Board-Konflikt (serverseitig erkannt)."""
    typ: str  # doppelbelegung | abwesenheit | maschinenkonflikt | auftrag_inaktiv | ruhezeit | wegezeit
    mitarbeiter_id: Optional[UUID] = None  # None bei Ressourcen-Zeilen
    datum: date
    slot: str
    text: str
    hart: bool = True  # wegezeit ist ein Hinweis, kein Blocker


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
    """Planner-Board-Zeile (Mitarbeiter oder Ressource mit Einsätzen)."""
    model_config = ConfigDict(from_attributes=True)

    # Zeilen-Identitaet: Mitarbeiter-Id oder Ressourcen-Id (zeile_id == mitarbeiter_id fuer Mitarbeiter)
    zeile_id: UUID
    ressource_typ: str  # mitarbeiter | fahrzeug | maschine
    kennzeichen: Optional[str] = None
    kategorie: Optional[str] = None
    mitarbeiter_id: Optional[UUID] = None
    name: str
    abteilung: Optional[str] = None
    kolonne_id: Optional[UUID] = None
    kolonne_name: Optional[str] = None
    qualifikation_id: Optional[UUID] = None
    qualifikation_name: Optional[str] = None
    soll_stunden: float = 0.0
    plan_stunden: float = 0.0
    soll_pro_tag: Dict[str, float] = {}  # "YYYY-MM-DD" -> Sollstunden (Mitarbeiter; Ressourcen: {})
    abwesenheiten: List[AbwesenheitOut] = []
    einsaetze: List[EinsatzOut] = []
    vortag_einsaetze: List[EinsatzOut] = []  # nur fuer Ruhe-/Wegezeit-Pruefungen, nicht zur Anzeige
    konflikte: List[KonfliktOut] = []


class BoardOptionen(BaseModel):
    """Filter-Optionen der Tafel."""
    abteilungen: List[str] = []
    kolonnen: List[Dict] = []
    auftraege: List[Dict] = []
    maschinen: List[Dict] = []
    qualifikationen: List[Dict] = []


class AuftragDockOut(BaseModel):
    """Auftrags-Dock des Planers: offene/laufende Auftraege mit Soll/Ist/Rest."""
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    nummer: Optional[str] = None
    name: str
    ort: Optional[str] = None
    kunde: Optional[str] = None
    status: str
    intern: bool
    start_datum: Optional[date] = None
    ende_datum: Optional[date] = None
    soll_stunden: Optional[float] = None  # budget_stunden; None = kein Budget
    ist_stunden: float = 0.0
    plan_stunden: float = 0.0
    rest_stunden: Optional[float] = None  # max(soll - ist, 0); None ohne Budget
    qualifikationen: List[str] = []  # abgeleitet: bisher eingeplant
    geraete: List[str] = []  # abgeleitet: Maschinen + Haupt-Ressourcen der Einsaetze
    mitarbeiter_zaehler: int = 0


class BoardResponse(BaseModel):
    """Planungstafel-Board (Planer-Sicht)."""
    von: date
    bis: date
    feiertage: Dict[str, str] = {}
    optionen: BoardOptionen
    zeilen: List[ZeileOut] = []
    ressourcen_zeilen: List[ZeileOut] = []
    auftrags_dock: List[AuftragDockOut] = []


class MonitorBoardResponse(BaseModel):
    """DSGVO-maskierter Zweitmonitor-Payload (Whitelist, kein Grund/Lohn)."""
    von: date
    bis: date
    generiert_am: datetime
    zeilen: List[MonitorZeileOut] = []


class EinsatzRequest(BaseModel):
    mitarbeiter_id: Optional[UUID] = None
    ressource_id: Optional[UUID] = None
    datum: date
    slot: str = Field(default="tag")
    status: str = Field(default="geplant")
    auftrag_id: Optional[UUID] = None
    kolonne_id: Optional[UUID] = None
    maschine_id: Optional[UUID] = None
    start_zeit: Optional[time] = None
    end_zeit: Optional[time] = None
    notiz: Optional[str] = Field(default=None, max_length=500)


class PlanerRessourceRequest(BaseModel):
    """Schnellanlage einer Fahrzeug-/Maschinen-Ressource direkt aus der Tafel."""
    model_config = ConfigDict(str_strip_whitespace=True)

    typ: Literal["fahrzeug", "maschine"]
    name: str = Field(min_length=1, max_length=100)
    kennzeichen: Optional[str] = Field(default=None, max_length=50)
    kategorie: Optional[str] = Field(default=None, max_length=100)


class PlanerRessourceOut(BaseModel):
    id: UUID
    typ: str
    name: str
    kennzeichen: Optional[str] = None
    kategorie: Optional[str] = None


class MaschineRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    nummer: Optional[str] = Field(default=None, max_length=100)
    standort: Optional[str] = Field(default=None, max_length=200)


class AnsichtRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    konfig: Optional[Dict] = None


class ZuweisungZiel(BaseModel):
    """Genau eine Ziel-ID: Mitarbeiter, Fahrzeug-/Maschinen-Ressource oder Kolonne."""
    mitarbeiter_id: Optional[UUID] = None
    ressource_id: Optional[UUID] = None
    kolonne_id: Optional[UUID] = None

    @model_validator(mode="after")
    def _genau_eine_id(self) -> "ZuweisungZiel":
        gesetzt = [
            feld for feld in ("mitarbeiter_id", "ressource_id", "kolonne_id")
            if getattr(self, feld) is not None
        ]
        if len(gesetzt) != 1:
            raise ValueError(
                "genau eine Ziel-ID angeben: mitarbeiter_id, ressource_id oder kolonne_id"
            )
        return self


class ZuweisungRequest(BaseModel):
    """Batch-Zuweisung eines Auftrags an Ziele ueber einen Zeitraum (Planer 2.0)."""
    von: date
    bis: date
    slot: Literal["tag", "frueh", "spaet", "nacht"] = "tag"
    auftrag_id: UUID
    maschine_id: Optional[UUID] = None
    wochentage: Optional[List[Annotated[int, Field(ge=0, le=6)]]] = Field(
        default=None,
        description="0 = Montag ... 6 = Sonntag (Python weekday()); None/leer = alle Tage",
    )
    ziele: List[ZuweisungZiel] = Field(min_length=1, max_length=50)
    notiz: Optional[str] = Field(
        default=None, max_length=500,
        description="Notiz an jedem Einsatz der Zuweisung (z. B. Meilenstein einer Projektphase)",
    )


class EinsaetzeBestaetigenRequest(BaseModel):
    """Batch: geplante Einsaetze auf "bestaetigt" setzen (Entwuerfe bestaetigen, Planer 2.0)."""
    ids: List[UUID] = Field(min_length=1, max_length=500)


class EinsaetzeBestaetigenResponse(BaseModel):
    bestaetigt: int


class ZuweisungUebersprungenOut(BaseModel):
    """Uebersprungener Tag (genehmigte Abwesenheit)."""
    name: str
    grund: str
    datum: date


class ZuweisungKonfliktOut(BaseModel):
    """Konflikt der Zuweisung gegen bestehende Einsaetze (berichtend, kein Block)."""
    typ: str
    text: str
    hart: bool
    datum: date
    slot: str


class ZuweisungResponse(BaseModel):
    erstellt: int
    uebersprungen: List[ZuweisungUebersprungenOut] = []
    konflikte: List[ZuweisungKonfliktOut] = []


class MonitorTokenResponse(BaseModel):
    token: str
    geraet_id: UUID
    expires_at: Optional[datetime] = None


class MonitorPinRequest(BaseModel):
    pin: str = Field(min_length=4, max_length=12)
