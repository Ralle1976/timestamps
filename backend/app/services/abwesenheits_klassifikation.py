"""Einheitliche Klassifikation von Abwesenheitsarten inkl. Lohn-Wertung.

Gemeinsame Einzelquelle fuer:
- Mitarbeiter-Zeitachsen-Matrix (GET /urlaubskonten/matrix)
- Wochen-/Monatszeitkarte (GET /analytics/zeitkarte)
- Ressourcenplaner (Planungstafel)

Fuenf verbindliche Hauptgruppen:
  1. U  — Urlaub (bezahlt, mindert Urlaubskonto)
  2. K  — Krank mit Lohnfortzahlung <= 6 W. (bezahlt nach EFZG)
  3. K0 — Krank ohne Lohnfortzahlung > 6 W. / Krankengeld (unbezahlt AG)
  4. ÜA — Überstundenabbau / Freizeitausgleich (mindert Zeitkonto)
  5. SF — Sonstige Fehlzeit (Sonderurlaub / unbezahlt / etc., Lohn-Wertung transparent)
"""
from dataclasses import dataclass
from typing import Literal

FehlzeitGruppe = Literal[
    "urlaub",
    "krank_lfz",
    "krank_ohne_lfz",
    "ueberstundenabbau",
    "sonstige_fehlzeit",
]


@dataclass(frozen=True)
class FehlzeitInfo:
    typ: str
    kuerzel: str
    gruppe: FehlzeitGruppe
    label: str
    lohn_wertung: str
    bezahlt: bool
    mindert_urlaubskonto: bool = False
    mindert_zeitkonto: bool = False


_MAP: dict[str, FehlzeitInfo] = {
    "urlaub": FehlzeitInfo(
        typ="urlaub",
        kuerzel="U",
        gruppe="urlaub",
        label="Urlaub",
        lohn_wertung="Bezahlt · mindert Urlaubskonto",
        bezahlt=True,
        mindert_urlaubskonto=True,
    ),
    "krank": FehlzeitInfo(
        typ="krank",
        kuerzel="K",
        gruppe="krank_lfz",
        label="Krank mit LFZ (≤ 6 W.)",
        lohn_wertung="Lohnfortzahlung AG (§3 EFZG)",
        bezahlt=True,
    ),
    "krank_ohne_lfz": FehlzeitInfo(
        typ="krank_ohne_lfz",
        kuerzel="K0",
        gruppe="krank_ohne_lfz",
        label="Krank ohne LFZ (> 6 W.)",
        lohn_wertung="Unbezahlt AG · Krankengeld",
        bezahlt=False,
    ),
    "fza": FehlzeitInfo(
        typ="fza",
        kuerzel="ÜA",
        gruppe="ueberstundenabbau",
        label="Überstundenabbau",
        lohn_wertung="Freizeitausgleich · mindert Zeitkonto",
        bezahlt=True,
        mindert_zeitkonto=True,
    ),
    "gleitzeit": FehlzeitInfo(
        typ="gleitzeit",
        kuerzel="ÜA",
        gruppe="ueberstundenabbau",
        label="Überstundenabbau (Gleitzeit)",
        lohn_wertung="Freizeitausgleich · mindert Zeitkonto",
        bezahlt=True,
        mindert_zeitkonto=True,
    ),
    "sonderurlaub": FehlzeitInfo(
        typ="sonderurlaub",
        kuerzel="SF",
        gruppe="sonstige_fehlzeit",
        label="Sonderurlaub",
        lohn_wertung="Sonstige Fehlzeit · bezahlt (§616 BGB)",
        bezahlt=True,
    ),
    "unbezahlt": FehlzeitInfo(
        typ="unbezahlt",
        kuerzel="SF",
        gruppe="sonstige_fehlzeit",
        label="Unbezahlte Freistellung",
        lohn_wertung="Sonstige Fehlzeit · unbezahlt",
        bezahlt=False,
    ),
    "kind_krank": FehlzeitInfo(
        typ="kind_krank",
        kuerzel="SF",
        gruppe="sonstige_fehlzeit",
        label="Kind-Krank",
        lohn_wertung="Sonstige Fehlzeit · bezahlt/KK",
        bezahlt=True,
    ),
    "berufsschule": FehlzeitInfo(
        typ="berufsschule",
        kuerzel="SF",
        gruppe="sonstige_fehlzeit",
        label="Berufsschule",
        lohn_wertung="Sonstige Fehlzeit · bezahlt (BBiG)",
        bezahlt=True,
    ),
    "fortbildung": FehlzeitInfo(
        typ="fortbildung",
        kuerzel="SF",
        gruppe="sonstige_fehlzeit",
        label="Fortbildung",
        lohn_wertung="Sonstige Fehlzeit · bezahlt",
        bezahlt=True,
    ),
    "mutterschutz": FehlzeitInfo(
        typ="mutterschutz",
        kuerzel="SF",
        gruppe="sonstige_fehlzeit",
        label="Mutterschutz",
        lohn_wertung="Sonstige Fehlzeit · MuSchG",
        bezahlt=True,
    ),
    "elternzeit": FehlzeitInfo(
        typ="elternzeit",
        kuerzel="SF",
        gruppe="sonstige_fehlzeit",
        label="Elternzeit",
        lohn_wertung="Sonstige Fehlzeit · unbezahlt AG",
        bezahlt=False,
    ),
    "kurzarbeit": FehlzeitInfo(
        typ="kurzarbeit",
        kuerzel="SF",
        gruppe="sonstige_fehlzeit",
        label="Kurzarbeit",
        lohn_wertung="Sonstige Fehlzeit · KUG",
        bezahlt=False,
    ),
    "saison_kug": FehlzeitInfo(
        typ="saison_kug",
        kuerzel="SF",
        gruppe="sonstige_fehlzeit",
        label="Saison-KUG",
        lohn_wertung="Sonstige Fehlzeit · Saison-KUG",
        bezahlt=False,
    ),
}

MASKIERT_INFO = FehlzeitInfo(
    typ="abwesend",
    kuerzel="ABW",
    gruppe="sonstige_fehlzeit",
    label="Abwesend",
    lohn_wertung="Abwesend (DSGVO-geschützt)",
    bezahlt=True,
)


def klassifiziere_fehlzeit(typ: str) -> FehlzeitInfo:
    """Ordnet einen antrag.typ der kanonischen Fehlzeitgruppe inkl. Lohn-Wertung zu."""
    return _MAP.get(
        typ,
        FehlzeitInfo(
            typ=typ,
            kuerzel="SF",
            gruppe="sonstige_fehlzeit",
            label=typ.replace("_", " ").title(),
            lohn_wertung="Sonstige Fehlzeit",
            bezahlt=False,
        ),
    )
