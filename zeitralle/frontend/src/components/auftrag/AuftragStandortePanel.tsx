/**
 * AuftragStandortePanel — Verwaltet 1..N OpenStreetMap-Standorte eines Auftrags
 * (z. B. Haupteingang + Lieferparkplatz Hinterhof) inkl. kompakter Karten-Vorschau.
 */
import React, { useCallback, useEffect, useRef, useState } from 'react';
import type L from 'leaflet';
import toast from 'react-hot-toast';
import { Edit2, MapPin, Plus, Star, Trash2 } from 'lucide-react';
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

  const previewRef = useRef<HTMLDivElement | null>(null);
  const previewMapRef = useRef<L.Map | null>(null);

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

  useEffect(() => {
    if (previewMapRef.current) {
      previewMapRef.current.remove();
      previewMapRef.current = null;
    }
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
          .bindPopup(`<strong>${s.name}</strong><br/>${s.adresse || ''}`)
          .addTo(map);
      }

      if (bounds.length === 1) {
        map.setView(bounds[0], 16);
      } else {
        map.fitBounds(bounds as L.LatLngBoundsExpression, { padding: [28, 28], maxZoom: 17 });
      }
      previewMapRef.current = map;
    })();

    return () => {
      disposed = true;
      previewMapRef.current?.remove();
      previewMapRef.current = null;
    };
  }, [standorte, defGreen, defYellow]);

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

  return (
    <div className="mt-5 border-t border-ink-border pt-4" data-testid="auftrag-standorte-panel">
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <MapPin className="h-4 w-4 text-primary-600" aria-hidden="true" />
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
          <div className="relative z-0 isolate overflow-hidden rounded-md border border-ink-border">
            <div ref={previewRef} className="h-44 w-full" data-testid="auftrag-standorte-map" />
          </div>

          <ul className="space-y-2">
            {standorte.map((s) => (
              <li
                key={s.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-ink-border bg-surface-sunken px-3 py-2 text-xs"
              >
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-1.5 font-semibold text-ink">
                    <span>{s.name}</span>
                    {s.is_primary && (
                      <span className="inline-flex items-center gap-1 rounded border border-primary-600/30 bg-primary-50 px-1.5 py-0.5 text-[10px] font-semibold text-primary-600">
                        <Star className="h-3 w-3" aria-hidden="true" />
                        {t('gps.standorte.primaryBadge')}
                      </span>
                    )}
                  </div>
                  {s.adresse && <div className="truncate text-ink-muted">{s.adresse}</div>}
                  <div className="mt-0.5 tabular-nums text-[11px] text-ink-muted">
                    {s.lat.toFixed(5)}, {s.lng.toFixed(5)} · {s.radius_green_m ?? defGreen}m /{' '}
                    {s.radius_yellow_m ?? defYellow}m
                  </div>
                </div>

                {kannBearbeiten && (
                  <div className="flex items-center gap-1">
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
