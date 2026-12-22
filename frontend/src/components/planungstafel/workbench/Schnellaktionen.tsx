/**
 * Schnellaktionen (Planer 2.0): der direkte Einstieg — Serie, Projektphase,
 * Entwürfe bestätigen — und gleich darunter der einklappbare Leitfaden.
 * Beides steht oben auf jedem Tab, damit der Einstieg ohne Vorwissen klar ist.
 */
import { useState } from 'react';
import { CalendarPlus, CheckCircle2, Copy, Milestone } from 'lucide-react';
import { getErrorMessage } from '../../../services';
import { BereichsLeitfaden, Button, InfoTooltip } from '../../common';
import {
  FUNKTIONEN, LEITFADEN_KURZ, LEITFADEN_KEY, LEITFADEN_TITEL, SCHRITTE, type Sprung,
} from './leitfaden';

const ENTWURF_HINT =
  'Macht alle offenen Entwürfe (Status „geplant“) der geladenen Tafel zu bestätigten Einsätzen — Zeiten und Ressourcen bleiben unverändert. '
  + 'Für Tafel-Einsätze gilt kein Freigabe-Horizont: Der Horizont aus den Einstellungen betrifft nur Termine des Terminplans.';
const KEIN_HORIZONT = 'Für Tafel-Einsätze gilt kein Freigabe-Horizont — sie gelten ab sofort als bestätigt.';
const KOPIER_HINT =
  'Aktive Einsätze einer Woche in eine andere kopieren. Nur konfliktfreie Einsätze werden übernommen.';

interface Props {
  /** Offene Entwürfe (Status „geplant“) der geladenen Tafel. */
  entwuerfe: number;
  onSerie(): void;
  onPhase(): void;
  onBestaetigen(): Promise<number>;
  /** Öffnet den Dialog „Woche kopieren“ (Slice 2). */
  onWocheKopieren(): void;
  onSprung(sprung: Sprung): void;
}

export default function Schnellaktionen({
  entwuerfe, onSerie, onPhase, onBestaetigen, onWocheKopieren, onSprung,
}: Props) {
  const [busy, setBusy] = useState(false);
  const [meldung, setMeldung] = useState('');

  async function bestaetigen() {
    setBusy(true);
    try {
      const n = await onBestaetigen();
      setMeldung(n === 0
        ? 'Kein offener Entwurf mehr.'
        : `${n} ${n === 1 ? 'Entwurf bestätigt.' : 'Entwürfe bestätigt.'} ${KEIN_HORIZONT}`);
    } catch (err) {
      setMeldung(`Nicht bestätigt — ${getErrorMessage(err)}`);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <section
        aria-label="Schnellaktionen"
        data-testid="planer-schnellaktionen"
        className="zr-schichtkante-akzent rounded-lg border border-ink-border bg-surface px-4 py-3 shadow-sm"
      >
        <div className="flex flex-wrap items-center gap-2">
          <Button variant="primary" onClick={onSerie} data-testid="planer-serie-oeffnen">
            <CalendarPlus className="me-1.5 h-4 w-4" aria-hidden="true" />
            + Einsatz / Serientermin
          </Button>
          <Button variant="secondary" onClick={onPhase} data-testid="planer-phase-oeffnen">
            <Milestone className="me-1.5 h-4 w-4" aria-hidden="true" />
            + Projektphase planen
          </Button>
          <Button variant="secondary" onClick={onWocheKopieren} data-testid="planer-woche-kopieren-oeffnen">
            <Copy className="me-1.5 h-4 w-4" aria-hidden="true" />
            Woche kopieren
          </Button>
          <InfoTooltip text={KOPIER_HINT} />
          <Button
            variant="secondary"
            disabled={entwuerfe === 0}
            isLoading={busy}
            onClick={() => void bestaetigen()}
            data-testid="planer-entwuerfe-bestaetigen"
          >
            <CheckCircle2 className="me-1.5 h-4 w-4" aria-hidden="true" />
            {`Entwürfe bestätigen (${entwuerfe})`}
          </Button>
          <InfoTooltip text={ENTWURF_HINT} />
          {/* Die Region steht immer im DOM — sonst wird die Meldung beim Erscheinen nicht vorgelesen. */}
          <p aria-live="polite" className="basis-full text-sm text-ink-muted">{meldung}</p>
        </div>
      </section>
      <BereichsLeitfaden
        titel={LEITFADEN_TITEL}
        kurzbeschreibung={LEITFADEN_KURZ}
        schritte={SCHRITTE}
        speicherSchluessel={LEITFADEN_KEY}
      >
        <FunktionsListe onSprung={onSprung} />
      </BereichsLeitfaden>
    </>
  );
}

function FunktionsListe({ onSprung }: { onSprung(sprung: Sprung): void }) {
  return (
    <dl className="grid gap-x-6 gap-y-3 md:grid-cols-2 xl:grid-cols-4">
      {FUNKTIONEN.map((funktion) => {
        const { name, text, sprung } = funktion;
        return (
          <div key={name} className="flex flex-col gap-0.5">
            <dt className="text-xs font-semibold text-ink">{name}</dt>
            <dd className="flex flex-col gap-0.5 text-xs leading-5 text-ink-muted">
              <span>{text}</span>
              {sprung && (
                <button
                  type="button"
                  onClick={() => onSprung(sprung)}
                  className="inline-flex min-h-[24px] self-start items-center text-xs font-semibold text-primary-ink underline hover:no-underline"
                >
                  {sprung.label}
                </button>
              )}
            </dd>
          </div>
        );
      })}
    </dl>
  );
}
