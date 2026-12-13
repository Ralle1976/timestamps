"""
TimeStamps Backend - Rundungslogik
Kritisch für korrekte Zeiterfassung und Lohnberechnung

TWO-TRACK-Rundung:
- runde_zeit(): zeitpunkt-basierte Rundung für Anzeige/Buchung
  (Clock-In/Clock-Out, NICHT lohnrelevant)
- runde_dauer() / berechne_arbeitsdauer(): dauer-basierte Rundung für
  die Abrechnung — die NETTO-Dauer (nach Pausenabzug) wird EINMALIG
  gerundet. Alle künftigen Konsumenten (Tages-Summen,
  Soll-Arbeitszeitkalender, Export) nutzen diesen Pfad mit ROHEN
  (unrunden) Zeitpunkten, um Doppelrundung zu vermeiden.

WICHTIG: Diese Logik muss AUDIT-LOG-fähig sein!
Jede Rundung wird geloggt (structlog) und später in audit_log gespeichert.
"""
from datetime import datetime, timedelta
from typing import Literal
from enum import Enum
import math

import structlog

logger = structlog.get_logger()


class RundungsTyp(str, Enum):
    """Unterstützte Rundungstypen"""
    KEINE = "keine"
    FUENF_MIN = "5_min"
    FUENFZEHN_MIN = "15_min"
    DREISSIG_MIN = "30_min"


