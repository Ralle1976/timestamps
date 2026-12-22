import { getErrorMessage, getErrorStatus } from '../../services';

export const INVALID_CREDENTIALS_DE =
  'Ungültige Anmeldedaten. Bitte E-Mail-Adresse und Passwort prüfen.';

/** Normalisiert auch englische 401-Alttexte einheitlich auf Deutsch (ohne User-Enumeration). */
export function formatLoginError(err: unknown): string {
  const raw = getErrorMessage(err);
  if (getErrorStatus(err) === 401 && raw === 'Invalid email or password') {
    return INVALID_CREDENTIALS_DE;
  }
  return raw;
}
