/**
 * Ansicht des Wunschberichts: Datenquelle, Zeitraum, Spalten, Gruppierung, Filter
 * und das Ergebnis. Reine Ansicht - der Container lädt den Katalog, rechnet und exportiert.
 */
import type { ReactNode } from 'react';
import { ChevronLeft, ChevronRight, Plus } from 'lucide-react';
import {
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  ErrorBanner,
  InlineAlert,
  Input,
  LogikCheckBanner,
  Select,
  Spinner,
} from '../common';
import { auditWunschbericht, type WunschberichtDropNotice } from '../../utils/logikAudit';
import { cn } from '../../utils';
import type {
  WunschberichtAntwort,
  WunschberichtFormat,
  WunschberichtKatalog,
  WunschberichtSpec,
} from '../../services/analyticsService';
import { pruefeZeitraum } from '../../utils/zeitraum';
import { WunschberichtAuswahl } from './WunschberichtAuswahl';
import { WunschberichtErgebnis } from './WunschberichtErgebnis';
import { WunschberichtFilterZeile } from './WunschberichtFilterZeile';
import {
  anfrageSpec,
  neuerFilter,
  pruefeSpec,
  tagesText,
  verfuegbareSpalten,
  type FehlerQuelle,
} from './wunschberichtUtils';

export interface WunschberichtAnsichtProps {
  katalog: WunschberichtKatalog | null;
  ladt: boolean;
  fehler: string | null;
  fehlerQuelle: FehlerQuelle;
  spec: WunschberichtSpec;
  ergebnis: WunschberichtAntwort | null;
  loadingErgebnis: boolean;
  exporting: WunschberichtFormat | null;
  /** Die Auswahl weicht von der Berechnung ab, deren Ergebnis gerade steht */
  geaendert: boolean;
  dropNotice?: WunschberichtDropNotice | null;
  onDismissDropNotice?: () => void;
  onChangeQuelle?: (quelle: WunschberichtSpec['quelle']) => void;
  onSpec: (spec: WunschberichtSpec) => void;
  onBerechnen: () => void;
  onExport: (format: WunschberichtFormat) => void;
  onNeuLaden: () => void;
  onVerschieben?: (tage: number) => void;
}

function Feld({ id, label, children }: { id: string; label: string; children: ReactNode }) {
  return (
    <div className="min-w-0">
      <label htmlFor={id} className="mb-1 block text-sm font-medium text-ink">
        {label}
      </label>
      {children}
    </div>
  );
}

