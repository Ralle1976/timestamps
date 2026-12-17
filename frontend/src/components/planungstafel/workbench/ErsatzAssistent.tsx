/**
 * Ersatz-Assistent (Planer 2.0, Slice 2): Ein Mitarbeiter-Einsatz mit
 * hartem Konflikt — wer kann ihn übernehmen? Der Server nennt die Gründe
 * und die freien, qualifizierten Kandidaten, die gleiche Kolonne zuerst.
 */
import { useCallback, useEffect, useState } from 'react';
import { getErrorMessage } from '../../../services';
import type { EinsatzOut } from '../../../services/planungstafelService';
import {
  getErsatzvorschlag, type ErsatzKandidat, type ErsatzVorschlag,
} from '../../../services/planungstafelAssistentService';
import { Button, InlineAlert, Spinner } from '../../common';
import { useDialogFokus } from './dialogFokus';
import { tagMonatJahr } from './kalenderRaster';
import { SLOT_KURZ } from './schichtZeiten';

/** Luftlinie aus Metern: volle Kilometer mit Komma, darunter „unter 1 km“. */
function luftlinieText(m: number): string {
  const km = Math.round(m / 100) / 10;
  return km < 1 ? 'Luftlinie unter 1 km' : `Luftlinie ca. ${String(km).replace('.', ',')} km`;
}

interface AnsichtProps {
  name: string;
  vorschlag: ErsatzVorschlag;
  /** Während des Übertragens — kein Kandidat lässt sich dann wählen. */
  disabled: boolean;
  onUebertragen(kandidat: ErsatzKandidat): void;
}

/** Ergebnis-Ansicht des Assistenten — reine Ansicht, der Dialog lädt und sendet. */
export function ErsatzAnsicht({ name, vorschlag, disabled, onUebertragen }: AnsichtProps) {
  const konflikte = Array.isArray(vorschlag?.konflikte) ? vorschlag.konflikte : [];
  const vorschlaege = Array.isArray(vorschlag?.vorschlaege) ? vorschlag.vorschlaege : [];
  return (
    <div>
      <p className="mt-3 text-sm text-ink">{`${name} kann nicht bleiben:`}</p>
      <ul className="mt-1 list-disc pl-4 text-xs leading-5 text-danger-600">
        {konflikte.map((k) => <li key={k}>{k}</li>)}
      </ul>
      {vorschlaege.length > 0 ? (
        <ul className="mt-3 space-y-1">
          {vorschlaege.map((k) => {
            const hinweise = Array.isArray(k.hinweise) ? k.hinweise : [];
            return (
              <li
                key={k.mitarbeiter_id}
                data-testid="planer-ersatz-kandidat"
                data-mitarbeiter-id={k.mitarbeiter_id}
                className="flex flex-wrap items-start justify-between gap-2 rounded-md border border-ink-border bg-surface px-3 py-2"
              >
                <div className="min-w-0 flex-1">
                  <p className="text-sm font-semibold text-ink">{k.name}</p>
                  <p className="text-xs leading-4 text-ink-muted">
                    {k.kolonne_name ? `Kolonne ${k.kolonne_name}` : 'ohne Kolonne'}
                    {k.gleiche_kolonne && ' · gleiche Kolonne'}
                    {k.entfernung_m != null && ` · ${luftlinieText(k.entfernung_m)}`}
                  </p>
                  {hinweise.length > 0 && (
                    <ul className="mt-0.5 list-disc pl-4 text-xs leading-4 text-plan-under">
                      {hinweise.map((h) => <li key={h}>{h}</li>)}
                    </ul>
                  )}
                </div>
                <Button
                  variant="secondary" size="sm" disabled={disabled}
                  onClick={() => onUebertragen(k)}
                  data-testid="planer-ersatz-uebertragen"
                >
                  Übertragen
                </Button>
              </li>
            );
          })}
        </ul>
      ) : (
        <p
          data-testid="planer-ersatz-leer"
          className="mt-3 rounded border border-ink-border bg-surface-sunken px-3 py-2 text-sm text-ink"
        >
          Kein freier Mitarbeiter mit passender Qualifikation gefunden.
        </p>
      )}
    </div>
  );
}

