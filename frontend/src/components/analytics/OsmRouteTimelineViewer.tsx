/**
 * OsmRouteTimelineViewer — Arbeitgeber-/Schicht-Wegpunkt- & OpenStreetMap-Auswertung.
 * Synchronisierte Liste (Start, Auftragswechsel, Pause, Ende) links neben
 * OpenStreetMap-Karte rechts mit Route, Gruen/Gelb/Rot-Auftragszonen,
 * halbtransparenten Genauigkeitskreisen (±accuracy_m) und Fused-Warnhinweis.
 */
import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import type L from 'leaflet';
import {
  AlertTriangle,
  Calendar,
  CheckCircle2,
  Compass,
  HelpCircle,
  Lock,
  MapPin,
  Maximize2,
  Minimize2,
  Navigation,
  RefreshCw,
  Route,
  User,
  XCircle,
} from 'lucide-react';
import { Button, Card, CardContent, CardHeader, CardTitle, ErrorBanner, Spinner } from '../common';
import { TimezoneBadge } from '../time/TimezoneBadge';
import { useAuth } from '../../hooks';
import { useI18n } from '../../i18n';
import { fetchSchichtAuswertung, fetchZeitkarte, getErrorMessage } from '../../services';
import type { GpsSchichtAuswertung, GpsWegpunktItem } from '../../types';
import { toDateString } from '../../utils';
import {
  createSitePinIcon,
  createWaypointIcon,
  DEFAULT_MAP_CENTER,
  formatDistanceLabel,
  formatGpsStatusLabel,
  getZoneVisualMeta,
  OSM_ATTRIBUTION,
  OSM_TILE_URL,
  ZONE_COLORS,
} from '../gps/osmUtils';
import { safeArray, safeNumber, useGuardedRequest } from './analyticsPanelGuards';

interface EmployeeOption {
  user_id: string;
  name: string;
  personalnummer?: string | null;
}

interface OsmRouteTimelineViewerProps {
  initialUserId?: string;
  initialDaten?: GpsSchichtAuswertung | null;
}

function zoneIcon(symbol: string) {
  switch (symbol) {
    case 'OK':
      return <CheckCircle2 className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />;
    case 'WARN':
      return <AlertTriangle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />;
    case 'OUT':
      return <XCircle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />;
    case 'ACC':
      return <Compass className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />;
    default:
      return <HelpCircle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />;
  }
}

