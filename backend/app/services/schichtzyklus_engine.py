"""
TimeStamps Backend - Schichtzyklus-Engine (MS 8 + Stage-2-Domain-Upgrade)

Aufloesung von Schichtplan-Zyklen (2-/3-/4-Schicht, Vollkonti) als reine
Zeitmathematik: keine DB, keine Uhr — dadurch ohne Postgres testbar und
von Service und Router gemeinsam nutzbar (Muster wie zeit_auswertung.py).

Ein Zyklus ist ein Run-Length-Muster (z. B. "2F-2S-2N-4FREI") ab
zyklus_startdatum. Aufloesung deterministisch:

    tag_index = ((datum - zyklus_startdatum).days + offset) % laenge

Tokens: F = Frueh, S = Spaet, N = Nacht, WE = Wochenend-Schicht,
FREI = freier Tag. Codes sind Mandanten-Freiheit; der Service mappt
Token -> SchichtDefinition.code des Mandanten.
"""
import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Dict, List, Mapping, Optional, Sequence, Tuple
from uuid import UUID

_MUSTER_RE = re.compile(r"^[1-9]\d*(F|S|N|WE|FREI)(-[1-9]\d*(F|S|N|WE|FREI))*$")
_TEIL_RE = re.compile(r"^([1-9]\d*)(F|S|N|FREI|WE)$")
_TOKEN_CODE = {"F": "F", "S": "S", "N": "N", "WE": "WE", "FREI": "FREI"}
_WOCHENTAGE_KURZ = ("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So")

MAX_SEGMENTE = 24
MAX_SEGMENT_ANZAHL = 99
MAX_ZYKLUS_LAENGE = 366


class SchichtZyklusFehler(ValueError):
    """Muster verletzt das Token-/Run-Length-Vokabular."""

    def __init__(
        self,
        message: str,
        *,
        fehler_code: str = "MUSTER_SYNTAX",
        position: Optional[int] = None,
        wert: Optional[str] = None,
        beispiel: str = "2F-2S-2N-4FREI",
    ):
        super().__init__(message)
        self.fehler_code = fehler_code
        self.position = position
        self.wert = wert
        self.beispiel = beispiel


@dataclass(frozen=True)
class ZyklusTag:
    """Ein Muster-Tag: Code oder FREI."""

    index: int
    token: str
    code: Optional[str]


@dataclass(frozen=True)
class Zyklus:
    """Aufgeloester Zyklus mit Muster-Tagen und Startdatum."""

    muster: str
    zyklus_startdatum: date
    tage: Tuple[ZyklusTag, ...]

    @property
    def laenge(self) -> int:
        return len(self.tage)

    def code_fuer_datum(self, datum: date, offset: int = 0) -> Optional[str]:
        """Muster-Code am lokalen Datum (inkl. Gruppen-Offset), None = frei."""
        if datum < self.zyklus_startdatum:
            raise SchichtZyklusFehler(
                "Datum vor zyklus_startdatum nicht aufloesbar: %s" % datum,
                fehler_code="DATUM_VOR_START",
            )
        delta = (datum - self.zyklus_startdatum).days
        return self.tage[(delta + offset) % self.laenge].code


def parse_segmente(muster: str) -> Tuple[Tuple[int, str], ...]:
    """Zerlegt ein kanonisches Run-Length-Muster in typisierte (anzahl, token)-Segmente."""
    roh = muster if muster is not None else ""
    text = roh.strip()
    if not text:
        raise SchichtZyklusFehler(
            "Muster darf nicht leer sein. Beispiel: 2F-2S-2N-4FREI.",
            fehler_code="MUSTER_LEER",
            position=0,
            wert=roh,
        )
    if text != roh or " " in text:
        raise SchichtZyklusFehler(
            "Muster darf keine Leerzeichen enthalten. Beispiel: 2F-2S-2N-4FREI.",
            fehler_code="MUSTER_LEERZEICHEN",
            position=roh.find(" ") if " " in roh else 0,
            wert=roh,
        )

    teile = text.split("-")
    if len(teile) > MAX_SEGMENTE:
        raise SchichtZyklusFehler(
            f"Maximal {MAX_SEGMENTE} Segmente erlaubt (aktuell {len(teile)}).",
            fehler_code="MUSTER_ZU_VIELE_SEGMENTE",
            wert=text,
        )

    segmente: List[Tuple[int, str]] = []
    pos = 0
    gesamt = 0
    for teil in teile:
        match = _TEIL_RE.match(teil)
        if not match:
            raise SchichtZyklusFehler(
                f"Ungueltiges Muster-Segment '{teil}'. Erlaubt: Anzahl (1–99) + Token (F, S, N, WE, FREI).",
                fehler_code="MUSTER_TOKEN",
                position=pos,
                wert=teil,
            )
        anzahl, token = int(match.group(1)), match.group(2)
        if anzahl > MAX_SEGMENT_ANZAHL:
            raise SchichtZyklusFehler(
                f"Segment '{teil}' ueberschreitet {MAX_SEGMENT_ANZAHL} Tage.",
                fehler_code="MUSTER_ANZAHL_ZU_GROSS",
                position=pos,
                wert=teil,
            )
        gesamt += anzahl
        if gesamt > MAX_ZYKLUS_LAENGE:
            raise SchichtZyklusFehler(
                f"Zykluslaenge ueberschreitet {MAX_ZYKLUS_LAENGE} Tage.",
                fehler_code="MUSTER_ZU_LANG",
                position=pos,
                wert=text,
            )
        segmente.append((anzahl, token))
        pos += len(teil) + 1

    return tuple(segmente)


