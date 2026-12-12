/**
 * Build-Metadaten (zur Vite-Build-Zeit ueber VITE_BUILD_SHA / VITE_BUILD_DATE eingebettet).
 * Sichtbar im Footer & auf den Login-Seiten, damit der Live-Stand jederzeit eindeutig ablesbar ist.
 */

const rawSha = (import.meta.env.VITE_BUILD_SHA as string | undefined)?.trim();
const rawDate = (import.meta.env.VITE_BUILD_DATE as string | undefined)?.trim();

export const BUILD_SHA = rawSha && rawSha.length > 0 && rawSha !== 'dev' ? rawSha.slice(0, 7) : 'lokal';
export const BUILD_DATE = rawDate && rawDate.length > 0 && rawDate !== 'unknown' ? rawDate : 'aktuell';
export const BUILD_LABEL = `TimeStamps · Build ${BUILD_SHA} · ${BUILD_DATE}`;
