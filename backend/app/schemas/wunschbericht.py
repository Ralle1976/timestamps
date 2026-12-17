"""Wunschbericht: Anfrage, Katalog und Antwort - strikt typisiert.

Spalten- und Filterschluessel sind hier Zeichenketten; der Service prueft sie
gegen den fest verdrahteten Katalog (wunschbericht_spalten). Kein Feld der
Anfrage erreicht SQL ungeprueft, unbekannte Felder werden abgelehnt.
"""
from datetime import date
from typing import Annotated, List, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field

WunschberichtOperator = Literal[
    "eq",
    "ne",
    "in",
    "not_in",
    "lt",
    "le",
    "gt",
    "ge",
    "between",
    "contains",
    "ist_null",
    "nicht_null",
]
# Filterwerte haben ein Mass: Riesenlisten sprengen sonst die Parametermenge
# und endlose Einzelwerte den Hinweiskopf des Exports.
MAX_WERT_LAENGE = 200
MAX_LISTE_LAENGE = 100
TextWert = Annotated[str, Field(max_length=MAX_WERT_LAENGE)]
WunschberichtWert = Union[TextWert, int, float, bool, None]
WunschberichtListenWert = Annotated[List[Union[TextWert, int, float]], Field(max_length=MAX_LISTE_LAENGE)]


class WunschberichtFilter(BaseModel):
    model_config = ConfigDict(extra="forbid")

    spalte: str = Field(min_length=1, max_length=40)
    operator: WunschberichtOperator
    wert: Union[WunschberichtWert, WunschberichtListenWert] = None
    wert_2: Optional[Union[TextWert, int, float]] = None


class WunschberichtSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    quelle: Literal["buchungen", "stempelungen"] = "buchungen"
    spalten: List[str] = Field(min_length=1, max_length=24)
    filter: List[WunschberichtFilter] = Field(default_factory=list, max_length=20)
    gruppiere_nach: List[str] = Field(default_factory=list, max_length=6)
    von: date
    bis: date


class WunschberichtExport(WunschberichtSpec):
    format: Literal["csv", "xlsx", "pdf"] = "csv"


class WunschberichtSpalteInfo(BaseModel):
    key: str
    label: str
    art: str
    quellen: List[str]
    aggregate: bool = False


class WunschberichtOperatorInfo(BaseModel):
    key: str
    label: str
    # 0 = kein Wert, 1 = ein Wert, 2 = zwei Grenzen, 3 = Werteliste
    werte: int


class WunschberichtKatalog(BaseModel):
    spalten: List[WunschberichtSpalteInfo]
    operatoren: List[WunschberichtOperatorInfo]
    operatoren_je_art: dict
    max_zeitraum_tage: int
    max_zeilen: int


class WunschberichtAntwort(BaseModel):
    spalten: List[str]
    zeilen: List[List[Optional[str]]]
    zeilen_anzahl: int
    zeitraum: str
    gruppiert_nach: List[str]