def parse_muster(muster: str) -> Tuple[ZyklusTag, ...]:
    """Run-Length-Muster in die Muster-Tage zerlegen ("2F-2S-2N-4FREI")."""
    text = (muster or "").strip()
    if not _MUSTER_RE.match(text):
        # Detaillierte Fehlermeldung ueber parse_segmente ausloesen
        parse_segmente(muster)
        raise SchichtZyklusFehler(
            "Ungueltiges Muster: %r — Syntax '2F-2S-2N-4FREI' "
            "(Anzahl>=1, Tokens F/S/N/WE/FREI)" % muster
        )
    segmente = parse_segmente(text)
    tage: List[ZyklusTag] = []
    index = 0
    for anzahl, token in segmente:
        for _ in range(anzahl):
            tage.append(ZyklusTag(index=index, token=token, code=_TOKEN_CODE.get(token)))
            index += 1
    return tuple(tage)


def baue_zyklus(muster: str, zyklus_startdatum: date) -> Zyklus:
    """Zyklus aus Muster + Startdatum bauen (laenge aus dem Muster)."""
    return Zyklus(
        muster=muster,
        zyklus_startdatum=zyklus_startdatum,
        tage=parse_muster(muster),
    )


def _schicht_zeiten_min(start_zeit: time, ende_zeit: time) -> Tuple[int, int]:
    """Start- und Endminuten seit Tagesbeginn (ende <= start => Mitternachtsubergang)."""
    s = start_zeit.hour * 60 + start_zeit.minute
    e = ende_zeit.hour * 60 + ende_zeit.minute
    if e <= s:
        e += 24 * 60
    return s, e


