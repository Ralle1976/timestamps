"""
TimeStamps Backend - DATEV-Paket-Builder und Format-Pruefung (MS 6)

Baut das Upload-Paket fuer den DATEV Lohnimportdatenservice (ZIP mit
metadaten.xml + lohn.csv) und spiegelt die typischen Kriterien der
DATEV "Technische Pruefung - Dateiformat" als lokalen Guard: ASCII-
Zeichensatz, stabile Spaltenstruktur, Groessen-Deckel. Ein Paket, das
diese Pruefung nicht besteht, wird GAR NICHT erst hochgeladen.

Ehrliche Abgrenzung: die echte serverseitige Formatpruefung macht DATEV
nach der Zertifizierung; unsere Pruefung deckt die technischen Kriterien
ab, die lokal pruefbar sind, und ist bewusst strenger (fail-closed).
"""
import io
import zipfile
import xml.etree.ElementTree as ET
from datetime import date
from typing import List, Optional

# DATEV hr:files nimmt grosse Dateien via 3-MiB-Chunks; das Paket selbst
# bleibt hier gedeckelt, damit ein Irrtum nicht 250 MB hochschiebt.
MAX_PAKET_BYTES = 50 * 1024 * 1024
MAX_ZEILEN = 500_000
MAX_ZEILENLAENGE = 1000

SPALTEN = [
    "satzart", "personalnummer", "nachname", "vorname", "datum",
    "stunden", "stundensatz_eur", "betrag_eur", "kostenstelle",
]

_KOPF = ";".join(SPALTEN)


def baue_paket(
    *,
    mandant: str,
    zeitraum_von: date,
    zeitraum_bis: date,
    saetze: List[dict],
) -> bytes:
    """ZIP-Paket mit metadaten.xml (Zeitraum, Mandant, Anzahl) und
    lohn.csv (ASCII, Semikolon) bauen."""
    if not saetze:
        raise ValueError("Paket ohne Saetze nicht erlaubt")
    if len(saetze) > MAX_ZEILEN:
        raise ValueError(f"mehr als {MAX_ZEILEN} Saetze nicht erlaubt")

    zeilen = [_KOPF]
    for satz in saetze:
        werte = [
            str(satz.get(name, ""))[:MAX_ZEILENLAENGE]
            for name in SPALTEN
        ]
        zeilen.append(";".join(werte))
    csv_text = "\n".join(zeilen) + "\n"
    csv_text.encode("ascii")  # fail-closed: Nicht-ASCII bricht hier ab

    metadaten = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<DatevMetadaten>\n'
        f'  <Mandant>{_ascii_xml(mandant)}</Mandant>\n'
        f'  <ZeitraumVon>{zeitraum_von.isoformat()}</ZeitraumVon>\n'
        f'  <ZeitraumBis>{zeitraum_bis.isoformat()}</ZeitraumBis>\n'
        f'  <AnzahlSaetze>{len(saetze)}</AnzahlSaetze>\n'
        f'  <FormatVersion>1.0</FormatVersion>\n'
        '</DatevMetadaten>\n'
    )
    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("metadaten.xml", metadaten)
        zf.writestr("lohn.csv", csv_text)
    paket = puffer.getvalue()
    if len(paket) > MAX_PAKET_BYTES:
        raise ValueError(f"Paket groesser als {MAX_PAKET_BYTES} Bytes")
    return paket


def _ascii_xml(text: str) -> str:
    return text.encode("ascii", "ignore").decode("ascii")


def pruefe_format(paket: bytes) -> List[str]:
    """Spiegelt die technischen Kriterien der DATEV Formatpruefung.

    Liefert Findings (leer = bestanden); wirft nie - der Router
    entscheidet, ob Findings den Upload blockieren (sie tun es).
    """
    findings: List[str] = []
    if not paket:
        return ["Paket ist leer."]
    if len(paket) > MAX_PAKET_BYTES:
        findings.append(f"Paket groesser als {MAX_PAKET_BYTES} Bytes.")
    try:
        with zipfile.ZipFile(io.BytesIO(paket)) as zf:
            namen = zf.namelist()
            if "metadaten.xml" not in namen or "lohn.csv" not in namen:
                findings.append(
                    "Paket braucht metadaten.xml und lohn.csv; gefunden: "
                    + ",".join(namen)
                )
                return findings
            xml_bytes = zf.read("metadaten.xml")
            csv_bytes = zf.read("lohn.csv")
    except zipfile.BadZipFile:
        return ["Paket ist kein gueltiges ZIP."]

    try:
        wurzel = ET.fromstring(xml_bytes.decode("utf-8"))
    except (ET.ParseError, UnicodeDecodeError):
        findings.append("metadaten.xml ist nicht parsebar (UTF-8-XML).")
        return findings
    if wurzel.tag != "DatevMetadaten":
        findings.append("metadaten.xml braucht Wurzelelement DatevMetadaten.")
    for feld in ("Mandant", "ZeitraumVon", "ZeitraumBis", "AnzahlSaetze"):
        if wurzel.find(feld) is None:
            findings.append(f"metadaten.xml ohne <{feld}>.")

    try:
        csv_text = csv_bytes.decode("ascii")
    except UnicodeDecodeError:
        findings.append("lohn.csv ist nicht ASCII (DATEV verlangt ASCII).")
        return findings

    zeilen = csv_text.splitlines()
    if not zeilen:
        findings.append("lohn.csv ist leer.")
        return findings
    kopf = zeilen[0]
    if kopf != _KOPF:
        findings.append(
            "lohn.csv-Header weicht ab; erwartet: " + _KOPF
        )
    spaltenzahl = len(kopf.split(";"))
    for nr, zeile in enumerate(zeilen[1:], start=2):
        if len(zeile) > MAX_ZEILENLAENGE:
            findings.append(f"Zeile {nr} zu lang (> {MAX_ZEILENLAENGE}).")
        if len(zeile.split(";")) != spaltenzahl:
            findings.append(f"Zeile {nr} hat falsche Spaltenzahl.")
    return findings
