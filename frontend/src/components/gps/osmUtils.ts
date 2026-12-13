/**
 * Shared OpenStreetMap / Leaflet utilities aligned with DESIGN.md tokens.
 * Uses inline SVG divIcons so Vite/PWA builds never break relative marker assets.
 */
import type L from 'leaflet';

export const OSM_TILE_URL = 'https://tile.openstreetmap.org/{z}/{x}/{y}.png';
export const OSM_ATTRIBUTION =
  '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap</a>';

export const DEFAULT_MAP_CENTER: [number, number] = [52.52, 13.405];

export const ZONE_COLORS: Record<string, string> = {
  green: '#15803D',
  yellow: '#A16207',
  red: '#B91C1C',
  uncertain_accuracy: '#C2410C',
  unknown: '#5E5A50',
};

export interface ZoneVisualMeta {
  key: string;
  color: string;
  badgeClass: string;
  symbol: 'OK' | 'WARN' | 'OUT' | 'ACC' | 'NONE';
}

export function getZoneVisualMeta(zone?: string | null): ZoneVisualMeta {
  switch (zone) {
    case 'green':
      return {
        key: 'gps.zones.green',
        color: ZONE_COLORS.green,
        badgeClass: 'border-success-600/30 bg-success-50 text-success-600',
        symbol: 'OK',
      };
    case 'yellow':
      return {
        key: 'gps.zones.yellow',
        color: ZONE_COLORS.yellow,
        badgeClass: 'border-warning-600/30 bg-warning-50 text-warning-600',
        symbol: 'WARN',
      };
    case 'red':
      return {
        key: 'gps.zones.red',
        color: ZONE_COLORS.red,
        badgeClass: 'border-danger-600/30 bg-danger-50 text-danger-600',
        symbol: 'OUT',
      };
    case 'uncertain_accuracy':
      return {
        key: 'gps.zones.uncertain_accuracy',
        color: ZONE_COLORS.uncertain_accuracy,
        badgeClass: 'border-primary-600/30 bg-primary-50 text-primary-600',
        symbol: 'ACC',
      };
    default:
      return {
        key: 'gps.zones.unknown',
        color: ZONE_COLORS.unknown,
        badgeClass: 'border-ink-border bg-surface-sunken text-ink-muted',
        symbol: 'NONE',
      };
  }
}

export function createSitePinIcon(Lmod: typeof L, isPrimary: boolean): L.DivIcon {
  const fill = isPrimary ? '#C2410C' : '#1C1B18';
  return Lmod.divIcon({
    className: 'zr-osm-site-pin',
    iconSize: [28, 36],
    iconAnchor: [14, 36],
    popupAnchor: [0, -32],
    html: `<svg width="28" height="36" viewBox="0 0 28 36" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
      <path d="M14 1C6.82 1 1 6.82 1 14c0 9.75 13 21 13 21s13-11.25 13-21C27 6.82 21.18 1 14 1Z" fill="${fill}" stroke="#FFFFFF" stroke-width="2"/>
      <circle cx="14" cy="14" r="5" fill="#FFFFFF"/>
    </svg>`,
  });
}

export function createWaypointIcon(
  Lmod: typeof L,
  index: number,
  zone?: string | null,
  selected = false
): L.DivIcon {
  const bg = ZONE_COLORS[zone ?? 'unknown'] ?? ZONE_COLORS.unknown;
  const ring = selected ? '#1C1B18' : '#FFFFFF';
  const scale = selected ? 34 : 28;
  return Lmod.divIcon({
    className: 'zr-osm-wp-pin',
    iconSize: [scale, scale],
    iconAnchor: [scale / 2, scale / 2],
    popupAnchor: [0, -(scale / 2) - 2],
    html: `<div style="width:${scale}px;height:${scale}px;border-radius:9999px;background:${bg};border:2.5px solid ${ring};color:#FFFFFF;font-weight:700;font-size:${selected ? 13 : 11}px;display:flex;align-items:center;justify-content:center;font-variant-numeric:tabular-nums;">${index}</div>`,
  });
}

export function formatDistanceLabel(meters?: number | null): string {
  if (meters == null || !Number.isFinite(meters)) return '—';
  if (meters >= 1000) return `${(meters / 1000).toFixed(2)} km`;
  return `${Math.round(meters)} m`;
}

export const KNOWN_GPS_STATUSES = new Set([
  'captured_high_accuracy',
  'captured_coarse_or_fused',
  'permission_denied',
  'signal_unavailable',
  'timeout',
  'not_supported',
  'skipped_by_user',
  'disabled_by_policy',
]);

export function formatGpsStatusLabel(
  t: (key: string) => string,
  status?: string | null
): string {
  if (!status) return '—';
  if (KNOWN_GPS_STATUSES.has(status)) {
    return t(`gps.statuses.${status}`);
  }
  return status;
}
