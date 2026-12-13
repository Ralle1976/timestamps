"""
TimeStamps Backend - GAEB-Import (MS 6)

Liest Leistungsverzeichnisse aus GAEB-DA-XML (Phasen DA81 LV, DA83
Angebot, DA86 Auftragsbestaetigung; Dateiendungen .X81/.X83/.X86 und
.D81/.D83/.D86 mit XML-Inhalt) und aus GAEB 90 Textdateien (.D81/.D83/
.D86, 80-Zeichen-Saetze).

Bewusste Abgrenzung: GAEB 2000 XML v1.2 (erkennbar an "D81."-Praefix-
Elementen ohne <BoQ>) wird erkannt, aber ehrlich abgelehnt - die
Elementstruktur unterscheidet sich grundlegend und ist im Markt kaum
noch verbreitet; bitte als DA XML exportieren.

Sicherheit: geparst wird mit xml.etree.ElementTree - externe Entities
und DTDs loest es nie auf (kein XXE-Pfad). Dateigroesse und Positions-
zahl sind gedeckelt, damit ein zip-bombenartiges LV den Worker nicht
aufhaelt.
"""
import io
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import List, Optional

MAX_GAEB_BYTES = 5 * 1024 * 1024
MAX_POSITIONEN = 20_000

# Kurztext laesst sich kappen; Langtext bleibt voll (Rechenunterlage)
MAX_KURZTEXT = 200


class GaebFormatFehler(ValueError):
    """Die Datei ist kein lesbares GAEB-Format (422 fuer den Router)."""


@dataclass
class GaebPosition:
    pos_nummer: Optional[str]
    art: str  # position | titel | pauschal | stundenlohn | wahl
    kurztext: Optional[str] = None
    langtext: Optional[str] = None
    menge: Optional[Decimal] = None
    einheit: Optional[str] = None
    einzelpreis: Optional[Decimal] = None
    gesamtpreis: Optional[Decimal] = None


@dataclass
class GaebImportResult:
    quelle: str  # gaeb_da_xml | gaeb_90
    gaeb_phase: str  # 81 | 83 | 86 | unbekannt
    positionen: List[GaebPosition] = field(default_factory=list)

    def zaehle(self) -> "GaebZahlen":
        return GaebZahlen(
            positionen=sum(1 for p in self.positionen if p.art != "titel"),
            titel=sum(1 for p in self.positionen if p.art == "titel"),
        )


@dataclass
class GaebZahlen:
    positionen: int
    titel: int


def phase_aus_dateiname(dateiname: str) -> str:
    """DA81/DA83/DA86 aus der Dateiendung (.X81/.D81 -> "81")."""
    m = re.search(r"[._][xXdD](\d\d)$", dateiname.lower())
    if m and m.group(1) in ("81", "83", "86"):
        return m.group(1)
    return "unbekannt"


def parse_gaeb(datei: bytes, dateiname: str) -> GaebImportResult:
    """Erkennt das Format und liefert die Positionen.

    Raises:
        GaebFormatFehler: Datei zu gross, kein GAEB, oder GAEB 2000 XML v1.2.
    """
    if len(datei) > MAX_GAEB_BYTES:
        raise GaebFormatFehler(
            f"GAEB-Datei ist {len(datei)} Bytes; erlaubt sind maximal "
            f"{MAX_GAEB_BYTES} (5 MB)."
        )

    kopf = datei.lstrip()[:200]
    if kopf.startswith(b"<?xml") or kopf.startswith(b"<"):
        ergebnis = _parse_da_xml(datei, dateiname)
    else:
        from app.services.gaeb_import_gaeb90 import parse_gaeb90
        ergebnis = parse_gaeb90(datei, dateiname)

    if not ergebnis.positionen:
        raise GaebFormatFehler(
            "Keine Positionen gefunden - ist die Datei ein GAEB-"
            "Leistungsverzeichnis (DA81/DA83/DA86)?"
        )
    return ergebnis


# ---------------------------------------------------------------------------
# GAEB DA XML (X81/X83/X86, XSD 3.x; Struktur: GAEB > BoQ > BoQBody >
# BoQCtgy/Itemlist > Item)
# ---------------------------------------------------------------------------

def _ln(el: ET.Element) -> str:
    """Lokaler Elementname ohne Namespace-Praefix."""
    tag = el.tag
    if isinstance(tag, str) and tag.startswith("{"):
        return tag.split("}", 1)[1]
    return tag if isinstance(tag, str) else ""


def _kind(el: Optional[ET.Element], name: str) -> Optional[ET.Element]:
    if el is None:
        return None
    for c in el:
        if _ln(c) == name:
            return c
    return None


def _text(el: Optional[ET.Element]) -> str:
    """Alle Fliesstexte eines Elements (eingebettete Bilder ausgelassen)."""
    if el is None:
        return ""
    teile = []
    if el.text and el.text.strip():
        teile.append(el.text.strip())
    for kind in el.iter():
        if _ln(kind).lower() in ("image",):
            continue
        if kind is not el and kind.text and kind.text.strip():
            teile.append(kind.text.strip())
    return re.sub(r"\s+", " ", " ".join(teile)).strip()


