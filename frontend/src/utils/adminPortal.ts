/**
 * Hilfsfunktionen zur Trennung von Mitarbeiter- und Admin-Portal.
 *
 * Unterstuetzt sowohl pfadbasierte Trennung (/admin/login vs. /login) als auch
 * eine dedizierte Admin-Subdomain (z. B. admin.zeiterfassung.example.com oder
 * VITE_ADMIN_HOSTS).
 */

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
