/**
 * Hinweisbanner der BMF-Pauschalen fuer Auswertung, Export und Einstellungen.
 * Zustand, Symbol und Wortlaut kommen vom Server und stehen wortgleich in der
 * Fussnote des Exports; die Schichtkante und das Symbol unterscheiden die
 * Zustaende zusaetzlich zur Farbe.
 */
import React from 'react';
import { ExternalLink } from 'lucide-react';
import { Link } from 'react-router-dom';
import { InlineAlert, type InlineAlertVariant } from '../common';
import type { BmfAktualitaetZeitraum } from '../../services/bmfService';
import { formatDate } from '../../utils';
import {
  formatiereDatumsangaben,
  formatPruefzeitpunkt,
  jahresLabel,
  quelleHostname,
  sichereQuelleUrl,
} from './bmfFormat';

const ZUSTAND: Record<
  BmfAktualitaetZeitraum['status'] | 'fallback',
  { variante: InlineAlertVariant; titel: string; text: 'warnung' | 'hinweis' }
> = {
  bestaetigt: { variante: 'success', titel: 'bestätigt', text: 'hinweis' },
  standard: { variante: 'warning', titel: 'nicht bestätigt', text: 'warnung' },
  fehlt: { variante: 'danger', titel: 'ohne Tabellenstand', text: 'warnung' },
  fallback: { variante: 'danger', titel: 'Registry nicht lesbar', text: 'warnung' },
};

interface Props {
  aktualitaet: BmfAktualitaetZeitraum;
  /** Wohin der Hinweis fuehrt, z. B. Admins in die Einstellungen. */
  link?: { label: string; to: string };
}

export const BmfStatusBanner: React.FC<Props> = ({ aktualitaet, link }) => {
  const zustand = ZUSTAND[aktualitaet.fallback ? 'fallback' : aktualitaet.status];
  const quelleUrl = sichereQuelleUrl(aktualitaet.quelle_url);
  const letztePruefung = formatPruefzeitpunkt(
    aktualitaet.letzte_pruefung ?? aktualitaet.bestaetigt_am
  );
  const geprueftAm = formatPruefzeitpunkt(aktualitaet.geprueft_am);
  const zeigeMeta =
    Boolean(aktualitaet.stand_datum) ||
    Boolean(aktualitaet.gueltig_ab) ||
    Boolean(letztePruefung) ||
    Boolean(geprueftAm);

  return (
    <InlineAlert
      variant={zustand.variante}
      title={`BMF-Pauschalen ${jahresLabel(aktualitaet)}: ${zustand.titel}`}
      data-testid="bmf-status-banner"
    >
      <p>{formatiereDatumsangaben(aktualitaet[zustand.text])}</p>
      {zeigeMeta && (
        <div
          className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-ink-muted"
          data-testid="bmf-status-meta"
        >
          {aktualitaet.stand_datum && (
            <span>
              Stand:{' '}
              <strong className="font-medium text-ink">{formatDate(aktualitaet.stand_datum)}</strong>
            </span>
          )}
          {aktualitaet.gueltig_ab && (
            <span>
              Gültig ab:{' '}
              <strong className="font-medium text-ink">{formatDate(aktualitaet.gueltig_ab)}</strong>
            </span>
          )}
          {letztePruefung ? (
            <span>
              Letzte Prüfung: <strong className="font-medium text-ink">{letztePruefung}</strong>
            </span>
          ) : (
            aktualitaet.status !== 'fehlt' && (
              <span>
                Letzte Prüfung: <strong className="font-medium text-ink">noch offen</strong>
              </span>
            )
          )}
          {geprueftAm && <span>Prüf-Check: {geprueftAm}</span>}
        </div>
      )}
      {(quelleUrl || link) && (
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 pt-1.5">
          {quelleUrl && (
            <a
              href={quelleUrl}
              target="_blank"
              rel="noopener noreferrer"
              data-testid="bmf-quelle-link"
              className="inline-flex min-h-[44px] sm:min-h-[28px] items-center gap-1 font-semibold text-primary-ink hover:underline"
            >
              Amtliche BMF-Quelle ({quelleHostname(quelleUrl)})
              <ExternalLink className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            </a>
          )}
          {link && (
            <Link to={link.to} className="inline-flex min-h-[44px] sm:min-h-[28px] items-center font-semibold text-primary-ink hover:underline">
              {link.label}
            </Link>
          )}
        </div>
      )}
    </InlineAlert>
  );
};
