"""
TimeStamps Backend - Antrag Domain Enums

AntragTyp (MS 12: additive Erweiterung um den DACH-Abwesenheitskatalog,
Codes = abwesenheitskatalog_service.STANDARD_KATALOG) und AntragStatus.
Leben in einem eigenen Modul (rollen.py-Muster: Domain-Enum separat,
schemas.py re-exportiert für Abwärtskompatibilität).
"""
from enum import Enum


class AntragTyp(str, Enum):
    """Leave request types (MS 12: additive extension of the DACH absence
    catalog; codes match abwesenheitskatalog_service.STANDARD_KATALOG)"""

    URLAUB = "urlaub"
    KRANK = "krank"
    KRANK_OHNE_LFZ = "krank_ohne_lfz"
    GLEITZEIT = "gleitzeit"
    SONDERURLAUB = "sonderurlaub"
    UNBEZAHLT = "unbezahlt"
    KIND_KRANK = "kind_krank"
    BERUFSSCHULE = "berufsschule"
    FORTBILDUNG = "fortbildung"
    MUTTERSCHUTZ = "mutterschutz"
    ELTERNZEIT = "elternzeit"
    FZA = "fza"
    KURARBEIT = "kurzarbeit"
    SAISON_KUG = "saison_kug"


class AntragStatus(str, Enum):
    """Leave request status"""

    OFFEN = "offen"
    GEGENVORSCHLAG = "gegenvorschlag"
    GENEHMIGT = "genehmigt"
    ABGELEHNT = "abgelehnt"
    ZURUECKGEZOGEN = "zurückgezogen"
    STORNIERT = "storniert"
    # krank = Anzeige (§5 EFZG): sick reports are notifications, not
    # approval requests — they are created directly with this status.
    ANGEZEIGT = "angezeigt"