def validiere_und_vorschau(
    *,
    muster: str,
    zyklus_startdatum: date,
    gruppen_offset: int = 0,
    vorschau_tage: int = 14,
    definitionen_je_code: Optional[Mapping[str, object]] = None,
) -> Dict[str, object]:
    """Validiert ein Schichtmuster, prueft Konflikte (C-01..C-08) und erzeugt eine Vorschau.

    Reine Funktion ohne DB-Zugriff: liefert strukturiertes Ergebnis statt 500.
    """
    befunde: List[Dict[str, object]] = []
    try:
        segmente = parse_segmente(muster)
        zyklus = baue_zyklus(muster, zyklus_startdatum)
    except SchichtZyklusFehler as exc:
        return {
            "status": "fehler",
            "normalisiert": None,
            "laenge": 0,
            "segmente": [],
            "vorschau": [],
            "befunde": [
                {
                    "code": exc.fehler_code,
                    "stufe": "fehler",
                    "feld": "muster",
                    "position": exc.position,
                    "wert": exc.wert,
                    "hinweis": str(exc),
                    "beispiel": exc.beispiel,
                }
            ],
        }

    normalisiert = "-".join(f"{anzahl}{token}" for anzahl, token in segmente)
    defs = definitionen_je_code or {}

    if gruppen_offset < 0 or gruppen_offset >= zyklus.laenge:
        befunde.append(
            {
                "code": "OFFSET_NORMALISIERT",
                "stufe": "warnung",
                "feld": "gruppen_offset",
                "hinweis": (
                    f"Tages-Offset {gruppen_offset} liegt ausserhalb 0–{zyklus.laenge - 1} "
                    f"und wird modulo Zykluslaenge ({gruppen_offset % zyklus.laenge}) angewendet."
                ),
            }
        )

    # C-02: Fehlende SchichtDefinitionen im Mandanten
    fehlende_codes = sorted(
        {
            token
            for _, token in segmente
            if token != "FREI" and defs and token not in defs
        }
    )
    for code in fehlende_codes:
        befunde.append(
            {
                "code": "SCHICHT_DEFINITION_FEHLT",
                "stufe": "warnung",
                "feld": "muster",
                "wert": code,
                "hinweis": f"Fuer das Token '{code}' existiert noch keine aktive Schicht-Definition.",
            }
        )

    # C-08: > 6 Arbeitstage am Stueck (inkl. Zyklus-Umbruch)
    max_serie = 0
    aktuell = 0
    zyklus_doppelt = list(zyklus.tage) + list(zyklus.tage)
    for tag in zyklus_doppelt:
        if tag.token == "FREI":
            aktuell = 0
        else:
            aktuell += 1
            if aktuell > max_serie:
                max_serie = aktuell
    if max_serie > 6:
        befunde.append(
            {
                "code": "SERIE_UEBER_6_TAGE",
                "stufe": "warnung",
                "feld": "muster",
                "hinweis": (
                    f"Das Muster enthaelt {min(max_serie, zyklus.laenge)} aufeinanderfolgende "
                    "Arbeitstage ohne FREI-Tag (Empfehlung: max. 6 Tage am Stueck)."
                ),
            }
        )

    # C-07: Ruhezeit < 11h zwischen direkt aufeinanderfolgenden Schichten (inkl. Zyklus-Grenze)
    if defs:
        for idx in range(zyklus.laenge):
            heute_tok = zyklus.tage[idx].token
            morgen_tok = zyklus.tage[(idx + 1) % zyklus.laenge].token
            if heute_tok == "FREI" or morgen_tok == "FREI":
                continue
            d1 = defs.get(heute_tok)
            d2 = defs.get(morgen_tok)
            if d1 is None or d2 is None:
                continue
            _, ende1 = _schicht_zeiten_min(d1.start_zeit, d1.ende_zeit)
            start2, _ = _schicht_zeiten_min(d2.start_zeit, d2.ende_zeit)
            ruhe_min = (24 * 60 + start2) - ende1
            if ruhe_min < 11 * 60:
                ruhe_h = round(ruhe_min / 60.0, 1)
                befunde.append(
                    {
                        "code": "RUHEZEIT_UNTER_11H",
                        "stufe": "fehler",
                        "feld": "muster",
                        "hinweis": (
                            f"Wechsel {heute_tok} -> {morgen_tok} (Tag {idx + 1} auf {((idx + 1) % zyklus.laenge) + 1}): "
                            f"nur {ruhe_h} h Ruhezeit (ArbZG §5 verlangt mind. 11 h)."
                        ),
                    }
                )
                break

    tage_zahl = max(1, min(vorschau_tage, 28))
    vorschau: List[Dict[str, object]] = []
    for i in range(tage_zahl):
        d = zyklus_startdatum + timedelta(days=i)
        code = zyklus.code_fuer_datum(d, gruppen_offset)
        definition = defs.get(code) if (code and code != "FREI") else None
        von_str = None
        bis_str = None
        netto_std = 0.0
        if definition is not None:
            von_str = definition.start_zeit.strftime("%H:%M")
            bis_str = definition.ende_zeit.strftime("%H:%M")
            s_min, e_min = _schicht_zeiten_min(definition.start_zeit, definition.ende_zeit)
            unbez = getattr(definition, "kurzpausen_unbezahlt_min", 0) or 0
            netto_std = round(max(0, (e_min - s_min) - unbez) / 60.0, 2)
        vorschau.append(
            {
                "datum": d,
                "wochentag": _WOCHENTAGE_KURZ[d.weekday()],
                "code": code or "FREI",
                "von": von_str,
                "bis": bis_str,
                "netto_stunden": netto_std,
            }
        )

    hat_fehler = any(b["stufe"] == "fehler" for b in befunde)
    hat_warnung = any(b["stufe"] == "warnung" for b in befunde)
    status_str = "fehler" if hat_fehler else ("warnung" if hat_warnung else "ok")

    return {
        "status": status_str,
        "normalisiert": normalisiert,
        "laenge": zyklus.laenge,
        "segmente": [{"anzahl": a, "token": t} for a, t in segmente],
        "vorschau": vorschau,
        "befunde": befunde,
    }


# =============================================================================
# Plan-Aufloesung (Zyklus + Gruppen + Overrides)
# =============================================================================


def resolve_plan(
    *,
    von: "date",
    bis: "date",
    zyklen: "Mapping[UUID, Zyklus]",
    gruppen: Sequence[object],
) -> List[dict]:
    """Plan-Grid fuer [von, bis]: je (Datum, Gruppe) der aufgeloeste Code.

    zyklen: Mapping zyklus_id -> Zyklus (Join ueber gruppe.zyklus_id).
    gruppen: Objekte mit .name, .zyklus_id, .gruppen_offset
    (SchichtGruppe-Entitaeten). Wenn ein Datum vor zyklus_startdatum liegt,
    wird die Zelle sauber als quelle='vor_start' (code=None) markiert statt
    den gesamten Plan mit einem 500er abzubrechen.
    """
    if von > bis:
        return []

    zyklus_je_id = dict(zyklen)
    plan: List[dict] = []

    datum = von
    while datum <= bis:
        zeile = {"datum": datum, "gruppen": []}
        for gruppe in gruppen:
            zyklus = zyklus_je_id.get(gruppe.zyklus_id)
            code = None
            quelle = "kein_zyklus"
            if zyklus is not None:
                if datum < zyklus.zyklus_startdatum:
                    code = None
                    quelle = "vor_start"
                else:
                    code = zyklus.code_fuer_datum(datum, gruppe.gruppen_offset)
                    quelle = "zyklus"
            zeile["gruppen"].append({
                "gruppe": gruppe.name,
                "code": code,
                "quelle": quelle,
            })
        plan.append(zeile)
        datum += timedelta(days=1)
    return plan
