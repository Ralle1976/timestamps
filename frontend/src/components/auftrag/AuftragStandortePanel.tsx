/**
 * AuftragStandortePanel — Verwaltet 1..N OpenStreetMap-Standorte eines Auftrags
 * (z. B. Haupteingang + Lieferparkplatz Hinterhof) inkl. kompakter Karten-Vorschau.
 */
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import type L from 'leaflet';
import toast from 'react-hot-toast';
import { Check, Edit2, MapPin, Maximize2, Minimize2, Plus, Sliders, Star, Trash2, X } from 'lucide-react';
import { Button, Spinner } from '../common';
import { useI18n } from '../../i18n';
import {
  createAuftragStandort,
  deleteAuftragStandort,
  fetchGpsPolicy,
  getErrorMessage,
  listAuftragStandorte,
  updateAuftragStandort,
} from '../../services';
import type { AuftragStandort, GpsPolicy } from '../../types';
import { createSitePinIcon, OSM_ATTRIBUTION, OSM_TILE_URL, ZONE_COLORS } from '../gps/osmUtils';
import { OsmPinPickerModal, type OsmPinSelection } from './OsmPinPickerModal';

interface AuftragStandortePanelProps {
  auftragId: string;
  defaultAdresse?: string | null;
  kannBearbeiten: boolean;
  onChanged?: () => void | Promise<void>;
}