class RundungsService:
    """
    Service für Zeitrundungen

    Rundungslogik:
    - KEINE: Keine Rundung, exakte Zeit
    - 5_MIN: Rundet auf nächste 5 Minuten (z.B. 07:02 → 07:05, 07:03 → 07:05)
    - 15_MIN: Rundet auf nächste 15 Minuten
    - 30_MIN: Rundet auf nächste 30 Minuten

    Regel: Bei >= 50% der Rundungsschrittzeit wird AUFGERUNDET, sonst ABGERUNDET
    Beispiel 5_MIN:
    - 07:02:29 → 07:00 (unter 2:30)
    - 07:02:31 → 07:05 (über 2:30)
    """

    @staticmethod
    def runde_zeit(
        timestamp: datetime,
        rundung: RundungsTyp,
        richtung: Literal["mathematisch", "auf", "ab"] = "mathematisch"
    ) -> datetime:
        """
        Rundet Zeitstempel nach gegebener Regel

        Args:
            timestamp: Zu rundender Zeitstempel
            rundung: Rundungstyp (keine, 5_min, 15_min, 30_min)
            richtung: Rundungsrichtung
                - mathematisch: Standard-Rundung (>= 50% = auf)
                - auf: Immer aufrunden
                - ab: Immer abrunden

        Returns:
            Gerundeter Zeitstempel
        """
        # KEINE Rundung
        if rundung == RundungsTyp.KEINE:
            return timestamp

        # Rundungsschritte definieren
        schritte = {
            RundungsTyp.FUENF_MIN: timedelta(minutes=5),
            RundungsTyp.FUENFZEHN_MIN: timedelta(minutes=15),
            RundungsTyp.DREISSIG_MIN: timedelta(minutes=30)
        }

        schritt = schritte.get(rundung)
        if not schritt:
            logger.error("ungueltige_rundung", rundung=rundung)
            return timestamp

        # Sekunden/Mikrosekunden auf 0 setzen
        basis_zeit = timestamp.replace(second=0, microsecond=0)

        # Berechne Differenz zum nächsten Rundungsschritt
        minuten_seit_stunde = basis_zeit.minute
        schritt_minuten = int(schritt.total_seconds() / 60)

        # Nächster Rundungspunkt
        naechster_schritt = (minuten_seit_stunde // schritt_minuten) * schritt_minuten
        differenz_minuten = minuten_seit_stunde - naechster_schritt

        # Differenz in Sekunden (inkl. Original-Sekunden)
        differenz_gesamt = timedelta(
            minutes=differenz_minuten,
            seconds=timestamp.second,
            microseconds=timestamp.microsecond
        )

        # Entscheide Rundungsrichtung
        if richtung == "auf":
            # Immer aufrunden
            if differenz_gesamt.total_seconds() > 0:
                gerundet = basis_zeit.replace(minute=naechster_schritt) + schritt
            else:
                gerundet = basis_zeit.replace(minute=naechster_schritt)

        elif richtung == "ab":
            # Immer abrunden
            gerundet = basis_zeit.replace(minute=naechster_schritt)

        else:  # mathematisch
            # Standard: >= 50% des Schritts = aufrunden
            schwelle = schritt.total_seconds() / 2
            if differenz_gesamt.total_seconds() >= schwelle:
                # Round up: go to next step boundary
                gerundet = basis_zeit.replace(minute=naechster_schritt)
                # Add one step if we're not already on a boundary
                if naechster_schritt < minuten_seit_stunde:
                    gerundet = gerundet + schritt
            else:
                # Round down: stay at current boundary
                gerundet = basis_zeit.replace(minute=naechster_schritt)

        # Logging für Audit Trail
        logger.info(
            "zeitrundung",
            original=timestamp.isoformat(),
            gerundet=gerundet.isoformat(),
            rundung=rundung.value,
            richtung=richtung,
            differenz_sekunden=round((gerundet - timestamp).total_seconds(), 2)
        )

        return gerundet

    @staticmethod
    def runde_dauer(
        dauer: timedelta,
        rundung: RundungsTyp,
        richtung: Literal["mathematisch", "auf", "ab"] = "mathematisch"
    ) -> timedelta:
        """
        Rundet eine DAUER (z.B. Netto-Arbeitszeit) auf den Rundungsschritt

        Im Gegensatz zu runde_zeit() wirkt diese Methode auf die Dauer,
        nicht auf den Zeitpunkt. Das ist der abrechnungsrelevante Pfad:
        Es wird einmalig die Netto-Dauer gerundet statt der Einzelzeitpunkte.

        Args:
            dauer: Zu rundende Dauer (negative Werte werden auf 0 geklemmt)
            rundung: Rundungstyp (keine, 5_min, 15_min, 30_min)
            richtung: Rundungsrichtung
                - mathematisch: kaufmännische Rundung (exakt 50% = AUFRUNDEN,
                  bewusst NICHT Python-round(), da dort Banker's Rounding greift)
                - auf: Immer aufrunden (exakt auf der Grenze bleibt unverändert)
                - ab: Immer abrunden (exakt auf der Grenze bleibt unverändert)

        Returns:
            Gerundete Dauer
        """
        if rundung == RundungsTyp.KEINE:
            return dauer

        schritte = {
            RundungsTyp.FUENF_MIN: timedelta(minutes=5),
            RundungsTyp.FUENFZEHN_MIN: timedelta(minutes=15),
            RundungsTyp.DREISSIG_MIN: timedelta(minutes=30)
        }

        schritt = schritte.get(rundung)
        if not schritt:
            logger.error("ungueltige_rundung", rundung=rundung)
            return dauer

        original_sekunden = max(dauer.total_seconds(), 0.0)  # Negativ auf 0 klemmen
        schritt_sekunden = schritt.total_seconds()
        anteil = original_sekunden / schritt_sekunden

        if richtung == "auf":
            anzahl_schritte = math.ceil(anteil)
        elif richtung == "ab":
            anzahl_schritte = math.floor(anteil)
        else:  # mathematisch
            # Kaufmännisch: exakt 50% rundet AUFRUNDEND (kein Banker's Rounding!)
            anzahl_schritte = math.floor(anteil + 0.5)

        gerundet_sekunden = anzahl_schritte * schritt_sekunden
        gerundet = timedelta(seconds=gerundet_sekunden)

        # Logging für Audit Trail
        logger.info(
            "dauerrundung",
            original_sekunden=round(dauer.total_seconds(), 2),
            gerundet_sekunden=gerundet_sekunden,
            rundung=rundung.value,
            richtung=richtung,
            differenz_sekunden=round(gerundet.total_seconds() - dauer.total_seconds(), 2)
        )

        return gerundet

    @staticmethod
    def berechne_arbeitsdauer(
        start: datetime,
        ende: datetime,
        pausen: list[tuple[datetime, datetime]] = None,
        rundung: RundungsTyp = RundungsTyp.KEINE
    ) -> timedelta:
        """
        Berechnet Netto-Arbeitsdauer mit einmaliger DAUER-basierter Rundung

        WICHTIG: Diese Funktion erwartet ROHE (unrunde) Zeitpunkte!
        NIEMALS vorgerundete Zeitstempel übergeben (z.B. Ergebnisse aus
        runde_zeit()), da sonst doppelt gerundet wird.

        Pfad: Rohe Zeitpunkte → Pausenabzug (überlappungsfrei) →
        EINMALIGE Rundung der NETTO-Dauer. Die Rundung wirkt auf die Dauer,
        nicht auf die Einzelzeitpunkte — deshalb kann das Ergebnis von einer
        zeitpunkt-basierten Rundung abweichen (gewollt, abrechnungsgerecht).

        Args:
            start: Arbeitsbeginn (roh/ungerundet)
            ende: Arbeitsende (roh/ungerundet)
            pausen: Liste von Pausen als (start, ende) Tupel; negative
                Intervalle werden übersprungen, Pausen werden auf
                [start, ende] geclippt (Teile außerhalb der Schicht zählen
                nicht) und überlappende Pausen werden vor dem Abzug
                zusammengeführt (kein doppelter Abzug)
            rundung: Rundungstyp für die NETTO-Dauer (nicht für Zeitpunkte)

        Returns:
            Netto-Arbeitsdauer (>= 0, einmalig gerundet)
        """
        if ende <= start:
            logger.warning("invalide_arbeitsdauer", start=start, ende=ende)
            return timedelta(0)

        # Brutto-Arbeitszeit
        brutto = ende - start

        # Pausen abziehen
        if pausen:
            # CLIP auf das Schichtfenster [start, ende]: Pausenteile außerhalb
            # der Arbeitszeit dürfen nicht abgezogen werden (Arbeit 08-16 mit
            # Pause 07:30-08:30 => nur 30min Abzug, nicht 60min).
            # Negative/invalide Intervalle überspringen, danach nach Start sortieren
            valide_pausen = sorted(
                (max(ps, start), min(pe, ende))
                for ps, pe in pausen
                if min(pe, ende) > max(ps, start)
            )

            # Überlappende Pausen mergen (verhindert doppelten Abzug)
            pausen_dauer = timedelta(0)
            merge_start: datetime = None
            merge_ende: datetime = None
            for ps, pe in valide_pausen:
                if merge_start is None:
                    merge_start, merge_ende = ps, pe
                elif ps <= merge_ende:
                    # Überschneidung/Berührung → Intervall erweitern
                    if pe > merge_ende:
                        merge_ende = pe
                else:
                    # Lücke → bisheriges Intervall abrechnen und neu starten
                    pausen_dauer += merge_ende - merge_start
                    merge_start, merge_ende = ps, pe
            if merge_start is not None:
                pausen_dauer += merge_ende - merge_start

            netto = brutto - pausen_dauer
        else:
            netto = brutto

        netto = max(netto, timedelta(0))  # Nie negativ

        # Einmalige dauer-basierte Rundung der NETTO-Dauer
        return RundungsService.runde_dauer(netto, rundung)


# Singleton Instance
rundung_service = RundungsService()