def _dezimal(roh: str) -> Optional[Decimal]:
    """GAEB-Zahlen: Punkt-Dezimal ("150.5"); deutsche Punkte-"1.234,56"
    als Fallback. Alles andere ist None."""
    roh = roh.strip()
    if not roh:
        return None
    try:
        return Decimal(roh)
    except InvalidOperation:
        pass
    try:
        return Decimal(roh.replace(".", "").replace(",", "."))
    except InvalidOperation:
        return None


def _parse_da_xml(datei: bytes, dateiname: str) -> GaebImportResult:
    try:
        root = ET.parse(io.BytesIO(datei)).getroot()
    except ET.ParseError as exc:
        raise GaebFormatFehler(f"Ungueltiges XML: {exc}") from exc

    if _kind(root, "BoQ") is None:
        # GAEB 2000 XML v1.2 traegt Elemente wie <D81.Aufkem> und kennt kein <BoQ>.
        praege_2000 = any(_ln(el).startswith(("D81.", "D83.", "D86.")) for el in root)
        if praege_2000:
            raise GaebFormatFehler(
                "GAEB 2000 XML v1.2 wird nicht unterstuetzt. Bitte das "
                "Leistungsverzeichnis als GAEB DA XML (.X81/.X83/.X86) exportieren."
            )
        raise GaebFormatFehler(
            "Das XML enthaelt kein <BoQ> (Bill of Quantities) - kein GAEB DA XML."
        )

    ergebnis = GaebImportResult(
        quelle="gaeb_da_xml", gaeb_phase=phase_aus_dateiname(dateiname)
    )
    boq = _kind(root, "BoQ")
    body = _kind(boq, "BoQBody")
    if body is None:
        raise GaebFormatFehler("GAEB DA XML ohne <BoQBody> - keine Positionen.")

    _laufe_durch_body(body, [], ergebnis)
    return ergebnis


def _laufe_durch_body(body: ET.Element, pfad: List[str], ergebnis: GaebImportResult) -> None:
    for knoten in body:
        name = _ln(knoten)
        if name == "BoQCtgy":
            rno = knoten.get("RNoPart", "")
            label = _text(_kind(knoten, "LblTx"))
            oz = ".".join(pfad + [rno]) if rno else ".".join(pfad)
            ergebnis.positionen.append(GaebPosition(
                pos_nummer=oz or None,
                art="titel",
                kurztext=label[:MAX_KURZTEXT] or None,
                langtext=label or None,
            ))
            if len(ergebnis.positionen) > MAX_POSITIONEN:
                raise GaebFormatFehler(
                    f"Leistungsverzeichnis hat mehr als {MAX_POSITIONEN} Elemente."
                )
            # GAEB DA XML haengt die Itemlist IN der Kategorie an; ein
            # nested <BoQBody> enthaelt Unterkategorien.
            itemlist = _kind(knoten, "Itemlist")
            if itemlist is not None:
                _verarbeite_itemlist(itemlist, pfad + [rno] if rno else pfad, ergebnis)
            sub = _kind(knoten, "BoQBody")
            if sub is not None:
                _laufe_durch_body(sub, pfad + [rno], ergebnis)
        elif name == "Itemlist":
            _verarbeite_itemlist(knoten, pfad, ergebnis)


def _verarbeite_itemlist(itemlist: ET.Element, pfad: List[str], ergebnis: GaebImportResult) -> None:
    for item in itemlist:
        if _ln(item) == "Item":
            ergebnis.positionen.append(_item_zeile(item, pfad))
            if len(ergebnis.positionen) > MAX_POSITIONEN:
                raise GaebFormatFehler(
                    f"Leistungsverzeichnis hat mehr als {MAX_POSITIONEN} Elemente."
                )


def _item_zeile(item: ET.Element, pfad: List[str]) -> GaebPosition:
    oz = ".".join(pfad + [item.get("RNoPart", "")]).strip(".")
    if item.get("RNoIndex"):
        oz += item.get("RNoIndex")

    desc = _kind(item, "Description")
    complete = _kind(desc, "CompleteText")
    kurz = _text(_kind(_kind(complete, "OutlineText"), "OutlTxt")) if complete is not None else ""
    lang = _text(_kind(complete, "DetailTxt")) if complete is not None else ""
    if not kurz and lang:
        kurz = lang[:MAX_KURZTEXT]

    art = "position"
    if _kind(item, "LumpSumItem") is not None:
        art = "pauschal"
    elif _kind(item, "HourIt") is not None:
        art = "stundenlohn"
    elif _kind(item, "ALNGroupNo") is not None:
        art = "wahl"

    return GaebPosition(
        pos_nummer=oz or None,
        art=art,
        kurztext=kurz[:MAX_KURZTEXT] or None,
        langtext=lang or None,
        menge=_dezimal(_text(_kind(item, "Qty"))),
        einheit=_text(_kind(item, "QU")) or None,
        einzelpreis=_dezimal(_text(_kind(item, "UP"))),
        gesamtpreis=_dezimal(_text(_kind(item, "IT"))),
    )