export const AuftragStandortePanel: React.FC<AuftragStandortePanelProps> = ({
  auftragId,
  defaultAdresse,
  kannBearbeiten,
  onChanged,
}) => {
  const { t } = useI18n();
  const [standorte, setStandorte] = useState<AuftragStandort[]>([]);
  const [policy, setPolicy] = useState<GpsPolicy | null>(null);
  const [loading, setLoading] = useState(true);
  const [pickerOpen, setPickerOpen] = useState(false);
  const [editingPin, setEditingPin] = useState<AuftragStandort | null>(null);
  const [fullscreenMap, setFullscreenMap] = useState(false);
  const [editingRadiiId, setEditingRadiiId] = useState<string | null>(null);
  const [draftGreen, setDraftGreen] = useState('');
  const [draftYellow, setDraftYellow] = useState('');
  const [savingRadii, setSavingRadii] = useState(false);

  const previewRef = useRef<HTMLDivElement | null>(null);
  const previewMapRef = useRef<L.Map | null>(null);
  const boundsRef = useRef<L.LatLngExpression[]>([]);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [rows, pol] = await Promise.all([
        listAuftragStandorte(auftragId),
        fetchGpsPolicy().catch(() => null),
      ]);
      setStandorte(rows);
      setPolicy(pol);
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [auftragId]);

  useEffect(() => {
    void load();
  }, [load]);

  const defGreen = policy?.default_radius_green_m ?? 100;
  const defYellow = policy?.default_radius_yellow_m ?? 300;
  const maxAccuracy = policy?.max_accuracy_m ?? 150;

  const fitMapBounds = useCallback((map: L.Map, bounds: L.LatLngExpression[]) => {
    if (bounds.length === 1) {
      map.setView(bounds[0], 16);
    } else if (bounds.length > 1) {
      map.fitBounds(bounds as L.LatLngBoundsExpression, { padding: [28, 28], maxZoom: 16 });
    }
  }, []);

  useEffect(() => {
    if (previewMapRef.current) {
      previewMapRef.current.remove();
      previewMapRef.current = null;
    }
    boundsRef.current = [];
    if (!previewRef.current || standorte.length === 0) return;
    let disposed = false;

    void (async () => {
      const [{ default: Lmod }] = await Promise.all([
        import('leaflet'),
        import('leaflet/dist/leaflet.css'),
      ]);
      if (disposed || !previewRef.current) return;

      const map = Lmod.map(previewRef.current, {
        zoomControl: true,
        scrollWheelZoom: false,
      });
      Lmod.tileLayer(OSM_TILE_URL, { attribution: OSM_ATTRIBUTION, maxZoom: 19 }).addTo(map);

      const bounds: L.LatLngExpression[] = [];
      for (const s of standorte) {
        bounds.push([s.lat, s.lng]);
        const g = s.radius_green_m ?? defGreen;
        const y = s.radius_yellow_m ?? defYellow;
        Lmod.circle([s.lat, s.lng], {
          radius: y,
          color: ZONE_COLORS.yellow,
          fillColor: ZONE_COLORS.yellow,
          fillOpacity: 0.1,
          weight: 1.5,
        }).addTo(map);
        Lmod.circle([s.lat, s.lng], {
          radius: g,
          color: ZONE_COLORS.green,
          fillColor: ZONE_COLORS.green,
          fillOpacity: 0.18,
          weight: 1.5,
        }).addTo(map);
        Lmod.marker([s.lat, s.lng], { icon: createSitePinIcon(Lmod, s.is_primary) })
          .bindPopup(
            `<strong>${s.name}</strong>${s.adresse ? `<br/>${s.adresse}` : ''}<br/>Grün ≤ ${g}m · Gelb ≤ ${y}m`
          )
          .addTo(map);
      }

      boundsRef.current = bounds;
      fitMapBounds(map, bounds);
      previewMapRef.current = map;
    })();

    return () => {
      disposed = true;
      previewMapRef.current?.remove();
      previewMapRef.current = null;
    };
  }, [standorte, defGreen, defYellow, fitMapBounds]);

  useEffect(() => {
    const map = previewMapRef.current;
    const tId = window.setTimeout(() => {
      if (!map) return;
      map.invalidateSize();
      if (boundsRef.current.length > 0) fitMapBounds(map, boundsRef.current);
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
  }, [fullscreenMap, fitMapBounds]);

  const handleSavePin = async (sel: OsmPinSelection) => {
    if (editingPin) {
      await updateAuftragStandort(auftragId, editingPin.id, {
        name: sel.name,
        adresse: sel.adresse || null,
        lat: sel.lat,
        lng: sel.lng,
        radius_green_m: sel.radius_green_m,
        radius_yellow_m: sel.radius_yellow_m,
        clear_radii: sel.radius_green_m === null && sel.radius_yellow_m === null,
        is_primary: sel.is_primary,
      });
      toast.success(t('gps.standorte.updatedToast'));
    } else {
      await createAuftragStandort(auftragId, {
        name: sel.name,
        adresse: sel.adresse || null,
        lat: sel.lat,
        lng: sel.lng,
        radius_green_m: sel.radius_green_m,
        radius_yellow_m: sel.radius_yellow_m,
        is_primary: sel.is_primary,
      });
      toast.success(t('gps.standorte.createdToast'));
    }
    setEditingPin(null);
    await load();
    await onChanged?.();
  };

  const handleSetPrimary = async (pin: AuftragStandort) => {
    try {
      await updateAuftragStandort(auftragId, pin.id, { is_primary: true });
      toast.success(t('gps.standorte.primaryToast'));
      await load();
      await onChanged?.();
    } catch (err) {
      toast.error(getErrorMessage(err));
    }
  };

  const handleDelete = async (pin: AuftragStandort) => {
    try {
      await deleteAuftragStandort(auftragId, pin.id);
      toast.success(t('gps.standorte.deletedToast'));
      await load();
      await onChanged?.();
    } catch (err) {
      toast.error(getErrorMessage(err));
    }
  };

  const openRadiiEditor = (pin: AuftragStandort) => {
    setEditingRadiiId(pin.id);
    setDraftGreen(pin.radius_green_m != null ? String(pin.radius_green_m) : '');
    setDraftYellow(pin.radius_yellow_m != null ? String(pin.radius_yellow_m) : '');
  };

  const saveInlineRadii = async (pin: AuftragStandort, resetToDefaults = false) => {
    const g = resetToDefaults || !draftGreen.trim() ? null : Number(draftGreen);
    const y = resetToDefaults || !draftYellow.trim() ? null : Number(draftYellow);
    if (!resetToDefaults) {
      if ((g != null && (!Number.isFinite(g) || g < 10)) || (y != null && (!Number.isFinite(y) || y < 20))) {
        toast.error(t('gps.settings.radiiOrderError'));
        return;
      }
      const effG = g ?? defGreen;
      const effY = y ?? defYellow;
      if (effY <= effG) {
        toast.error(t('gps.settings.radiiOrderError'));
        return;
      }
    }
    setSavingRadii(true);
    try {
      await updateAuftragStandort(auftragId, pin.id, {
        radius_green_m: g,
        radius_yellow_m: y,
        clear_radii: g === null && y === null,
      });
      toast.success(t('gps.standorte.updatedToast'));
      setEditingRadiiId(null);
      await load();
      await onChanged?.();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setSavingRadii(false);
    }
  };

  const thresholdLegend = (
    <div
      data-testid="standorte-threshold-legend"
      className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-ink-border bg-surface-sunken px-3 py-2 text-[11px]"
    >
      <div className="flex flex-wrap items-center gap-2">
        <span className="inline-flex items-center gap-1 rounded border border-success-600/30 bg-success-50 px-2 py-0.5 font-medium text-success-600">
          <span className="h-2 w-2 rounded-full bg-success-600" />
          {t('gps.standorte.legendGreen', { m: defGreen })}
        </span>
        <span className="inline-flex items-center gap-1 rounded border border-warning-600/30 bg-warning-50 px-2 py-0.5 font-medium text-warning-600">
          <span className="h-2 w-2 rounded-full bg-warning-600" />
          {t('gps.standorte.legendYellow', { m: defYellow })}
        </span>
        <span className="inline-flex items-center gap-1 rounded border border-danger-600/30 bg-danger-50 px-2 py-0.5 font-medium text-danger-600">
          <span className="h-2 w-2 rounded-full bg-danger-600" />
          {t('gps.standorte.legendRed', { m: defYellow })}
        </span>
        <span className="text-ink-muted">
          {t('gps.standorte.legendAccuracy', { m: maxAccuracy })}
        </span>
      </div>
      {kannBearbeiten && (
        <Link
          to="/einstellungen"
          className="font-medium text-primary-ink underline-offset-2 hover:underline"
        >
          {t('gps.standorte.globalDefaultsLink')}
        </Link>
      )}
    </div>
  );

  return (
    <div className="mt-5 border-t border-ink-border pt-4" data-testid="auftrag-standorte-panel">
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <MapPin className="h-4 w-4 text-primary-ink" aria-hidden="true" />
          <h3 className="text-sm font-semibold text-ink">{t('gps.standorte.title')}</h3>
        </div>
        {kannBearbeiten && (
          <Button
            size="sm"
            variant="secondary"
            data-testid="add-standort-btn"
            onClick={() => {
              setEditingPin(null);
              setPickerOpen(true);
            }}
          >
            <Plus className="me-1 h-4 w-4" aria-hidden="true" />
            {t('gps.standorte.addBtn')}
          </Button>
        )}
      </div>

      {loading ? (
        <Spinner size="sm" />
      ) : standorte.length === 0 ? (
        <p className="rounded-md border border-dashed border-ink-border bg-surface-sunken px-3 py-2.5 text-xs text-ink-muted">
          {t('gps.standorte.empty')}
        </p>
      ) : (
        <div className="space-y-3">
          {thresholdLegend}

          <div
            className={
              fullscreenMap
                ? 'fixed inset-0 z-[1200] !mt-0 flex flex-col gap-3 bg-surface p-3 sm:p-5'
                : 'space-y-2'
            }
          >
            {fullscreenMap && (
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-ink-border pb-2">
                <div className="flex items-center gap-2">
                  <MapPin className="h-4 w-4 text-primary-ink" aria-hidden="true" />
                  <h4 className="text-sm font-semibold text-ink">{t('gps.standorte.title')}</h4>
                </div>
                <button
                  type="button"
                  onClick={() => setFullscreenMap(false)}
                  data-testid="standorte-map-fullscreen-close"
                  className="inline-flex min-h-[36px] items-center gap-1.5 rounded border border-ink-border bg-surface-sunken px-3 py-1 text-xs font-medium text-ink hover:bg-primary-50"
                >
                  <Minimize2 className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>{t('gps.standorte.fullscreenClose')}</span>
                </button>
              </div>
            )}

            {fullscreenMap && thresholdLegend}

            <div
              className={
                fullscreenMap
                  ? 'relative z-0 isolate min-h-[65vh] flex-1 overflow-hidden rounded-md border border-ink-border'
                  : 'relative z-0 isolate h-72 w-full overflow-hidden rounded-md border border-ink-border lg:h-[440px]'
              }
            >
              {!fullscreenMap && (
                <button
                  type="button"
                  onClick={() => setFullscreenMap(true)}
                  data-testid="standorte-map-fullscreen-btn"
                  title={t('gps.standorte.fullscreenOpen')}
                  aria-label={t('gps.standorte.fullscreenOpen')}
                  className="absolute end-2.5 top-2.5 z-[1100] inline-flex min-h-[34px] items-center gap-1.5 rounded border border-ink-border bg-surface/95 px-2.5 py-1 text-xs font-medium text-ink shadow-md hover:bg-primary-50"
                >
                  <Maximize2 className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>{t('gps.standorte.fullscreenOpen')}</span>
                </button>
              )}
              <div
                ref={previewRef}
                className="relative z-0 h-full w-full"
                data-testid="auftrag-standorte-map"
              />
            </div>
          </div>

          <ul className="space-y-2">
            {standorte.map((s) => (
              <li
                key={s.id}
                className="space-y-2 rounded-md border border-ink-border bg-surface-sunken px-3 py-2 text-xs"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-1.5 font-semibold text-ink">
                      <span>{s.name}</span>
                      {s.is_primary && (
                        <span className="inline-flex items-center gap-1 rounded border border-primary-600/30 bg-primary-50 px-1.5 py-0.5 text-[10px] font-semibold text-primary-ink">
                          <Star className="h-3 w-3" aria-hidden="true" />
                          {t('gps.standorte.primaryBadge')}
                        </span>
                      )}
                    </div>
                    {s.adresse && <div className="truncate text-ink-muted">{s.adresse}</div>}
                    <div className="mt-0.5 tabular-nums text-[11px] text-ink-muted">
                      {s.lat.toFixed(5)}, {s.lng.toFixed(5)} · Grün ≤ {s.radius_green_m ?? defGreen}m · Gelb ≤{' '}
                      {s.radius_yellow_m ?? defYellow}m · Rot &gt; {s.radius_yellow_m ?? defYellow}m
                    </div>
                  </div>

                  {kannBearbeiten && (
                    <div className="flex flex-wrap items-center gap-1">
                      {!s.is_primary && (
                        <button
                          type="button"
                          onClick={() => void handleSetPrimary(s)}
                          className="inline-flex min-h-[36px] items-center gap-1 rounded border border-ink-border bg-surface px-2 py-1 text-[11px] font-medium text-ink hover:bg-primary-50"
                        >
                          <Star className="h-3 w-3" aria-hidden="true" />
                          {t('gps.standorte.makePrimary')}
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={() =>
                          editingRadiiId === s.id ? setEditingRadiiId(null) : openRadiiEditor(s)
                        }
                        data-testid={`edit-radii-btn-${s.id}`}
                        className="inline-flex min-h-[36px] items-center gap-1 rounded border border-ink-border bg-surface px-2 py-1 text-[11px] font-medium text-ink hover:bg-primary-50"
                      >
                        <Sliders className="h-3 w-3" aria-hidden="true" />
                        <span>{t('gps.standorte.editThresholds')}</span>
                      </button>
                      <button
                        type="button"
                        aria-label={t('gps.standorte.editPin')}
                        onClick={() => {
                          setEditingPin(s);
                          setPickerOpen(true);
                        }}
                        className="inline-flex min-h-[36px] min-w-[36px] items-center justify-center rounded border border-ink-border bg-surface text-ink hover:bg-primary-50"
                      >
                        <Edit2 className="h-3.5 w-3.5" aria-hidden="true" />
                      </button>
                      <button
                        type="button"
                        aria-label={t('gps.standorte.deletePin')}
                        onClick={() => void handleDelete(s)}
                        className="inline-flex min-h-[36px] min-w-[36px] items-center justify-center rounded border border-ink-border bg-surface text-danger-600 hover:bg-danger-50"
                      >
                        <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                      </button>
                    </div>
                  )}
                </div>

                {kannBearbeiten && editingRadiiId === s.id && (
                  <div className="flex flex-wrap items-end gap-2 border-t border-ink-border pt-2">
                    <div>
                      <label htmlFor={`pin-green-${s.id}`} className="block text-[11px] font-medium text-ink">
                        {t('gps.picker.customGreenLabel', { defaultM: defGreen })}
                      </label>
                      <input
                        id={`pin-green-${s.id}`}
                        type="number"
                        min={10}
                        max={50000}
                        value={draftGreen}
                        placeholder={String(defGreen)}
                        onChange={(e) => setDraftGreen(e.target.value)}
                        className="mt-0.5 min-h-[34px] w-28 rounded border border-ink-strong bg-surface px-2 py-1 text-xs tabular-nums text-ink"
                      />
                    </div>
                    <div>
                      <label htmlFor={`pin-yellow-${s.id}`} className="block text-[11px] font-medium text-ink">
                        {t('gps.picker.customYellowLabel', { defaultM: defYellow })}
                      </label>
                      <input
                        id={`pin-yellow-${s.id}`}
                        type="number"
                        min={20}
                        max={50000}
                        value={draftYellow}
                        placeholder={String(defYellow)}
                        onChange={(e) => setDraftYellow(e.target.value)}
                        className="mt-0.5 min-h-[34px] w-28 rounded border border-ink-strong bg-surface px-2 py-1 text-xs tabular-nums text-ink"
                      />
                    </div>
                    <Button
                      size="sm"
                      variant="primary"
                      isLoading={savingRadii}
                      onClick={() => void saveInlineRadii(s, false)}
                    >
                      <Check className="me-1 h-3.5 w-3.5" aria-hidden="true" />
                      {t('common.save')}
                    </Button>
                    <Button
                      size="sm"
                      variant="secondary"
                      disabled={savingRadii}
                      onClick={() => void saveInlineRadii(s, true)}
                    >
                      {t('gps.standorte.resetThresholds')}
                    </Button>
                    <button
                      type="button"
                      onClick={() => setEditingRadiiId(null)}
                      aria-label={t('common.cancel')}
                      className="inline-flex min-h-[34px] min-w-[34px] items-center justify-center rounded border border-ink-border bg-surface text-ink-muted hover:text-ink"
                    >
                      <X className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  </div>
                )}
              </li>
            ))}
          </ul>
        </div>
      )}

      <OsmPinPickerModal
        isOpen={pickerOpen}
        defaultGreenM={defGreen}
        defaultYellowM={defYellow}
        initial={
          editingPin
            ? {
                name: editingPin.name,
                adresse: editingPin.adresse ?? '',
                lat: editingPin.lat,
                lng: editingPin.lng,
                radius_green_m: editingPin.radius_green_m ?? null,
                radius_yellow_m: editingPin.radius_yellow_m ?? null,
                is_primary: editingPin.is_primary,
              }
            : {
                name: standorte.length === 0 ? 'Haupteingang' : `Standort ${standorte.length + 1}`,
                adresse: defaultAdresse ?? '',
                is_primary: standorte.length === 0,
              }
        }
        onClose={() => {
          setPickerOpen(false);
          setEditingPin(null);
        }}
        onConfirm={handleSavePin}
      />
    </div>
  );
};
