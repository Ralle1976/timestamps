"""
TimeStamps Backend - HTTP-Header fuer Datei-Downloads

Content-Disposition nach RFC 6266: ASCII-Fallback plus UTF-8-Dateiname
(filename*). Dateinamen werden serverseitig gebaut; zusaetzlich werden
CR/LF/Quotes entfernt, damit kein Header-Injection moeglich ist.
"""
import re
from decimal import Decimal
from urllib.parse import quote

_UNSICHER = re.compile(r'[\r\n"\\]')


def content_disposition(filename: str) -> str:
    """Injektionsfreier Content-Disposition-Header fuer einen Download."""
    name = (filename or "export").replace("/", "_").replace("\\", "_")
    name = _UNSICHER.sub("_", name).strip() or "export"
    ascii_name = name.encode("ascii", "replace").decode("ascii").replace("?", "_")
    return (
        f'attachment; filename="{ascii_name}"; '
        f"filename*=UTF-8''{quote(name, safe='')}"
    )


def dezimal_de(wert: Decimal | int | float | str, stellen: int = 2) -> str:
    """Deutsches Dezimalkomma ohne Tausendertrennzeichen (DATEV/CSV).

    Negative Werte bleiben negativ — sie sind Zahlen, keine Formeln.
    """
    return f"{Decimal(str(wert)):.{stellen}f}".replace(".", ",")
