/**
 * 2D-Zwilling der Schichtplanwand (S-VR-Planer): Ressourcen mit je vier Schichtzeilen
 * über den Tagen der Woche — dieselben Zellen wie die In-World-Wand. Der Klick wählt
 * die Zelle; Form, Farbe und Label tragen jeden Status.
 */
import React from 'react';
import type { Slot, ZeileOut } from '../../services/planungstafelService';
import { EmptyState } from '../common';
import { cn } from '../../utils/cn';
import { wandZeilen } from './vrBoardAuswahl';
import { isoDatum, istWochenende, tagLabel, tageZwischen, wocheLabel } from './vrKalender';
import { useVrRaum } from './vrRaumKontext';
import { SLOT_LABEL, SLOT_REIHENFOLGE } from './vrWallLayout';

const STATUS_LABEL = { geplant: 'geplant', bestaetigt: 'bestätigt', abgesagt: 'abgesagt' } as const;
const STATUS_FARBE = { geplant: 'bg-ink-strong', bestaetigt: 'bg-success-600', abgesagt: 'bg-danger-600' } as const;

function ZellenKnopf({ zeile, datum, slot }: { zeile: ZeileOut; datum: string; slot: Slot }) {
  const { stand, raum } = useVrRaum();
  const einsatz = zeile.einsaetze.find((e) => e.datum === datum && e.slot === slot);
  const abwesenheit = zeile.abwesenheiten.find((a) => a.von_datum <= datum && datum <= a.bis_datum);
  const konflikt = zeile.konflikte.find((k) => k.datum === datum && k.slot === slot);
  const hart = konflikt?.hart !== false;
  const auswahl = stand.auswahl;
  const gewaehlt = !!auswahl && auswahl.zeileId === zeile.zeile_id && auswahl.datum === datum && auswahl.slot === slot;
  const inhalt = einsatz
    ? `${einsatz.auftrag_name ?? 'ohne Auftrag'}${einsatz.start_zeit ? ` ${einsatz.start_zeit}–${einsatz.end_zeit ?? ''}` : ''}`
    : abwesenheit
      ? `${abwesenheit.typ_label}${abwesenheit.genehmigt === false ? ' (beantragt)' : ''}`
      : 'frei';
  const label = `${zeile.name}, ${tagLabel(datum)}, ${SLOT_LABEL[slot]}: ${inhalt}${einsatz ? `, ${STATUS_LABEL[einsatz.status]}` : ''}${
    konflikt ? `. ${hart ? 'Konflikt' : 'Hinweis'}: ${konflikt.text}` : ''
  }`;

  return (
    <button
      type="button"
      title={label}
      aria-label={label}
      aria-pressed={gewaehlt}
      disabled={stand.busy}
      onClick={() => raum.zelleWaehlen({ zeileId: zeile.zeile_id, datum, slot })}
      className={cn(
        'min-h-[44px] w-full rounded-md border px-2 py-1.5 text-left text-xs transition-colors hover:border-primary-600',
        gewaehlt ? 'border-primary-600 ring-2 ring-primary-600' : 'border-ink-border',
        stand.umlegen && einsatz?.id === stand.umlegen && 'border-dashed border-ink-strong',
        abwesenheit || (konflikt && !hart) ? 'bg-warning-50' : konflikt ? 'bg-danger-50' : einsatz ? 'bg-surface' : 'bg-surface-canvas',
      )}
    >
      <span className="flex min-w-0 items-center gap-1.5">
        {einsatz && <span aria-hidden="true" className={cn('inline-block h-2 w-2 shrink-0 rounded-full', STATUS_FARBE[einsatz.status])} />}
        {konflikt && (
          <span aria-hidden="true" className={cn('shrink-0 text-sm font-bold leading-none', hart ? 'text-danger-600' : 'text-warning-600')}>
            {hart ? '▲' : '◆'}
          </span>
        )}
        <span className={cn('truncate', !einsatz && !abwesenheit && 'text-ink-muted')}>{inhalt}</span>
      </span>
      {einsatz?.maschine_name && <span className="block truncate text-[11px] text-ink-muted">{einsatz.maschine_name}</span>}
    </button>
  );
}

