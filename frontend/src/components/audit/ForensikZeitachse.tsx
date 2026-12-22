/**
 * Ansicht der Forensik-Zeitachse: Filter, Zustände und die nach Erfassungstag
 * gegliederte Liste. Reine Ansicht - der Container lädt, sie zeigt.
 */
import { ChevronLeft, ChevronRight, History, Info, AlertTriangle } from 'lucide-react';
import {
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  EmptyState,
  ErrorBanner,
  InlineAlert,
  Spinner,
} from '../common';
import type { ForensikAntwort } from '../../services';
import { useI18n } from '../../i18n';
import { MAX_ZEITRAUM_TAGE, pruefeZeitraum } from '../../utils/zeitraum';
import { ForensikEreignisCard } from './ForensikEreignisCard';
import { ForensikFilterForm } from './ForensikFilterForm';
import { ForensikLegende, ForensikZusammenfassung } from './ForensikLegende';
import { LIMIT, gruppierenNachTag, type ForensikFilter } from './forensikUtils';

export interface ForensikZeitachseProps {
  filter: ForensikFilter;
  mitarbeiterOptionen: ReadonlyArray<{ id: string; name: string }>;
  mitarbeiterFehler: boolean;
  /** Der Filter weicht von der Suche ab, deren Ergebnis gerade steht */
  geaendert: boolean;
  loading: boolean;
  fehler: string | null;
  daten: ForensikAntwort | null;
  onFilter: (aenderung: Partial<ForensikFilter>) => void;
  onSuchen: () => void;
  onVerschieben?: (tage: number) => void;
}

export function ForensikZeitachse({
  filter,
  mitarbeiterOptionen,
  mitarbeiterFehler,
  geaendert,
  loading,
  fehler,
  daten,
  onFilter,
  onSuchen,
  onVerschieben,
}: ForensikZeitachseProps) {
  const { t } = useI18n();
  const zeitraumFehler = pruefeZeitraum(filter.von, filter.bis, MAX_ZEITRAUM_TAGE);
  const gruppen = daten ? gruppierenNachTag(daten.ereignisse) : [];
  const limitText = `Das Limit von ${LIMIT} Ereignissen ist erreicht – die Liste ist unvollständig.`;

  return (
    <Card data-testid="forensik-timeline" padding="lg">
      <CardHeader className="mb-6 flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <CardTitle>{t('audit.forensicTimeline.title')}</CardTitle>
          <p className="mt-1 max-w-2xl text-sm text-ink-muted">
            {t('audit.forensicTimeline.subtitle')}
          </p>
        </div>
        <div className="flex max-w-full flex-wrap gap-2">
          <Button
            type="button"
            variant="secondary"
            size="sm"
            aria-label={t('common.shiftBack30')}
            onClick={() => onVerschieben?.(-30)}
          >
            <ChevronLeft className="me-1.5 h-4 w-4" aria-hidden="true" />
            {t('common.shiftBack30')}
          </Button>
          <Button
            type="button"
            variant="secondary"
            size="sm"
            aria-label={t('common.shiftForward30')}
            onClick={() => onVerschieben?.(30)}
          >
            {t('common.shiftForward30')}
            <ChevronRight className="ms-1.5 h-4 w-4" aria-hidden="true" />
          </Button>
        </div>
      </CardHeader>

      <CardContent className="space-y-4">
        <ForensikFilterForm
          filter={filter}
          zeitraumFehler={zeitraumFehler}
          mitarbeiterOptionen={mitarbeiterOptionen}
          mitarbeiterFehler={mitarbeiterFehler}
          loading={loading}
          onFilter={onFilter}
          onSuchen={onSuchen}
        />

        {zeitraumFehler ? (
          <p id="forensik-zeitraum" role="alert" className="flex items-start gap-2 text-sm font-medium text-danger-600">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            {zeitraumFehler}
          </p>
        ) : geaendert ? (
          <p role="status" className="flex items-start gap-2 text-sm text-ink-muted">
            <Info className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            Filter geändert – zum Anwenden erneut suchen.
          </p>
        ) : null}

        {fehler && <ErrorBanner message={fehler} onRetry={onSuchen} />}

        {daten === null && !fehler && loading && (
          <div role="status" className="flex items-center justify-center gap-3 py-10 text-sm text-ink-muted">
            <Spinner size="sm" />
            Forensik wird geladen …
          </div>
        )}

        {daten && (
          <div className="space-y-4">
            {daten.limit_erreicht && (
              <InlineAlert variant="warning" title={limitText}>
                Zeitraum verkürzen oder Ereignistypen und Mitarbeiter eingrenzen. Änderungen,
                Anträge und Entscheidungen werden bevorzugt gezeigt, Stempel füllen die übrigen Plätze.
              </InlineAlert>
            )}

            {gruppen.length === 0 ? (
              <EmptyState
                icon={History}
                title="Keine Ereignisse in diesem Zeitraum"
                description={
                  filter.nurAnomalien
                    ? 'Für diese Auswahl liegt keine Auffälligkeit vor.'
                    : 'Für diese Auswahl liegen keine Ereignisse vor.'
                }
              />
            ) : (
              <>
                <ForensikZusammenfassung daten={daten} />
                {gruppen.map((gruppe) => (
                  <section key={gruppe.label} aria-label={gruppe.label} className="space-y-3">
                    <h4 className="border-b border-ink-border pb-1.5 text-sm font-semibold uppercase tracking-wide text-ink-muted">
                      {gruppe.label}
                    </h4>
                    {gruppe.ereignisse.map((ereignis) => (
                      <ForensikEreignisCard key={ereignis.id} ereignis={ereignis} />
                    ))}
                  </section>
                ))}
              </>
            )}

            <ForensikLegende schwellen={daten.schwellen} />
          </div>
        )}
      </CardContent>
    </Card>
  );
}