interface Props {
  einsatz: EinsatzOut;
  /** Name des Mitarbeiters, der aktuell eingeplant ist. */
  name: string;
  onUebertragen(einsatz: EinsatzOut, kandidat: ErsatzKandidat): Promise<void>;
  onClose(): void;
}

export default function ErsatzAssistent({ einsatz, name, onUebertragen, onClose }: Props) {
  const bereich = useDialogFokus<HTMLDivElement>(onClose);
  const [laedt, setLaedt] = useState(true);
  const [ladeFehler, setLadeFehler] = useState<string | null>(null);
  const [vorschlag, setVorschlag] = useState<ErsatzVorschlag | null>(null);
  const [uebertraegt, setUebertraegt] = useState(false);
  const [fehler, setFehler] = useState<string | null>(null);
  const [versuch, setVersuch] = useState(0);

  const laden = useCallback(async () => {
    setLaedt(true);
    setLadeFehler(null);
    try {
      const res = await getErsatzvorschlag(einsatz.id);
      if (!res || typeof res !== 'object' || !Array.isArray(res.konflikte) || !Array.isArray(res.vorschlaege)) {
        setVorschlag(null);
        setLadeFehler('Antwort des Servers zum Ersatzvorschlag ist unvollständig.');
      } else {
        setVorschlag(res);
      }
    } catch (err) {
      setVorschlag(null);
      setLadeFehler(getErrorMessage(err));
    } finally {
      setLaedt(false);
    }
  }, [einsatz.id]);

  useEffect(() => { void laden(); }, [laden, versuch]);

  async function uebertragen(kandidat: ErsatzKandidat) {
    setUebertraegt(true);
    setFehler(null);
    try {
      await onUebertragen(einsatz, kandidat);
      onClose();
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setUebertraegt(false);
    }
  }

  return (
    <div
      className="fixed inset-0 z-40 flex items-start justify-center overflow-y-auto bg-black/40 p-4 sm:items-center"
      role="dialog" aria-modal="true" aria-labelledby="planer-ersatz-titel"
      data-testid="planer-ersatz-dialog"
    >
      <div
        ref={bereich}
        tabIndex={-1}
        className="max-h-[calc(100dvh-2rem)] w-full max-w-xl overflow-y-auto rounded-xl border border-ink-border bg-surface p-5 shadow-lg"
      >
        <h2 id="planer-ersatz-titel" className="text-lg font-semibold text-ink">
          {`Ersatz für ${einsatz.auftrag_name ?? 'Einsatz'}`}
        </h2>
        <p className="mt-1 text-sm text-ink-muted">
          {`am ${tagMonatJahr(einsatz.datum)}, ${SLOT_KURZ[einsatz.slot]}`}
        </p>

        {laedt && <Spinner className="mt-4" />}
        {ladeFehler && (
          <InlineAlert
            variant="danger" className="mt-3" data-testid="planer-ersatz-fehler"
            actionLabel="Erneut versuchen" onAction={() => setVersuch((n) => n + 1)}
          >
            {ladeFehler}
          </InlineAlert>
        )}
        {vorschlag && (
          <ErsatzAnsicht
            name={name}
            vorschlag={vorschlag}
            disabled={uebertraegt}
            onUebertragen={(k) => void uebertragen(k)}
          />
        )}
        {fehler && <p role="alert" className="mt-3 text-sm text-danger-600">{fehler}</p>}

        <div className="mt-4 flex flex-wrap items-center justify-end gap-2">
          <Button variant="secondary" onClick={onClose}>Schließen</Button>
        </div>
      </div>
    </div>
  );
}