export const VrPlanerTabelle: React.FC = () => {
  const { stand } = useVrRaum();
  const tage = tageZwischen(stand.von, stand.bis);
  const heute = isoDatum(new Date());
  const woche = wocheLabel(stand.von, stand.bis);

  if (stand.boardFehler) {
    return (
      <p role="alert" className="rounded-lg border border-danger-600 bg-danger-50 px-3 py-2 text-xs text-ink">
        Fehler beim Laden der Planungstafel: {stand.boardFehler}
      </p>
    );
  }
  if (!stand.board) {
    return (
      <p role="status" className="px-1 py-2 text-xs text-ink-muted">
        Lade Planungstafel …
      </p>
    );
  }
  const zeilen = wandZeilen(stand.fokus, stand.board);
  if (zeilen.length === 0) {
    return <EmptyState title="Keine Zeilen für diesen Fokus" description="Andere Station wählen oder den Fokus aufheben." />;
  }

  return (
    <div className="overflow-x-auto rounded-lg border border-ink-border bg-surface">
      <table className="w-full min-w-[720px] border-separate border-spacing-0 text-xs">
        <caption className="px-3 py-2 text-left text-ink-muted">
          Einsatz- und Schichtplan {woche} — Zelle wählen, um einen Einsatz anzulegen, zu ändern, umzulegen oder zu stornieren.
        </caption>
        <thead>
          <tr>
            <th scope="col" className="sticky left-0 z-10 bg-surface px-3 py-2 text-left font-semibold text-ink">
              Ressource
            </th>
            <th scope="col" className="px-2 py-2 text-left font-semibold text-ink-muted">
              Schicht
            </th>
            {tage.map((tag) => (
              <th
                scope="col"
                key={tag}
                className={cn(
                  'border-l border-ink-border px-2 py-2 text-left font-semibold',
                  tag === heute ? 'text-primary-ink' : istWochenende(tag) ? 'text-ink-muted' : 'text-ink',
                )}
              >
                {tagLabel(tag)}
                {tag === heute && <span className="ms-1.5 text-[11px] font-normal">Heute</span>}
                {stand.board?.feiertage?.[tag] && (
                  <span className="block text-[11px] font-normal text-warning-600">{stand.board.feiertage[tag]}</span>
                )}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {zeilen.map((zeile, i) =>
            SLOT_REIHENFOLGE.map((slot, s) => (
              <tr key={`${zeile.zeile_id}-${slot}`} className={i % 2 === 1 ? 'bg-surface-canvas' : undefined}>
                {s === 0 && (
                  <th
                    scope="rowgroup"
                    rowSpan={SLOT_REIHENFOLGE.length}
                    className={cn('sticky left-0 z-10 px-3 py-2 text-left align-top', i % 2 === 1 ? 'bg-surface-canvas' : 'bg-surface')}
                  >
                    <span className="block font-semibold text-ink">{zeile.name}</span>
                    {zeile.plan_stunden !== undefined && (
                      <span className="block text-[11px] text-ink-muted">
                        {zeile.plan_stunden.toFixed(1)} h geplant{zeile.soll_stunden !== undefined ? ` / ${zeile.soll_stunden.toFixed(1)} h` : ''}
                      </span>
                    )}
                    {zeile.konflikte.length > 0 && (
                      <span
                        className={cn(
                          'text-[11px] font-semibold',
                          zeile.konflikte.some((k) => k.hart !== false) ? 'text-danger-600' : 'text-warning-600',
                        )}
                      >
                        ▲ {zeile.konflikte.length} {zeile.konflikte.length === 1 ? 'Konflikt' : 'Konflikte'}
                      </span>
                    )}
                  </th>
                )}
                <th scope="row" className={cn('px-2 text-left text-[11px] font-normal text-ink-muted', s === 0 && 'border-t-2 border-t-ink-strong')}>
                  {SLOT_LABEL[slot]}
                </th>
                {tage.map((tag) => (
                  <td key={tag} className={cn('border-l border-ink-border px-1 py-1', s === 0 && 'border-t-2 border-t-ink-strong')}>
                    <ZellenKnopf zeile={zeile} datum={tag} slot={slot} />
                  </td>
                ))}
              </tr>
            )),
          )}
        </tbody>
      </table>
    </div>
  );
};
