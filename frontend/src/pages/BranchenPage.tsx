/**
 * BranchenPage (MS 13) - /einstellungen/branchen
 * Branche waehlen und einzelne Module uebersteuern. Zeigt die Grundsaetze,
 * eine Modul-Vorschau vor der Uebernahme, sichere Zurueck-Navigation und eine
 * direkte Rueckgaengig-Funktion fuer den letzten Stand.
 */
import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { AlertCircle, ArrowLeft, CheckCircle2, Layers, RotateCcw, Scale, ShieldCheck } from 'lucide-react';
import { MainLayout } from '../layouts';
import { AuditChangeHistoryPanel, BereichsHistorieButton } from '../components/audit';
import { Button, Card, CardContent, CardHeader, InfoTooltip, Spinner } from '../components/common';
import { ModulFlagListe } from '../components/branchen/ModulFlagListe';
import { BranchenGrundsaetzeCard } from '../components/branchen/BranchenGrundsaetzeCard';
import {
  fetchBranchenEinstellungen,
  fetchPresetKatalog,
  getErrorMessage,
  moduleFlagsSetzen,
  presetWaehlen,
} from '../services';
import { useModuleFlagsStore } from '../store';
import { cn } from '../utils';
import type {
  BranchePresetId,
  BranchenEinstellungen,
  ModuleFlag,
  ModuleFlags,
  PresetKatalogEintrag,
  PresetKatalogResponse,
} from '../types';

interface VorherigerStand {
  preset: BranchePresetId;
  presetName: string;
  ueberschrieben: Partial<ModuleFlags>;
}

