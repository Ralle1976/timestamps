/**
 * Cockpit-Kennzahlen (Contract: GET /cockpit/kpi)
 *
 * Serverseitig berechnet, mandantenweit und nur fuer Backoffice-Rollen.
 * `fehler` listet die Namen der Kennzahlen, die nicht berechenbar waren —
 * diese Werte sind nicht belastbar und werden nicht als 0 angezeigt.
 */

export interface CockpitKpi {
  /** ISO-Zeitstempel des Messzeitpunkts. */
  stand: string;
  mitarbeiter: {
    gesamt: number;
    aktiv: number;
    heute_im_dienst: number;
    heute_offen: number;
  };
  heute: {
    gekommen: number;
    gegangen: number;
    offene_schichten: number;
  };
  antraege: {
    offen: number;
    krank: number;
  };
  korrekturen: {
    offen: number;
    rueckfrage: number;
  };
  monatsabschluss: {
    stufe: string;
    stufe_nummer: number;
    abgeschlossen: number;
    gesamt: number;
  };
  audit: {
    integritaet_prozent: number;
    eintraege: number;
  };
  ueberstunden_stunden: number;
  urlaub: {
    offene_antraege_tage: number;
    resturlaub_tage: number;
  };
  export: {
    gesperrt: boolean;
    letzter_lauf: string | null;
  };
  hinweise: {
    offen: number;
  };
  /** Namen der nicht berechenbaren Kennzahlen (z. B. "audit"). */
  fehler: string[];
}
