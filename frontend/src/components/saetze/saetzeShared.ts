/**
 * Gemeinsame Stil- und Format-Helfer der Saetze-Bereiche (MS 4).
 * Geld-Eingabe im deutschen Format (Komma), API verlangt "x.xx".
 */

export const inputCls =
  'min-h-[44px] w-full rounded-md border border-ink-strong bg-surface px-3 text-sm text-ink ' +
  'placeholder:text-ink-muted focus:border-primary-600';

export const labelCls = 'mb-1 block text-sm font-medium text-ink';

/** "12.50" -> "12,50" fuer die Anzeige. */
export function eu(value: string | null): string {
  if (value === null || value === '') return '–';
  return value.replace('.', ',');
}

/** Eingabe "12,50", "12.50" oder "1.234,50" -> API-Format "12.50" / "1234.50". */
export function toApiDecimal(eingabe: string): string | null {
  const roh = eingabe.trim().replace(/\s+/g, '');
  if (!roh) return null;
  if (!/^[+-]?[\d.,]+$/.test(roh)) return null;

  let normalisiert: string;
  const hatKomma = roh.includes(',');
  const hatPunkt = roh.includes('.');

  if (hatKomma && hatPunkt) {
    // Letztes Trennzeichen ist das Dezimalzeichen (z.B. "1.234,50" vs "1,234.50").
    if (roh.lastIndexOf(',') > roh.lastIndexOf('.')) {
      normalisiert = roh.replace(/\./g, '').replace(',', '.');
    } else {
      normalisiert = roh.replace(/,/g, '');
    }
  } else if (hatKomma) {
    if (/^[+-]?\d{1,3}(,\d{3})+$/.test(roh)) {
      normalisiert = roh.replace(/,/g, '');
    } else if (roh.split(',').length === 2) {
      normalisiert = roh.replace(',', '.');
    } else {
      return null;
    }
  } else if (hatPunkt) {
    if (/^[+-]?\d{1,3}(\.\d{3})+$/.test(roh) && roh.split('.').length > 2) {
      normalisiert = roh.replace(/\./g, '');
    } else if (roh.split('.').length === 2) {
      // Einzelner Punkt = Dezimaltrenner ("12.50"), nicht Tausenderpunkt.
      normalisiert = roh;
    } else {
      return null;
    }
  } else {
    normalisiert = roh;
  }

  const wert = Number(normalisiert);
  if (!Number.isFinite(wert)) return null;
  return wert.toFixed(2);
}

export function heuteIso(): string {
  return new Date().toISOString().slice(0, 10);
}

export interface SatzFormFelder {
  gueltigVon: string;
  gueltigBis: string;
  grund: string;
}

/** API-SatzBasisRequest aus Formularwerten (leeres gueltig_bis = unbefristet). */
export function satzBasisRequest(felder: SatzFormFelder): {
  gueltig_von: string;
  gueltig_bis: string | null;
  grund: string;
} {
  return {
    gueltig_von: felder.gueltigVon,
    gueltig_bis: felder.gueltigBis ? felder.gueltigBis : null,
    grund: felder.grund,
  };
}