export const OsmRouteTimelineViewer: React.FC<OsmRouteTimelineViewerProps> = ({
  initialUserId,
  initialDaten,
}) => {
  const { user, isAdmin, isKolonnenführer, canStampTime } = useAuth();
  const { t, locale } = useI18n();
  const canPickOther = isAdmin || isKolonnenführer;

  const todayStr = useMemo(() => toDateString(new Date()), []);
  const [employees, setEmployees] = useState<EmployeeOption[]>([]);
  const [userId, setUserId] = useState<string>(initialUserId || user?.id || '');
  const [vonDatum, setVonDatum] = useState<string>(todayStr);
  const [bisDatum, setBisDatum] = useState<string>(todayStr);

  const [data, setData] = useState<GpsSchichtAuswertung | null>(initialDaten ?? null);
  const [loading, setLoading] = useState(initialDaten === undefined);
  const [error, setError] = useState<string | null>(null);
  const [selectedWpId, setSelectedWpId] = useState<string | null>(null);
  const [fullscreenMap, setFullscreenMap] = useState(false);

  const mapBoxRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const boundsRef = useRef<L.LatLngExpression[]>([]);
  const wpMarkersRef = useRef<Record<string, L.Marker>>({});
  const accCirclesRef = useRef<Record<string, L.Circle>>({});
  const runRouteGuarded = useGuardedRequest();

  useEffect(() => {
    let active = true;
    const controller = new AbortController();
    fetchZeitkarte({ zeitraum: 'woche', stichtag: todayStr }, { signal: controller.signal })
      .then((res) => {
        if (!active) return;
        const list = safeArray(res?.auswaehlbare_mitarbeiter);
        setEmployees(list);
        if (!initialUserId && list.length > 0) {
          const preferOther = !canStampTime
            ? list.find((m) => m.user_id !== user?.id) ?? list[0]
            : list[0];
          setUserId((prev) => {
            if (!canStampTime && prev === user?.id && preferOther) {
              return preferOther.user_id;
            }
            return prev && list.some((m) => m.user_id === prev) ? prev : preferOther.user_id;
          });
        }
      })
      .catch(() => {
        // Fallback: falls Mitarbeiterliste nicht ladbar, bleibt eigener userId aktiv
      });
    return () => {
      active = false;
      controller.abort();
    };
  }, [canStampTime, initialUserId, todayStr, user?.id]);

  const loadRoute = useCallback(
    () =>
      runRouteGuarded(
        (signal) =>
          fetchSchichtAuswertung(
            {
              user_id: userId || undefined,
              von_datum: vonDatum,
              bis_datum: bisDatum,
            },
            { signal },
          ),
        {
          onStart: () => {
            setLoading(true);
            setError(null);
          },
          onSuccess: (res) => {
            const nextData = res && typeof res === 'object' ? res : null;
            setData(nextData);
            const wps = safeArray(nextData?.wegpunkte);
            setSelectedWpId((prev) =>
              prev && wps.some((w) => w.id === prev)
                ? prev
                : wps.find((w) => w.gps_lat != null && w.gps_lng != null)?.id ??
                  wps[0]?.id ??
                  null
            );
          },
          onError: (err) => setError(getErrorMessage(err)),
          onFinally: () => setLoading(false),
        },
      ),
    [runRouteGuarded, userId, vonDatum, bisDatum],
  );

  useEffect(() => {
    if (userId || user?.id) {
      void loadRoute();
    }
  }, [loadRoute, userId, user?.id]);

  // Render / update Leaflet map whenever evaluation changes
  useEffect(() => {
    if (mapRef.current) {
      mapRef.current.remove();
      mapRef.current = null;
    }
    wpMarkersRef.current = {};
    accCirclesRef.current = {};

    if (!mapBoxRef.current || !data || data.gps_redacted) return;

    const allWps = safeArray(data.wegpunkte);
    const allStandorte = safeArray(data.standorte);
    const validWps = allWps.filter(
      (w): w is GpsWegpunktItem & { gps_lat: number; gps_lng: number } =>
        w.gps_lat != null && w.gps_lng != null
    );
    if (validWps.length === 0 && allStandorte.length === 0) return;

    let disposed = false;
    let raf = 0;

    void (async () => {
      const [{ default: Lmod }] = await Promise.all([
        import('leaflet'),
        import('leaflet/dist/leaflet.css'),
      ]);
      if (disposed || !mapBoxRef.current) return;

      const map = Lmod.map(mapBoxRef.current, { zoomControl: true });
      Lmod.tileLayer(OSM_TILE_URL, { attribution: OSM_ATTRIBUTION, maxZoom: 19 }).addTo(map);

      const bounds: L.LatLngExpression[] = [];

      // 1) Order site pins + green/yellow target rings
      for (const s of allStandorte) {
        bounds.push([s.lat, s.lng]);
        Lmod.circle([s.lat, s.lng], {
          radius: s.effective_radius_yellow_m,
          color: ZONE_COLORS.yellow,
          fillColor: ZONE_COLORS.yellow,
          fillOpacity: 0.1,
          weight: 1.5,
        }).addTo(map);
        Lmod.circle([s.lat, s.lng], {
          radius: s.effective_radius_green_m,
          color: ZONE_COLORS.green,
          fillColor: ZONE_COLORS.green,
          fillOpacity: 0.18,
          weight: 1.5,
        }).addTo(map);
        Lmod.marker([s.lat, s.lng], { icon: createSitePinIcon(Lmod, s.is_primary) })
          .bindPopup(
            `<div style="font-size:12px;"><strong>${s.auftrag_name}</strong><br/>${s.name}${
              s.adresse ? `<br/><span style="color:#5E5A50">${s.adresse}</span>` : ''
            }</div>`
          )
          .addTo(map);
      }

      const accentColor =
        typeof document !== 'undefined'
          ? getComputedStyle(document.documentElement).getPropertyValue('--zr-accent').trim() ||
            '#C2410C'
          : '#C2410C';

      // 2) Route polyline between chronological waypoints
      if (validWps.length >= 2) {
        Lmod.polyline(
          validWps.map((w) => [w.gps_lat, w.gps_lng] as [number, number]),
          {
            color: accentColor,
            weight: 3,
            opacity: 0.85,
            dashArray: '6 4',
          }
        ).addTo(map);
      }

      // 3) Translucent ±accuracy_m circles + numbered waypoint markers
      validWps.forEach((wp, idx) => {
        bounds.push([wp.gps_lat, wp.gps_lng]);
        const zoneColor = ZONE_COLORS[wp.gps_zone_status ?? 'unknown'] ?? ZONE_COLORS.unknown;
        const isSelected = wp.id === selectedWpId;

        if (wp.gps_accuracy_m != null && wp.gps_accuracy_m > 0) {
          const circle = Lmod.circle([wp.gps_lat, wp.gps_lng], {
            radius: wp.gps_accuracy_m,
            color: wp.fused_warning ? ZONE_COLORS.uncertain_accuracy : zoneColor,
            fillColor: wp.fused_warning ? ZONE_COLORS.uncertain_accuracy : zoneColor,
            fillOpacity: isSelected ? 0.24 : 0.12,
            weight: isSelected ? 2 : 1,
            dashArray: wp.fused_warning ? '4 4' : undefined,
          }).addTo(map);
          accCirclesRef.current[wp.id] = circle;
        }

        const timeStr = new Date(wp.timestamp).toLocaleTimeString(locale === 'de' ? 'de-DE' : locale, {
          hour: '2-digit',
          minute: '2-digit',
        });
        const marker = Lmod.marker([wp.gps_lat, wp.gps_lng], {
          icon: createWaypointIcon(Lmod, idx + 1, wp.gps_zone_status, isSelected),
        })
          .bindPopup(
            `<div style="font-size:12px;min-width:170px;">
              <strong>#${idx + 1} · ${t(`gps.events.${wp.ereignis_typ}`)} (${timeStr})</strong>
              ${wp.auftrag_name ? `<br/>${wp.auftrag_name}` : ''}
              ${wp.distance_to_target_m != null ? `<br/>Δ ${formatDistanceLabel(wp.distance_to_target_m)}` : ''}
              ${wp.gps_accuracy_m != null ? ` · ±${Math.round(wp.gps_accuracy_m)} m` : ''}
              ${wp.fused_warning ? `<br/><span style="color:${accentColor};font-weight:600;">${t('gps.analytics.fusedWarnings')}</span>` : ''}
            </div>`
          )
          .on('click', () => setSelectedWpId(wp.id))
          .addTo(map);
        wpMarkersRef.current[wp.id] = marker;
      });

      boundsRef.current = bounds;
      if (bounds.length === 1) {
        map.setView(bounds[0], 16);
      } else if (bounds.length > 1) {
        map.fitBounds(bounds as L.LatLngBoundsExpression, { padding: [32, 32], maxZoom: 17 });
      } else {
        map.setView(DEFAULT_MAP_CENTER, 12);
      }

      mapRef.current = map;
      raf = requestAnimationFrame(() => map.invalidateSize());
    })();

    return () => {
      disposed = true;
      if (raf) cancelAnimationFrame(raf);
      boundsRef.current = [];
      mapRef.current?.remove();
      mapRef.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [data, locale]);

  useEffect(() => {
    const map = mapRef.current;
    const tId = window.setTimeout(() => {
      if (!map) return;
      map.invalidateSize();
      if (boundsRef.current.length === 1) {
        map.setView(boundsRef.current[0], 16);
      } else if (boundsRef.current.length > 1) {
        map.fitBounds(boundsRef.current as L.LatLngBoundsExpression, { padding: [32, 32], maxZoom: 17 });
      }
    }, 60);
    if (!fullscreenMap) return () => window.clearTimeout(tId);
    const onKey = (ev: KeyboardEvent) => {
      if (ev.key === 'Escape') setFullscreenMap(false);
    };
    window.addEventListener('keydown', onKey);
    return () => {
      window.clearTimeout(tId);
      window.removeEventListener('keydown', onKey);
    };
  }, [fullscreenMap]);

  // Pan/open popup when user clicks a timeline item on the left
  useEffect(() => {
    if (!selectedWpId || !mapRef.current || !data || data.gps_redacted) return;
    const wp = safeArray(data.wegpunkte).find((w) => w.id === selectedWpId);
    if (wp && wp.gps_lat != null && wp.gps_lng != null) {
      mapRef.current.panTo([wp.gps_lat, wp.gps_lng]);
      wpMarkersRef.current[selectedWpId]?.openPopup();
    }
    Object.entries(accCirclesRef.current).forEach(([id, c]) => {
      c.setStyle({
        fillOpacity: id === selectedWpId ? 0.25 : 0.11,
        weight: id === selectedWpId ? 2 : 1,
      });
    });
  }, [selectedWpId, data]);

  const shiftRange = (daysBack: number) => {
    const end = new Date();
    const start = new Date();
    start.setDate(end.getDate() - daysBack);
    setVonDatum(toDateString(start));
    setBisDatum(toDateString(end));
  };

  return (
    <div className="space-y-4" data-testid="osm-route-timeline-viewer">
      {/* Filter Toolbar */}
      <Card>
        <CardContent className="pt-4">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <div className="flex flex-wrap items-end gap-3">
              {canPickOther && employees.length > 0 && (
                <div>
                  <label htmlFor="gps-emp-select" className="block text-xs font-medium text-ink-muted">
                    <User className="me-1 inline h-3.5 w-3.5" aria-hidden="true" />
                    {t('gps.analytics.employeeLabel')}
                  </label>
                  <select
                    id="gps-emp-select"
                    data-testid="gps-emp-select"
                    value={userId}
                    onChange={(e) => setUserId(e.target.value)}
                    className="mt-1 min-h-[40px] rounded-md border border-ink-strong bg-surface px-2.5 py-1.5 text-sm text-ink"
                  >
                    {employees.map((m) => (
                      <option key={m.user_id} value={m.user_id}>
                        {m.name}
                        {m.personalnummer ? ` (#${m.personalnummer})` : ''}
                      </option>
                    ))}
                  </select>
                </div>
              )}

              <div>
                <label htmlFor="gps-von-date" className="block text-xs font-medium text-ink-muted">
                  <Calendar className="me-1 inline h-3.5 w-3.5" aria-hidden="true" />
                  {t('gps.analytics.fromDate')}
                </label>
                <input
                  id="gps-von-date"
                  type="date"
                  value={vonDatum}
                  onChange={(e) => setVonDatum(e.target.value)}
                  className="mt-1 min-h-[40px] rounded-md border border-ink-strong bg-surface px-2.5 py-1.5 text-sm tabular-nums text-ink"
                />
              </div>

              <div>
                <label htmlFor="gps-bis-date" className="block text-xs font-medium text-ink-muted">
                  {t('gps.analytics.toDate')}
                </label>
                <input
                  id="gps-bis-date"
                  type="date"
                  value={bisDatum}
                  onChange={(e) => setBisDatum(e.target.value)}
                  className="mt-1 min-h-[40px] rounded-md border border-ink-strong bg-surface px-2.5 py-1.5 text-sm tabular-nums text-ink"
                />
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <Button size="sm" variant="secondary" onClick={() => shiftRange(0)}>
                {t('gps.analytics.todayBtn')}
              </Button>
              <Button size="sm" variant="secondary" onClick={() => shiftRange(6)}>
                {t('gps.analytics.weekBtn')}
              </Button>
              <Button
                size="sm"
                variant="primary"
                onClick={() => void loadRoute()}
                isLoading={loading}
              >
                <RefreshCw className="me-1.5 h-3.5 w-3.5" aria-hidden="true" />
                {t('gps.analytics.loadBtn')}
              </Button>
            </div>
          </div>
        </CardContent>
      </Card>

      <ErrorBanner message={error} />

      {loading && !data ? (
        <Card>
          <CardContent className="py-10">
            <Spinner size="md" />
          </CardContent>
        </Card>
      ) : data ? (
        (() => {
          const wegpunkte = safeArray(data.wegpunkte);
          const standorte = safeArray(data.standorte);
          const zoneSummary = data.zone_summary ?? {};
          const hasMapGeometry =
            wegpunkte.some((w) => w.gps_lat != null && w.gps_lng != null) || standorte.length > 0;
          const fusedCount = safeNumber(data.fused_warning_count);
          const maxAcc = safeNumber(data.max_accuracy_m);
          const greenRadius = safeNumber(data.default_radius_green_m);
          const yellowRadius = safeNumber(data.default_radius_yellow_m);

          return (
            <>
              {(!data.gps_addon_aktiv || data.gps_modus === 'aus') && (
                <div className="flex items-start gap-2.5 rounded-lg border border-ink-border bg-surface-sunken px-4 py-3 text-xs text-ink">
                  <MapPin className="mt-0.5 h-4 w-4 shrink-0 text-ink-muted" aria-hidden="true" />
                  <div>
                    <div className="font-semibold">{t('gps.analytics.addonDisabledTitle')}</div>
                    <p className="mt-0.5 text-ink-muted">{t('gps.analytics.addonDisabledBody')}</p>
                  </div>
                </div>
              )}

              {data.gps_redacted && (
                <div
                  data-testid="gps-redacted-banner"
                  className="flex items-start gap-2.5 rounded-lg border border-warning-600/30 bg-warning-50 px-4 py-3 text-xs text-warning-600"
                >
                  <Lock className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                  <div>
                    <div className="font-semibold">{t('gps.analytics.redactedTitle')}</div>
                    <p className="mt-0.5">{t('gps.analytics.redactedBody')}</p>
                  </div>
                </div>
              )}

              {fusedCount > 0 && !data.gps_redacted && (
                <div
                  data-testid="gps-fused-warning-banner"
                  className="flex items-start gap-2.5 rounded-lg border border-primary-600/30 bg-primary-50 px-4 py-3 text-xs text-primary-ink"
                >
                  <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                  <div>
                    <div className="font-semibold">
                      {t('gps.analytics.fusedBannerTitle', { count: fusedCount })}
                    </div>
                    <p className="mt-0.5">{t('gps.analytics.fusedBannerBody', { maxAcc })}</p>
                  </div>
                </div>
              )}

              {/* KPI Summary Strip */}
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                <Card>
                  <CardContent className="py-3">
                    <div className="text-xs font-medium text-ink-muted">
                      {t('gps.analytics.waypointsCount')}
                    </div>
                    <div className="mt-1 text-2xl font-semibold tabular-nums text-ink">
                      {wegpunkte.length}
                    </div>
                  </CardContent>
                </Card>
                <Card>
                  <CardContent className="py-3">
                    <div className="text-xs font-medium text-ink-muted">
                      <Route className="me-1 inline h-3.5 w-3.5 text-primary-ink" aria-hidden="true" />
                      {t('gps.analytics.routeDistance')}
                    </div>
                    <div className="mt-1 text-2xl font-semibold tabular-nums text-ink">
                      {data.gps_redacted ? '—' : formatDistanceLabel(data.total_route_distance_m)}
                    </div>
                  </CardContent>
                </Card>
                <Card>
                  <CardContent className="py-3">
                    <div className="text-xs font-medium text-ink-muted">
                      {t('gps.analytics.fusedWarnings')}
                    </div>
                    <div className="mt-1 flex flex-wrap items-center gap-2">
                      <span className="text-2xl font-semibold tabular-nums text-ink">
                        {fusedCount}
                      </span>
                      <span className="text-xs tabular-nums text-success-600">
                        OK: {safeNumber(zoneSummary.green)}
                      </span>
                      <span className="text-xs tabular-nums text-warning-600">
                        {safeNumber(zoneSummary.yellow)}
                      </span>
                    </div>
                  </CardContent>
                </Card>
              </div>

              {/* Synchronized Timeline + OpenStreetMap */}
              <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
                {/* Timeline Left */}
                <Card className="lg:col-span-5">
                  <CardHeader>
                    <div className="flex items-center gap-2">
                      <Navigation className="h-4 w-4 text-primary-ink" aria-hidden="true" />
                      <CardTitle className="text-base">{data.user_name ?? '–'}</CardTitle>
                    </div>
                  </CardHeader>
                  <CardContent>
                    {wegpunkte.length === 0 ? (
                      <p className="text-sm text-ink-muted">{t('gps.analytics.emptyWaypoints')}</p>
                    ) : (
                      <ol className="max-h-[480px] space-y-2.5 overflow-y-auto pe-1">
                        {wegpunkte.map((wp, idx) => {
                          const zMeta = getZoneVisualMeta(wp.gps_zone_status);
                          const isSel = wp.id === selectedWpId;
                          const timeStr = new Date(wp.timestamp).toLocaleString(
                            locale === 'de' ? 'de-DE' : locale,
                            { dateStyle: 'short', timeStyle: 'short' }
                          );
                          return (
                            <li key={wp.id}>
                              <button
                                type="button"
                                onClick={() => setSelectedWpId(wp.id)}
                                data-testid={`gps-waypoint-${wp.id}`}
                                className={
                                  'w-full rounded-md border p-3 text-start transition-colors ' +
                                  (isSel
                                    ? 'border-primary-600 bg-primary-50/60'
                                    : 'border-ink-border bg-surface hover:bg-surface-sunken')
                                }
                              >
                                <div className="flex flex-wrap items-center justify-between gap-2">
                                  <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-ink">
                                    <span className="inline-flex h-5 w-5 items-center justify-center rounded-full bg-ink text-[11px] tabular-nums text-surface">
                                      {idx + 1}
                                    </span>
                                    <span>{t(`gps.events.${wp.ereignis_typ}`)}</span>
                                  </span>
                                  <div className="flex flex-wrap items-center gap-1.5">
                                    <span className="text-[11px] tabular-nums text-ink-muted">
                                      {timeStr}
                                    </span>
                                    <TimezoneBadge
                                      timezone={wp.event_timezone}
                                      timestamp={wp.timestamp}
                                      showDomestic={wp.quelle === 'zeiteintrag'}
                                      compact
                                    />
                                  </div>
                                </div>

                                {wp.auftrag_name && (
                                  <div className="mt-1 text-xs font-medium text-ink">
                                    {wp.auftrag_name}
                                    {wp.matched_standort_name ? ` · ${wp.matched_standort_name}` : ''}
                                  </div>
                                )}

                                <div className="mt-2 flex flex-wrap items-center gap-1.5 text-[11px]">
                                  <span
                                    className={
                                      'inline-flex items-center gap-1 rounded border px-1.5 py-0.5 font-semibold ' +
                                      zMeta.badgeClass
                                    }
                                  >
                                    {zoneIcon(zMeta.symbol)}
                                    <span>{t(zMeta.key)}</span>
                                  </span>

                                  {wp.gps_accuracy_m != null && !wp.gps_redacted && (
                                    <span className="rounded border border-ink-border bg-surface-sunken px-1.5 py-0.5 tabular-nums text-ink-muted">
                                      {t('gps.analytics.accuracyLabel', { acc: Math.round(wp.gps_accuracy_m) })}
                                    </span>
                                  )}

                                  {wp.distance_to_target_m != null && !wp.gps_redacted && (
                                    <span className="rounded border border-ink-border bg-surface-sunken px-1.5 py-0.5 tabular-nums text-ink-muted">
                                      {t('gps.analytics.distanceToSiteLabel', {
                                        dist: formatDistanceLabel(wp.distance_to_target_m),
                                      })}
                                    </span>
                                  )}

                                  {wp.gps_platform && (
                                    <span className="rounded border border-ink-border bg-surface px-1.5 py-0.5 text-ink-muted">
                                      {t(`gps.platforms.${wp.gps_platform}`)}
                                    </span>
                                  )}
                                </div>

                                {wp.gps_status && (
                                  <div className="mt-1 text-[11px] text-ink-muted">
                                    {formatGpsStatusLabel(t, wp.gps_status)}
                                    {wp.gps_source_hint ? ` · ${t(`gps.sources.${wp.gps_source_hint}`)}` : ''}
                                  </div>
                                )}
                              </button>
                            </li>
                          );
                        })}
                      </ol>
                    )}
                  </CardContent>
                </Card>

                {/* OpenStreetMap Right */}
                <Card
                  className={
                    fullscreenMap
                      ? 'fixed inset-0 z-[1200] !mt-0 flex flex-col overflow-hidden rounded-none border-0 bg-surface'
                      : 'lg:col-span-7'
                  }
                >
                  <CardHeader>
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <CardTitle className="text-base">{t('gps.analytics.title')}</CardTitle>
                      <div className="flex flex-wrap items-center gap-2 text-[11px] text-ink-muted">
                        <span className="inline-flex items-center gap-1 rounded border border-success-600/30 bg-success-50 px-1.5 py-0.5 text-success-600">
                          <span className="h-2 w-2 rounded-full bg-success-600" />
                          {t('gps.analytics.legendGreen', { m: greenRadius })}
                        </span>
                        <span className="inline-flex items-center gap-1 rounded border border-warning-600/30 bg-warning-50 px-1.5 py-0.5 text-warning-600">
                          <span className="h-2 w-2 rounded-full bg-warning-600" />
                          {t('gps.analytics.legendYellow', { m: yellowRadius })}
                        </span>
                        <span className="inline-flex items-center gap-1 rounded border border-danger-600/30 bg-danger-50 px-1.5 py-0.5 text-danger-600">
                          <span className="h-2 w-2 rounded-full bg-danger-600" />
                          {t('gps.analytics.legendRed', { m: yellowRadius })}
                        </span>
                        <span className="inline-flex items-center gap-1 rounded border border-primary-600/30 bg-primary-50 px-1.5 py-0.5 text-primary-ink">
                          <span className="h-2 w-2 rounded-full bg-primary-600" />
                          {t('gps.analytics.legendUncertain', { m: maxAcc })}
                        </span>
                        {!data.gps_redacted && hasMapGeometry && (
                          <button
                            type="button"
                            onClick={() => setFullscreenMap((v) => !v)}
                            data-testid="route-map-fullscreen-btn"
                            className="inline-flex min-h-[32px] items-center gap-1 rounded border border-ink-border bg-surface-sunken px-2 py-1 text-xs font-medium text-ink hover:bg-primary-50"
                          >
                            {fullscreenMap ? (
                              <>
                                <Minimize2 className="h-3.5 w-3.5" aria-hidden="true" />
                                <span>{t('gps.analytics.fullscreenClose')}</span>
                              </>
                            ) : (
                              <>
                                <Maximize2 className="h-3.5 w-3.5" aria-hidden="true" />
                                <span>{t('gps.analytics.fullscreenOpen')}</span>
                              </>
                            )}
                          </button>
                        )}
                      </div>
                    </div>
                  </CardHeader>
                  <CardContent className={fullscreenMap ? 'flex flex-1 flex-col' : undefined}>
                    {data.gps_redacted ? (
                      <div className="flex h-[440px] items-center justify-center rounded-md border border-dashed border-ink-border bg-surface-sunken p-6 text-center text-sm text-ink-muted">
                        <div>
                          <Lock className="mx-auto mb-2 h-6 w-6 text-warning-600" aria-hidden="true" />
                          <p>{t('gps.analytics.redactedBody')}</p>
                        </div>
                      </div>
                    ) : hasMapGeometry ? (
                      <div
                        className={
                          fullscreenMap
                            ? 'relative z-0 isolate min-h-[70vh] flex-1 overflow-hidden rounded-md border border-ink-strong'
                            : 'relative z-0 isolate h-[480px] w-full overflow-hidden rounded-md border border-ink-strong'
                        }
                      >
                        <div
                          ref={mapBoxRef}
                          data-testid="osm-route-map"
                          className="h-full w-full"
                        />
                      </div>
                    ) : (
                      <div className="flex h-[440px] items-center justify-center rounded-md border border-dashed border-ink-border bg-surface-sunken p-6 text-center text-sm text-ink-muted">
                        {t('gps.analytics.mapEmptyHint')}
                      </div>
                    )}
                  </CardContent>
                </Card>
              </div>
            </>
          );
        })()
      ) : null}
    </div>
  );
};
