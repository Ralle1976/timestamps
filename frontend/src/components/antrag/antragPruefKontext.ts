/**
 * Abgeleitete Anzeige-Werte des Prüf-Kontexts (Status-Label, kritische Warnung,
 * Resturlaub-Text). Reine Logik ohne Komponenten, damit Fast Refresh für die
 * Karte in AntragPruefKontextCard greift.
 */
import { formatDate } from '../../utils';
import type { AntragPruefKontext, AntragResponse } from '../../types';
import { formatAntragTage } from './antragLabels';

export function pruefKontextFuerAntrag(
  kontext: AntragPruefKontext | null,
  antragId: string
): AntragPruefKontext | null {
  return kontext && kontext.antrag_id === antragId ? kontext : null;
}

export function statusAnzeige(
  kontext: AntragPruefKontext | null,
  req: AntragResponse | null
): { label: string; tone: 'success' | 'warning' | 'danger' } {
  if (kontext) {
    if (kontext.beschaeftigungsstatus === 'ausgeschieden') {
      return {
        label: kontext.austrittsdatum
          ? `Ausgeschieden zum ${formatDate(kontext.austrittsdatum)}`
          : 'Ausgeschieden',
        tone: 'danger',
      };
    }
    if (kontext.beschaeftigungsstatus === 'inaktiv') {
      return { label: 'Inaktiv / deaktiviert', tone: 'danger' };
    }
    if (kontext.beschaeftigungsstatus === 'austritt_geplant') {
      return {
        label: kontext.austrittsdatum
          ? `Austritt geplant zum ${formatDate(kontext.austrittsdatum)}`
          : 'Austritt geplant',
        tone: 'warning',
      };
    }
    return { label: 'Aktiv', tone: 'success' };
  }
  if (req?.mitarbeiter_austrittsdatum) {
    return {
      label: `Austritt: ${formatDate(req.mitarbeiter_austrittsdatum)}`,
      tone: 'warning',
    };
  }
  if (req?.mitarbeiter_aktiv === false) {
    return { label: 'Inaktiv / deaktiviert', tone: 'danger' };
  }
  return { label: 'Aktiv', tone: 'success' };
}

export function hatKritischeWarnung(kontext: AntragPruefKontext | null): boolean {
  return Boolean(
    kontext?.ausgeschieden ||
      kontext?.antrag_nach_austritt ||
      kontext?.resturlaub_ueberschritten ||
      kontext?.genehmigung_geblockt ||
      kontext?.beschaeftigungs_sperre_grund
  );
}

// Nach dem Austritt nimmt das Backend auch keinen Gegenvorschlag mehr an (#116);
// ohne geladenen Kontext weiß das Panel noch nichts und lässt den Knopf frei.
export function gegenvorschlagMoeglich(kontext: AntragPruefKontext | null): boolean {
  const status = kontext?.beschaeftigungsstatus;
  return status !== 'ausgeschieden' && status !== 'inaktiv';
}

// Ein nicht geladener Kontext ist kein fehlendes Urlaubskonto - hier darf die
// Zusammenfassung keine Aussage über den Kontostand treffen.
export function resturlaubText(kontext: AntragPruefKontext | null, typ: string): string {
  if (!kontext) return 'nicht geladen';
  if (!kontext.urlaubskonto_vorhanden) return 'Kein Konto';
  if (typ !== 'urlaub' || kontext.resturlaub_nach_genehmigung == null) {
    return formatAntragTage(kontext.resturlaub_tage);
  }
  return `${formatAntragTage(kontext.resturlaub_tage)} → ${formatAntragTage(kontext.resturlaub_nach_genehmigung)}`;
}
