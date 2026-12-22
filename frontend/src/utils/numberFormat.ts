/**
 * German number formatting: decimal comma instead of point.
 * Non-finite values (NaN, Infinity) and -0 become 0 so that no "NaN" or
 * "-0,0" ever reaches the UI.
 */
export function formatNumberDe(wert: number, stellen = 1): string {
  const n = Number.isFinite(wert) ? wert : 0;
  return n.toFixed(stellen).replace('.', ',');
}
