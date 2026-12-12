"""
TimeStamps Backend - ArbZG-Erweiterte Compliance (§3 Abs. 2, §6, §9/§11)

Recalc-gebundene Compliance-Pruefungen auf Basis des arbeitstag-Aggregats.
Anders als der clock_in-Pre-Check (arbzg_service.py) haben diese Checks
Mehr-Tages-/Mehr-Wochen-Fenster zur Verfuegung: Ausgleichsdurchschnitte
brauchen 6 Monate bzw. 24 Wochen Vergangenheit, Ersatzruhetage bis zu
8 Wochen Zukunft. Sie laufen deshalb als Bericht NACH dem Ist-Abgleich
(gleiche Transaktion, Audit-Eintrag wie die bestehenden Compliance-
Warnungen) und werden vom /arbeitszeitkonto/recalc-Router aufgerufen.

Alle Findings sind WARNUNGEN bzw. HINWEISE, nie BLOCKs: Ausnahmen sind
dokumentationspflichtig (§3 Abs. 2 Ausgleich, §6 Abs. 2, §10
Sonn-/Feiertagsausnahmen). Ein harter Block bleibt allein §5 (Ruhezeit)
im clock_in-Pre-Check.

Fachliche Annahmen (MVP, bewusst dokumentiert):
- Werktag-Maßstab: Ø-Arbeitszeit = Summe netto_gerundet_sek / Anzahl
  Werktage (Mo-Sa ohne tenant-Feiertage) im Fenster. Nicht Teiler durch
  die Zahl der tatsaechlich gearbeiteten Tage — sonst wuerde Teilzeit
  den Durchschnitt kuenstlich erhoehen.
- §3 Abs. 2: 6 Kalendermonate ODER 24 Wochen sind ALTERNATIVE
  Ausgleichsrahmen (Arbeitgeberwahl). Warnung erst wenn BEIDE Rahmen
  ueberschritten sind; ein verletzter Rahmen -> Hinweis.
- §6: Keine Nachtarbeitnehmer-Klassifizierung (Regelmaeßigkeit fehlt).
  Geprueft wird jeder Tag, dessen Schichten mind. 2h Anteil an der
  Nachtzeit (23:00-06:00 Ortszeit, §2 Abs. 3) haben. 2h = Schwelle des
  §6 Abs. 1 fuer Nachtarbeit.
- §6 "8h in 24h": netto_gerundet_sek des Start-Tags (Nachtschichten
  gehoeren laut Ist-Abgleich dem Start-Tag, umfassen also die gesamte
  Nachtschicht inkl. Mitternachtsanteil).
- §9: Pauschal-Warnung bei Sonn-/Feiertagsarbeit; ob eine §10-
  Branchenausnahme (z. B. Bewachung, Gastronomie, Bau teils) greift,
  muss der Betrieb dokumentieren.
- §11 Abs. 3: Ersatzruhetag = Kalendertag im arbeitstag-Aggreg ohne
  Arbeitsnachweis (netto 0, keine 'arbeit'-Saldierung). Frist: 14 Tage
  nach Sonntagsarbeit, 56 Tage (8 Wochen) nach Feiertagsarbeit.
- Fehlt das arbeitstag-Aggregate (noch kein Recalc), gibt es einen
  Hinweis statt eines Fehlers — der Bericht ist nur so gut wie die
  Recalc-Abdeckung.
"""
import calendar
from datetime import date, timedelta
from typing import Any, Dict, List, Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.arbeitstag import Arbeitstag
from app.repositories.arbeitstag_repo import ArbeitstagRepo
from app.repositories.audit_repo import AuditRepo
from app.services.soll_arbeitszeit_service import SollArbeitszeitService
# Schicht-/Nachtfenster-Mathematik lebt in zeit_auswertung (auch Analytics
# und DATEV nutzen sie). Die Unterstrich-Aliase bleiben fuer Bestandsimporte.
from app.services.zeit_auswertung import (
    nacht_anteil_sek as _nacht_anteil_sek,
    schichten_einer_zeile as _schichten_einer_zeile,
)

# §3 Abs. 2 / §6 Abs. 2: Durchschnitts-grenze werktäglich 8h
MAX_DURCHSCHNITT_SEK = 8 * 3600

# Schwelle, ab der eine Schicht als Nachtschicht geprüft wird (§6 Abs. 1)
MIN_NACHT_ANTEIL_SEK = 2 * 3600

# §11 Abs. 3 Fristen für den Ersatzruhetag (Tage nach dem Beschäftigungstag)
ERSATZRUHETAG_TAGE_SONNTAG = 14
ERSATZRUHETAG_TAGE_FEIERTAG = 56

