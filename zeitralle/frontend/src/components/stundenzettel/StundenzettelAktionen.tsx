/**
 * StundenzettelAktionen (MS 13)
 * Die erlaubten Uebergaenge am Bogen: Abgeben (Eigentuemer), Freigeben und
 * Zurueckgeben (Backoffice), Storno eines freigegebenen Bogens (Backoffice).
 * Gruende sind Pflicht, wo das GoBD-Verfahren sie verlangt.
 */
import React, { useState } from 'react';
import { Button } from '../common';
import type { StundenzettelDetail, StundenzettelStatus } from '../../types';

export type Aktion = 'abgeben' | 'freigeben' | 'zurueckgeben' | 'storno';

interface Props {
  detail: StundenzettelDetail;
  istAdmin: boolean;
  istEigentuemer: boolean;
  busy: boolean;
  onAktion: (aktion: Aktion, wert: { notiz?: string; grund?: string }) => void;
}

const TEXTE: Record<Aktion, { titel: string; label: string; grundPflicht: boolean; hinweis: string }> = {
  abgeben: {
    titel: 'Stundenzettel abgeben',
    label: 'Abgeben',
    grundPflicht: false,
    hinweis: 'Nach der Abgabe ist der Bogen eingefroren; das Backoffice prüft und gibt frei.',
  },
  freigeben: {
    titel: 'Stundenzettel freigeben',
    label: 'Freigeben',
    grundPflicht: false,
    hinweis: 'Die Freigabe übernimmt die Stunden in den Ist-Abgleich der Woche.',
  },
  zurueckgeben: {
    titel: 'Stundenzettel zurückgeben',
    label: 'Zurückgeben',
    grundPflicht: true,
    hinweis: 'Der Bogen geht mit Ihrer Begründung zurück in den Entwurf.',
  },
  storno: {
    titel: 'Stundenzettel stornieren',
    label: 'Stornieren',
    grundPflicht: true,
    hinweis: 'Der ganze Bogen wird storniert und die Woche neu gerechnet. Danach ist ein neuer Bogen fällig.',
  },
};

export const StundenzettelAktionen: React.FC<Props> = ({
  detail,
  istAdmin,
  istEigentuemer,
  busy,
  onAktion,
}) => {
  const [offen, setOffen] = useState<Aktion | null>(null);
  const [text, setText] = useState('');
  const [fehler, setFehler] = useState<string | null>(null);

  const status: StundenzettelStatus = detail.status;
  const verfuegbar: Aktion[] = [];
  if (status === 'entwurf' && istEigentuemer) verfuegbar.push('abgeben');
  if (status === 'abgegeben' && istAdmin) verfuegbar.push('freigeben', 'zurueckgeben');
  if (status === 'freigegeben' && istAdmin) verfuegbar.push('storno');

  if (verfuegbar.length === 0) return null;

  const starten = (aktion: Aktion) => {
    setOffen(aktion);
    setText('');
    setFehler(null);
  };

  const bestaetigen = () => {
    if (!offen) return;
    const vorgabe = TEXTE[offen];
    if (vorgabe.grundPflicht && text.trim().length < 3) {
      setFehler('Bitte eine Begründung mit mindestens 3 Zeichen angeben.');
      return;
    }
    onAktion(offen, offen === 'freigeben' || offen === 'abgeben'
      ? { notiz: text.trim() || undefined }
      : { grund: text.trim() });
    setOffen(null);
  };

  return (
    <>
      <div className="flex flex-wrap gap-2">
        {verfuegbar.map((aktion) => (
          <Button
            key={aktion}
            size="sm"
            variant={aktion === 'storno' || aktion === 'zurueckgeben' ? 'danger' : 'primary'}
            onClick={() => starten(aktion)}
            disabled={busy}
          >
            {TEXTE[aktion].label}
          </Button>
        ))}
      </div>

      {offen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-gray-900/50 p-4">
          <div role="dialog" aria-modal="true" className="w-full max-w-md rounded-lg bg-white p-6">
            <h2 className="text-lg font-semibold text-gray-900">{TEXTE[offen].titel}</h2>
            <p className="mt-2 text-sm text-gray-600">{TEXTE[offen].hinweis}</p>
            <label htmlFor="aktion-text" className="mt-4 block text-sm font-medium text-gray-700">
              {TEXTE[offen].grundPflicht ? 'Begründung' : 'Notiz (optional)'}
            </label>
            <textarea
              id="aktion-text"
              value={text}
              onChange={(event) => setText(event.target.value)}
              rows={3}
              className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm"
            />
            {fehler && <p className="mt-1 text-sm text-red-600">{fehler}</p>}
            <div className="mt-5 flex justify-end gap-2">
              <Button variant="ghost" size="sm" onClick={() => setOffen(null)}>
                Abbrechen
              </Button>
              <Button
                size="sm"
                variant={offen === 'storno' || offen === 'zurueckgeben' ? 'danger' : 'primary'}
                onClick={bestaetigen}
                isLoading={busy}
              >
                {TEXTE[offen].label}
              </Button>
            </div>
          </div>
        </div>
      )}
    </>
  );
};
