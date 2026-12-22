/**
 * Gemeinsame Labels und Entitaetstypen fuer Objekt- und Bereichs-Historien.
 */

export const ENTITAET_TYPEN = [
  { wert: 'zeiteintrag', label: 'Zeiteintrag' },
  { wert: 'korrektur_antrag', label: 'Korrekturantrag' },
  { wert: 'antrag', label: 'Antrag' },
  { wert: 'mitarbeiter', label: 'Mitarbeiter' },
  { wert: 'auftrag', label: 'Auftrag' },
  { wert: 'kolonne', label: 'Kolonne' },
  { wert: 'stundenzettel', label: 'Stundenzettel' },
  { wert: 'monatsabschluss', label: 'Monatsabschluss' },
  { wert: 'arbeitsunfall', label: 'Arbeitsunfall' },
  { wert: 'urlaubskonto', label: 'Urlaubskonto' },
  { wert: 'tenant_settings', label: 'Mandanten-Einstellungen / Branche' },
  { wert: 'einsatz', label: 'Planungseinsatz' },
  { wert: 'kiosk_zugang', label: 'Kiosk-Zugang' },
];

export const AKTION_LABEL: Record<string, string> = {
  clockin: 'Stempelung',
  edit: 'Änderung',
  edit_zeiteintrag: 'Änderung am Zeiteintrag',
  delete_zeiteintrag: 'Storno (DELETE→Storno)',
  storno: 'Storno',
  korrektur_beantragt: 'Korrektur beantragt',
  korrektur_neueintrag: 'Korrigierter Eintrag angelegt',
  korrektur_entschieden: 'Korrektur entschieden',
  korrektur_rueckfrage: 'Rückfrage gestellt',
  korrektur_antwort: 'Antwort auf Rückfrage',
  korrektur_zurueckgezogen: 'Korrektur zurückgezogen',
  klonen: 'Eintrag geklont',
  create_antrag: 'Antrag gestellt',
  approve_antrag: 'Antrag entschieden',
  withdraw_antrag: 'Antrag zurückgezogen',
  storniere_antrag: 'Antrag storniert',
  compliance_warning: 'ArbZG-Hinweis',
  branchen_preset_gesetzt: 'Branchen-Preset geändert',
  branchen_flags_gesetzt: 'Modul-Schalter geändert',
  aussendienst_flag_update: 'Aussendienst Pro geändert',
  mfa_policy_aktualisiert: '2FA-Policy aktualisiert',
  change_password: 'Passwort geändert',
  deletion_request_created: 'DSGVO-Löschantrag erstellt',
  deletion_approved: 'DSGVO-Löschung genehmigt',
  deletion_rejected: 'DSGVO-Löschung abgelehnt',
};

export function aktionLabel(aktion: string): string {
  return AKTION_LABEL[aktion] ?? aktion.replace(/_/g, ' ');
}
