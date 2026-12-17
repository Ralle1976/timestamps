"""BMF-Auslandspauschalen: Bewertung der Aktualitaet je Tag und Zeitraum, Fussnote des Exports.

Reine Logik ohne Datenbank - `bmf_sync` liest die mandantenbezogene Registry
und ruft diese Funktionen zurueck. Zustand je Jahr:

  bestaetigt  ein Admin hat den fuer das Datum wirksamen Tabellenstand geprueft
  standard    ein Tabellenstand ist wirksam, fuer das Jahr aber nicht bestaetigt
  fehlt       kein Tabellenstand gilt fuer das Datum

Vor der Reisekosten-Auswertung (Leistungsnachweis) und vor jedem ihrer
Exporte greift der schlimmste Zustand des Zeitraums (Reihenfolge wie oben).
Berichte ohne Pauschalen (Arbeitsnachweis, Fehlzeitenstatistik) und der
VMA-Vorschlag des Aussendiensts (fixierte Inlandssaetze) bleiben ohne Hinweis.
"""
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional, Sequence, Tuple

from app.services.bmf_registry import (
    BERLIN_TZ,
    GEWAHRLEISTUNGSHINWEIS,
    Bestaetigung,
    BmfVersion,
)

STATUS_RANG = {"bestaetigt": 0, "standard": 1, "fehlt": 2}


def _rang(version: BmfVersion) -> Tuple[Any, ...]:
    # gleicher Gueltigkeitsbeginn: Import vor Standard, dann neuerer Stand/Import
    return (
        version.gueltig_ab,
        version.quelle_typ != "fixture",
        version.stand_datum,
        version.importiert_am or datetime.min.replace(tzinfo=timezone.utc),
    )


def _stichtage(von: date, bis: date, versionen: Sequence[BmfVersion]) -> List[date]:
    """Je Abschnitt ein Stichtag: Der Zustand wechselt nur am 1. Januar und an Gueltigkeitsbeginnen."""
    tage = {von}
    for jahr in range(von.year + 1, bis.year + 1):
        tage.add(date(jahr, 1, 1))
    for version in versionen:
        if von < version.gueltig_ab <= bis:
            tage.add(version.gueltig_ab)
    return sorted(tage)


def version_fuer_datum(versionen: Sequence[BmfVersion], stichtag: date) -> Optional[BmfVersion]:
    """Der Stand, der am Stichtag gilt (letzter Beginn <= Stichtag)."""
    kandidaten = [version for version in versionen if version.gueltig_ab <= stichtag]
    return max(kandidaten, key=_rang, default=None)


def version_ist_wirksam_fuer_jahr(version: BmfVersion, jahr: int, versionen: Sequence[BmfVersion]) -> bool:
    """True, wenn der Stand an mindestens einem Tag des Jahres gilt."""
    return any(
        version_fuer_datum(versionen, tag) is version
        for tag in _stichtage(date(jahr, 1, 1), date(jahr, 12, 31), versionen)
    )


def _hinweis(jahr: int, status: str, version: BmfVersion, bestaetigt: Optional[Bestaetigung]) -> str:
    if status == "fehlt":
        return f"BMF-Pauschalen {jahr}: kein Tabellenstand geladen."
    if status == "bestaetigt":
        return (
            f"BMF-Pauschalen {jahr}: Tabellenstand vom {version.stand_datum.isoformat()} "
            f"(gültig ab {version.gueltig_ab.isoformat()}) am "
            f"{bestaetigt.bestaetigt_am.astimezone(BERLIN_TZ).date().isoformat()} geprüft und bestätigt."
        )
    quelle = "mitgelieferter Standard" if version.quelle_typ == "fixture" else f'geladener Stand "{version.quelle_hinweis}"'
    return (
        f"BMF-Pauschalen {jahr}: {quelle} vom {version.stand_datum.isoformat()} "
        f"(gültig ab {version.gueltig_ab.isoformat()}), nicht bestätigt - ohne Gewähr."
    )


def _warnung(jahr: int, status: str, version: Optional[BmfVersion]) -> str:
    if status == "bestaetigt":
        return ""
    if status == "fehlt":
        return (
            f"Achtung: Für das Jahr {jahr} sind keine BMF-Auslandspauschalen geladen. "
            f"Hinweis: {GEWAHRLEISTUNGSHINWEIS}."
        )
    if version.quelle_typ == "fixture":
        detail = (
            f"es gilt der mitgelieferte Standard (Stand {version.stand_datum.isoformat()}, "
            f"gültig ab {version.gueltig_ab.isoformat()}), noch nicht bestätigt"
        )
    else:
        detail = (
            f'geladener Stand "{version.quelle_hinweis}" ({version.stand_datum.isoformat()}) '
            f"ist noch nicht bestätigt"
        )
    return f"Hinweis: {GEWAHRLEISTUNGSHINWEIS} - Jahr {jahr}: {detail}."


