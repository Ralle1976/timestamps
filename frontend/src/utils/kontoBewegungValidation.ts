/**
 * Gemeinsame Plausibilitäts- und Vorzeichenprüfung für Überstunden- und
 * Urlaubskonto-Buchungen (GoBD-Ledger, Issue #104).
 */
export type KontoBewegungVorgangsart = 'auszahlung' | 'korrektur' | 'uebertrag' | 'verfall';
export type KontoBewegungTyp = 'ueberstunden' | 'urlaub';

export interface KontoBewegungValidationInput {
  vorgangsart: KontoBewegungVorgangsart;
  betragNum: number;
  kontoTyp: KontoBewegungTyp;
  verfuegbarerSaldo?: number | null;
}

function fmtDe(val: number): string {
  return Math.abs(val).toFixed(2).replace('.', ',');
}

export function validateKontoBewegungInput({
  vorgangsart,
  betragNum,
  kontoTyp,
  verfuegbarerSaldo,
}: KontoBewegungValidationInput): string | null {
  const einheit = kontoTyp === 'ueberstunden' ? 'Std' : 'Tage';
  // Der Ledger speichert zwei Dezimalen, zur geraden Zahl gerundet: 0,005 wird dort zu 0,00
  // und wäre eine Nullbuchung.
  if (!Number.isFinite(betragNum) || Math.abs(betragNum) <= 0.005) {
    return `Bitte einen Betrag ungleich 0 angeben (+ Gutschrift / - Auszahlung bzw. Verfall).`;
  }
  if (vorgangsart === 'auszahlung' && betragNum > 0) {
    return `Auszahlung muss negativ sein (z. B. -${kontoTyp === 'ueberstunden' ? '8,00' : '2,00'} statt +${fmtDe(betragNum)}).`;
  }
  if (vorgangsart === 'verfall' && betragNum > 0) {
    return `Verfall muss negativ sein (z. B. -2,00 statt +${fmtDe(betragNum)}).`;
  }
  if (vorgangsart === 'uebertrag' && betragNum < 0) {
    return `Übertrag muss positiv sein (z. B. +2,00 statt -${fmtDe(betragNum)}).`;
  }
  if (vorgangsart === 'auszahlung' && verfuegbarerSaldo !== null && verfuegbarerSaldo !== undefined) {
    if (verfuegbarerSaldo <= 0 || verfuegbarerSaldo + betragNum < -0.0001) {
      const verfuegbar = Math.max(verfuegbarerSaldo, 0);
      return `Auszahlung von ${fmtDe(betragNum)} ${einheit} überschreitet den verfügbaren Saldo (${fmtDe(verfuegbar)} ${einheit}).`;
    }
  }
  return null;
}

export function getBewegungPlaceholder(
  vorgangsart: KontoBewegungVorgangsart,
  kontoTyp: KontoBewegungTyp
): string {
  if (vorgangsart === 'auszahlung') {
    return kontoTyp === 'ueberstunden' ? 'z. B. -8,00' : 'z. B. -2,00';
  }
  if (vorgangsart === 'verfall') {
    return 'z. B. -2,00';
  }
  if (vorgangsart === 'uebertrag') {
    return 'z. B. +2,00';
  }
  return kontoTyp === 'ueberstunden' ? 'z. B. -2,00 oder +4,50' : 'z. B. -1,00 oder +2,00';
}