export const BranchenPage: React.FC = () => {
  const anwenden = useModuleFlagsStore((state) => state.anwenden);
  const [katalog, setKatalog] = useState<PresetKatalogResponse | null>(null);
  const [einstellungen, setEinstellungen] = useState<BranchenEinstellungen | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [speichert, setSpeichert] = useState(false);
  const [meldung, setMeldung] = useState<string | null>(null);
  const [aktionsFehler, setAktionsFehler] = useState<string | null>(null);
  const [vorschauPreset, setVorschauPreset] = useState<PresetKatalogEintrag | null>(null);
  const [letzterStand, setLetzterStand] = useState<VorherigerStand | null>(null);

  const laden = useCallback(async () => {
    setIsLoading(true);
    setLoadError(null);
    try {
      const [katalogDaten, settings] = await Promise.all([
        fetchPresetKatalog(),
        fetchBranchenEinstellungen(),
      ]);
      setKatalog(katalogDaten);
      setEinstellungen(settings);
    } catch (err) {
      setLoadError(getErrorMessage(err));
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void laden();
  }, [laden]);

  const speichereMitUndo = async (aktion: () => Promise<BranchenEinstellungen>, text: string) => {
    const gesichert: VorherigerStand | null = einstellungen
      ? {
          preset: einstellungen.preset,
          presetName: einstellungen.preset_name,
          ueberschrieben: { ...einstellungen.ueberschrieben },
        }
      : null;

    setSpeichert(true);
    setAktionsFehler(null);
    setMeldung(null);
    try {
      const neu = await aktion();
      setEinstellungen(neu);
      anwenden(neu);
      setVorschauPreset(null);
      if (gesichert) {
        setLetzterStand(gesichert);
      }
      setMeldung(text);
    } catch (err) {
      setAktionsFehler(getErrorMessage(err));
    } finally {
      setSpeichert(false);
    }
  };

  const presetUebernehmen = (preset: PresetKatalogEintrag) =>
    speichereMitUndo(
      () => presetWaehlen({ preset: preset.id }),
      `Branche „${preset.name}“ gespeichert. Die Module sind angepasst.`,
    );

  const flagAendern = (flag: ModuleFlag, wert: boolean) =>
    speichereMitUndo(
      () => moduleFlagsSetzen({ flags: { [flag]: wert } }),
      'Modul-Anpassung gespeichert.',
    );

  const rueckgaengig = async () => {
    if (!letzterStand || speichert) return;
    const ziel = letzterStand;
    setSpeichert(true);
    setAktionsFehler(null);
    setMeldung(null);
    try {
      let wiederhergestellt = await presetWaehlen({ preset: ziel.preset });
      if (Object.keys(ziel.ueberschrieben).length > 0) {
        wiederhergestellt = await moduleFlagsSetzen({ flags: ziel.ueberschrieben });
      }
      setEinstellungen(wiederhergestellt);
      anwenden(wiederhergestellt);
      setVorschauPreset(null);
      setLetzterStand(null);
      setMeldung(`Vorheriger Stand („${ziel.presetName}“) wurde wiederhergestellt.`);
    } catch (err) {
      setAktionsFehler(getErrorMessage(err));
    } finally {
      setSpeichert(false);
    }
  };

  const anzahlUeberschrieben = einstellungen
    ? Object.keys(einstellungen.ueberschrieben).length
    : 0;

  return (
    <MainLayout>
      <div className="mx-auto min-w-0 max-w-4xl space-y-6 overflow-x-clip">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <Link
            to="/einstellungen"
            className="inline-flex min-h-[36px] items-center gap-1.5 rounded-md border border-ink-border bg-surface px-3 py-1.5 text-sm font-medium text-ink transition-colors hover:bg-surface-sunken"
          >
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            Zurück zu Einstellungen
          </Link>
          <InfoTooltip
            title="Branche & Module"
            text="Jedes Preset schaltet passende Komfortmodule ein oder aus. Mit „Zurück zum vorherigen Stand“ stellen Sie nach einer Änderung die alte Auswahl samt Modul-Anpassungen wieder her."
            align="right"
          />
        </div>

        <div>
          <h1 className="text-3xl font-bold tracking-tight text-ink">Branche &amp; Module</h1>
          <p className="mt-1 text-ink-muted">
            Wählen Sie eine Branchenvorlage als Startpunkt oder passen Sie jedes Modul einzeln an.
          </p>
          <div className="mt-3">
            <BereichsHistorieButton bereich="branchen" label="Änderungshistorie Branche & Module" />
          </div>
        </div>

        <BranchenGrundsaetzeCard />

        {isLoading && <Spinner size="lg" className="py-12" />}

        {loadError && (
          <div
            role="alert"
            className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
          >
            <div className="flex items-start gap-2">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <div className="space-y-3">
                <p>{loadError}</p>
                <Button variant="secondary" size="sm" onClick={() => void laden()}>
                  Erneut versuchen
                </Button>
              </div>
            </div>
          </div>
        )}

        {!isLoading && !loadError && katalog && einstellungen && (
          <>
            {meldung && (
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-green-200 bg-green-50 px-4 py-3 text-sm text-green-800">
                <span className="flex items-center gap-2">
                  <CheckCircle2 className="h-4 w-4 shrink-0" />
                  {meldung}
                </span>
                {letzterStand && (
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => void rueckgaengig()}
                    disabled={speichert}
                  >
                    <RotateCcw className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
                    Zurück zum vorherigen Stand
                  </Button>
                )}
              </div>
            )}
            {aktionsFehler && (
              <div
                role="alert"
                className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
              >
                {aktionsFehler}
              </div>
            )}

            <Card variant="bordered">
              <CardHeader>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Layers className="h-4 w-4 text-ink-muted" />
                    <h2 className="text-lg font-semibold text-ink">Aktuelle Branche</h2>
                  </div>
                  {letzterStand && !meldung && (
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => void rueckgaengig()}
                      disabled={speichert}
                    >
                      <RotateCcw className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
                      Zurück zu „{letzterStand.presetName}“
                    </Button>
                  )}
                </div>
              </CardHeader>
              <CardContent>
                <p className="text-sm text-ink">
                  <span className="font-semibold">{einstellungen.preset_name}</span>
                  {einstellungen.preset_gewaehlt_am
                    ? ` · bestätigt am ${new Date(einstellungen.preset_gewaehlt_am).toLocaleDateString('de-DE')}`
                    : ' · noch nicht aktiv bestätigt'}
                  {anzahlUeberschrieben > 0
                    ? ` · ${anzahlUeberschrieben} manuelle Modul-Anpassung(en)`
                    : ''}
                </p>
                <p className="mt-1 text-xs text-ink-muted">
                  Klicken Sie unten auf eine Branche, um vor dem Speichern die Vorschau der
                  enthaltenen Module zu prüfen.
                </p>
              </CardContent>
            </Card>

            <section aria-labelledby="preset-titel" className="space-y-3">
              <h2 id="preset-titel" className="text-lg font-semibold text-ink">
                Branche wählen (mit Modul-Vorschau)
              </h2>
              <div className="grid gap-3 sm:grid-cols-2">
                {katalog.presets.map((preset) => {
                  const aktiv = einstellungen.preset === preset.id;
                  const inVorschau = vorschauPreset?.id === preset.id;
                  const aktiveModule = katalog.module.filter((m) => preset.flags[m.id]);

                  return (
                    <button
                      key={preset.id}
                      type="button"
                      disabled={speichert}
                      onClick={() => {
                        if (aktiv && anzahlUeberschrieben === 0) {
                          setVorschauPreset(null);
                          return;
                        }
                        setVorschauPreset(inVorschau ? null : preset);
                      }}
                      aria-pressed={aktiv}
                      className={cn(
                        'flex min-h-[44px] flex-col justify-between rounded-lg border p-4 text-left transition-colors duration-150 disabled:opacity-60',
                        inVorschau
                          ? 'border-warning-600 bg-warning-50'
                          : aktiv
                            ? 'border-primary-600 bg-primary-50'
                            : 'border-ink-border bg-surface hover:border-ink-strong',
                      )}
                    >
                      <div>
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-sm font-semibold text-ink">{preset.name}</span>
                          <div className="flex items-center gap-1.5">
                            {aktiv && (
                              <span className="rounded bg-primary-600 px-2 py-0.5 text-xs font-medium text-primary-contrast">
                                aktiv
                              </span>
                            )}
                            {inVorschau && (
                              <span className="rounded bg-warning-600 px-2 py-0.5 text-xs font-medium text-[var(--zr-warning-contrast)]">
                                Vorschau
                              </span>
                            )}
                          </div>
                        </div>
                        <p className="mt-1 text-xs text-ink-muted">{preset.beschreibung}</p>
                      </div>
                      <div className="mt-3 flex flex-wrap gap-1">
                        {aktiveModule.map((modul) => (
                          <span
                            key={modul.id}
                            className="rounded border border-ink-border bg-surface px-1.5 py-0.5 text-[11px] font-medium text-ink"
                          >
                            {modul.label}
                          </span>
                        ))}
                      </div>
                    </button>
                  );
                })}
              </div>

              {vorschauPreset && (
                <Card variant="bordered" className="border-amber-300 bg-amber-50/70">
                  <CardContent className="space-y-3 pt-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h3 className="text-sm font-semibold text-ink">
                        Vorschau: Wechsel auf „{vorschauPreset.name}“
                      </h3>
                      {anzahlUeberschrieben > 0 && (
                        <span className="rounded bg-amber-100 px-2 py-0.5 text-xs font-medium text-amber-900">
                          Ersetzt {anzahlUeberschrieben} manuelle Anpassung(en) (per „Zurück“
                          wiederherstellbar)
                        </span>
                      )}
                    </div>
                    <div className="grid gap-1.5 text-xs sm:grid-cols-3">
                      {katalog.module.map((modul) => {
                        const vorher = einstellungen.flags[modul.id];
                        const nachher = vorschauPreset.flags[modul.id];
                        const geaendert = vorher !== nachher;
                        return (
                          <div
                            key={modul.id}
                            className={cn(
                              'flex items-center justify-between rounded border px-2 py-1',
                              geaendert
                                ? nachher
                                  ? 'border-green-300 bg-green-50 text-green-900'
                                  : 'border-red-200 bg-red-50 text-red-900'
                                : 'border-ink-border bg-surface text-ink-muted',
                            )}
                          >
                            <span>{modul.label}</span>
                            <span className="font-semibold">
                              {geaendert
                                ? `${vorher ? 'an' : 'aus'} → ${nachher ? 'AN' : 'AUS'}`
                                : nachher
                                  ? 'an'
                                  : 'aus'}
                            </span>
                          </div>
                        );
                      })}
                    </div>
                    <div className="flex flex-wrap justify-end gap-2 pt-1">
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => setVorschauPreset(null)}
                        disabled={speichert}
                      >
                        Abbrechen / Zurück
                      </Button>
                      <Button
                        size="sm"
                        onClick={() => void presetUebernehmen(vorschauPreset)}
                        isLoading={speichert}
                      >
                        Branche übernehmen
                      </Button>
                    </div>
                  </CardContent>
                </Card>
              )}
            </section>

            {/* Transparente Pflichtregeln (D-R5): Gesetzlich unveränderbar vs. Branchen-Standard */}
            {(einstellungen.pflichtregeln?.length ?? 0) > 0 && (
              <Card variant="bordered">
                <CardHeader>
                  <div className="flex items-center gap-2">
                    <Scale className="h-4 w-4 text-primary-ink" aria-hidden="true" />
                    <h2 className="text-lg font-semibold text-ink">
                      Wirksame Regeln ({einstellungen.preset_name})
                    </h2>
                  </div>
                  <p className="mt-1 text-sm text-ink-muted">
                    Klare Trennung zwischen gesetzlichem Minimum (in jeder Branche aktiv) und
                    branchenspezifischen Standardregeln.
                  </p>
                </CardHeader>
                <CardContent>
                  <div className="grid gap-2.5 sm:grid-cols-2">
                    {einstellungen.pflichtregeln?.map((regel) => (
                      <div
                        key={`${regel.id}-${regel.titel}`}
                        className={cn(
                          'rounded-md border border-ink-border bg-surface-canvas p-3 text-sm',
                          regel.klasse === 'L' ? 'zr-schichtkante-laeuft' : 'zr-schichtkante-ruht'
                        )}
                      >
                        <div className="flex flex-wrap items-center justify-between gap-1.5">
                          <span className="font-semibold text-ink">{regel.titel}</span>
                          <span
                            className={cn(
                              'inline-flex items-center gap-1 rounded border px-1.5 py-0.5 text-[11px] font-medium',
                              regel.klasse === 'L'
                                ? 'border-success-600/30 bg-success-50 text-success-600'
                                : 'border-primary-200 bg-primary-50 text-primary-ink'
                            )}
                          >
                            {regel.klasse === 'L' && (
                              <ShieldCheck className="h-3 w-3" aria-hidden="true" />
                            )}
                            {regel.klasse === 'L'
                              ? `Gesetz${regel.rechtsgrundlage ? ` (${regel.rechtsgrundlage})` : ''}`
                              : 'Branche'}
                          </span>
                        </div>
                        <p className="mt-1 text-xs text-ink-muted">{regel.beschreibung}</p>
                      </div>
                    ))}
                  </div>
                </CardContent>
              </Card>
            )}

            <Card variant="bordered">
              <CardHeader>
                <h2 className="text-lg font-semibold text-ink">Module im Detail</h2>
                <p className="mt-1 text-sm text-ink-muted">
                  Jedes Modul lässt sich unabhängig von der Branche zu- oder abschalten.
                  Abgeschaltete Module verschwinden aus Navigation und Hilfe (gesetzliche
                  Pflichtbereiche bleiben davon unberührt). Bei ausgeschalteter
                  „Stempeluhr“ nimmt der Server zusätzlich keine Stempelungen mehr an.
                </p>
              </CardHeader>
              <CardContent>
                <ModulFlagListe
                  module={katalog.module}
                  flags={einstellungen.flags}
                  ueberschrieben={einstellungen.ueberschrieben}
                  onToggle={(flag, wert) => void flagAendern(flag, wert)}
                  onReset={() => {
                    const aktuellesPreset = katalog.presets.find(
                      (p) => p.id === einstellungen.preset,
                    );
                    if (aktuellesPreset) void presetUebernehmen(aktuellesPreset);
                  }}
                  disabled={speichert}
                />
              </CardContent>
            </Card>

            <AuditChangeHistoryPanel title="Branchen & Stammdaten Historie" />
          </>
        )}
      </div>
    </MainLayout>
  );
};
