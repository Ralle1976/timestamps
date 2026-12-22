/**
 * AussendienstCard Component (MS 14, Admin)
 * Aussendienst Pro sauber ein-/abschaltbar: Modul-Flag plus Branchen-Presets
 * (handwerk/reinigung/wartung = an, buero = aus). Flag AUS = alle
 * Aussendienst-Endpoints liefern 403 und die UI blendet das Modul aus.
 */

import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import toast from 'react-hot-toast';
import { Car } from 'lucide-react';

import { Button, Card, CardContent, CardHeader, CardTitle } from '../common';
import {
  applyBranchenPreset,
  fetchAussendienstSettings,
  getErrorMessage,
  saveAussendienstSettings,
} from '../../services';
import type { AussendienstSettings } from '../../types';

export const AussendienstCard: React.FC = () => {
  const [settings, setSettings] = useState<AussendienstSettings | null>(null);
  const [busy, setBusy] = useState(false);
  const [fehler, setFehler] = useState<string | null>(null);

  const lade = useCallback(async () => {
    try {
      setSettings(await fetchAussendienstSettings());
      setFehler(null);
    } catch (err) {
      setFehler(getErrorMessage(err));
    }
  }, []);

  useEffect(() => {
    void lade();
  }, [lade]);

  const setze = async (aktion: () => Promise<AussendienstSettings>, erfolg: string) => {
    setBusy(true);
    try {
      setSettings(await aktion());
      toast.success(erfolg);
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  if (!settings) {
    return (
      <Card>
        <CardContent>
          <p className="text-sm text-ink-muted">
            {fehler ? fehler : 'Einstellungen werden geladen…'}
          </p>
        </CardContent>
      </Card>
    );
  }

  return (
    <Card>
      <CardHeader>
        <div className="flex items-center gap-2">
          <Car className="h-5 w-5 text-primary-ink" />
          <CardTitle>Aussendienst Pro</CardTitle>
        </div>
      </CardHeader>
      <CardContent>
        <p className="text-sm text-ink-muted">
          Fahrtzeit, Kilometer, VMA, Auslöse und digitale Kunden-Regieberichte
          mit Touch-/Maus-Signatur. Ist das Modul aus, verschwinden die
          Aussendienst-Felder und die Regieberichte aus der Oberfläche.
        </p>

        <div className="mt-4 flex items-center gap-3">
          <span
            data-testid="aussendienst-flag"
            className={
              'rounded-full px-2 py-0.5 text-xs font-medium ' +
              (settings.aussendienst_pro_aktiv
                ? 'bg-success-50 text-success-600'
                : 'bg-surface-sunken text-ink-muted')
            }
          >
            {settings.aussendienst_pro_aktiv ? 'Aktiv' : 'Inaktiv'}
          </span>
          <Button
            size="sm"
            variant={settings.aussendienst_pro_aktiv ? 'secondary' : 'primary'}
            disabled={busy}
            onClick={() =>
              void setze(
                () => saveAussendienstSettings(!settings.aussendienst_pro_aktiv),
                settings.aussendienst_pro_aktiv
                  ? 'Aussendienst Pro deaktiviert.'
                  : 'Aussendienst Pro aktiviert.'
              )
            }
          >
            {settings.aussendienst_pro_aktiv ? 'Deaktivieren' : 'Aktivieren'}
          </Button>
        </div>

        <p className="mt-5 text-sm font-medium text-ink">Vorauswahl für Aussendienst Pro</p>
        <p className="text-xs text-ink-muted">
          Schaltet ausschließlich das Modul Aussendienst Pro ein oder aus. Die übrige
          Branchen- und Modulanpassung finden Sie unter{' '}
          <Link to="/einstellungen/branchen" className="inline-flex min-h-[28px] items-center font-medium text-primary-ink hover:underline">
            Branche &amp; Module
          </Link>
          .
        </p>
        <div className="mt-2 grid grid-cols-1 gap-2 sm:grid-cols-2">
          {settings.presets.map((preset) => (
            <button
              key={preset.key}
              type="button"
              disabled={busy}
              data-testid={'preset-' + preset.key}
              onClick={() =>
                void setze(
                  () => applyBranchenPreset(preset.key),
                  'Preset "' + preset.name + '" angewendet.'
                )
              }
              className={
                'rounded-lg border p-3 text-left transition-colors disabled:cursor-not-allowed ' +
                (preset.aussendienst_pro_aktiv
                  ? 'border-primary-200 bg-primary-50 hover:border-primary-400'
                  : 'border-ink-border bg-surface hover:border-ink-strong')
              }
            >
              <p className="text-sm font-medium text-ink">{preset.name}</p>
              <p className="mt-0.5 text-xs text-ink-muted">{preset.beschreibung}</p>
              <p className="mt-1 text-xs font-medium text-ink-muted">
                Modul: {preset.aussendienst_pro_aktiv ? 'an' : 'aus'}
              </p>
            </button>
          ))}
        </div>
      </CardContent>
    </Card>
  );
};
