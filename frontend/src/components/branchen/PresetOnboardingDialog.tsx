/**
 * PresetOnboardingDialog (MS 13)
 * Beim ersten Anmelden eines Admins im Mandanten ist die Branche noch nicht
 * gewaehlt (preset_gewaehlt_am leer). Der Dialog stellt die fuenf Presets vor
 * und schliesst sich mit der Wahl. "Spaeter" merkt sich die Auslassung nur fuer
 * diese Sitzung - beim naechsten Login fragt er wieder.
 *
 * Er haengt in MainLayout, nicht in App.tsx: das Kiosk-Terminal laeuft ohne
 * Layout und darf hier nie einen Dialog zeigen.
 */
import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Building2, X } from 'lucide-react';
import { Button } from '../common';
import { useAuthStore, useModuleFlagsStore } from '../../store';
import {
  fetchPresetKatalog,
  presetWaehlen,
  getErrorMessage,
} from '../../services';
import { cn } from '../../utils';
import type { BranchePresetId, PresetKatalogEintrag } from '../../types';
import {
  dismissPresetOnboarding,
  isPresetOnboardingDismissed,
} from './presetOnboardingStorage';

export interface PresetOnboardingDialogProps {
  /** Signalisiert der Layout-Hülle, dass der Branchen-Dialog geprüft/geschlossen ist (#301). */
  onResolved?: () => void;
}