def bewerte_aktualitaet(
    stichtag: date,
    versionen: Sequence[BmfVersion],
    bestaetigungen: Sequence[Bestaetigung],
) -> Dict[str, Any]:
    """Zustand fuer einen einzelnen Tag."""
    version = version_fuer_datum(versionen, stichtag)
    bestaetigt = None
    if version is not None:
        bestaetigt = next(
            (
                eintrag
                for eintrag in bestaetigungen
                if eintrag.jahr == stichtag.year
                and eintrag.kennung == version.kennung
                and eintrag.pruefsumme == version.pruefsumme
            ),
            None,
        )
    if version is None:
        status = "fehlt"
    elif bestaetigt is not None:
        status = "bestaetigt"
    else:
        status = "standard"
    vorhanden = version is not None
    return {
        "status": status,
        "bezugsdatum": stichtag.isoformat(),
        "bezugsjahr": stichtag.year,
        "bestaetigt": bestaetigt is not None,
        "geladen": vorhanden and version.quelle_typ != "fixture",
        "veraltet": status != "bestaetigt",
        "warnung": _warnung(stichtag.year, status, version),
        "hinweis": _hinweis(stichtag.year, status, version, bestaetigt),
        "stand_jahr": version.gueltig_ab.year if vorhanden else None,
        "bmf_schreiben_datum": version.stand_datum.isoformat() if vorhanden else None,
        "stand_datum": version.stand_datum.isoformat() if vorhanden else None,
        "gueltig_ab": version.gueltig_ab.isoformat() if vorhanden else None,
        "quelle_url": version.quelle_url if vorhanden else None,
        "quelle_hinweis": version.quelle_hinweis if vorhanden else None,
        "quelle_typ": version.quelle_typ if vorhanden else None,
        "kennung": version.kennung if vorhanden else None,
        "pruefsumme": version.pruefsumme if vorhanden else None,
        "bestaetigt_am": bestaetigt.bestaetigt_am.isoformat() if bestaetigt is not None else None,
        "bestaetigt_von": bestaetigt.bestaetigt_von if bestaetigt is not None else None,
        "letzte_pruefung": bestaetigt.bestaetigt_am.isoformat() if bestaetigt is not None else None,
    }


def _massgebliche_abschnitte(abschnitte: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Je Jahr die Abschnitte des schlimmsten Zustands.

    Sind im selben Jahr zwei Staende unbestaetigt, zaehlen beide: Hinweis und
    Fussnote des Exports nennen sonst nur den vom Jahresanfang.
    """
    rang: Dict[int, int] = {}
    for eintrag in abschnitte:
        jahr = eintrag["bezugsjahr"]
        rang[jahr] = max(rang.get(jahr, 0), STATUS_RANG[eintrag["status"]])
    return [
        eintrag
        for eintrag in abschnitte
        if STATUS_RANG[eintrag["status"]] == rang[eintrag["bezugsjahr"]]
    ]


def bewerte_zeitraum(
    von: date,
    bis: date,
    versionen: Sequence[BmfVersion],
    bestaetigungen: Sequence[Bestaetigung],
) -> Dict[str, Any]:
    """Schlimmster Zustand des Zeitraums; `jahre` je Jahr dessen schlimmsten Tag.

    `abschnitte` haelt je Abschnitt (von, 1. Januar, Gueltigkeitsbeginn) den
    Zustand ab seinem Stichtag - die Oberflaeche bietet daraus je wirksamem
    Stand die Bestaetigung an. Die `warnung` nennt jeden unbestaetigten Stand
    der Stichtage, nicht nur den schlimmsten Tag des Jahres.
    """
    if bis < von:
        raise ValueError("bis_datum darf nicht vor von_datum liegen.")
    abschnitte = [bewerte_aktualitaet(tag, versionen, bestaetigungen) for tag in _stichtage(von, bis, versionen)]
    jahre: List[Dict[str, Any]] = []
    for eintrag in abschnitte:
        if jahre and jahre[-1]["bezugsjahr"] == eintrag["bezugsjahr"]:
            if STATUS_RANG[eintrag["status"]] > STATUS_RANG[jahre[-1]["status"]]:
                jahre[-1] = eintrag
        else:
            jahre.append(eintrag)
    schlimmster = jahre[0]
    for eintrag in jahre[1:]:
        if STATUS_RANG[eintrag["status"]] > STATUS_RANG[schlimmster["status"]]:
            schlimmster = eintrag
    warnungen: List[str] = []
    for eintrag in _massgebliche_abschnitte(abschnitte):
        if eintrag["warnung"] and eintrag["warnung"] not in warnungen:
            warnungen.append(eintrag["warnung"])
    return {
        **schlimmster,
        "bezugsdatum": bis.isoformat(),
        "bezugsjahr": bis.year,
        "jahre": jahre,
        "abschnitte": abschnitte,
        "warnung": " ".join(warnungen),
        "fallback": False,
        "geprueft_am": datetime.now(timezone.utc).isoformat(),
    }


def export_fussnote(aktualitaet: Dict[str, Any]) -> str:
    """Hinweis fuer CSV/XLSX/PDF - immer gesetzt, auch im bestaetigten Fall.

    PDF-Zeichensaetze sind latin-1: Gedankenstrich und Anfuehrungszeichen werden
    deshalb hier ersetzt, nicht erst beim Zeichnen.
    """
    if aktualitaet["fallback"]:
        text = (
            "BMF-Pauschalen: Registry nicht lesbar, es gilt der mitgelieferte Standard ohne Gewähr "
            f"- {GEWAHRLEISTUNGSHINWEIS}."
        )
    else:
        hinweise: List[str] = []
        for eintrag in _massgebliche_abschnitte(aktualitaet["abschnitte"]):
            if eintrag["hinweis"] not in hinweise:
                hinweise.append(eintrag["hinweis"])
        text = " ".join(hinweise)
        if aktualitaet["veraltet"]:
            text = f"{text} {GEWAHRLEISTUNGSHINWEIS}."
    return text.replace("—", "-").replace("„", '"').replace("“", '"')