# Ausgleichsrahmen: §3 Abs. 2 (6 Monate / 24 Wochen), §6 Abs. 2 (1 Monat / 4 Wochen)
FENSTER_PARA3 = ("6_monate", "24_wochen")
FENSTER_PARA6 = ("1_monat", "4_wochen")
_FENSTER_ALLE = FENSTER_PARA3 + FENSTER_PARA6

# Schwellwert-Toleranz beim Durchschnittsvergleich (Sekunden); verhindert
# Floating-Point-Rundungs-Warnungen bei exakt 8.0h-Daten (28800.0 vs 28800.001)
_EPSILON_SEK = 1.0


def _monate_zurueck(datum: date, monate: int) -> date:
    """Datum vor `monate` Kalendermonaten, Tag auf Monatslänge geklemmt."""
    jahr, monat = datum.year, datum.month - monate
    while monat <= 0:
        monat += 12
        jahr -= 1
    tag = min(datum.day, calendar.monthrange(jahr, monat)[1])
    return date(jahr, monat, tag)


def _fenster_beginn(referenz_datum: date, fenster: str) -> date:
    """Erster Tag (inklusive) des Ausgleichsfensters, das am Referenzdatum endet."""
    if fenster == "6_monate":
        return _monate_zurueck(referenz_datum, 6)
    if fenster == "1_monat":
        return _monate_zurueck(referenz_datum, 1)
    if fenster == "24_wochen":
        return referenz_datum - timedelta(days=24 * 7 - 1)
    if fenster == "4_wochen":
        return referenz_datum - timedelta(days=4 * 7 - 1)
    raise ValueError(f"Unbekanntes Ausgleichsfenster: {fenster!r}")


def _zaehle_werktage(von: date, bis: date, feiertage: set) -> int:
    """Werktage im Fenster: Montag-Samstag ohne tenant-Feiertage
    (sonntags weekly + Feiertage sind keine Werktage im ArbZG-Sinn)."""
    if von > bis:
        return 0
    anzahl, tag = 0, von
    while tag <= bis:
        if tag.weekday() != 6 and tag not in feiertage:
            anzahl += 1
        tag += timedelta(days=1)
    return anzahl


def _durchschnitt_infos(
    *,
    von: date,
    bis: date,
    zeilen: List[Arbeitstag],
    feiertage: set,
    fenster: str,
) -> Dict[str, Any]:
    """Reine Durchschnitts-rechnung über geladene arbeitstag-Zeilen."""
    gearbeitete_sek = sum(
        z.netto_gerundet_sek
        for z in zeilen
        if von <= z.tag <= bis and z.netto_gerundet_sek > 0
    )
    werktage = _zaehle_werktage(von, bis, feiertage)
    durchschnitt = gearbeitete_sek / werktage if werktage else 0.0
    return {
        "fenster": fenster,
        "von": von,
        "bis": bis,
        "werktage": werktage,
        "gearbeitete_sek": gearbeitete_sek,
        "durchschnitt_sek": durchschnitt,
        "hat_daten": gearbeitete_sek > 0,
    }


def _ist_nachtschicht(zeile: Arbeitstag) -> bool:
    """MVP-Kriterium: mind. 2h Schichtanteil in der Nachtzeit (§6 Abs. 1)."""
    anteil = sum(
        _nacht_anteil_sek(s, e) for s, e in _schichten_einer_zeile(zeile)
    )
    return anteil >= MIN_NACHT_ANTEIL_SEK