export function WunschberichtAnsicht({
  katalog,
  ladt,
  fehler,
  fehlerQuelle,
  spec,
  ergebnis,
  loadingErgebnis,
  exporting,
  geaendert,
  dropNotice = null,
  onDismissDropNotice,
  onChangeQuelle,
  onSpec,
  onBerechnen,
  onExport,
  onNeuLaden,
  onVerschieben,
}: WunschberichtAnsichtProps) {
  const angebot = katalog ? verfuegbareSpalten(katalog, spec.quelle) : [];
  const maxTage = katalog?.max_zeitraum_tage ?? 0;
  const zeitraumUngueltig = katalog !== null && pruefeZeitraum(spec.von, spec.bis, maxTage) !== null;
  const meldung = katalog ? pruefeSpec(anfrageSpec(spec, katalog), katalog) : null;
  const datumKlasse = cn('min-h-[44px] text-sm', zeitraumUngueltig && 'border-danger-600');
  const wbFindings = auditWunschbericht({
    dropNotice,
    ergebnisZeilenCount: ergebnis ? ergebnis.zeilen.length : null,
    activeFilterCount: spec.filter.length,
    quelleLabel: spec.quelle === 'stempelungen' ? 'Stempelungen' : 'Buchungen',
  });

  return (
    <Card data-testid="wunschbericht-builder" padding="lg">
      <CardHeader className="mb-6 flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <CardTitle>Wunschbericht</CardTitle>
          <p className="mt-1 max-w-2xl text-sm text-ink-muted">
            Stellen Sie sich eine Auswertung selbst zusammen: Datenquelle, Spalten, Filter und
            Gruppierung über einen Zeitraum. Das Ergebnis lässt sich als CSV, Excel oder PDF mit
            GoBD-Hinweiskopf sichern.
          </p>
        </div>
        <div className="flex shrink-0 gap-2">
          <Button
            type="button"
            variant="secondary"
            size="sm"
            aria-label="30 Tage zurück"
            onClick={() => onVerschieben?.(-30)}
          >
            <ChevronLeft className="h-4 w-4" aria-hidden="true" />
            30 Tage zurück
          </Button>
          <Button
            type="button"
            variant="secondary"
            size="sm"
            aria-label="30 Tage vor"
            onClick={() => onVerschieben?.(30)}
          >
            30 Tage vor
            <ChevronRight className="h-4 w-4" aria-hidden="true" />
          </Button>
        </div>
      </CardHeader>

      <CardContent className="space-y-6">
        {fehlerQuelle === 'katalog' && fehler && (
          <ErrorBanner message={fehler} onRetry={onNeuLaden} retryLabel="Erneut laden" />
        )}

        {ladt && (
          <div role="status" className="flex items-center justify-center gap-3 py-10 text-sm text-ink-muted">
            <Spinner size="sm" />
            Spaltenkatalog wird geladen …
          </div>
        )}

        {katalog && (
          <form
            onSubmit={(event) => {
              event.preventDefault();
              onBerechnen();
            }}
            aria-label="Wunschbericht zusammenstellen"
            className="space-y-6"
          >
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-[minmax(0,200px)_minmax(0,170px)_minmax(0,170px)_minmax(0,140px)_auto] lg:items-end">
              <Feld id="wb-quelle" label="Datenquelle">
                <Select
                  id="wb-quelle"
                  value={spec.quelle}
                  onChange={(event) => {
                    const nextQuelle = event.target.value as WunschberichtSpec['quelle'];
                    if (onChangeQuelle) {
                      onChangeQuelle(nextQuelle);
                    } else {
                      onSpec({ ...spec, quelle: nextQuelle });
                    }
                  }}
                  className="min-h-[44px] text-sm"
                >
                  <option value="buchungen">Buchungen</option>
                  <option value="stempelungen">Stempelungen</option>
                </Select>
              </Feld>
              <Feld id="wb-von" label="Von">
                <Input
                  id="wb-von"
                  type="date"
                  value={spec.von}
                  aria-invalid={zeitraumUngueltig}
                  onChange={(event) => onSpec({ ...spec, von: event.target.value })}
                  className={datumKlasse}
                />
              </Feld>
              <Feld id="wb-bis" label="Bis">
                <Input
                  id="wb-bis"
                  type="date"
                  value={spec.bis}
                  aria-invalid={zeitraumUngueltig}
                  onChange={(event) => onSpec({ ...spec, bis: event.target.value })}
                  className={datumKlasse}
                />
              </Feld>
              <div>
                <p className="mb-1 text-sm font-medium text-ink-muted">Zeitraum</p>
                <p className="flex min-h-[44px] items-center text-sm tabular-nums text-ink">
                  {tagesText(spec.von, spec.bis, maxTage)}
                </p>
              </div>
              <div className="lg:justify-self-end">
                <Button type="submit" isLoading={loadingErgebnis} disabled={meldung !== null}>
                  Berechnen
                </Button>
              </div>
            </div>

            <WunschberichtAuswahl spec={spec} angebot={angebot} onSpec={onSpec} />

            <section aria-labelledby="wb-filter-titel" className="space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h4 id="wb-filter-titel" className="text-sm font-medium text-ink">
                  {`Filter (${spec.filter.length})`}
                </h4>
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  onClick={() =>
                    onSpec({ ...spec, filter: [...spec.filter, neuerFilter(katalog, spec.quelle)] })
                  }
                >
                  <Plus className="h-4 w-4" aria-hidden="true" />
                  Filter hinzufügen
                </Button>
              </div>
              {spec.filter.length === 0 ? (
                <p className="text-xs text-ink-muted">Ohne Filter stehen alle Zeilen im Bericht.</p>
              ) : (
                <div className="space-y-2">
                  {spec.filter.map((zeile, index) => (
                    <WunschberichtFilterZeile
                      key={index}
                      katalog={katalog}
                      zeile={zeile}
                      nr={index + 1}
                      spalten={angebot}
                      onAendern={(neu) =>
                        onSpec({
                          ...spec,
                          filter: spec.filter.map((alt, i) => (i === index ? neu : alt)),
                        })
                      }
                      onEntfernen={() =>
                        onSpec({ ...spec, filter: spec.filter.filter((_, i) => i !== index) })
                      }
                    />
                  ))}
                </div>
              )}
            </section>

            {fehlerQuelle === 'berechnen' && fehler && <ErrorBanner message={fehler} />}

            {meldung && (
              <InlineAlert variant="warning" title="Noch nicht möglich">
                {meldung}
              </InlineAlert>
            )}

            <LogikCheckBanner
              findings={wbFindings}
              onAction={(actionId) => {
                if (actionId === 'dismiss-drop-notice') {
                  onDismissDropNotice?.();
                } else if (actionId === 'clear-wb-filters') {
                  onSpec({ ...spec, filter: [] });
                }
              }}
            />
          </form>
        )}

        {ergebnis && (
          <>
            {geaendert && (
              <p role="status" className="text-sm text-ink-muted">
                Die Auswahl hat sich seit der letzten Berechnung geändert. Berechnen Sie erneut –
                der Export entspricht jeweils dem gezeigten Ergebnis.
              </p>
            )}
            <WunschberichtErgebnis
              ergebnis={ergebnis}
              exporting={exporting}
              fehler={fehlerQuelle === 'export' ? fehler : null}
              onExport={onExport}
            />
          </>
        )}
      </CardContent>
    </Card>
  );
}
