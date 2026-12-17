/**
 * Wirksame Tabellenstaende im gewaehlten Jahr, je Abschnitt ab seinem Stichtag:
 * woher der Stand kommt, seit wann er gilt, ob er bestaetigt ist - und der
 * Knopf dafuer.
 */
import React, { useEffect, useMemo, useRef } from 'react';
import { AlertOctagon, AlertTriangle, CheckCircle2 } from 'lucide-react';
import { Button } from '../common';
import type { BmfAktualitaetInfo, BmfBestaetigung } from '../../services/bmfService';
import { cn, formatDate } from '../../utils';
import { formatiereDatumsangaben, verdichteAbschnitte } from './bmfFormat';

interface Props {
  jahr: number;
  abschnitte: BmfAktualitaetInfo[];
  bestaetigungen: BmfBestaetigung[];
  /** Kennung, deren Bestaetigung gerade laeuft; die uebrigen Knoepfe ruhen solange. */
  aktiveKennung: string | null;
  onBestaetigen: (kennung: string) => void;
}

const ZUSTANDSZEILE: Record<
  BmfAktualitaetInfo['status'],
  { Icon: React.ComponentType<{ className?: string }>; farbe: string }
> = {
  bestaetigt: { Icon: CheckCircle2, farbe: 'text-success-600' },
  standard: { Icon: AlertTriangle, farbe: 'text-warning-600' },
  fehlt: { Icon: AlertOctagon, farbe: 'text-danger-600' },
};

export const BmfJahresAbschnitte: React.FC<Props> = ({
  jahr,
  abschnitte,
  bestaetigungen,
  aktiveKennung,
  onBestaetigen,
}) => {
  const sichtbare = useMemo(() => verdichteAbschnitte(abschnitte), [abschnitte]);
  // Nach der Bestaetigung unmountet der Knopf und der Fokus fielen auf <body>:
  // die Statuszeile des Abschnitts uebernimmt ihn (tabIndex -1 + ref).
  const statusZeilen = useRef(new Map<string, HTMLElement>());
  const laufendeKennung = useRef<string | null>(null);

  useEffect(() => {
    const beendet = laufendeKennung.current;
    laufendeKennung.current = aktiveKennung;
    if (!beendet || beendet === aktiveKennung) return;
    // nur beim Statuswechsel durch genau diese Aktion: bei gescheiterter
    // Bestaetigung bleibt der Knopf stehen und behaelt den Fokus
    const abschnitt = sichtbare.find((eintrag) => eintrag.kennung === beendet);
    if (abschnitt?.status === 'bestaetigt') statusZeilen.current.get(beendet)?.focus();
  }, [aktiveKennung, sichtbare]);

  return (
    <div data-testid="bmf-jahresabschnitte">
      <p className="text-sm font-medium text-ink">Wirksame Tabellenstände im Jahr {jahr}</p>
      <ul className="divide-y divide-ink-border">
        {sichtbare.map((abschnitt, index) => {
          const { Icon, farbe } = ZUSTANDSZEILE[abschnitt.status];
          const bestaetigtAm =
            abschnitt.status === 'bestaetigt' ? abschnitt.bestaetigt_am : null;
          const giltAb = abschnitt.gueltig_ab ? `gültig ab ${formatDate(abschnitt.gueltig_ab)}` : '';
          const standVon = abschnitt.stand_datum
            ? `Tabellenstand vom ${formatDate(abschnitt.stand_datum)}`
            : '';
          const entwertet = bestaetigungen.some(
            (eintrag) =>
              eintrag.jahr === jahr &&
              eintrag.kennung === abschnitt.kennung &&
              !eintrag.gueltig
          );
          return (
            <li key={`${abschnitt.bezugsdatum}-${abschnitt.kennung}`} className="py-2 text-sm">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div className="min-w-0">
                  {index > 0 && (
                    <p className="text-xs text-ink-muted">ab {formatDate(abschnitt.bezugsdatum)}</p>
                  )}
                  {abschnitt.quelle_hinweis && (
                    <p className="font-medium text-ink">
                      {formatiereDatumsangaben(abschnitt.quelle_hinweis)}
                    </p>
                  )}
                  {(standVon || giltAb) && (
                    <p className="text-xs text-ink-muted">{[standVon, giltAb].filter(Boolean).join(' · ')}</p>
                  )}
                </div>
                {abschnitt.status === 'standard' && abschnitt.kennung && (
                  <Button
                    type="button"
                    size="sm"
                    variant="secondary"
                    disabled={aktiveKennung !== null}
                    isLoading={aktiveKennung === abschnitt.kennung}
                    onClick={() => {
                      if (abschnitt.kennung) onBestaetigen(abschnitt.kennung);
                    }}
                    data-testid={`bmf-bestaetigen-${abschnitt.kennung}`}
                  >
                    Bestätigen
                  </Button>
                )}
              </div>
              <p
                ref={(element) => {
                  if (!abschnitt.kennung) return;
                  if (element) statusZeilen.current.set(abschnitt.kennung, element);
                  else statusZeilen.current.delete(abschnitt.kennung);
                }}
                tabIndex={-1}
                className="mt-1 flex items-center gap-1 text-xs text-ink-muted focus:rounded-sm focus:outline-none focus:ring-1 focus:ring-primary-500"
              >
                <Icon className={cn('h-3.5 w-3.5 shrink-0', farbe)} aria-hidden="true" />
                {abschnitt.status === 'bestaetigt' &&
                  (bestaetigtAm ? `Bestätigt am ${formatDate(bestaetigtAm)}` : 'Bestätigt')}
                {abschnitt.status === 'standard' && 'Nicht bestätigt'}
                {abschnitt.status === 'fehlt' && 'Kein Tabellenstand: zuerst einen Stand für dieses Jahr laden'}
              </p>
              {entwertet && (
                <p className="mt-1 flex items-center gap-1 text-xs text-ink-muted">
                  <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-ink-muted" aria-hidden="true" />
                  Frühere Bestätigung entwertet: der Stand wurde neu geladen
                </p>
              )}
            </li>
          );
        })}
      </ul>
    </div>
  );
};