class ArbZGErweitertService:
    """
    Recalc-gebundene ArbZG-Compliance (§3 Abs. 2, §6, §9/§11) auf
    arbeitstag-Basis. Liefert Warnungen/Hinweise, prüft nie blockierend.

    Integration: Aufruf durch den /arbeitszeitkonto/recalc-Router nach
    erfolgreichem Ist-Abgleich — gleiche Session/Transaktion, Audit-Eintrag
    atomar zum Recalc. Der clock_in-Pre-Check bleibt unangetastet (dort
    fehlen die Mehr-Tages-Aggregate).
    """

    def __init__(self, session: AsyncSession):
        self.tag_repo = ArbeitstagRepo(session)
        self.soll = SollArbeitszeitService(session)
        self.audit = AuditRepo(session)

    async def berechne_durchschnittsarbeitszeit(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        referenz_datum: date,
        fenster: str,
    ) -> Dict[str, Any]:
        """
        Ø-Arbeitszeit je Werktag über ein Ausgleichsfenster (§3 Abs. 2 /
        §6 Abs. 2), endend am Referenzdatum.

        Zähler: Summe netto_gerundet_sek aller Tage mit Arbeit im Fenster.
        Nenner: Werktage (Mo-Sa ohne tenant-Feiertage) im Fenster.

        Args:
            fenster: '6_monate' | '24_wochen' (§3) | '1_monat' | '4_wochen' (§6).

        Returns:
            Dict mit durchschnitt_sek, werktage, gearbeitete_sek, hat_daten
            (False => noch kein Recalc im Fenster => Hinweis statt Fehler).
        """
        von = _fenster_beginn(referenz_datum, fenster)
        feiertage = await self.soll.lade_feiertage(tenant_id=tenant_id)
        zeilen = await self.tag_repo.list_tage(
            tenant_id=tenant_id, user_id=user_id, von=von, bis=referenz_datum
        )
        return _durchschnitt_infos(
            von=von,
            bis=referenz_datum,
            zeilen=zeilen,
            feiertage=feiertage,
            fenster=fenster,
        )

    async def pruefe_zeitraum(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        von: date,
        bis: date,
        ausloeser_user_id: Optional[UUID] = None,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Compliance-Bericht über die Tage [von, bis] (typisch das Recalc-
        Fenster). Prüft §3 Abs. 2 (Ausgleichsdurchschnitt), §6 (Nachtarbeit),
        §9 (Sonn-/Feiertagsarbeit) und §11 Abs. 3 (Ersatzruhetag) — alles
        auf WARN/HINWEIS-Ebene, atomar mit einem AuditLog-Eintrag.

        Returns:
            {"warnungen": [...], "hinweise": [...]} — nie eine Exception
            wegen fehlender Daten (Hinweis stattdessen).
        """
        if von > bis:
            raise ValueError("von muss vor oder gleich bis sein")

        feiertage = await self.soll.lade_feiertage(tenant_id=tenant_id)

        # Datenbereich: Ausgleichsfenster rückwärts ab `bis` (§3: 6 Monate),
        # Ersatzruhetags-Frist vorwärts ab jedem geprüften Tag (§11: 8 Wochen).
        ab = min(von, _fenster_beginn(bis, "6_monate"))
        bis_daten = bis + timedelta(days=ERSATZRUHETAG_TAGE_FEIERTAG)
        zeilen = await self.tag_repo.list_tage(
            tenant_id=tenant_id, user_id=user_id, von=ab, bis=bis_daten
        )
        nach_tag = {z.tag: z for z in zeilen}

        warnungen: List[str] = []
        hinweise: List[str] = []

        # === §3 Abs. 2: Ausgleichsdurchschnitt 6 Monate / 24 Wochen ===
        self._pruefe_para3(bis, zeilen, feiertage, warnungen, hinweise)

        # === §6: Nachtarbeit (8h/24h + Durchschnitt 1 Monat / 4 Wochen) ===
        self._pruefe_para6(von, bis, zeilen, feiertage, warnungen, hinweise)

        # === §9 / §11 Abs. 3: Sonn-/Feiertagsarbeit + Ersatzruhetag ===
        self._pruefe_para9_para11(
            von, bis, zeilen, feiertage, nach_tag, warnungen, hinweise
        )

        if warnungen or hinweise:
            await self.audit.log(
                tenant_id=tenant_id,
                user_id=ausloeser_user_id,
                aktion="compliance_warning",
                entitaet_typ="arbeitstag",
                entitaet_id=user_id,
                neuer_wert={
                    "warnings": warnungen,
                    "hinweise": hinweise,
                    "von": von.isoformat(),
                    "bis": bis.isoformat(),
                    "kontext": "arbzg_erweitert_zeitraum",
                },
                ip_adresse=ip_adresse,
                user_agent=user_agent,
            )

        return {"warnungen": warnungen, "hinweise": hinweise}

    # === Prüf-Blöcke ===

    @staticmethod
    def _pruefe_para3(
        bis: date,
        zeilen: List[Arbeitstag],
        feiertage: set,
        warnungen: List[str],
        hinweise: List[str],
    ) -> None:
        infos = {
            f: _durchschnitt_infos(
                von=_fenster_beginn(bis, f),
                bis=bis,
                zeilen=zeilen,
                feiertage=feiertage,
                fenster=f,
            )
            for f in FENSTER_PARA3
        }
        if not any(i["hat_daten"] for i in infos.values()):
            hinweise.append(
                "ArbZG §3 Abs. 2: Kein Ist-Abgleich im Ausgleichsfenster "
                "vorhanden — zunächst /arbeitszeitkonto/recalc ausführen."
            )
            return
        verletzt = [
            f for f, i in infos.items()
            if i["durchschnitt_sek"] > MAX_DURCHSCHNITT_SEK + _EPSILON_SEK
        ]
        werte = " / ".join(
            f"{i['durchschnitt_sek'] / 3600:.1f}h ({f})" for f, i in infos.items()
        )
        if len(verletzt) == len(FENSTER_PARA3):
            warnungen.append(
                f"ArbZG §3 Abs. 2: Durchschnitts-arbeitszeit über 8h werktäglich "
                f"({werte}). Verlängerung auf 10h nur mit gültigem Ausgleich."
            )
        elif verletzt:
            hinweise.append(
                f"ArbZG §3 Abs. 2: Ausgleichsrahmen {verletzt[0]} überschritten "
                f"({werte}) — Ausgleich im anderen Rahmen noch möglich."
            )

    @staticmethod
    def _pruefe_para6(
        von: date,
        bis: date,
        zeilen: List[Arbeitstag],
        feiertage: set,
        warnungen: List[str],
        hinweise: List[str],
    ) -> None:
        """§6: MVP — jeder Tag mit Nachtschicht wird geprüft, keine
        Nachtarbeitnehmer-Klassifizierung (Regelmaßigkeit ungeprüft)."""
        nacht_tage = [
            z for z in zeilen
            if von <= z.tag <= bis and _ist_nachtschicht(z)
        ]
        for z in nacht_tage:
            if z.netto_gerundet_sek > MAX_DURCHSCHNITT_SEK:
                warnungen.append(
                    f"ArbZG §6 Abs. 2: Nachtarbeit am {z.tag.isoformat()} "
                    f"{z.netto_gerundet_sek / 3600:.1f}h — mehr als 8h "
                    f"innerhalb von 24 Stunden."
                )
        if not nacht_tage:
            return
        infos = {
            f: _durchschnitt_infos(
                von=_fenster_beginn(bis, f),
                bis=bis,
                zeilen=zeilen,
                feiertage=feiertage,
                fenster=f,
            )
            for f in FENSTER_PARA6
        }
        verletzt = [
            f for f, i in infos.items()
            if i["durchschnitt_sek"] > MAX_DURCHSCHNITT_SEK + _EPSILON_SEK
        ]
        werte = " / ".join(
            f"{i['durchschnitt_sek'] / 3600:.1f}h ({f})" for f, i in infos.items()
        )
        if len(verletzt) == len(FENSTER_PARA6):
            warnungen.append(
                f"ArbZG §6 Abs. 2: Durchschnitts-arbeitszeit des Nachtarbeitnehmers "
                f"über 8h ({werte})."
            )
        elif verletzt:
            hinweise.append(
                f"ArbZG §6 Abs. 2: Ausgleichsrahmen {verletzt[0]} überschritten "
                f"({werte}) — Ausgleich im anderen Rahmen noch möglich."
            )

    @staticmethod
    def _pruefe_para9_para11(
        von: date,
        bis: date,
        zeilen: List[Arbeitstag],
        feiertage: set,
        nach_tag: Dict[date, Arbeitstag],
        warnungen: List[str],
        hinweise: List[str],
    ) -> None:
        for z in zeilen:
            if not (von <= z.tag <= bis):
                continue
            if z.saldierung_typ != "arbeit" or z.netto_gerundet_sek <= 0:
                continue
            ist_sonntag = z.tag.weekday() == 6
            ist_feiertag = z.tag in feiertage
            if not (ist_sonntag or ist_feiertag):
                continue

            if ist_sonntag:
                warnungen.append(
                    f"ArbZG §9: Arbeit am Sonntag {z.tag.isoformat()} "
                    f"grundsätzlich verboten — §10-Ausnahme dokumentieren."
                )
            else:
                warnungen.append(
                    f"ArbZG §9: Arbeit am Feiertag {z.tag.isoformat()} "
                    f"grundsätzlich verboten — §10-Ausnahme dokumentieren."
                )

            # §11 Abs. 3: Ersatzruhetag binnen 14 Tagen (Sonntag) /
            # 8 Wochen (Feiertag) nach dem Beschäftigungstag.
            frist = (
                ERSATZRUHETAG_TAGE_SONNTAG
                if ist_sonntag
                else ERSATZRUHETAG_TAGE_FEIERTAG
            )
            fenster_von = z.tag + timedelta(days=1)
            fenster_bis = z.tag + timedelta(days=frist)
            tage_im_fenster = [
                nach_tag.get(fenster_von + timedelta(days=i))
                for i in range((fenster_bis - fenster_von).days + 1)
            ]
            if any(t is None for t in tage_im_fenster):
                hinweise.append(
                    f"ArbZG §11 Abs. 3: Ersatzruhetag für {z.tag.isoformat()} "
                    f"noch nicht prüfbar — Ist-Abgleich deckt das Fristfenster "
                    f"({fenster_von.isoformat()} bis {fenster_bis.isoformat()}) "
                    f"nicht vollständig ab."
                )
            elif not any(
                t.netto_gerundet_sek == 0 and t.saldierung_typ != "arbeit"
                for t in tage_im_fenster
            ):
                warnungen.append(
                    f"ArbZG §11 Abs. 3: Kein Ersatzruhetag binnen {frist} Tagen "
                    f"für die Sonn-/Feiertagsarbeit am {z.tag.isoformat()} "
                    f"nachgewiesen."
                )
