/**
 * Ergebnis einer Berechnung: Kopfzeile, Exporte und die Tabelle als Vorschau.
 * Die Liste scrollt im Seitenfluss; lange Ergebnisse werden gekürzt, der Export ist vollständig.
 */
import { FileSpreadsheet, FileText, Table, type LucideIcon } from 'lucide-react';
import { Button, ErrorBanner, ResizableMaximizeCanvas } from '../common';
import type { WunschberichtAntwort, WunschberichtFormat } from '../../services/analyticsService';

/** Zeilen in der Ansicht; alles Weitere steht nur im Export */
export const VORSCHAU_ZEILEN = 200;

const EXPORTE: ReadonlyArray<{ format: WunschberichtFormat; label: string; icon: LucideIcon }> = [
  { format: 'csv', label: 'CSV', icon: Table },
  { format: 'xlsx', label: 'Excel', icon: FileSpreadsheet },
  { format: 'pdf', label: 'PDF', icon: FileText },
];

export interface WunschberichtErgebnisProps {
  ergebnis: WunschberichtAntwort;
  exporting: WunschberichtFormat | null;
  /** Fehler des letzten Exports; steht bei den Export-Tasten, weil dort geklickt wurde */
  fehler: string | null;
  onExport: (format: WunschberichtFormat) => void;
}

export function WunschberichtErgebnis({ ergebnis, exporting, fehler, onExport }: WunschberichtErgebnisProps) {
  const anzahl = ergebnis.zeilen.length;
  const vorschau = ergebnis.zeilen.slice(0, VORSCHAU_ZEILEN);
  const weitere = anzahl - vorschau.length;
  const ueberschrift = `Ergebnis: ${anzahl} ${anzahl === 1 ? 'Zeile' : 'Zeilen'} · ${ergebnis.zeitraum}`;

  return (
    <ResizableMaximizeCanvas
      storageKey="wunschbericht-ergebnis"
      title={ueberschrift}
      subtitle={
        ergebnis.gruppiert_nach.length > 0
          ? `Gruppiert nach ${ergebnis.gruppiert_nach.join(', ')}`
          : undefined
      }
      className="mt-2"
    >
      <section aria-labelledby="wb-ergebnis-titel" className="space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0">
          <h4 id="wb-ergebnis-titel" className="text-base font-semibold text-ink">
            {ueberschrift}
          </h4>
          {ergebnis.gruppiert_nach.length > 0 && (
            <p className="mt-0.5 text-sm text-ink-muted">
              {`Gruppiert nach ${ergebnis.gruppiert_nach.join(', ')}`}
            </p>
          )}
        </div>
        <div className="space-y-2">
          <div className="flex flex-wrap gap-2" role="group" aria-label="Ergebnis exportieren">
            {EXPORTE.map(({ format, label, icon: Icon }) => (
              <Button
                key={format}
                type="button"
                variant="secondary"
                size="sm"
                aria-label={`${label} exportieren`}
                isLoading={exporting === format}
                disabled={exporting !== null && exporting !== format}
                onClick={() => onExport(format)}
              >
                {exporting !== format && <Icon className="h-4 w-4" aria-hidden="true" />}
                {label}
              </Button>
            ))}
          </div>
          <p className="max-w-md text-xs text-ink-muted">
            Jeder Export trägt den Hinweiskopf (Mandant, Zeitraum, Ersteller, Filter) und den
            GoBD-Hinweis, dass eine Auswertung kein Beleg ist.
          </p>
        </div>
      </div>

      {fehler && <ErrorBanner message={fehler} />}

      {anzahl === 0 ? (
        <p className="rounded-lg border border-dashed border-ink-border px-4 py-6 text-center text-sm text-ink-muted">
          Keine Zeilen für diese Auswahl.
        </p>
      ) : (
        <div className="overflow-x-auto rounded-lg border border-ink-border">
          <table className="w-full border-collapse text-sm">
            <caption className="sr-only">{ueberschrift}</caption>
            <thead>
              <tr className="bg-surface-sunken">
                {ergebnis.spalten.map((name, index) => (
                  <th
                    key={`${name}-${index}`}
                    scope="col"
                    className="whitespace-nowrap px-3 py-2 text-start font-semibold text-ink"
                  >
                    {name}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {vorschau.map((zeile, zeilenNr) => (
                <tr key={zeilenNr} className="border-t border-ink-border hover:bg-surface-sunken">
                  {zeile.map((zelle, spaltenNr) => (
                    <td
                      key={spaltenNr}
                      className="min-w-[6rem] px-3 py-2 align-top tabular-nums text-ink"
                    >
                      {zelle ?? '–'}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {weitere > 0 && (
        <p className="text-sm text-ink-muted">
          {`Vorschau der ersten ${VORSCHAU_ZEILEN} Zeilen, ${weitere} weitere stehen nur im Export.`}
        </p>
      )}
      </section>
    </ResizableMaximizeCanvas>
  );
}
