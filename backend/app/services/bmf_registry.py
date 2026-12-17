"""BMF-Auslandspauschalen: Standardtabelle, Pruefsumme und Pruefung des Import-Dokuments.

Reine Logik ohne Datenbank - `bmf_sync` liest die mandantenbezogene Registry
und ruft diese Funktionen zurueck. Die Bewertung der Aktualitaet je Jahr steht
in `bmf_bewertung`.
"""
import hashlib
import json
from dataclasses import dataclass
from datetime import date, datetime
from functools import lru_cache
from typing import Any, Dict, Iterable, List, Optional, Tuple
from zoneinfo import ZoneInfo

from app.schemas.bmf import STANDARD_KENNUNG_PREFIX, BmfDokument
from app.services.vma import (
    AUSLANDS_PAUSCHALEN_BMF,
    BMF_GUELTIG_AB,
    BMF_QUELLE_URL,
    BMF_SCHREIBEN_DATUM,
)

# Kennung des mitgelieferten Standard, benannt nach seinem Gueltigkeitsjahr
STANDARD_KENNUNG = f"{STANDARD_KENNUNG_PREFIX}{BMF_GUELTIG_AB[:4]}"
# Geschaeftszeit: "heute" und das Datum einer Bestaetigung zaehlen in Berliner Zeit
BERLIN_TZ = ZoneInfo("Europe/Berlin")
# Der Hinweis steht wortgleich in Auswertung, Export und Hilfe.
GEWAHRLEISTUNGSHINWEIS = "Aktualität der BMF-Auslandspauschalen prüfen — Standard ohne Gewähr"
QUELLE_TYPEN = ("fixture", "upload", "url")


@dataclass(frozen=True)
class BmfVersion:
    """Ein Tabellenstand: mitgelieferter Standard (fixture) oder Import des Mandanten."""

    kennung: str
    gueltig_ab: date
    stand_datum: date
    quelle_hinweis: str
    quelle_url: Optional[str]
    quelle_typ: str
    pauschalen: Tuple[Dict[str, Any], ...]
    pruefsumme: str
    importiert_am: Optional[datetime] = None
    importiert_von: Optional[str] = None


@dataclass(frozen=True)
class Bestaetigung:
    jahr: int
    kennung: str
    pruefsumme: str
    bestaetigt_am: datetime
    bestaetigt_von: Optional[str]


# ---------------------------------------------------------------------------
# Mitgelieferter Standard (Werte und Stand unveraendert aus vma.py)
# ---------------------------------------------------------------------------


def _standard_saetze() -> Tuple[Dict[str, Any], ...]:
    return tuple(
        {
            "code": p.code,
            "land": p.land,
            "stadt": p.stadt,
            "vma_24h_eur": f"{p.vma_24h_eur:.2f}",
            "vma_8h_eur": f"{p.vma_8h_eur:.2f}",
            "uebernachtung_eur": f"{p.uebernachtung_eur:.2f}",
            "waehrung": p.waehrung,
        }
        for p in AUSLANDS_PAUSCHALEN_BMF
    )


def pruefsumme_berechnen(saetze: Iterable[Dict[str, Any]]) -> str:
    """SHA-256 ueber die normalisierten Saetze (unabhaengig von ihrer Reihenfolge)."""
    kanonisch = json.dumps(
        sorted(saetze, key=lambda satz: satz["code"]),
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(kanonisch.encode("utf-8")).hexdigest()


@lru_cache(maxsize=1)
def standard_version() -> BmfVersion:
    saetze = _standard_saetze()
    return BmfVersion(
        kennung=STANDARD_KENNUNG,
        gueltig_ab=date.fromisoformat(BMF_GUELTIG_AB),
        stand_datum=date.fromisoformat(BMF_SCHREIBEN_DATUM),
        quelle_hinweis=f"Mitgelieferter Standard (BMF-Schreiben vom {BMF_SCHREIBEN_DATUM})",
        quelle_url=BMF_QUELLE_URL,
        quelle_typ="fixture",
        pauschalen=saetze,
        pruefsumme=pruefsumme_berechnen(saetze),
    )


def pauschalen_als_dict(version: BmfVersion) -> List[Dict[str, Any]]:
    return [dict(satz) for satz in version.pauschalen]


# ---------------------------------------------------------------------------
# Import-Dokument
# ---------------------------------------------------------------------------


def dokument_pruefen(payload: Any) -> Tuple[BmfDokument, List[Dict[str, Any]]]:
    """Validiert das Import-Dokument und liefert die normalisierten Saetze.

    Fehlt die Inland-Zeile (DE), wird sie vorangestellt: Die Tabelle im Programm
    zeigt immer Inland und Ausland, ein reines Auslandsdokument kennt kein DE.
    """
    dokument = BmfDokument.model_validate(payload)
    saetze: List[Dict[str, Any]] = [
        {
            "code": satz.code,
            "land": satz.land,
            "stadt": satz.stadt or None,
            "vma_24h_eur": f"{satz.vma_24h_eur:.2f}",
            "vma_8h_eur": f"{satz.vma_8h_eur:.2f}",
            "uebernachtung_eur": f"{satz.uebernachtung_eur:.2f}",
            "waehrung": satz.waehrung,
        }
        for satz in dokument.pauschalen
    ]
    if not any(satz["code"] == "DE" for satz in saetze):
        inland = next(satz for satz in _standard_saetze() if satz["code"] == "DE")
        saetze.insert(0, dict(inland))
    return dokument, saetze
