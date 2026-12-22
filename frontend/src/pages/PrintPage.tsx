/**
 * PrintPage (MS 10): Leitstand-Export fuer A4/A3 Querformat. Laedt das Board
 * und zeigt die Druck-Dokumente (components/planungstafel/PrintDokumente).
 */
import { useEffect, useState } from 'react';
import { useSearchParams, Link } from 'react-router-dom';
import { ArrowLeft } from 'lucide-react';
import { getBoard, type BoardResponse } from '../services/planungstafelService';
import { PrintDokumente } from '../components/planungstafel';
import { getErrorMessage } from '../services';

type Papier = 'A4' | 'A3';

function addTage(iso: string, n: number): string {
  const d = new Date(`${iso}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
}

export const PrintPage: React.FC = () => {
  const [params] = useSearchParams();
  const von = params.get('von') ?? addTage(new Date().toISOString().slice(0, 10), 0);
  const bis = params.get('bis') ?? addTage(von, 6);
  const [papier, setPapier] = useState<Papier>('A4');
  const [board, setBoard] = useState<BoardResponse | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    getBoard(von, bis)
      .then(setBoard)
      .catch((err) => setError(getErrorMessage(err)));
  }, [von, bis]);

  return (
    <div className="min-h-screen bg-surface p-6 text-ink print:bg-white print:p-0 print:text-black">
      <style>{`@page { size: ${papier} landscape; margin: 12mm; }
        @media print { body { -webkit-print-color-adjust: exact; print-color-adjust: exact; } }`}</style>
      <div className="mb-4 flex items-center gap-3 print:hidden">
        <Link to="/planer" className="flex min-h-[24px] items-center gap-1 text-sm text-primary-ink hover:underline">
          <ArrowLeft className="h-4 w-4" /> Zur Tafel
        </Link>
        <span className="flex-1" />
        {(['A4', 'A3'] as Papier[]).map((p) => (
          <button key={p} type="button" onClick={() => setPapier(p)}
            className={`rounded border px-3 py-1.5 text-sm font-semibold ${papier === p ? 'border-primary-600 bg-primary-600 text-[var(--zr-accent-contrast)]' : 'border-ink-border bg-surface text-ink-muted hover:text-ink'}`}>
            {p} Querformat
          </button>
        ))}
        <button type="button" onClick={() => window.print()}
          className="rounded bg-emerald-700 px-4 py-1.5 text-sm font-semibold text-white">
          Drucken / PDF speichern
        </button>
      </div>
      {error && <p className="rounded bg-red-50 p-3 text-sm text-red-800">{error}</p>}
      {!board && !error && <p className="text-sm text-ink-muted">Board wird geladen…</p>}
      {board && <PrintDokumente board={board} von={von} bis={bis} />}
    </div>
  );
};
