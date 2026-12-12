/**
 * KundennachweisFormular (MS 13)
 * Druckt die freigegebenen Stunden eines Auftrags als PDF. Belegnummer und
 * Prüfsumme stehen im Dokument; ohne freigegebene Stunden antwortet der
 * Server mit 404, die Meldung landet sichtbar im Formular.
 */
import React, { useState } from 'react';
import { Download } from 'lucide-react';
import { Button } from '../common';
import { downloadKundennachweis, getErrorMessage } from '../../services';
import type { Auftrag } from '../../types';

const HEUTE = () => new Date().toISOString().slice(0, 10);

export const KundennachweisFormular: React.FC<{ auftraege: Auftrag[] }> = ({ auftraege }) => {
  const [auftragId, setAuftragId] = useState('');
  const [von, setVon] = useState(() => {
    const heute = new Date();
    const montag = new Date(heute);
    montag.setDate(heute.getDate() - ((heute.getDay() + 6) % 7) - 7);
    return montag.toISOString().slice(0, 10);
  });
  const [bis, setBis] = useState(HEUTE);
  const [laedt, setLaedt] = useState(false);
  const [fehler, setFehler] = useState<string | null>(null);

  const laden = async () => {
    if (!auftragId || !von || !bis) {
      setFehler('Bitte Auftrag und Zeitraum angeben.');
      return;
    }
    setLaedt(true);
    setFehler(null);
    try {
      const blob = await downloadKundennachweis(auftragId, von, bis);
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = `stundennachweis-${von}-${bis}.pdf`;
      link.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setLaedt(false);
    }
  };

  return (
    <div className="space-y-3">
      <div className="grid gap-2 sm:grid-cols-3">
        <label className="block text-sm">
          <span className="font-medium text-gray-700">Auftrag</span>
          <select
            value={auftragId}
            onChange={(event) => setAuftragId(event.target.value)}
            className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2"
          >
            <option value="">wählen …</option>
            {auftraege.map((auftrag) => (
              <option key={auftrag.id} value={auftrag.id}>
                {auftrag.nummer ? `${auftrag.nummer} · ` : ''}
                {auftrag.name}
              </option>
            ))}
          </select>
        </label>
        <label className="block text-sm">
          <span className="font-medium text-gray-700">Von</span>
          <input
            type="date"
            lang="de"
            value={von}
            onChange={(event) => setVon(event.target.value)}
            className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2"
          />
        </label>
        <label className="block text-sm">
          <span className="font-medium text-gray-700">Bis</span>
          <input
            type="date"
            lang="de"
            value={bis}
            onChange={(event) => setBis(event.target.value)}
            className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2"
          />
        </label>
      </div>
      {fehler && (
        <p role="alert" className="rounded border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
          {fehler}
        </p>
      )}
      <Button size="sm" onClick={() => void laden()} isLoading={laedt}>
        <Download className="mr-2 h-4 w-4" />
        PDF herunterladen
      </Button>
    </div>
  );
};
