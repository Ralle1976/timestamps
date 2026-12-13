"""
TimeStamps Backend - Analytics-Schemas (Wochen-/Monatsauswertung)

API-Vertrag fuer /analytics/uebersicht. Stunden sind floats mit zwei
Dezimalstellen (in Decimal gerechnet, einmalig konvertiert), der
kumulative Saldo ist der Vortrag aus dem Arbeitszeitkonto plus aktueller
Saldo.
"""
from datetime import date
from typing import List, Optional
from uuid import UUID

from pydantic import Field

from .common import BaseSchema


class AnalyticsZeitraumResponse(BaseSchema):
    """Aufgeloester Auswertungszeitraum."""

    typ: str = Field(..., description="woche oder monat")
    label: str = Field(..., description="z.B. KW 48 2026 oder 11/2026")
    von: date
    bis: date


class AnalyticsMitarbeiterResponse(BaseSchema):
    """Kennzahlen eines Mitarbeiters im Zeitraum."""

    user_id: UUID
    name: str
    personalnummer: Optional[str] = None
    kolonne_id: Optional[UUID] = None
    soll_stunden: float
    ist_stunden: float
    saldo_stunden: float = Field(..., description="ist - soll (positiv = Plus)")
    kumulativ_saldo_stunden: float
    urlaub_stunden: float
    krank_stunden: float
    nacht_stunden: float
    sonntag_stunden: float
    feiertag_stunden: float
    pausen_verstoesse: int
    tages_verstoesse: int
    ruhezeit_verstoesse: int
    tage: int
    compliance_status: str = Field(
        ..., description="gruen, gelb, rot oder keine_daten"
    )
    warnungen: List[str] = Field(default_factory=list)
    jarbschg_verstoesse: int = 0
    mutterschutz_aktiv: bool = False
    schutz_warnungen: List[str] = Field(default_factory=list)


class AnalyticsSummeResponse(BaseSchema):
    """Mandantensumme des Auswertungsbereichs."""

    soll_stunden: float
    ist_stunden: float
    saldo_stunden: float
    kumulativ_saldo_stunden: float
    urlaub_stunden: float
    krank_stunden: float
    nacht_stunden: float
    sonntag_stunden: float
    feiertag_stunden: float
    pausen_verstoesse: int
    tages_verstoesse: int
    ruhezeit_verstoesse: int
    mitarbeiter: int
    compliance_status: str


class AnalyticsSerienPunktResponse(BaseSchema):
    """Ein Balken der Verlaufsdarstellung."""

    label: str
    von: date
    bis: date
    soll_stunden: float
    ist_stunden: float
    saldo_stunden: float


class AnalyticsUebersichtResponse(BaseSchema):
    """Antwort von GET /analytics/uebersicht."""

    zeitraum: AnalyticsZeitraumResponse
    kennzahlen: List[AnalyticsMitarbeiterResponse]
    summe: AnalyticsSummeResponse
    serie: List[AnalyticsSerienPunktResponse]
    hinweise: List[str]
    gesamt_mitarbeiter: int
    limit: int
    offset: int


class ZeitkarteMitarbeiterOut(BaseSchema):
    user_id: UUID
    name: str
    personalnummer: Optional[str] = None
    kolonne_name: Optional[str] = None
    rolle: Optional[str] = None
    ist_festgehalt: bool = False
    employment_type: str = "FULL_TIME"


class ZeitkarteAuswahlOut(BaseSchema):
    user_id: UUID
    name: str
    personalnummer: Optional[str] = None


class ZeitkarteTagOut(BaseSchema):
    datum: date
    wochentag: str
    ist_wochenende: bool
    ist_feiertag: bool
    feiertag_name: Optional[str] = None
    kommen: Optional[str] = None
    gehen: Optional[str] = None
    pause_minuten: int
    soll_stunden: float
    ist_stunden: float
    saldo_stunden: float
    nacht_stunden: float
    sonntag_stunden: float
    feiertag_stunden: float
    status_typ: str
    status_kuerzel: str
    status_label: str
    lohn_wertung: str
    hinweise: List[str] = Field(default_factory=list)
    roh_kommen: Optional[str] = None
    roh_gehen: Optional[str] = None
    roh_pause_minuten: int = 0
    roh_stunden: float = 0.0
    roh_hash_prefix: Optional[str] = None
    auftrag_roh_stunden: float = 0.0
    auto_pause_konflikt_offen: bool = False
    notizen_intern: List[str] = Field(default_factory=list)
    notizen_kunde: List[str] = Field(default_factory=list)
    bewertung_aenderungen: List[str] = Field(default_factory=list)
    modifiziert: bool = False
    event_timezones: List[str] = Field(default_factory=list)
    ortszeit_kommen: Optional[str] = None
    ortszeit_gehen: Optional[str] = None


class ZeitkarteKontoOut(BaseSchema):
    key: str
    label: str
    enabled: bool = True
    wert: str
    untertitel: Optional[str] = None
    ampel: str = "gruen"


class ZeitkarteRetroDeltaOut(BaseSchema):
    id: str
    ursprung_periode: str
    datum: str
    lohnart: str
    stunden_delta: float
    grund: str


class ZeitkarteZusammenfassungOut(BaseSchema):
    soll_stunden: float
    ist_stunden: float
    saldo_stunden: float
    kumulativ_saldo_stunden: float
    pausen_minuten: int
    pausen_stunden: float
    zuschlaege_gesamt_stunden: float
    nacht_stunden: float
    sonntag_stunden: float
    feiertag_stunden: float
    urlaub_tage: int
    urlaub_stunden: float
    krank_mit_lfz_tage: int
    krank_mit_lfz_stunden: float
    krank_ohne_lfz_tage: int
    krank_ohne_lfz_stunden: float
    ueberstundenabbau_tage: int
    ueberstundenabbau_stunden: float
    sonstige_fehlzeit_tage: int
    sonstige_fehlzeit_stunden: float
    arbeitstage_anzahl: int
    compliance_status: str
    lohnbuero_hinweis: str


class ZeitkarteResponse(BaseSchema):
    """Antwort von GET /analytics/zeitkarte (Wochen- oder Monatszeitkarte)."""

    zeitraum: AnalyticsZeitraumResponse
    mitarbeiter: ZeitkarteMitarbeiterOut
    auswaehlbare_mitarbeiter: List[ZeitkarteAuswahlOut] = Field(default_factory=list)
    tage: List[ZeitkarteTagOut] = Field(default_factory=list)
    konten: List[ZeitkarteKontoOut] = Field(default_factory=list)
    retro_deltas: List[ZeitkarteRetroDeltaOut] = Field(default_factory=list)
    zusammenfassung: ZeitkarteZusammenfassungOut