const PresetOnboardingDialog: React.FC<PresetOnboardingDialogProps> = ({ onResolved }) => {
  const navigate = useNavigate();
  const user = useAuthStore((state) => state.user);
  const storedEinstellungen = useModuleFlagsStore((state) => state.einstellungen);
  const flagsGeladen = useModuleFlagsStore((state) => state.geladen);
  const laden = useModuleFlagsStore((state) => state.laden);
  const anwenden = useModuleFlagsStore((state) => state.anwenden);
  const [presets, setPresets] = useState<PresetKatalogEintrag[]>([]);
  const [moduleLabels, setModuleLabels] = useState<Record<string, string>>({});
  const [offen, setOffen] = useState(false);
  const [gewaehlt, setGewaehlt] = useState<BranchePresetId | null>(null);
  const [speichert, setSpeichert] = useState(false);
  const [fehler, setFehler] = useState<string | null>(null);

  useEffect(() => {
    if (user?.rolle !== 'admin' || isPresetOnboardingDismissed()) {
      onResolved?.();
      return;
    }
    if (!flagsGeladen) {
      void laden();
      return;
    }
    if (!storedEinstellungen?.auswahl_offen) {
      setOffen(false);
      onResolved?.();
      return;
    }
    let abgebrochen = false;
    void (async () => {
      try {
        const katalog = await fetchPresetKatalog();
        if (abgebrochen) return;
        setPresets(katalog.presets);
        setModuleLabels(
          Object.fromEntries(katalog.module.map((modul) => [modul.id, modul.label])),
        );
        setGewaehlt(storedEinstellungen.preset);
        setOffen(storedEinstellungen.auswahl_offen);
      } catch {
        // Ohne Katalog bleibt der Dialog aus - das Onboarding ist kein Blocker.
        if (!abgebrochen) onResolved?.();
      }
    })();
    return () => {
      abgebrochen = true;
    };
  }, [user?.rolle, flagsGeladen, storedEinstellungen, laden, onResolved]);

  const spaeter = React.useCallback(() => {
    dismissPresetOnboarding();
    setOffen(false);
    onResolved?.();
  }, [onResolved]);

  useEffect(() => {
    if (!offen || presets.length === 0 || typeof document === 'undefined') return;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';

    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape' && !speichert) {
        event.preventDefault();
        spaeter();
      }
    };
    window.addEventListener('keydown', onKeyDown);

    return () => {
      document.body.style.overflow = prevOverflow;
      window.removeEventListener('keydown', onKeyDown);
    };
  }, [offen, presets.length, speichert, spaeter]);

  const speichern = async () => {
    if (!gewaehlt) return;
    setSpeichert(true);
    setFehler(null);
    try {
      const einstellungen = await presetWaehlen({ preset: gewaehlt });
      anwenden(einstellungen);
      setOffen(false);
      onResolved?.();
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setSpeichert(false);
    }
  };

  if (!offen || presets.length === 0) return null;

  return (
    <div
      data-testid="preset-onboarding-overlay"
      className="fixed inset-0 z-50 flex items-center justify-center overflow-hidden bg-black/60 p-2 sm:p-4"
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="branchen-onboarding-titel"
        className="flex max-h-[90dvh] w-full max-w-2xl flex-col overflow-hidden rounded-lg border border-ink-border bg-surface shadow-xl"
      >
        <div className="flex shrink-0 items-center justify-between gap-3 border-b border-ink-border bg-surface px-4 py-3 sm:px-6 sm:py-4">
          <div className="flex min-w-0 items-center gap-2">
            <Building2 className="h-5 w-5 shrink-0 text-primary-ink" aria-hidden="true" />
            <h2
              id="branchen-onboarding-titel"
              className="min-w-0 break-words text-base font-bold leading-snug text-ink sm:text-xl"
            >
              Welche Branche passt zu Ihrem Betrieb?
            </h2>
          </div>
          <button
            type="button"
            onClick={spaeter}
            disabled={speichert}
            aria-label="Dialog schließen"
            className="inline-flex min-h-[44px] min-w-[44px] shrink-0 items-center justify-center rounded-md text-ink-muted transition-colors hover:bg-surface-sunken hover:text-ink disabled:opacity-50"
          >
            <X className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>

        <div className="min-h-0 flex-1 overflow-y-auto px-4 py-3 sm:px-6 sm:py-4">
          <p className="text-xs text-ink-muted sm:text-sm">
            Die Wahl steuert, welche Module sichtbar sind – etwa Kolonnen und GAEB im
            Handwerk oder Stundenzettel im Büro. Sie können alles später ändern.
          </p>

          <div className="mt-4 grid gap-2 sm:grid-cols-2">
            {presets.map((preset) => (
              <button
                key={preset.id}
                type="button"
                onClick={() => setGewaehlt(preset.id)}
                className={cn(
                  'rounded-md border p-3 text-left transition-colors',
                  gewaehlt === preset.id
                    ? 'border-primary-600 bg-primary-50'
                    : 'border-ink-border hover:border-ink-strong',
                )}
              >
                <div className="text-sm font-semibold text-ink">{preset.name}</div>
                <p className="mt-1 text-xs text-ink-muted">{preset.beschreibung}</p>
              </button>
            ))}
          </div>

          {gewaehlt && (
            <div className="mt-3 rounded-md border border-ink-border bg-surface-sunken px-3 py-2 text-xs text-ink">
              <span className="font-semibold">Enthaltene Komfortmodule: </span>
              {Object.entries(presets.find((p) => p.id === gewaehlt)?.flags ?? {})
                .filter(([, aktiv]) => aktiv)
                .map(([id]) => moduleLabels[id] ?? id)
                .join(', ') || 'nur gesetzliche Basismodule'}
              <span className="mt-1 block text-ink-muted">
                Pflichtbereiche (Urlaub, Abwesenheiten, Monatsabschluss, Arbeitsunfälle &amp; Audit)
                bleiben immer aktiv. Jederzeit unter „Einstellungen → Branche &amp; Module“
                anpassbar oder rückgängig zu machen.
              </span>
            </div>
          )}

          {fehler && (
            <p role="alert" className="mt-4 rounded border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
              {fehler}
            </p>
          )}
        </div>

        <div className="flex shrink-0 flex-wrap items-center justify-between gap-2 border-t border-ink-border bg-surface px-4 py-2.5 sm:px-6 sm:py-3.5">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => {
              spaeter();
              navigate('/einstellungen/branchen');
            }}
            disabled={speichert}
          >
            Grundsätze &amp; Details öffnen
          </Button>
          <div className="ms-auto flex flex-wrap gap-2">
            <Button variant="ghost" size="sm" onClick={spaeter} disabled={speichert}>
              Später
            </Button>
            <Button
              size="sm"
              onClick={() => void speichern()}
              isLoading={speichert}
              disabled={!gewaehlt}
            >
              Branche übernehmen
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
};

export default PresetOnboardingDialog;
