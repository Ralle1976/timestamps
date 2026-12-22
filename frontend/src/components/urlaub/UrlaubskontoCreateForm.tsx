/**
 * Anlage-Formular für ein Jahres-Urlaubskonto (#123): Pflichtfeld Jahresanspruch
 * mit Plausibilitätsprüfung vor dem Senden, direkte Erfolgs-/Fehlermeldung.
 */

import React, { useCallback, useState } from 'react';
import { Plus } from 'lucide-react';
import { Button, InlineAlert } from '../common';
import { createKonto, getErrorMessage, type KontoMitStand } from '../../services';
import { useFokusInsBild, type Meldung } from '../../hooks';
import { fmtDeTage, validateUrlaubskontoInput } from '../../pages/urlaubskontoUtils';

interface MitarbeiterOption {
  id: string;
  name: string;
}

interface Props {
  jahr: number;
  mitarbeiter: MitarbeiterOption[];
  nameLookup: Map<string, string>;
  onKontenChanged: (geaendert: KontoMitStand) => void;
  onErfolg: (text: string) => void;
  /** Erfolgsmeldung der letzten Anlage; sie gehört in dieses Formular (#220). */
  erfolg: string | null;
}

export const UrlaubskontoCreateForm: React.FC<Props> = ({
  jahr,
  mitarbeiter,
  nameLookup,
  onKontenChanged,
  onErfolg,
  erfolg,
}) => {
  const [nUser, setNUser] = useState('');
  const [nAnspruch, setNAnspruch] = useState('30');
  const [nUebertrag, setNUebertrag] = useState('0');
  const [nVertreter, setNVertreter] = useState('');
  const [nEintritt, setNEintritt] = useState('');
  const [nAustritt, setNAustritt] = useState('');
  const [nSaving, setNSaving] = useState(false);
  const [nFehler, setNFehler] = useState<Meldung | null>(null);

  const kontoAnlegen = useCallback(
    async (ev: React.FormEvent) => {
      ev.preventDefault();
      setNFehler(null);
      onErfolg('');
      const check = validateUrlaubskontoInput({
        userId: nUser,
        anspruchStr: nAnspruch,
        uebertragStr: nUebertrag,
        vertreterId: nVertreter,
        eintrittsdatum: nEintritt,
        austrittsdatum: nAustritt,
      });
      if (!check.ok) {
        setNFehler({ text: check.error });
        return;
      }
      setNSaving(true);
      try {
        const neu = await createKonto({
          user_id: nUser,
          jahr,
          ...check.values,
        });
        onKontenChanged(neu);
        const empName = neu.konto.mitarbeiter_name || nameLookup.get(nUser) || 'Mitarbeiter';
        onErfolg(
          `Urlaubskonto für ${empName} (${jahr}) mit ${fmtDeTage(neu.stand.jahresanspruch_tage)} Jahresanspruch angelegt.`,
        );
        setNUser('');
        setNAnspruch('30');
        setNUebertrag('0');
        setNVertreter('');
        setNEintritt('');
        setNAustritt('');
      } catch (e) {
        setNFehler({ text: getErrorMessage(e) });
      } finally {
        setNSaving(false);
      }
    },
    [nUser, nAnspruch, nUebertrag, nVertreter, nEintritt, nAustritt, jahr, nameLookup, onKontenChanged, onErfolg],
  );

  // Wer absendet, steht auf dem Smartphone unten am Button; die Meldung steht oben im Formular (#220).
  const fehlerBlick = useFokusInsBild<HTMLDivElement>(nFehler);
  const erfolgBlick = useFokusInsBild<HTMLDivElement>(erfolg);

  return (
    <form
      onSubmit={kontoAnlegen}
      noValidate
      data-testid="urlaubskonto-create-form"
      className="space-y-3 rounded-md border border-ink-border bg-surface-canvas p-3.5"
    >
      <h3 className="text-sm font-semibold text-ink">Neues Urlaubskonto anlegen</h3>

      {nFehler && (
        <div ref={fehlerBlick} tabIndex={-1} className="scroll-mt-20 scroll-mb-20 md:scroll-mb-0">
          <InlineAlert
            variant="danger"
            title="Eingabe prüfen"
            data-testid="urlaubskonto-fehler"
          >
            {nFehler.text}
          </InlineAlert>
        </div>
      )}

      {erfolg && (
        <div ref={erfolgBlick} tabIndex={-1} className="scroll-mt-20 scroll-mb-20 md:scroll-mb-0">
          <InlineAlert
            variant="success"
            title="Gespeichert"
            data-testid="urlaubskonto-erfolg"
          >
            {erfolg}
          </InlineAlert>
        </div>
      )}

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
        <label className="text-xs font-medium text-ink">
          Mitarbeiter *
          <select
            required
            value={nUser}
            onChange={(e) => setNUser(e.target.value)}
            className="mt-1 block min-h-[44px] w-full rounded border border-ink-strong/60 bg-surface px-2.5 py-2 text-sm text-ink"
          >
            <option value="">— wählen —</option>
            {mitarbeiter.map((m) => (
              <option key={m.id} value={m.id}>
                {m.name}
              </option>
            ))}
          </select>
        </label>
        <label className="text-xs font-medium text-ink">
          Jahresanspruch (Tage) *
          <input
            type="number"
            required
            min={0}
            max={365}
            step={0.5}
            value={nAnspruch}
            onChange={(e) => setNAnspruch(e.target.value)}
            className="mt-1 block min-h-[44px] w-full rounded border border-ink-strong/60 bg-surface px-2.5 py-2 text-sm tabular-nums text-ink"
          />
        </label>
        <label className="text-xs font-medium text-ink">
          Übertrag (Tage)
          <input
            type="number"
            min={0}
            max={365}
            step={0.5}
            value={nUebertrag}
            onChange={(e) => setNUebertrag(e.target.value)}
            className="mt-1 block min-h-[44px] w-full rounded border border-ink-strong/60 bg-surface px-2.5 py-2 text-sm tabular-nums text-ink"
          />
        </label>
        <label className="text-xs font-medium text-ink">
          Vertreter (optional)
          <select
            value={nVertreter}
            onChange={(e) => setNVertreter(e.target.value)}
            className="mt-1 block min-h-[44px] w-full rounded border border-ink-strong/60 bg-surface px-2.5 py-2 text-sm text-ink"
          >
            <option value="">— kein Vertreter —</option>
            {mitarbeiter
              .filter((m) => m.id !== nUser)
              .map((m) => (
                <option key={m.id} value={m.id}>
                  {m.name}
                </option>
              ))}
          </select>
        </label>
        <label className="text-xs font-medium text-ink">
          Eintrittsdatum (optional)
          <input
            type="date"
            value={nEintritt}
            onChange={(e) => setNEintritt(e.target.value)}
            aria-describedby="urlaubskonto-fenster-hinweis"
            className="mt-1 block min-h-[44px] w-full rounded border border-ink-strong/60 bg-surface px-2.5 py-2 text-sm text-ink"
          />
        </label>
        <label className="text-xs font-medium text-ink">
          Austrittsdatum (optional)
          <input
            type="date"
            value={nAustritt}
            onChange={(e) => setNAustritt(e.target.value)}
            aria-describedby="urlaubskonto-fenster-hinweis"
            className="mt-1 block min-h-[44px] w-full rounded border border-ink-strong/60 bg-surface px-2.5 py-2 text-sm text-ink"
          />
        </label>
      </div>

      <p id="urlaubskonto-fenster-hinweis" className="text-xs text-ink-muted">
        Bleiben Eintritt oder Austritt leer, gilt das Datum aus dem Mitarbeiterstamm. Ändert sich ein
        Datum dort später – auch durch Austritt oder Wiedereintritt –, folgt das Konto ab dem Jahr
        des Datums. Konten früherer Jahre behalten ihr Fenster.
      </p>

      <div>
        <Button type="submit" isLoading={nSaving}>
          <Plus className="me-1.5 h-4 w-4" aria-hidden="true" /> Konto anlegen
        </Button>
      </div>
    </form>
  );
};
