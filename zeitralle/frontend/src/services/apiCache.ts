/**
 * Cache der Service-Worker-API-Antworten.
 *
 * Der Workbox-Runtime-Cache enthielt die Antworten aller GET /api/... -
 * damit auch Arbeitszeiten, Antraege und Einstellungen (personenbezogene
 * Daten). Beim Abmelden bleiben sie sonst auf dem Geraet liegen: auf einem
 * geteilten Rechner koennte der naechste Nutzer sie auslesen.
 */

/** Leert den API-Cache (falls vorhanden). */
export async function clearApiCache(): Promise<void> {
  if (typeof caches === 'undefined') return;
  try {
    const namen = await caches.keys();
    await Promise.all(
      namen
        .filter((name) => name.includes('backend-api'))
        .map((name) => caches.delete(name))
    );
  } catch {
    // Cache-API nicht verfuegbar (z.B. im Test) - kein Grund zum Abbruch.
  }
}
