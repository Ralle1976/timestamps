"""TimeStamps Backend - Cockpit-Kennzahlen (MS 11)

Vertrag von GET /cockpit/kpi. Jede Kennzahl ist einzeln berechenbar: der
Service liefert fuer jede Gruppe einen Wert, und eine Kennzahl, die nicht
berechenbar war, landet in ``fehler`` statt die ganze Antwort zu kippen.
"""
from datetime import datetime
from typing import List

from pydantic import BaseModel, ConfigDict


class MitarbeiterKpi(BaseModel):
    """Mitarbeiter-Bestand und Anwesenheit heute."""

    model_config = ConfigDict(from_attributes=True)

    gesamt: int
    aktiv: int
    heute_im_dienst: int
    heute_offen: int


class HeuteKpi(BaseModel):
    """Stempelereignisse des heutigen Tages."""

    model_config = ConfigDict(from_attributes=True)

    gekommen: int
    gegangen: int
    offene_schichten: int


class AntragKpi(BaseModel):
    """Offene Anträge (Urlaub/Krankheit)."""

    model_config = ConfigDict(from_attributes=True)

    offen: int
    krank: int


class KorrekturKpi(BaseModel):
    """Nachkorrektur-Workflow (MS 3)."""

    model_config = ConfigDict(from_attributes=True)

    offen: int
    rueckfrage: int


class MonatsabschlussKpi(BaseModel):
    """3-Stufen-Monatsabschluss (MS 12)."""

    model_config = ConfigDict(from_attributes=True)

    stufe: str
    stufe_nummer: int
    abgeschlossen: int
    gesamt: int


class AuditKpi(BaseModel):
    """GoBD-Audit-Chain."""

    model_config = ConfigDict(from_attributes=True)

    integritaet_prozent: float
    eintraege: int


class UrlaubKpi(BaseModel):
    """Urlaubskonto und offene Urlaubsanträge (MS 12)."""

    model_config = ConfigDict(from_attributes=True)

    offene_antraege_tage: float
    resturlaub_tage: float


class ExportKpi(BaseModel):
    """Export-Lock und letzter Exportlauf (MS 5)."""

    model_config = ConfigDict(from_attributes=True)

    gesperrt: bool
    letzter_lauf: datetime | None


class HinweisKpi(BaseModel):
    """Offene Hinweise/Mahnwesen (MS 13)."""

    model_config = ConfigDict(from_attributes=True)

    offen: int


class CockpitKpiResponse(BaseModel):
    """Antwort von GET /cockpit/kpi.

    ``stand`` ist der Messzeitpunkt, damit der Nutzer sieht, wie frisch die
    Zahlen sind. ``fehler`` listet die Kennzahlen, die nicht berechenbar waren
    (leer = alles berechenbar).
    """

    model_config = ConfigDict(from_attributes=True)

    stand: datetime
    mitarbeiter: MitarbeiterKpi
    heute: HeuteKpi
    antraege: AntragKpi
    korrekturen: KorrekturKpi
    monatsabschluss: MonatsabschlussKpi
    audit: AuditKpi
    ueberstunden_stunden: float
    urlaub: UrlaubKpi
    export: ExportKpi
    hinweise: HinweisKpi
    fehler: List[str]
