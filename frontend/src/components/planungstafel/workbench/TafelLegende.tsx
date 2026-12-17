/**
 * Legende unter der Tafel (Planer 2.0): Einsatz-Farben je Farbmodus — mit
 * den Namen, die die Farbtöne gerade meinen —, Schicht-Kennzeichen,
 * Fehlzeiten-Kürzel, Auslastung und Konfliktzeichen — und der Einstieg in
 * die Urlaubskonto-Matrix, der die Seite nicht verlässt.
 */
import { AlertTriangle, CalendarRange, Minus } from 'lucide-react';
import { Button } from '../../common';
import { FEHLZEIT_LEGENDE } from '../../../utils/fehlzeiten';
import { FARBMODI, PLAN_FARBE, type Farbmodus } from './farben';
import { BADGE_FOLGE, BADGE_META } from './hinweise';
import { SLOTS, SLOT_BUCHSTABE, SLOT_KURZ } from './schichtZeiten';
import { SLOT_BADGE } from './tafelTypen';
import TafelBadge from './TafelBadge';

const LEGENDE: Record<Farbmodus, { klasse: string; label: string }[]> = {
  status: [
    { klasse: 'border-l-primary-600 bg-primary-600/10', label: 'geplant' },
    { klasse: 'border-l-success-600 bg-success-50', label: 'bestätigt' },
    { klasse: 'border-l-ink-border bg-transparent', label: 'abgesagt' },
  ],
  auftrag: PLAN_FARBE.map((klasse, i) => ({ klasse, label: `Auftrag ${i + 1}` })),
  qualifikation: PLAN_FARBE.map((klasse, i) => ({ klasse, label: `Qualifikation ${i + 1}` })),
  auslastung: [
    { klasse: 'border-l-plan-under bg-plan-under/10', label: 'unterbucht' },
    { klasse: 'border-l-success-600 bg-success-50', label: 'ausgelastet' },
    { klasse: 'border-l-danger-600 bg-danger-50', label: 'überbucht' },
  ],
};

const MAX_NAMEN = 8;
const Gruppe = 'flex flex-wrap items-center gap-x-3 gap-y-1.5';
const Trenner = <span className="h-3.5 w-px bg-ink-border" aria-hidden="true" />;

/** Was ein Farbton gerade bedeutet: Nummer der Auftrags-Farbe und sichtbarer Name. */
export interface FarbSchluessel {
  index: number;
  name: string;
}

interface Props {
  farbmodus: Farbmodus;
  /** Nur Fahrzeuge/Maschinen im Blick: die Fehlzeiten-Kürzel würden nichts erklären. */
  mitFehlzeiten: boolean;
  onFehlzeiten(): void;
  /** Sichtbare Aufträge bzw. Qualifikationen — sie entschlüsseln die sechs Farbtöne. */
  schluessel?: FarbSchluessel[];
}

export default function TafelLegende({ farbmodus, mitFehlzeiten, onFehlzeiten, schluessel = [] }: Props) {
  const titel = FARBMODI.find((f) => f.id === farbmodus)?.label ?? '';
  // Bei Auftrag und Qualifikation wechseln sechs Farbtöne; ohne sichtbaren Namen bleibt das Muster als Beispiel.
  const wechselnd = farbmodus === 'auftrag' || farbmodus === 'qualifikation';
  const eintraege = wechselnd && schluessel.length
    ? schluessel.map((s) => ({ klasse: PLAN_FARBE[s.index - 1] ?? '', label: s.name }))
    : LEGENDE[farbmodus];
  return (
    <div
      aria-label="Legende"
      className="flex flex-col gap-2 rounded-lg border border-ink-border bg-surface px-4 py-2.5 text-xs text-ink lg:flex-row lg:items-center lg:justify-between"
    >
      <div className="flex flex-col gap-2 lg:flex-row lg:items-center lg:gap-4">
        <div className={Gruppe}>
          <span className="font-semibold">Einsätze nach {titel}</span>
          {eintraege.slice(0, MAX_NAMEN).map((e, i) => (
            <span key={`${e.label}-${i}`} className="inline-flex max-w-[180px] items-center gap-1.5">
              <span
                className={`inline-block h-2.5 w-2.5 rounded-sm border-l-[3px] ${e.klasse}`}
                aria-hidden="true"
              />
              <span className="min-w-0 truncate">{e.label}</span>
            </span>
          ))}
          {eintraege.length > MAX_NAMEN && (
            <span className="text-ink-muted" title={eintraege.slice(MAX_NAMEN).map((e) => e.label).join(', ')}>
              + {eintraege.length - MAX_NAMEN} weitere
            </span>
          )}
          {wechselnd && !schluessel.length && <span className="text-ink-muted">Farbe wechselt je {titel}</span>}
        </div>
        {Trenner}
        <div className={Gruppe}>
          <span className="inline-flex items-center gap-1.5">
            <span
              className="inline-flex gap-0.5"
              role="img"
              aria-label={`Schicht-Kürzel: ${SLOTS.map((s) => `${SLOT_BUCHSTABE[s]} ${SLOT_KURZ[s]}`).join(', ')}`}
            >
              {SLOTS.map((s) => (
                <span key={s} className={`${SLOT_BADGE} border-ink-border bg-surface text-ink`} aria-hidden="true">
                  {SLOT_BUCHSTABE[s]}
                </span>
              ))}
            </span>
            Schicht
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className={`${SLOT_BADGE} border-success-600 bg-success-600 text-white`} aria-hidden="true">T</span>
            bestätigt
          </span>
        </div>
        {mitFehlzeiten && (
          <>
            {Trenner}
            <div className={Gruppe}>
              {FEHLZEIT_LEGENDE.map((item) => (
                <span key={item.gruppe} className="inline-flex items-center gap-1">
                  <span className={`inline-flex min-w-[24px] items-center justify-center rounded border px-1 py-0.5 text-[10px] font-bold leading-none ${item.badgeClass}`}>
                    {item.kuerzel}
                  </span>
                  <span className="text-ink-muted">{item.kurzLabel}</span>
                </span>
              ))}
            </div>
          </>
        )}
        {Trenner}
        <div className={Gruppe}>
          <span className="inline-flex items-center gap-1 text-danger-600">
            <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />blockiert
          </span>
          <span className="inline-flex items-center gap-1 text-plan-under">
            <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />Hinweis
          </span>
          <span className="inline-flex items-center gap-1 text-plan-under">
            <Minus className="h-3.5 w-3.5" aria-hidden="true" />unterbucht
          </span>
          <span className="inline-flex items-center gap-1 text-danger-600">
            <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />überbucht
          </span>
        </div>
        {Trenner}
        <div className={Gruppe}>
          <span className="font-semibold">Hinweise</span>
          {BADGE_FOLGE.map((typ) => {
            const meta = BADGE_META[typ];
            return <TafelBadge key={typ} badge={{ typ, text: meta.label, hart: meta.hart }} mitText />;
          })}
        </div>
      </div>
      <Button variant="secondary" size="sm" onClick={onFehlzeiten} className="self-start lg:self-auto">
        <CalendarRange className="mr-1.5 h-3.5 w-3.5 text-primary-600" aria-hidden="true" />
        Urlaub &amp; Fehlzeiten ansehen
      </Button>
    </div>
  );
}
