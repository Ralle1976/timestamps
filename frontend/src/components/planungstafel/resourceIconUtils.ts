/**
 * Reine Hilfsfunktionen fuer Ressourcentyp-Erkennung (getrennt von React-Komponenten
 * fuer react-refresh/only-export-components).
 */

export function isVehicleResource(name: string, kennzeichen?: string | null): boolean {
  if (kennzeichen && /[A-Z]{1,3}[-\s][A-Z]{1,2}\s*\d+/i.test(kennzeichen)) {
    return true;
  }
  return /(sprinter|transporter|bulli|pritsche|lkw|pkw|fahrzeug|wagen|bus|kasten)/i.test(name);
}
