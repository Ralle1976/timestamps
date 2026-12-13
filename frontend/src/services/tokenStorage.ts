/**
 * Token Storage
 * Access/Refresh-Tokens im localStorage.
 *
 * XSS-TRADEOFF (bewusst für den MVP akzeptiert): localStorage ist per XSS
 * lesbar — ein kompromittiertes Bundle kann Tokens exfiltrieren. Alternativen
 * (httpOnly-Cookie via Backend) brauchen einen Cookie-Pfad im Auth-Router und
 * CSRF-Schutz; solange der Access-Token kurzlebig ist und Refresh rotiert,
 * ist das Risiko begrenzt. Migration zu Cookies ist ein Drop-in hier.
 */

const ACCESS_TOKEN_KEY = 'timestamps_access_token';
const REFRESH_TOKEN_KEY = 'timestamps_refresh_token';

export function getAccessToken(): string | null {
  return localStorage.getItem(ACCESS_TOKEN_KEY);
}

export function getRefreshToken(): string | null {
  return localStorage.getItem(REFRESH_TOKEN_KEY);
}

export function setTokens(accessToken: string, refreshToken: string): void {
  localStorage.setItem(ACCESS_TOKEN_KEY, accessToken);
  localStorage.setItem(REFRESH_TOKEN_KEY, refreshToken);
}

export function clearTokens(): void {
  localStorage.removeItem(ACCESS_TOKEN_KEY);
  localStorage.removeItem(REFRESH_TOKEN_KEY);
}
