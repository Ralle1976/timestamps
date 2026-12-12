"""
TimeStamps Backend - Lohnart- & Kostenstellen-Mapping-Engine

Mandantenfaellige Zuordnung der internen Lohnarten (normalstunden,
ueberstunden, ...) auf die Ziel-Lohnart des Lohnprogramms plus Kostenstelle
und Gueltigkeitsfenster. Ohne Mandantenzeile gilt das DATEV-Standardprofil.

Reine Funktionen: die Engine bekommt die Mandantenzeilen als Liste und
entscheidet deterministisch. Die DB-Anbindung liegt im Repo/Service.
"""
import re
from dataclasses import dataclass
from datetime import date
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

QUELLEN = (
    "normalstunden",
    "ueberstunden",
    "nachtstunden",
    "sonntagsstunden",
    "feiertagsstunden",
    "urlaub",
    "krank",
)

# DATEV kennt Lohnarten als 3-6stellige Nummern. Andere Zielschemata
# (CSV-Profile) laufen ueber den Profil-Mapper, nicht hier.
_LOHNART_MUSTER = re.compile(r"^\d{3,6}$")

_OHNE_DATUM: date = date(1900, 1, 1)


@dataclass(frozen=True)
class MappingZeile:
    """Eine Mapping-Regel (Mandantenzeile oder Standard)."""

    quelle: str
    ziel_schluessel: str
    ziel_bezeichnung: str
    kostenstelle: Optional[str] = None
    gueltig_ab: Optional[date] = None
    gueltig_bis: Optional[date] = None
    aktiv: bool = True


DATEV_STANDARD: Tuple[MappingZeile, ...] = (
    MappingZeile("normalstunden", "1000", "Normalstunden"),
    MappingZeile("ueberstunden", "1001", "Ueberstunden"),
    MappingZeile("nachtstunden", "1010", "Nachtstunden"),
    MappingZeile("sonntagsstunden", "1020", "Sonntagsstunden"),
    MappingZeile("feiertagsstunden", "1030", "Feiertagsstunden"),
    MappingZeile("urlaub", "1200", "Urlaubsstunden"),
    MappingZeile("krank", "1210", "Krankstunden"),
)


def datev_standard_mapping() -> Tuple[MappingZeile, ...]:
    return DATEV_STANDARD


def validiere_mapping(zeile: MappingZeile) -> List[str]:
    """Fachliche Pruefung einer Regel (deutsche Meldungen fuer die UI)."""
    fehler: List[str] = []
    if zeile.quelle not in QUELLEN:
        fehler.append(f"Unbekannte Quelle {zeile.quelle!r}; erlaubt: {', '.join(QUELLEN)}")
    if not _LOHNART_MUSTER.match(zeile.ziel_schluessel or ""):
        fehler.append(
            "Ziel-Lohnart muss 3-6stellig numerisch sein "
            f"(DATEV), nicht {zeile.ziel_schluessel!r}"
        )
    if not (zeile.ziel_bezeichnung or "").strip():
        fehler.append("Ziel-Bezeichnung darf nicht leer sein")
    if len(zeile.ziel_bezeichnung or "") > 120:
        fehler.append("Ziel-Bezeichnung ist laenger als 120 Zeichen")
    if len(zeile.kostenstelle or "") > 50:
        fehler.append("Kostenstelle ist laenger als 50 Zeichen")
    if zeile.gueltig_ab and zeile.gueltig_bis and zeile.gueltig_bis < zeile.gueltig_ab:
        fehler.append("Gueltig-bis liegt vor Gueltig-ab")
    return fehler


def _gilt_am(zeile: MappingZeile, stichtag: date) -> bool:
    if not zeile.aktiv:
        return False
    if zeile.gueltig_ab is not None and zeile.gueltig_ab > stichtag:
        return False
    if zeile.gueltig_bis is not None and zeile.gueltig_bis < stichtag:
        return False
    return True


def _rang(zeile: MappingZeile) -> Tuple[date, str]:
    """Hoechste Gueltig-ab gewinnt; Gleichstand deterministisch nach Ziel."""
    return (zeile.gueltig_ab or _OHNE_DATUM, zeile.ziel_schluessel)


def loese_mapping(
    mandant_zeilen: Iterable[MappingZeile],
    quelle: str,
    stichtag: date,
    *,
    standard: Sequence[MappingZeile] = DATEV_STANDARD,
) -> Optional[MappingZeile]:
    """Mandantenregel vor Standardregel; sonst None (nicht exportieren).

    Bewusst keine stille Naeherung: eine deaktivierte oder abgelaufene
    Mandantenregel ohne gueltigen Standard fuehrt dazu, dass die Lohnart
    nicht exportiert wird - der Aufrufer meldet das als Hinweis.
    """
    kandidaten = [
        zeile
        for zeile in mandant_zeilen
        if zeile.quelle == quelle and _gilt_am(zeile, stichtag)
    ]
    if kandidaten:
        return max(kandidaten, key=_rang)
    standard_kandidaten = [
        zeile
        for zeile in standard
        if zeile.quelle == quelle and _gilt_am(zeile, stichtag)
    ]
    return max(standard_kandidaten, key=_rang) if standard_kandidaten else None


def mapping_je_quelle(
    mandant_zeilen: Iterable[MappingZeile],
    stichtag: date,
    *,
    standard: Sequence[MappingZeile] = DATEV_STANDARD,
) -> Dict[str, MappingZeile]:
    """Aufgeloestes Mapping aller Quellen zum Stichtag (fehlende fehlen)."""
    zeilen = list(mandant_zeilen)
    aufgeloest: Dict[str, MappingZeile] = {}
    for quelle in QUELLEN:
        regel = loese_mapping(zeilen, quelle, stichtag, standard=standard)
        if regel is not None:
            aufgeloest[quelle] = regel
    return aufgeloest
