/**
 * Hilfsfunktionen zur Trennung von Mitarbeiter- und Admin-Portal.
 *
 * Unterstuetzt sowohl pfadbasierte Trennung (/admin/login vs. /login) als auch
 * eine dedizierte Admin-Subdomain (z. B. admin.zeiterfassung.example.com oder
 * VITE_ADMIN_HOSTS).
 */

import type { UserRole } from '../types';

export function isAdminPortalHost(hostname?: string): boolean {
  const host =
    hostname ?? (typeof window !== 'undefined' ? window.location.hostname.toLowerCase() : '');
  if (!host) return false;
  if (host.startsWith('admin.')) return true;
  const configured = (import.meta.env.VITE_ADMIN_HOSTS as string | undefined) ?? '';
  if (!configured.trim()) return false;
  return configured
    .split(',')
    .map((entry) => entry.trim().toLowerCase())
    .filter(Boolean)
    .includes(host);
}

export function isAdminLoginPath(pathname?: string): boolean {
  const path = pathname ?? (typeof window !== 'undefined' ? window.location.pathname : '');
  return path === '/admin/login' || (path === '/login' && isAdminPortalHost());
}

export function getLoginPath(forAdmin = false): string {
  if (isAdminPortalHost()) {
    return '/admin/login';
  }
  return forAdmin ? '/admin/login' : '/login';
}

/**
 * Ziel für den Rücklink vom Admin-Portal ins Mitarbeiter-Portal.
 * Auf demselben Host (Pfadtrennung) ist das `/login`. Auf einem dedizierten
 * Admin-Host würde `/login` erneut zum Admin-Portal führen — dort wird stattdessen
 * `VITE_EMPLOYEE_APP_URL` (sofern gültig und nicht selbst ein Admin-Host)
 * genutzt, oder `null` zurückgegeben (Link ausblenden).
 */
export function getEmployeePortalHref(
  hostname?: string,
  configuredUrl?: string
): string | null {
  if (!isAdminPortalHost(hostname)) {
    return '/login';
  }
  const raw = (
    configuredUrl ??
    (import.meta.env.VITE_EMPLOYEE_APP_URL as string | undefined) ??
    ''
  ).trim();
  if (!raw) return null;
  try {
    const parsed = new URL(raw);
    if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') {
      return null;
    }
    const currentHost =
      hostname?.toLowerCase() ??
      (typeof window !== 'undefined' ? window.location.hostname.toLowerCase() : '');
    const targetHost = parsed.hostname.toLowerCase();
    if ((currentHost && targetHost === currentHost) || isAdminPortalHost(targetHost)) {
      return null;
    }
    return parsed.toString();
  } catch {
    return null;
  }
}

/**
 * Login-Portal fuer abgemeldete Besucher einer Route. Auf Verwaltungs-Routen
 * (nur Admin oder Admin + Pruefer) ist der Admin die Hauptrolle: Er landet direkt
 * im Admin-Portal, der Pruefer folgt nach dessen 403 dem Link zum Mitarbeiter-Login.
 * Alle anderen Routen bleiben bei /login, weil das Admin-Portal ihre Rollen abweist.
 */
export function getLoginPathForRoute(
  requiredRole?: UserRole | null,
  allowedRoles?: readonly UserRole[] | null
): string {
  const nurVerwaltung =
    requiredRole === 'admin' ||
    (!!allowedRoles?.includes('admin') &&
      allowedRoles.every((rolle) => rolle === 'admin' || rolle === 'pruefer_readonly'));
  return getLoginPath(nurVerwaltung);
}
