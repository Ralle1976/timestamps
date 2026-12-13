/**
 * OsmPinPickerModal — Interaktiver OpenStreetMap Standort-Picker.
 * Unterstuetzt Adresssuche (Nominatim Proxy), Click/Drag zur Feinjustierung
 * (z. B. Lieferparkplatz Hinterhof) sowie Doppelklick fuer sofortige Uebernahme.
 */
import React, { useEffect, useRef, useState } from 'react';
import type L from 'leaflet';
import toast from 'react-hot-toast';
import { Check, Crosshair, MapPin, Maximize2, Minimize2, Search, X } from 'lucide-react';
import { Button } from '../common';
import { useI18n } from '../../i18n';
import { geocodeAddress, getErrorMessage } from '../../services';
import type { GeocodeResultItem } from '../../types';
import {
  createSitePinIcon,
  DEFAULT_MAP_CENTER,
  OSM_ATTRIBUTION,
  OSM_TILE_URL,
  ZONE_COLORS,
} from '../gps/osmUtils';

export interface OsmPinSelection {
  name: string;
  adresse: string;
  lat: number;
  lng: number;
  radius_green_m: number | null;
  radius_yellow_m: number | null;
  is_primary: boolean;
}

interface OsmPinPickerModalProps {
  isOpen: boolean;
  initial?: Partial<OsmPinSelection>;
  defaultGreenM?: number;
  defaultYellowM?: number;
  onClose: () => void;
  onConfirm: (selection: OsmPinSelection) => void | Promise<void>;
}

