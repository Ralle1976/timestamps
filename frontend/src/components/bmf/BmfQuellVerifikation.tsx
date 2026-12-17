/**
 * Quell-Verifikation & Sachbearbeiter-Pruefvermerk fuer die BMF-Reisepauschalen:
 * zeigt Stand-Datum, gueltig ab, letzten Pruefzeitpunkt sowie den direkt im neuen
 * Tab oeffenbaren Link zur amtlichen BMF-Quelle samt 1-Klick-Bestaetigung.
 */
import React from 'react';
import { CheckCircle2, ExternalLink } from 'lucide-react';
import { Button } from '../common';
import type { BmfAktualitaetZeitraum, BmfVersionInfo } from '../../services/bmfService';
import { formatDate } from '../../utils';
import { formatPruefzeitpunkt, quelleHostname, sichereQuelleUrl } from './bmfFormat';

interface Props {
  jahr: number;
  aktualitaet: BmfAktualitaetZeitraum;
  version?: BmfVersionInfo | null;
  amtlicheQuelleUrl?: string;
  busy: string | null;
  onBestaetigen: () => void;
}

export const BmfQuellVerifikation: React.FC<Props> = ({
  jahr,
  aktualitaet,
  version = null,
  amtlicheQuelleUrl,
  busy,
  onBestaetigen,
}) => {
  const standDatum = aktualitaet.stand_datum ?? version?.stand_datum ?? null;
  const gueltigAb = aktualitaet.gueltig_ab ?? version?.gueltig_ab ?? null;
  const letztePruefung = formatPruefzeitpunkt(
    aktualitaet.letzte_pruefung ?? aktualitaet.bestaetigt_am
  );
  const geprueftAm = formatPruefzeitpunkt(aktualitaet.geprueft_am);
  const quelleUrl = sichereQuelleUrl(
    aktualitaet.quelle_url ?? version?.quelle_url ?? amtlicheQuelleUrl
  );
  const hatOffenenStand = aktualitaet.abschnitte.some(
    (abschnitt) => abschnitt.status === 'standard' && Boolean(abschnitt.kennung)
  );

  return (
    <div
      className="rounded-lg border border-ink-border bg-surface-sunken/50 p-3.5"
      data-testid="bmf-quell-verifikation"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-sm font-semibold text-ink">
            Amtliche BMF-Quelle &amp; Sachbearbeiter-Prüfvermerk
          </p>
          <p className="text-xs text-ink-muted">
            Die Pauschalen werden automatisch bereitgestellt. Nach Sichtprüfung der amtlichen
            BMF-Seite genügt ein Klick zur Freigabe für Auswertung &amp; Export.
          </p>
        </div>
        {quelleUrl && (
          <a
            href={quelleUrl}
            target="_blank"
            rel="noopener noreferrer"
            data-testid="bmf-card-quelle-link"
            className="inline-flex min-h-[34px] items-center gap-1.5 rounded-md border border-ink-border bg-surface px-2.5 py-1 text-xs font-semibold text-primary-ink transition-colors hover:border-primary-600 hover:underline"
          >
            Amtliche BMF-Quelle ({quelleHostname(quelleUrl)})
            <ExternalLink className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          </a>
        )}
      </div>

      <dl className="mt-3 grid grid-cols-1 gap-2.5 text-xs sm:grid-cols-3">
        <div className="rounded-md border border-ink-border bg-surface px-3 py-2">
          <dt className="text-ink-muted">Stand-Datum &amp; Gültigkeit</dt>
          <dd className="mt-0.5 font-medium tabular-nums text-ink">
            {standDatum ? `Stand ${formatDate(standDatum)}` : `Kein Stand für ${jahr}`}
            {gueltigAb && ` · gültig ab ${formatDate(gueltigAb)}`}
          </dd>
        </div>
        <div className="rounded-md border border-ink-border bg-surface px-3 py-2">
          <dt className="text-ink-muted">Letzter Prüfzeitpunkt</dt>
          <dd className="mt-0.5 font-medium tabular-nums text-ink">
            {letztePruefung ? `Bestätigt am ${letztePruefung}` : `Noch nicht für ${jahr} bestätigt`}
            {aktualitaet.bestaetigt_von && (
              <span className="block font-normal text-ink-muted">
                Prüfer-ID: {aktualitaet.bestaetigt_von.slice(0, 8)}
              </span>
            )}
          </dd>
        </div>
        <div className="rounded-md border border-ink-border bg-surface px-3 py-2">
          <dt className="text-ink-muted">Abruf- &amp; Status-Check</dt>
          <dd className="mt-0.5 font-medium tabular-nums text-ink">
            {geprueftAm ? `Geprüft am ${geprueftAm}` : 'Live bei Seitenaufruf geprüft'}
          </dd>
        </div>
      </dl>

      <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
        {hatOffenenStand ? (
          <Button
            type="button"
            variant="primary"
            size="sm"
            disabled={busy !== null}
            isLoading={busy === 'quelle-bestaetigen'}
            onClick={onBestaetigen}
            data-testid="bmf-quelle-bestaetigen"
          >
            <CheckCircle2 className="mr-2 h-4 w-4" aria-hidden="true" />
            Quelle prüfen &amp; aktuellen Stand für Auswertung bestätigen
          </Button>
        ) : aktualitaet.status === 'bestaetigt' ? (
          <p
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-success-600"
            data-testid="bmf-quelle-bestaetigt-badge"
          >
            <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
            Aktueller Stand für Auswertung {jahr} geprüft und bestätigt
          </p>
        ) : null}
        <span className="text-xs text-ink-muted">
          Kein Abtippen nötig — Änderungen nur über offizielles BMF-Schreiben/JSON-Stand.
        </span>
      </div>
    </div>
  );
};
