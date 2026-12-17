"""Handwerker-Checklisten & Prüfprotokolle (TRBS 2121, Brandschutz, BGB/VOB, DGUV V3).

Eigenständige, typisierte Vorlagen-Bibliothek mit Pflichtfeld- und
Sperrvermerk-Validierung sowie strukturierter Export-Erzeugung (JSON,
Markdown, PDF-Struktur). Kein Cloud-Dienst, keine Datenbank-Migration.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from typing import Any, Dict, List, Literal, Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, Field

VorlageSchluessel = Literal[
    "geruest_trbs_2121",
    "brandschutz_baustelle",
    "abnahme_bgb_vob",
    "dguv_v3_pruefung",
]
KategorieTyp = Literal["arbeitssicherheit", "brandschutz", "abnahme", "elektro"]
FeldTyp = Literal["text", "date", "select", "boolean", "number"]
PunktStatus = Literal["ok", "mangel", "nicht_zutreffend"]
FreigabeStatus = Literal[
    "freigegeben",
    "freigabe_unter_vorbehalt",
    "gesperrt",
    "unvollstaendig",
]

SCHEMA_VERSION = "1.0.0"


class FeldDefinition(BaseModel):
    feld_id: str
    label: str
    feld_typ: FeldTyp
    pflicht: bool = True
    optionen: List[str] = Field(default_factory=list)
    hilfetext: Optional[str] = None
    platzhalter: Optional[str] = None
    bedingt_pflicht_wenn: Dict[str, Any] = Field(default_factory=dict)


class PruefpunktDefinition(BaseModel):
    punkt_id: str
    nummer: int
    abschnitt: str
    titel: str
    beschreibung: str
    norm_referenz: str
    kritisch_sperrvermerk: bool = True
    pflicht_notiz_bei_mangel: bool = True
    erlaubte_status: List[PunktStatus] = Field(
        default_factory=lambda: ["ok", "mangel", "nicht_zutreffend"]
    )


class SignaturAnforderung(BaseModel):
    rolle_id: str
    label: str
    pflicht: bool = True
    hinweis: Optional[str] = None


class PruefprotokollVorlage(BaseModel):
    schluessel: VorlageSchluessel
    titel: str
    untertitel: str
    rechtsgrundlage: str
    kategorie: KategorieTyp
    version: str = SCHEMA_VERSION
    pruefintervall_hinweis: str
    sperrvermerk_hinweis: str
    pflichtfelder: List[FeldDefinition]
    pruefpunkte: List[PruefpunktDefinition]
    signatur_anforderungen: List[SignaturAnforderung]


class PunktAntwortInput(BaseModel):
    punkt_id: str = Field(..., min_length=1, max_length=80)
    status: PunktStatus
    notiz: Optional[str] = Field(None, max_length=1000)
    messwert: Optional[str] = Field(None, max_length=120)


class SignaturInput(BaseModel):
    rolle_id: str = Field(..., min_length=1, max_length=60)
    name: str = Field(..., min_length=1, max_length=150)
    rolle_titel: Optional[str] = Field(None, max_length=120)
    signatur_data_url: Optional[str] = Field(None, max_length=2_000_000)
    signiert_am_utc: Optional[str] = Field(None, max_length=64)


class PruefprotokollPruefRequest(BaseModel):
    vorlage_schluessel: VorlageSchluessel
    auftrag_id: Optional[UUID] = None
    auftrag_bezeichnung: Optional[str] = Field(None, max_length=200)
    metadaten: Dict[str, Any] = Field(default_factory=dict)
    antworten: List[PunktAntwortInput] = Field(..., min_length=1)
    signaturen: List[SignaturInput] = Field(default_factory=list)
    include_export: bool = True


class MangelEintrag(BaseModel):
    punkt_id: str
    nummer: int
    titel: str
    norm_referenz: str
    kritisch_sperrvermerk: bool
    notiz: str
    messwert: Optional[str] = None


class PdfAbschnitt(BaseModel):
    titel: str
    zeilen: List[Dict[str, str]]


class PdfExportStruktur(BaseModel):
    dokument_titel: str
    untertitel: str
    rechtsgrundlage: str
    mandant: str
    auftrag_bezeichnung: str
    freigabe_status: FreigabeStatus
    sperrvermerk_aktiv: bool
    sperrvermerk_banner: Optional[str] = None
    erstellt_am_utc: str
    pruefsumme_sha256: str
    abschnitte: List[PdfAbschnitt]
    pruefpunkt_tabelle: List[Dict[str, str]]
    maengel_tabelle: List[Dict[str, str]]
    signaturen: List[Dict[str, str]]


class ExportPaket(BaseModel):
    json_daten: Dict[str, Any]
    markdown: str
    pdf_struktur: PdfExportStruktur


class PruefprotokollPruefResponse(BaseModel):
    protokoll_id: str
    vorlage_schluessel: VorlageSchluessel
    vorlage_titel: str
    gueltig: bool
    freigabe_status: FreigabeStatus
    sperrvermerk_aktiv: bool
    sperrvermerk_text: Optional[str] = None
    sperrvermerk_gruende: List[str] = Field(default_factory=list)
    fehler: List[str] = Field(default_factory=list)
    warnungen: List[str] = Field(default_factory=list)
    fehlende_pflichtfelder: List[str] = Field(default_factory=list)
    fehlende_pruefpunkte: List[str] = Field(default_factory=list)
    offene_maengel: List[MangelEintrag] = Field(default_factory=list)
    erfuellte_punkte: int
    gesamt_punkte: int
    pruefsumme_sha256: str
    erstellt_am_utc: str
    exporte: Optional[ExportPaket] = None


def _build_vorlagen() -> Dict[VorlageSchluessel, PruefprotokollVorlage]:
    geruest = PruefprotokollVorlage(
        schluessel="geruest_trbs_2121",
        titel="Gerüstbau-Prüfung & Freigabe (TRBS 2121 Teil 1)",
        untertitel="Ersteller-Freigabe nach Fertigstellung & arbeitstägliche Nutzer-Sichtprüfung",
        rechtsgrundlage="BetrSichV § 14, TRBS 2121 Teil 1, DIN EN 12811",
        kategorie="arbeitssicherheit",
        pruefintervall_hinweis=(
            "Ersteller-Freigabe vor erstmaliger Verwendung sowie nach Änderungen/Sturm; "
            "tägliche Sichtprüfung vor jedem Arbeitsbeginn durch Nutzer."
        ),
        sperrvermerk_hinweis=(
            "GERÜST GESPERRT — Betreten verboten! Verbotsschild am Zugang anbringen "
            "und erst nach Mängelbeseitigung durch befähigte Person freigeben."
        ),
        pflichtfelder=[
            FeldDefinition(
                feld_id="pruef_modus",
                label="Prüfungsart",
                feld_typ="select",
                optionen=["ersteller_freigabe", "taegliche_sichtpruefung"],
                hilfetext="Ersteller-Freigabe (befähigte Person) vs. tägliche Nutzer-Sichtprüfung",
            ),
            FeldDefinition(
                feld_id="standort_abschnitt",
                label="Bauabschnitt / Gerüstlage",
                feld_typ="text",
                platzhalter="z. B. Nordfassade Achse A-D, Feld 1-8",
            ),
            FeldDefinition(
                feld_id="geruest_art_klasse",
                label="Gerüstart & Lastklasse",
                feld_typ="select",
                optionen=[
                    "Lastklasse 1 (0,75 kN/m²)",
                    "Lastklasse 2 (1,50 kN/m²)",
                    "Lastklasse 3 (2,00 kN/m²)",
                    "Lastklasse 4 (3,00 kN/m²)",
                    "Lastklasse 5 (4,50 kN/m²)",
                    "Lastklasse 6 (6,00 kN/m²)",
                    "Schutzgerüst / Fanggerüst",
                ],
            ),
            FeldDefinition(feld_id="pruefer_name", label="Name des Prüfers", feld_typ="text"),
            FeldDefinition(feld_id="pruef_datum", label="Prüfdatum", feld_typ="date"),
            FeldDefinition(
                feld_id="befaehigte_person_nachweis",
                label="Nachweis befähigte Person (Ersteller)",
                feld_typ="text",
                pflicht=False,
                bedingt_pflicht_wenn={"pruef_modus": "ersteller_freigabe"},
                hilfetext="Pflicht bei Ersteller-Freigabe nach BetrSichV § 14 Abs. 1",
            ),
            FeldDefinition(
                feld_id="geruest_ersteller_firma",
                label="Gerüstersteller (Fachbetrieb)",
                feld_typ="text",
                pflicht=False,
                bedingt_pflicht_wenn={"pruef_modus": "ersteller_freigabe"},
            ),
        ],
        pruefpunkte=[
            PruefpunktDefinition(
                punkt_id="trbs_01_untergrund",
                nummer=1,
                abschnitt="Standsicherheit",
                titel="Untergrund, Fußplatten & Gewindespindeln",
                beschreibung="Tragfähiger Untergrund, lastverteilende Unterlagen, max. Spindelauszug eingehalten.",
                norm_referenz="TRBS 2121-1 Nr. 4.2 / DIN EN 12811",
            ),
            PruefpunktDefinition(
                punkt_id="trbs_02_konstruktion",
                nummer=2,
                abschnitt="Standsicherheit",
                titel="Gerüstkonstruktion, Ständer & Kupplungen",
                beschreibung="Bauteile unbeschädigt, kraftschlüssige Verbindungen und Fallstecker/Bolzen gesichert.",
                norm_referenz="DIN EN 12811-1",
            ),
            PruefpunktDefinition(
                punkt_id="trbs_03_verankerung",
                nummer=3,
                abschnitt="Standsicherheit",
                titel="Verankerung am Bauwerk & Ankerraster",
                beschreibung="Verankerungen nach Regelausführung/Aufbauanleitung vollständig und fest.",
                norm_referenz="TRBS 2121-1 Nr. 4.2",
            ),
            PruefpunktDefinition(
                punkt_id="trbs_04_aussteifung",
                nummer=4,
                abschnitt="Standsicherheit",
                titel="Aussteifung, Diagonalen & Horizontalverbände",
                beschreibung="Planmäßige Vertikal- und Horizontaldiagonalen vorhanden und unversehrt.",
                norm_referenz="DIN EN 12811-1",
            ),
            PruefpunktDefinition(
                punkt_id="trbs_05_belaege",
                nummer=5,
                abschnitt="Arbeitsfläche",
                titel="Gerüstbeläge lückenlos & gegen Abheben gesichert",
                beschreibung="Vollständiger Belag ohne Stolperstellen, Abhebesicherungen eingerastet.",
                norm_referenz="TRBS 2121-1 Nr. 4.2",
            ),
            PruefpunktDefinition(
                punkt_id="trbs_06_seitenschutz",
                nummer=6,
                abschnitt="Absturzsicherung",
                titel="Dreiteiliger Seitenschutz (Geländer, Zwischenholm, Bordbrett)",
                beschreibung="Umlaufender Seitenschutz inkl. Stirnseiten bei Absturzhöhe > 2,0 m vollständig.",
                norm_referenz="ASR A2.1 / TRBS 2121-1",
            ),
            PruefpunktDefinition(
                punkt_id="trbs_07_zugaenge",
                nummer=7,
                abschnitt="Zugänge",
                titel="Zugänge, Treppentürme / Leitergänge & Durchstiegsluken",
                beschreibung="Sichere Innenaufstiege oder Treppen, Durchstiegsklappen geschlossen.",
                norm_referenz="TRBS 2121-1 / TRBS 2121-2",
            ),
            PruefpunktDefinition(
                punkt_id="trbs_08_wandabstand",
                nummer=8,
                abschnitt="Absturzsicherung",
                titel="Wandabstand (<= 0,30 m) bzw. Innenseitenschutz",
                beschreibung="Abstand zur Fassade <= 0,30 m oder vollständiger Innenseitenschutz montiert.",
                norm_referenz="TRBS 2121-1 / DGUV V 38",
            ),
            PruefpunktDefinition(
                punkt_id="trbs_09_tragfaehigkeit",
                nummer=9,
                abschnitt="Betrieb",
                titel="Tragfähigkeit, Lastklasse-Beschilderung & keine Überlastung",
                beschreibung="Lastklasse angegeben, keine unzulässige Materiallagerung auf Gerüstfeldern.",
                norm_referenz="BetrSichV § 14",
            ),
            PruefpunktDefinition(
                punkt_id="trbs_10_elektro_erdung",
                nummer=10,
                abschnitt="Umgebung",
                titel="Schutzabstand zu Freileitungen & Gerüsterdung",
                beschreibung="Sicherheitsabstand zu elektrischen Anlagen eingehalten, Blitzschutz/Erdung geprüft.",
                norm_referenz="DIN VDE 0105-100 / DGUV V 3",
            ),
            PruefpunktDefinition(
                punkt_id="trbs_11_witterung_verkehr",
                nummer=11,
                abschnitt="Umgebung",
                titel="Witterungseinflüsse & Verkehrssicherung (Fußgängerschutz)",
                beschreibung="Keine Eis-/Schneeglätte, Schutznetze/Warnmarkierungen im Verkehrsraum intakt.",
                norm_referenz="TRBS 2121-1 / RSA 21",
                kritisch_sperrvermerk=False,
            ),
            PruefpunktDefinition(
                punkt_id="trbs_12_freigabe_kennzeichnung",
                nummer=12,
                abschnitt="Freigabe",
                titel="Gerüstfreigabeschein am Zugang & keine unbefugte Änderung",
                beschreibung="Sichtbare Freigabeplakette (grün) angebracht, keine eigenmächtigen Umbauten.",
                norm_referenz="TRBS 2121-1 Nr. 4.1",
            ),
        ],
        signatur_anforderungen=[
            SignaturAnforderung(rolle_id="pruefer", label="Prüfer / Befähigte Person", pflicht=True),
            SignaturAnforderung(
                rolle_id="bauleitung_nutzer",
                label="Aufsichtführender / Nutzer-Koordinator",
                pflicht=False,
                hinweis="Optional bei Übergabe zwischen Gerüstersteller und Nutzerkolonne",
            ),
        ],
    )

    brandschutz = PruefprotokollVorlage(
        schluessel="brandschutz_baustelle",
        titel="Baustellen-Brandschutz & Heißarbeiten",
        untertitel="Vorbeugender Brandschutz, Fluchtwege & Schweiß-/Heißarbeitserlaubnis",
        rechtsgrundlage="ArbStättV, ASR A2.2, DGUV Information 205-001, VdS 2008",
        kategorie="brandschutz",
        pruefintervall_hinweis="Vor Aufnahme feuergefährlicher Arbeiten sowie wöchentliche Baustellenbegehung.",
        sperrvermerk_hinweis=(
            "BRANDSCHUTZ-SPERRE — Heißarbeiten und feuergefährliche Tätigkeiten sofort einstellen "
            "und Bereich räumen, bis Mängel abgestellt sind!"
        ),
        pflichtfelder=[
            FeldDefinition(feld_id="arbeitsbereich", label="Arbeitsbereich / Geschoss", feld_typ="text"),
            FeldDefinition(feld_id="pruefer_name", label="Verantwortlicher Prüfer", feld_typ="text"),
            FeldDefinition(feld_id="pruef_datum", label="Prüfdatum", feld_typ="date"),
            FeldDefinition(
                feld_id="heissarbeiten_durchgefuehrt",
                label="Feuergefährliche Arbeiten (Schweißen/Trennen/Flämmen)?",
                feld_typ="boolean",
            ),
            FeldDefinition(
                feld_id="heissarbeit_erlaubnisschein_nr",
                label="Heißarbeitserlaubnisschein-Nr.",
                feld_typ="text",
                pflicht=False,
                bedingt_pflicht_wenn={"heissarbeiten_durchgefuehrt": True},
            ),
            FeldDefinition(
                feld_id="brandwache_name",
                label="Name der eingeteilten Brandwache",
                feld_typ="text",
                pflicht=False,
                bedingt_pflicht_wenn={"heissarbeiten_durchgefuehrt": True},
            ),
            FeldDefinition(
                feld_id="brandwache_nachkontrolle_min",
                label="Nachkontrolle / Brandwache nach Abschluss (Minuten)",
                feld_typ="number",
                pflicht=False,
                bedingt_pflicht_wenn={"heissarbeiten_durchgefuehrt": True},
                hilfetext="Empfohlen mindestens 60–120 Minuten nach Arbeitsende",
            ),
        ],
        pruefpunkte=[
            PruefpunktDefinition(
                punkt_id="bs_01_fluchtwege",
                nummer=1,
                abschnitt="Rettungswege",
                titel="Flucht- und Rettungswege frei & gekennzeichnet",
                beschreibung="Treppenhäuser, Ausgänge und Zufahrten für Feuerwehr unverstellt.",
                norm_referenz="ArbStättV / ASR A2.3",
            ),
            PruefpunktDefinition(
                punkt_id="bs_02_loeschmittel",
                nummer=2,
                abschnitt="Löscheinrichtungen",
                titel="Feuerlöscher geprüft, sichtbar & griffbereit",
                beschreibung="Mindestens PG6/Schaumlöscher mit gültiger Prüfplakette (<= 2 Jahre) direkt vor Ort.",
                norm_referenz="ASR A2.2",
            ),
            PruefpunktDefinition(
                punkt_id="bs_03_gefahrstoffe",
                nummer=3,
                abschnitt="Lagerung",
                titel="Brennbare Baustoffe & Druckgasflaschen gesichert",
                beschreibung="Stehende Lagerung mit Ventilschutzkappe, Mindestabstand zu Zündquellen.",
                norm_referenz="TRGS 510 / DGUV R 100-500",
            ),
            PruefpunktDefinition(
                punkt_id="bs_04_erlaubnisschein",
                nummer=4,
                abschnitt="Heißarbeiten",
                titel="Schriftliche Schweiß-/Heißarbeitserlaubnis liegt vor",
                beschreibung="Freigabe durch Bauleitung/Brandschutzbeauftragten vor Arbeitsbeginn erteilt.",
                norm_referenz="VdS 2008 / DGUV Inf. 205-001",
            ),
            PruefpunktDefinition(
                punkt_id="bs_05_umgebung_10m",
                nummer=5,
                abschnitt="Heißarbeiten",
                titel="Umfeld (>= 10 m) geräumt & Durchbrüche abgedichtet",
                beschreibung="Brennbare Materialien entfernt oder nicht brennbar abgedeckt, Fugen verschlossen.",
                norm_referenz="VdS 2008",
            ),
            PruefpunktDefinition(
                punkt_id="bs_06_brandwache_aktiv",
                nummer=6,
                abschnitt="Brandwache",
                titel="Brandwache während der Heißarbeiten ständig vor Ort",
                beschreibung="Eingewiesene Person beobachtet Funkenflug mit einsatzbereitem Löschmittel.",
                norm_referenz="DGUV Inf. 205-001",
            ),
            PruefpunktDefinition(
                punkt_id="bs_07_nachkontrolle",
                nummer=7,
                abschnitt="Brandwache",
                titel="Nachkontrolle auf Glimmnester nach Abschluss gesichert",
                beschreibung="Kontrollgänge über 1–2 Stunden nach Arbeitsende festgelegt und dokumentiert.",
                norm_referenz="VdS 2008",
            ),
            PruefpunktDefinition(
                punkt_id="bs_08_alarmierung",
                nummer=8,
                abschnitt="Organisation",
                titel="Notruf 112, Brandmeldeweg & Sammelplatz ausgehängt",
                beschreibung="Alle eingesetzten Mitarbeiter sind über Alarmierung und Sammelplatz unterwiesen.",
                norm_referenz="DGUV Vorschrift 1",
                kritisch_sperrvermerk=False,
            ),
        ],
        signatur_anforderungen=[
            SignaturAnforderung(rolle_id="pruefer", label="Bauleitung / Prüfer", pflicht=True),
            SignaturAnforderung(rolle_id="brandwache", label="Ausführender / Brandwache", pflicht=False),
        ],
    )

    abnahme = PruefprotokollVorlage(
        schluessel="abnahme_bgb_vob",
        titel="Bau- & Werkabnahmeprotokoll (BGB / VOB)",
        untertitel="Förmliche Abnahme, Teilabnahme, Mängel-/Vorbehaltsfeststellung & E-Signatur",
        rechtsgrundlage="BGB §§ 640, 650g, VOB/B § 12",
        kategorie="abnahme",
        pruefintervall_hinweis="Bei Fertigstellung der vertraglichen Bauleistung oder in sich abgeschlossener Teilabschnitte.",
        sperrvermerk_hinweis=(
            "ABNAHME VERWEIGERT / GESPERRT — Wesentliche Mängel stehen der Abnahmewirkung "
            "(§ 640 BGB / § 12 Abs. 3 VOB/B) entgegen; Nachabnahme nach Beseitigung erforderlich."
        ),
        pflichtfelder=[
            FeldDefinition(feld_id="auftraggeber_name", label="Auftraggeber (AG)", feld_typ="text"),
            FeldDefinition(feld_id="auftragnehmer_name", label="Auftragnehmer (AN)", feld_typ="text"),
            FeldDefinition(feld_id="bauvorhaben_objekt", label="Bauvorhaben / Gewerk", feld_typ="text"),
            FeldDefinition(
                feld_id="abnahme_art",
                label="Abnahmeart",
                feld_typ="select",
                optionen=["foermlich", "teilabnahme", "nach_maengelbeseitigung"],
            ),
            FeldDefinition(
                feld_id="abnahme_ergebnis",
                label="Abnahmeergebnis",
                feld_typ="select",
                optionen=["ohne_maengel", "mit_vorbehalt", "verweigert"],
            ),
            FeldDefinition(feld_id="abnahme_datum", label="Abnahmedatum", feld_typ="date"),
            FeldDefinition(
                feld_id="maengelbeseitigung_frist",
                label="Frist zur Mängelbeseitigung",
                feld_typ="date",
                pflicht=False,
                bedingt_pflicht_wenn={"abnahme_ergebnis": "mit_vorbehalt"},
            ),
            FeldDefinition(
                feld_id="vorbehalt_vertragsstrafe",
                label="Vorbehalt Vertragsstrafe (§ 11 VOB/B) erklärt?",
                feld_typ="boolean",
                pflicht=False,
            ),
        ],
        pruefpunkte=[
            PruefpunktDefinition(
                punkt_id="abn_01_leistungsumfang",
                nummer=1,
                abschnitt="Leistung",
                titel="Vertraglicher Leistungsumfang gemäß LV/Angebot vollständig",
                beschreibung="Alle vereinbarten Haupt- und Nebenleistungen sind fertiggestellt.",
                norm_referenz="BGB § 640 / VOB/B § 12",
            ),
            PruefpunktDefinition(
                punkt_id="abn_02_ausfuehrungsqualitaet",
                nummer=2,
                abschnitt="Qualität",
                titel="Anerkannte Regeln der Technik & Sichtprüfung",
                beschreibung="Fachgerechte Ausführung ohne wesentliche optische oder konstruktive Mängel.",
                norm_referenz="VOB/B § 13",
            ),
            PruefpunktDefinition(
                punkt_id="abn_03_funktion",
                nummer=3,
                abschnitt="Funktion",
                titel="Funktions-, Dichtheits- und Inbetriebnahmeprüfung",
                beschreibung="Technische Anlagen/Bauteile unter Betriebsbedingungen erfolgreich getestet.",
                norm_referenz="VOB/B § 12 Abs. 4",
            ),
            PruefpunktDefinition(
                punkt_id="abn_04_unterlagen",
                nummer=4,
                abschnitt="Dokumentation",
                titel="Revisionsunterlagen, Messprotokolle & Einweisung übergeben",
                beschreibung="Bedienungsanleitungen, Fachunternehmererklärungen und Wartungshinweise liegen vor.",
                norm_referenz="VOB/B § 13 / EnEV/GEG",
                kritisch_sperrvermerk=False,
            ),
            PruefpunktDefinition(
                punkt_id="abn_05_aufmass",
                nummer=5,
                abschnitt="Abrechnung",
                titel="Aufmaß, Stunden- & Nachtragsabgleich dokumentiert",
                beschreibung="Gemeinsames Aufmaß bzw. freigegebene Regieberichte liegen vor.",
                norm_referenz="VOB/B § 14",
                kritisch_sperrvermerk=False,
            ),
            PruefpunktDefinition(
                punkt_id="abn_06_maengelerfassung",
                nummer=6,
                abschnitt="Mängel & Vorbehalt",
                titel="Festgestellte Restmängel inkl. Beseitigungsfrist aufgenommen",
                beschreibung="Bekannte Mängel mit Nachbesserungsfrist vorbehalten (§ 640 Abs. 3 BGB).",
                norm_referenz="BGB § 640 Abs. 3",
                kritisch_sperrvermerk=False,
            ),
            PruefpunktDefinition(
                punkt_id="abn_07_vorbehalte",
                nummer=7,
                abschnitt="Rechtsfolgen",
                titel="Vorbehalte (Vertragsstrafe / Gewährleistungsbeginn) geklärt",
                beschreibung="Beginn der Verjährungsfrist für Mängelansprüche schriftlich festgehalten.",
                norm_referenz="VOB/B § 11 / § 13",
                kritisch_sperrvermerk=False,
            ),
            PruefpunktDefinition(
                punkt_id="abn_08_uebergabe",
                nummer=8,
                abschnitt="Übergabe",
                titel="Objekt-/Schlüsselübergabe & Gefahrübergang bestätigt",
                beschreibung="Übergabe an Auftraggeber erfolgt; Schutz- und Obhutspflicht geht über.",
                norm_referenz="BGB § 644 / VOB/B § 12 Abs. 6",
                kritisch_sperrvermerk=False,
            ),
        ],
        signatur_anforderungen=[
            SignaturAnforderung(rolle_id="auftragnehmer", label="Auftragnehmer (AN)", pflicht=True),
            SignaturAnforderung(rolle_id="auftraggeber", label="Auftraggeber (AG)", pflicht=True),
        ],
    )

    dguv_v3 = PruefprotokollVorlage(
        schluessel="dguv_v3_pruefung",
        titel="DGUV V3 Prüfung elektrischer Betriebsmittel",
        untertitel="Erst- & Wiederholungsprüfung ortsveränderlicher Betriebsmittel / Baustrom",
        rechtsgrundlage="DGUV Vorschrift 3, DIN VDE 0701-0702, BetrSichV § 14",
        kategorie="elektro",
        pruefintervall_hinweis="Auf Baustellen Richtwert alle 3–6 Monate (abhängig von Fehlerquote und Einsatz).",
        sperrvermerk_hinweis=(
            "BETRIEBSMITTEL GESPERRT — Sofort außer Betrieb nehmen, Netzstecker sichern/kennzeichnen!"
        ),
        pflichtfelder=[
            FeldDefinition(feld_id="betriebsmittel_bezeichnung", label="Betriebsmittel / Typ", feld_typ="text"),
            FeldDefinition(feld_id="inventar_nummer", label="Inventar-/Seriennummer", feld_typ="text"),
            FeldDefinition(
                feld_id="schutzklasse",
                label="Schutzklasse",
                feld_typ="select",
                optionen=["SK_I", "SK_II", "SK_III"],
            ),
            FeldDefinition(feld_id="messgeraet_typ", label="Messgerät & Kalibrier-Nr.", feld_typ="text"),
            FeldDefinition(feld_id="pruefer_elektrofachkraft", label="Verantwortliche Elektrofachkraft", feld_typ="text"),
            FeldDefinition(feld_id="pruef_datum", label="Prüfdatum", feld_typ="date"),
            FeldDefinition(feld_id="naechste_pruefung_datum", label="Nächste Prüfung fällig am", feld_typ="date"),
        ],
        pruefpunkte=[
            PruefpunktDefinition(
                punkt_id="v3_01_sichtpruefung",
                nummer=1,
                abschnitt="Sichtprüfung",
                titel="Gehäuse, Zuleitung, Knickschutz & Stecker unbeschädigt",
                beschreibung="Keine Risse, gequetschten Leitungen, losen Zugentlastungen oder Verschmorungen.",
                norm_referenz="DIN VDE 0701-0702 Abs. 5.1",
            ),
            PruefpunktDefinition(
                punkt_id="v3_02_schutzleiter",
                nummer=2,
                abschnitt="Messung",
                titel="Schutzleiterwiderstand R_PE <= 0,3 Ohm (SK I)",
                beschreibung="Durchgängigkeit inkl. Leitungsbewegung geprüft (bei SK II/III nicht zutreffend).",
                norm_referenz="DIN VDE 0701-0702 Abs. 5.2",
            ),
            PruefpunktDefinition(
                punkt_id="v3_03_isolation",
                nummer=3,
                abschnitt="Messung",
                titel="Isolationswiderstand R_ISO im Normbereich",
                beschreibung=">= 1,0 MOhm (SK I) bzw. >= 2,0 MOhm (SK II) bei Nennprüfspannung.",
                norm_referenz="DIN VDE 0701-0702 Abs. 5.3",
            ),
            PruefpunktDefinition(
                punkt_id="v3_04_ableitstrom",
                nummer=4,
                abschnitt="Messung",
                titel="Schutzleiter-/Berührungsstrom innerhalb Grenzwert",
                beschreibung="Differenzstrom-/Ersatzableitstrommessung unauffällig (< 3,5 mA bzw. < 0,5 mA).",
                norm_referenz="DIN VDE 0701-0702 Abs. 5.4",
            ),
            PruefpunktDefinition(
                punkt_id="v3_05_funktion_rcd",
                nummer=5,
                abschnitt="Funktion",
                titel="Funktionsprüfung & RCD/FI-Auslösung (falls vorhanden)",
                beschreibung="Schalter, Not-Aus und Fehlerstromschutzschalter (<= 30 mA) lösen normgerecht aus.",
                norm_referenz="DIN VDE 0100-600 / DGUV V 3",
            ),
            PruefpunktDefinition(
                punkt_id="v3_06_plakette",
                nummer=6,
                abschnitt="Kennzeichnung",
                titel="Prüfplakette angebracht & nächste Prüffrist vermerkt",
                beschreibung="Lesbare Plakette mit nächstem Prüftermin dauerhaft am Gerät befestigt.",
                norm_referenz="DGUV V 3 § 5",
                kritisch_sperrvermerk=False,
            ),
            PruefpunktDefinition(
                punkt_id="v3_07_einsatz_baustelle",
                nummer=7,
                abschnitt="Baustelleneignung",
                titel="Baustelleneignung (IP44/IP54, H07RN-F Gummischlauchleitung)",
                beschreibung="Geeignete Schutzart und schwere Gummischlauchleitung für Baustelleneinsatz.",
                norm_referenz="DGUV Information 203-006",
            ),
        ],
        signatur_anforderungen=[
            SignaturAnforderung(rolle_id="elektrofachkraft", label="Prüfende Elektrofachkraft", pflicht=True),
        ],
    )

    return {
        geruest.schluessel: geruest,
        brandschutz.schluessel: brandschutz,
        abnahme.schluessel: abnahme,
        dguv_v3.schluessel: dguv_v3,
    }


VORLAGEN_REGISTRY: Dict[VorlageSchluessel, PruefprotokollVorlage] = _build_vorlagen()


def _ist_ausgefuellt(wert: Any, feld_typ: FeldTyp) -> bool:
    if wert is None:
        return False
    if feld_typ == "boolean":
        return isinstance(wert, bool)
    if feld_typ == "number":
        return isinstance(wert, (int, float)) and not isinstance(wert, bool)
    return bool(str(wert).strip())


def _bedingung_erfuellt(bedingt: Dict[str, Any], metadaten: Dict[str, Any]) -> bool:
    if not bedingt:
        return False
    return all(metadaten.get(k) == v for k, v in bedingt.items())


def _format_markdown(
    *,
    protokoll_id: str,
    vorlage: PruefprotokollVorlage,
    auftrag_bezeichnung: str,
    metadaten: Dict[str, Any],
    freigabe_status: FreigabeStatus,
    sperrvermerk_aktiv: bool,
    sperrvermerk_text: Optional[str],
    sperrvermerk_gruende: List[str],
    zeilen: List[Dict[str, str]],
    maengel: List[MangelEintrag],
    signaturen: List[SignaturInput],
    pruefsumme: str,
    erstellt_am_utc: str,
) -> str:
    lines = [
        f"# {vorlage.titel}",
        f"**Rechtsgrundlage:** {vorlage.rechtsgrundlage}  ",
        f"**Protokoll-ID:** `{protokoll_id}` · **Auftrag:** {auftrag_bezeichnung}  ",
        f"**Status:** `{freigabe_status.upper()}` · **Erstellt (UTC):** {erstellt_am_utc}",
        "",
    ]
    if sperrvermerk_aktiv and sperrvermerk_text:
        lines.extend([f"> **SPERRVERMERK AKTIV:** {sperrvermerk_text}", ""])
        for grund in sperrvermerk_gruende:
            lines.append(f"- Kritischer Sperrgrund: {grund}")
        lines.append("")

    lines.append("## Metadaten & Pflichtangaben")
    lines.append("| Feld | Wert |")
    lines.append("|---|---|")
    for feld in vorlage.pflichtfelder:
        wert = metadaten.get(feld.feld_id)
        anzeige = "-" if wert is None or str(wert).strip() == "" else str(wert)
        lines.append(f"| {feld.label} | {anzeige} |")

    lines.extend(["", "## Prüfpunkte", "| Nr. | Prüfpunkt | Norm | Status | Notiz / Messwert |", "|---|---|---|---|---|"])
    for row in zeilen:
        lines.append(
            f"| {row['nr']} | {row['titel']} | {row['norm']} | {row['status_label']} | {row['notiz']} |"
        )

    if maengel:
        lines.extend(["", "## Festgestellte Mängel"])
        for m in maengel:
            flag = "SPERRVERMERK" if m.kritisch_sperrvermerk else "Hinweis/Vorbehalt"
            lines.append(f"- **#{m.nummer} {m.titel}** [{flag}]: {m.notiz}")

    lines.extend(["", "## Signaturen & Nachweis"])
    if signaturen:
        for sig in signaturen:
            zeit = sig.signiert_am_utc or erstellt_am_utc
            lines.append(f"- **{sig.rolle_id}**: {sig.name} ({zeit})")
    else:
        lines.append("- Noch keine Signatur erfasst")
    lines.append(f"\n**SHA-256 Prüfsumme:** `{pruefsumme}`")
    return "\n".join(lines)


class PruefprotokollVorlagenService:
    """Service für typisierte Vorlagen, Validierung, Sperrvermerk & Export-Struktur."""

    def liste_vorlagen(self, kategorie: Optional[KategorieTyp] = None) -> List[PruefprotokollVorlage]:
        alle = list(VORLAGEN_REGISTRY.values())
        if kategorie is None:
            return alle
        return [v for v in alle if v.kategorie == kategorie]

    def hole_vorlage(self, schluessel: str) -> Optional[PruefprotokollVorlage]:
        return VORLAGEN_REGISTRY.get(schluessel)  # type: ignore[arg-type]

    def pruefe_und_exportiere(
        self,
        req: PruefprotokollPruefRequest,
        *,
        mandant_name: str = "TimeStamps Handwerk",
        tenant_id: Optional[UUID] = None,
        actor_user_id: Optional[UUID] = None,
    ) -> PruefprotokollPruefResponse:
        vorlage = self.hole_vorlage(req.vorlage_schluessel)
        if vorlage is None:
            raise ValueError(f"Unbekannte Prüfprotokoll-Vorlage: {req.vorlage_schluessel}")

        erstellt_am = datetime.now(timezone.utc).isoformat()
        protokoll_id = str(uuid4())
        fehler: List[str] = []
        warnungen: List[str] = []
        fehlende_pflichtfelder: List[str] = []
        fehlende_pruefpunkte: List[str] = []
        sperrvermerk_gruende: List[str] = []
        offene_maengel: List[MangelEintrag] = []

        # 1. Pflicht- und bedingte Pflichtfelder validieren
        for feld in vorlage.pflichtfelder:
            ist_pflicht = feld.pflicht or _bedingung_erfuellt(feld.bedingt_pflicht_wenn, req.metadaten)
            if not ist_pflicht:
                continue
            wert = req.metadaten.get(feld.feld_id)
            if not _ist_ausgefuellt(wert, feld.feld_typ):
                fehlende_pflichtfelder.append(feld.feld_id)
                fehler.append(f"Pflichtfeld fehlt: {feld.label}")
            elif feld.feld_typ == "select" and feld.optionen and str(wert) not in feld.optionen:
                fehler.append(f"Ungültiger Wert für {feld.label}: {wert}")

        if req.vorlage_schluessel == "brandschutz_baustelle" and req.metadaten.get("heissarbeiten_durchgefuehrt") is True:
            nachkontrolle = req.metadaten.get("brandwache_nachkontrolle_min")
            if isinstance(nachkontrolle, (int, float)) and nachkontrolle < 60:
                warnungen.append(
                    "Brandwache-Nachkontrolle unter 60 Minuten: VdS 2008 / DGUV Inf. 205-001 empfiehlt mindestens 60–120 Min."
                )

        # 2. Prüfpunkte & Sperrvermerk prüfen
        antwort_map = {a.punkt_id: a for a in req.antworten}
        unbekannte_ids = [aid for aid in antwort_map if aid not in {p.punkt_id for p in vorlage.pruefpunkte}]
        for uid in unbekannte_ids:
            fehler.append(f"Unbekannter Prüfpunkt: {uid}")

        status_labels = {"ok": "OK", "mangel": "MANGEL", "nicht_zutreffend": "N/A"}
        tabellen_zeilen: List[Dict[str, str]] = []
        erfuellte_punkte = 0

        for punkt in vorlage.pruefpunkte:
            ant = antwort_map.get(punkt.punkt_id)
            if ant is None:
                fehlende_pruefpunkte.append(punkt.punkt_id)
                fehler.append(f"Prüfpunkt #{punkt.nummer} ({punkt.titel}) nicht bewertet")
                tabellen_zeilen.append(
                    {
                        "nr": str(punkt.nummer),
                        "punkt_id": punkt.punkt_id,
                        "abschnitt": punkt.abschnitt,
                        "titel": punkt.titel,
                        "norm": punkt.norm_referenz,
                        "status": "offen",
                        "status_label": "OFFEN",
                        "notiz": "-",
                    }
                )
                continue

            if ant.status not in punkt.erlaubte_status:
                fehler.append(f"Status '{ant.status}' ist für Punkt #{punkt.nummer} unzulässig")
                continue

            erfuellte_punkte += 1
            notiz_clean = (ant.notiz or "").strip()
            if ant.messwert:
                notiz_clean = f"{notiz_clean} [Messwert: {ant.messwert}]".strip()

            if ant.status == "mangel":
                if punkt.pflicht_notiz_bei_mangel and len((ant.notiz or "").strip()) < 5:
                    fehler.append(
                        f"Mangelbeschreibung für Punkt #{punkt.nummer} ({punkt.titel}) muss mind. 5 Zeichen enthalten"
                    )
                mangel = MangelEintrag(
                    punkt_id=punkt.punkt_id,
                    nummer=punkt.nummer,
                    titel=punkt.titel,
                    norm_referenz=punkt.norm_referenz,
                    kritisch_sperrvermerk=punkt.kritisch_sperrvermerk,
                    notiz=(ant.notiz or "").strip() or "Mangel ohne Detailtext",
                    messwert=ant.messwert,
                )
                offene_maengel.append(mangel)
                if punkt.kritisch_sperrvermerk:
                    sperrvermerk_gruende.append(f"#{punkt.nummer} {punkt.titel} ({punkt.norm_referenz})")

            tabellen_zeilen.append(
                {
                    "nr": str(punkt.nummer),
                    "punkt_id": punkt.punkt_id,
                    "abschnitt": punkt.abschnitt,
                    "titel": punkt.titel,
                    "norm": punkt.norm_referenz,
                    "status": ant.status,
                    "status_label": status_labels[ant.status],
                    "notiz": notiz_clean or "-",
                }
            )

        if req.vorlage_schluessel == "abnahme_bgb_vob" and req.metadaten.get("abnahme_ergebnis") == "verweigert":
            sperrvermerk_gruende.append("Abnahmeergebnis ausdrücklich auf 'verweigert' gesetzt (§ 640 BGB / § 12 VOB/B)")

        # 3. Signaturen prüfen
        vorhandene_sig = {s.rolle_id: s for s in req.signaturen if s.name.strip()}
        fehlende_pflicht_signaturen: List[str] = []
        for req_sig in vorlage.signatur_anforderungen:
            if req_sig.pflicht and req_sig.rolle_id not in vorhandene_sig:
                fehlende_pflicht_signaturen.append(req_sig.label)
                warnungen.append(f"Pflicht-Signatur fehlt noch: {req_sig.label}")

        sperrvermerk_aktiv = len(sperrvermerk_gruende) > 0
        sperrvermerk_text = vorlage.sperrvermerk_hinweis if sperrvermerk_aktiv else None

        if sperrvermerk_aktiv:
            freigabe_status: FreigabeStatus = "gesperrt"
        elif fehler:
            freigabe_status = "unvollstaendig"
        elif offene_maengel or (
            req.vorlage_schluessel == "abnahme_bgb_vob" and req.metadaten.get("abnahme_ergebnis") == "mit_vorbehalt"
        ):
            freigabe_status = "freigabe_unter_vorbehalt"
        elif fehlende_pflicht_signaturen:
            freigabe_status = "unvollstaendig"
        else:
            freigabe_status = "freigegeben"

        auftrag_label = (
            req.auftrag_bezeichnung
            or (str(req.auftrag_id) if req.auftrag_id else None)
            or str(req.metadaten.get("bauvorhaben_objekt") or req.metadaten.get("standort_abschnitt") or "Allgemeiner Baustelleneinsatz")
        )

        kanonisch = {
            "schema_version": SCHEMA_VERSION,
            "vorlage_schluessel": vorlage.schluessel,
            "tenant_id": str(tenant_id) if tenant_id else None,
            "actor_user_id": str(actor_user_id) if actor_user_id else None,
            "auftrag_id": str(req.auftrag_id) if req.auftrag_id else None,
            "auftrag_bezeichnung": auftrag_label,
            "metadaten": req.metadaten,
            "antworten": [a.model_dump() for a in req.antworten],
            "freigabe_status": freigabe_status,
            "sperrvermerk_aktiv": sperrvermerk_aktiv,
        }
        pruefsumme = hashlib.sha256(
            json.dumps(kanonisch, sort_keys=True, ensure_ascii=False).encode("utf-8")
        ).hexdigest()

        exporte: Optional[ExportPaket] = None
        if req.include_export:
            meta_zeilen = [
                {
                    "label": f.label,
                    "wert": "-" if req.metadaten.get(f.feld_id) in (None, "") else str(req.metadaten.get(f.feld_id)),
                }
                for f in vorlage.pflichtfelder
            ]
            maengel_tabelle = [
                {
                    "nr": str(m.nummer),
                    "titel": m.titel,
                    "norm": m.norm_referenz,
                    "einstufung": "SPERRVERMERK" if m.kritisch_sperrvermerk else "Vorbehalt/Hinweis",
                    "notiz": m.notiz,
                }
                for m in offene_maengel
            ]
            sig_liste = [
                {
                    "rolle_id": s.rolle_id,
                    "name": s.name,
                    "rolle_titel": s.rolle_titel or s.rolle_id,
                    "signiert_am_utc": s.signiert_am_utc or erstellt_am,
                    "hat_bild": "ja" if s.signatur_data_url else "nein",
                }
                for s in req.signaturen
            ]
            pdf_struktur = PdfExportStruktur(
                dokument_titel=vorlage.titel,
                untertitel=vorlage.untertitel,
                rechtsgrundlage=vorlage.rechtsgrundlage,
                mandant=mandant_name,
                auftrag_bezeichnung=auftrag_label,
                freigabe_status=freigabe_status,
                sperrvermerk_aktiv=sperrvermerk_aktiv,
                sperrvermerk_banner=sperrvermerk_text,
                erstellt_am_utc=erstellt_am,
                pruefsumme_sha256=pruefsumme,
                abschnitte=[PdfAbschnitt(titel="Kopf- & Pflichtdaten", zeilen=meta_zeilen)],
                pruefpunkt_tabelle=tabellen_zeilen,
                maengel_tabelle=maengel_tabelle,
                signaturen=sig_liste,
            )
            markdown = _format_markdown(
                protokoll_id=protokoll_id,
                vorlage=vorlage,
                auftrag_bezeichnung=auftrag_label,
                metadaten=req.metadaten,
                freigabe_status=freigabe_status,
                sperrvermerk_aktiv=sperrvermerk_aktiv,
                sperrvermerk_text=sperrvermerk_text,
                sperrvermerk_gruende=sperrvermerk_gruende,
                zeilen=tabellen_zeilen,
                maengel=offene_maengel,
                signaturen=req.signaturen,
                pruefsumme=pruefsumme,
                erstellt_am_utc=erstellt_am,
            )
            exporte = ExportPaket(
                json_daten={
                    "protokoll_id": protokoll_id,
                    **kanonisch,
                    "sperrvermerk_gruende": sperrvermerk_gruende,
                    "offene_maengel": [m.model_dump() for m in offene_maengel],
                    "signaturen": sig_liste,
                    "pruefsumme_sha256": pruefsumme,
                    "erstellt_am_utc": erstellt_am,
                },
                markdown=markdown,
                pdf_struktur=pdf_struktur,
            )

        return PruefprotokollPruefResponse(
            protokoll_id=protokoll_id,
            vorlage_schluessel=vorlage.schluessel,
            vorlage_titel=vorlage.titel,
            gueltig=len(fehler) == 0,
            freigabe_status=freigabe_status,
            sperrvermerk_aktiv=sperrvermerk_aktiv,
            sperrvermerk_text=sperrvermerk_text,
            sperrvermerk_gruende=sperrvermerk_gruende,
            fehler=fehler,
            warnungen=warnungen,
            fehlende_pflichtfelder=fehlende_pflichtfelder,
            fehlende_pruefpunkte=fehlende_pruefpunkte,
            offene_maengel=offene_maengel,
            erfuellte_punkte=erfuellte_punkte,
            gesamt_punkte=len(vorlage.pruefpunkte),
            pruefsumme_sha256=pruefsumme,
            erstellt_am_utc=erstellt_am,
            exporte=exporte,
        )