export const OsmPinPickerModal: React.FC<OsmPinPickerModalProps> = ({
  isOpen,
  initial,
  defaultGreenM = 100,
  defaultYellowM = 300,
  onClose,
  onConfirm,
}) => {
  const { t } = useI18n();
  const mapContainerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const markerRef = useRef<L.Marker | null>(null);
  const greenCircleRef = useRef<L.Circle | null>(null);
  const yellowCircleRef = useRef<L.Circle | null>(null);

  const [name, setName] = useState(initial?.name || 'Haupteingang');
  const [adresse, setAdresse] = useState(initial?.adresse || '');
  const [lat, setLat] = useState<number>(initial?.lat ?? DEFAULT_MAP_CENTER[0]);
  const [lng, setLng] = useState<number>(initial?.lng ?? DEFAULT_MAP_CENTER[1]);
  const [customGreen, setCustomGreen] = useState<string>(
    initial?.radius_green_m != null ? String(initial.radius_green_m) : ''
  );
  const [customYellow, setCustomYellow] = useState<string>(
    initial?.radius_yellow_m != null ? String(initial.radius_yellow_m) : ''
  );
  const [isPrimary, setIsPrimary] = useState<boolean>(initial?.is_primary ?? true);
  const [hits, setHits] = useState<GeocodeResultItem[]>([]);
  const [searching, setSearching] = useState(false);
  const [saving, setSaving] = useState(false);
  const [fullscreenMap, setFullscreenMap] = useState(false);
  const savingRef = useRef(false);

  const latestRef = useRef({ name, adresse, customGreen, customYellow, isPrimary });
  latestRef.current = { name, adresse, customGreen, customYellow, isPrimary };

  useEffect(() => {
    if (!isOpen) {
      setFullscreenMap(false);
      return;
    }
    setName(initial?.name || 'Haupteingang');
    setAdresse(initial?.adresse || '');
    setLat(initial?.lat ?? DEFAULT_MAP_CENTER[0]);
    setLng(initial?.lng ?? DEFAULT_MAP_CENTER[1]);
    setCustomGreen(initial?.radius_green_m != null ? String(initial.radius_green_m) : '');
    setCustomYellow(initial?.radius_yellow_m != null ? String(initial.radius_yellow_m) : '');
    setIsPrimary(initial?.is_primary ?? true);
    setHits([]);
  }, [isOpen, initial]);

  const effectiveGreen = customGreen ? Number(customGreen) || defaultGreenM : defaultGreenM;
  const effectiveYellow = customYellow ? Number(customYellow) || defaultYellowM : defaultYellowM;

  const submitPin = async (targetLat: number, targetLng: number) => {
    if (savingRef.current) return;
    const cur = latestRef.current;
    const g = cur.customGreen ? Number(cur.customGreen) : null;
    const y = cur.customYellow ? Number(cur.customYellow) : null;
    if (g != null && y != null && y <= g) {
      toast.error(t('gps.settings.radiiOrderError'));
      return;
    }
    savingRef.current = true;
    setSaving(true);
    try {
      await onConfirm({
        name: cur.name.trim() || 'Standort',
        adresse: cur.adresse.trim(),
        lat: Number(targetLat.toFixed(7)),
        lng: Number(targetLng.toFixed(7)),
        radius_green_m: g,
        radius_yellow_m: y,
        is_primary: cur.isPrimary,
      });
      onClose();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      savingRef.current = false;
      setSaving(false);
    }
  };

  useEffect(() => {
    if (!isOpen || !mapContainerRef.current) return;
    let disposed = false;
    let raf = 0;
    const startLat = initial?.lat ?? DEFAULT_MAP_CENTER[0];
    const startLng = initial?.lng ?? DEFAULT_MAP_CENTER[1];

    void (async () => {
      const [{ default: Lmod }] = await Promise.all([
        import('leaflet'),
        import('leaflet/dist/leaflet.css'),
      ]);
      if (disposed || !mapContainerRef.current) return;

      const map = Lmod.map(mapContainerRef.current, {
        doubleClickZoom: false,
        zoomControl: true,
      }).setView([startLat, startLng], 16);

      Lmod.tileLayer(OSM_TILE_URL, {
        attribution: OSM_ATTRIBUTION,
        maxZoom: 19,
      }).addTo(map);

      const yellowCircle = Lmod.circle([startLat, startLng], {
        radius: effectiveYellow,
        color: ZONE_COLORS.yellow,
        fillColor: ZONE_COLORS.yellow,
        fillOpacity: 0.12,
        weight: 2,
      }).addTo(map);

      const greenCircle = Lmod.circle([startLat, startLng], {
        radius: effectiveGreen,
        color: ZONE_COLORS.green,
        fillColor: ZONE_COLORS.green,
        fillOpacity: 0.2,
        weight: 2,
      }).addTo(map);

      const marker = Lmod.marker([startLat, startLng], {
        draggable: true,
        icon: createSitePinIcon(Lmod, true),
      }).addTo(map);

      const syncCoords = (nextLat: number, nextLng: number) => {
        const rLat = Number(nextLat.toFixed(7));
        const rLng = Number(nextLng.toFixed(7));
        setLat(rLat);
        setLng(rLng);
        marker.setLatLng([rLat, rLng]);
        greenCircle.setLatLng([rLat, rLng]);
        yellowCircle.setLatLng([rLat, rLng]);
      };

      marker.on('drag', () => {
        const p = marker.getLatLng();
        greenCircle.setLatLng([p.lat, p.lng]);
        yellowCircle.setLatLng([p.lat, p.lng]);
      });

      marker.on('dragend', () => {
        const p = marker.getLatLng();
        syncCoords(p.lat, p.lng);
      });

      map.on('click', (ev: L.LeafletMouseEvent) => {
        syncCoords(ev.latlng.lat, ev.latlng.lng);
      });

      map.on('dblclick', (ev: L.LeafletMouseEvent) => {
        syncCoords(ev.latlng.lat, ev.latlng.lng);
        void submitPin(ev.latlng.lat, ev.latlng.lng);
      });

      mapRef.current = map;
      markerRef.current = marker;
      greenCircleRef.current = greenCircle;
      yellowCircleRef.current = yellowCircle;

      raf = requestAnimationFrame(() => map.invalidateSize());
    })();

    return () => {
      disposed = true;
      if (raf) cancelAnimationFrame(raf);
      mapRef.current?.remove();
      mapRef.current = null;
      markerRef.current = null;
      greenCircleRef.current = null;
      yellowCircleRef.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isOpen]);

  useEffect(() => {
    markerRef.current?.setLatLng([lat, lng]);
    greenCircleRef.current?.setLatLng([lat, lng]).setRadius(Math.max(10, effectiveGreen));
    yellowCircleRef.current?.setLatLng([lat, lng]).setRadius(Math.max(20, effectiveYellow));
  }, [lat, lng, effectiveGreen, effectiveYellow]);

  useEffect(() => {
    if (!isOpen) return;
    const tId = window.setTimeout(() => mapRef.current?.invalidateSize(), 60);
    if (!fullscreenMap) return () => window.clearTimeout(tId);
    const onKey = (ev: KeyboardEvent) => {
      if (ev.key === 'Escape') setFullscreenMap(false);
    };
    window.addEventListener('keydown', onKey);
    return () => {
      window.clearTimeout(tId);
      window.removeEventListener('keydown', onKey);
    };
  }, [fullscreenMap, isOpen]);

  const handleSearch = async () => {
    const q = adresse.trim();
    if (q.length < 3) {
      toast.error(t('gps.picker.minQueryError'));
      return;
    }
    setSearching(true);
    try {
      const res = await geocodeAddress(q, 5);
      setHits(res.results);
      if (!res.service_reachable && res.message) {
        toast.error(res.message);
      } else if (res.results.length === 0) {
        toast(t('gps.picker.noHits'));
      } else {
        const first = res.results[0];
        setLat(Number(first.lat.toFixed(7)));
        setLng(Number(first.lng.toFixed(7)));
        mapRef.current?.setView([first.lat, first.lng], 17);
      }
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setSearching(false);
    }
  };

  if (!isOpen) return null;

  return (
    <div
      className="fixed inset-0 z-[60] flex items-center justify-center bg-black/55 p-3 sm:p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="osm-picker-title"
    >
      <div
        className={
          fullscreenMap
            ? 'flex h-[94vh] w-full max-w-[96vw] flex-col overflow-hidden rounded-lg border border-ink-border bg-surface text-ink'
            : 'flex max-h-[92vh] w-full max-w-4xl flex-col overflow-hidden rounded-lg border border-ink-border bg-surface text-ink'
        }
      >
        <div className="flex items-center justify-between border-b border-ink-border px-4 py-3">
          <div className="flex items-center gap-2">
            <MapPin className="h-5 w-5 text-primary-600" aria-hidden="true" />
            <h2 id="osm-picker-title" className="text-base font-semibold">
              {t('gps.picker.title')}
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label={t('common.close')}
            className="inline-flex min-h-[44px] min-w-[44px] items-center justify-center rounded-md text-ink-muted hover:bg-surface-sunken"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        <div className="space-y-3 overflow-y-auto p-4">
          {/* Address search */}
          <div className="flex flex-col gap-2 sm:flex-row">
            <div className="flex-1">
              <label htmlFor="osm-addr-search" className="sr-only">
                {t('gps.picker.addressLabel')}
              </label>
              <input
                id="osm-addr-search"
                data-testid="osm-address-input"
                type="text"
                value={adresse}
                onChange={(e) => setAdresse(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') {
                    e.preventDefault();
                    void handleSearch();
                  }
                }}
                placeholder={t('gps.picker.addressPlaceholder')}
                className="min-h-[44px] w-full rounded-md border border-ink-strong bg-surface px-3 py-2 text-sm text-ink"
              />
            </div>
            <Button
              variant="secondary"
              onClick={() => void handleSearch()}
              isLoading={searching}
              data-testid="osm-search-btn"
              className="min-h-[44px]"
            >
              <Search className="me-1.5 h-4 w-4" aria-hidden="true" />
              {t('gps.picker.searchBtn')}
            </Button>
          </div>

          {hits.length > 0 && (
            <div className="max-h-32 overflow-y-auto rounded-md border border-ink-border bg-surface-sunken p-1.5 text-xs">
              {hits.map((hit, idx) => (
                <button
                  key={`${hit.lat}-${hit.lng}-${idx}`}
                  type="button"
                  onClick={() => {
                    setAdresse(hit.display_name);
                    setLat(Number(hit.lat.toFixed(7)));
                    setLng(Number(hit.lng.toFixed(7)));
                    mapRef.current?.setView([hit.lat, hit.lng], 17);
                  }}
                  className="flex min-h-[36px] w-full items-center gap-2 rounded px-2 py-1 text-start text-ink hover:bg-surface"
                >
                  <Crosshair className="h-3.5 w-3.5 shrink-0 text-primary-600" aria-hidden="true" />
                  <span className="truncate">{hit.display_name}</span>
                </button>
              ))}
            </div>
          )}

          {/* Interactive Leaflet Map + Fullscreen Toggle */}
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
            <div className="flex flex-wrap items-center gap-2 text-[11px] text-ink-muted">
              <span className="inline-flex items-center gap-1 rounded border border-success-600/30 bg-success-50 px-2 py-0.5 font-medium text-success-600">
                <span className="h-2 w-2 rounded-full bg-success-600" />
                {t('gps.standorte.legendGreen', { m: effectiveGreen })}
              </span>
              <span className="inline-flex items-center gap-1 rounded border border-warning-600/30 bg-warning-50 px-2 py-0.5 font-medium text-warning-600">
                <span className="h-2 w-2 rounded-full bg-warning-600" />
                {t('gps.standorte.legendYellow', { m: effectiveYellow })}
              </span>
              <span className="inline-flex items-center gap-1 rounded border border-danger-600/30 bg-danger-50 px-2 py-0.5 font-medium text-danger-600">
                <span className="h-2 w-2 rounded-full bg-danger-600" />
                {t('gps.standorte.legendRed', { m: effectiveYellow })}
              </span>
            </div>
            <button
              type="button"
              onClick={() => setFullscreenMap((v) => !v)}
              data-testid="osm-picker-fullscreen-btn"
              className="inline-flex min-h-[34px] items-center gap-1.5 rounded border border-ink-border bg-surface-sunken px-2.5 py-1 text-xs font-medium text-ink hover:bg-primary-50"
            >
              {fullscreenMap ? (
                <>
                  <Minimize2 className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>{t('gps.picker.fullscreenClose')}</span>
                </>
              ) : (
                <>
                  <Maximize2 className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>{t('gps.picker.fullscreenOpen')}</span>
                </>
              )}
            </button>
          </div>

          <div
            className={
              fullscreenMap
                ? 'relative z-0 isolate h-[58vh] w-full overflow-hidden rounded-md border border-ink-strong'
                : 'relative z-0 isolate h-64 w-full overflow-hidden rounded-md border border-ink-strong sm:h-80 lg:h-[420px]'
            }
          >
            <div
              ref={mapContainerRef}
              data-testid="osm-picker-map"
              className="h-full w-full"
            />
          </div>

          <p className="text-xs text-ink-muted">{t('gps.picker.interactionHint')}</p>

          {/* Pin metadata & optional custom radii */}
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label htmlFor="osm-pin-name" className="block text-xs font-medium text-ink">
                {t('gps.picker.pinNameLabel')}
              </label>
              <input
                id="osm-pin-name"
                data-testid="osm-pin-name-input"
                type="text"
                value={name}
                onChange={(e) => setName(e.target.value)}
                maxLength={120}
                className="mt-1 min-h-[40px] w-full rounded-md border border-ink-strong bg-surface px-3 py-1.5 text-sm text-ink"
              />
            </div>

            <div className="flex items-end">
              <label className="flex min-h-[40px] cursor-pointer items-center gap-2 text-xs font-medium text-ink">
                <input
                  type="checkbox"
                  checked={isPrimary}
                  onChange={(e) => setIsPrimary(e.target.checked)}
                  className="h-4 w-4 rounded border-ink-strong text-primary-600"
                />
                <span>{t('gps.picker.isPrimaryLabel')}</span>
              </label>
            </div>

            <div>
              <label htmlFor="osm-pin-green" className="block text-xs font-medium text-ink">
                {t('gps.picker.customGreenLabel', { defaultM: defaultGreenM })}
              </label>
              <input
                id="osm-pin-green"
                type="number"
                min={10}
                max={50000}
                value={customGreen}
                placeholder={String(defaultGreenM)}
                onChange={(e) => setCustomGreen(e.target.value)}
                className="mt-1 min-h-[40px] w-full rounded-md border border-ink-strong bg-surface px-3 py-1.5 text-sm tabular-nums text-ink"
              />
            </div>

            <div>
              <label htmlFor="osm-pin-yellow" className="block text-xs font-medium text-ink">
                {t('gps.picker.customYellowLabel', { defaultM: defaultYellowM })}
              </label>
              <input
                id="osm-pin-yellow"
                type="number"
                min={20}
                max={50000}
                value={customYellow}
                placeholder={String(defaultYellowM)}
                onChange={(e) => setCustomYellow(e.target.value)}
                className="mt-1 min-h-[40px] w-full rounded-md border border-ink-strong bg-surface px-3 py-1.5 text-sm tabular-nums text-ink"
              />
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-ink-border bg-surface-sunken px-3 py-2 text-xs tabular-nums text-ink-muted">
            <span>
              WGS84: <strong className="text-ink">{lat.toFixed(6)}, {lng.toFixed(6)}</strong>
            </span>
            <span>
              {t('gps.picker.ringSummary', { green: effectiveGreen, yellow: effectiveYellow })}
            </span>
          </div>
        </div>

        <div className="flex justify-end gap-2 border-t border-ink-border px-4 py-3">
          <Button variant="ghost" onClick={onClose} disabled={saving} className="min-h-[44px]">
            {t('common.cancel')}
          </Button>
          <Button
            variant="primary"
            onClick={() => void submitPin(lat, lng)}
            isLoading={saving}
            data-testid="osm-picker-confirm"
            className="min-h-[44px]"
          >
            <Check className="me-1.5 h-4 w-4" aria-hidden="true" />
            {t('gps.picker.confirmBtn')}
          </Button>
        </div>
      </div>
    </div>
  );
};
