/**
 * PrintPage (MS 10): Leitstand-Export fuer A4/A3 Querformat. Vier
 * Dokumente je Seite (page-break): Wochen-Einsatzplan,
 * Baustellen-Besetzung, Maschinen-Belegung, 4-Schicht-Plan.
 * Ohne Lohn-/Kostensätze — Board-Payload enthaelt solche Felder nicht.
 */
import { useEffect, useState } from 'react';
import { useSearchParams, Link } from 'react-router-dom';
import { ArrowLeft } from 'lucide-react';
import {
  getBoard,
  type BoardResponse,
  type ZeileOut,
} from '../services/planungstafelService';
import { getErrorMessage } from '../services';

type Papier = 'A4' | 'A3';

const WOCHTAG = ['Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa', 'So'];

function addTage(iso: string, n: number): string {
  const d = new Date(`${iso}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
}

function tagLabel(iso: string): string {
  const d = new Date(`${iso}T00:00:00Z`);
  return `${WOCHTAG[(d.getUTCDay() + 6) % 7]} ${iso.slice(8, 10)}.${iso.slice(5, 7)}.`;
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
        <Link to="/planer" className="flex items-center gap-1 text-sm text-primary-700 hover:underline">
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
      {board && (
        <>
          <DokumentWochenplan board={board} von={von} bis={bis} />
          <DokumentBaustellen board={board} von={von} bis={bis} />
          <DokumentMaschinen board={board} von={von} bis={bis} />
          <DokumentSchichten board={board} von={von} bis={bis} />
        </>
      )}
    </div>
  );
};

function Kopf(titel: string, bereich: string): React.ReactNode {
  return (
    <div className="mb-3 border-b-2 border-ink-strong pb-2 print:border-black">
      <h1 className="text-xl font-bold">TimeStamps — {titel}</h1>
      <p className="text-xs text-ink-muted print:text-black">Zeitraum: {bereich} · Erstellt: {new Date().toLocaleString('de-DE')} · Ohne Lohn-/Kostensätze</p>
    </div>
  );
}

/** Dokument 1: Wochen-Einsatzplan (Mitarbeiter x Tage, Einsatzkuerzel). */
function DokumentWochenplan({ board, von, bis }: { board: BoardResponse; von: string; bis: string }) {
  const tage: string[] = [];
  for (let d = von; d <= bis; d = addTage(d, 1)) tage.push(d);
  return (
    <section className="print:break-after-page">
      {Kopf('Wochen-Einsatzplan', `${von} – ${bis}`)}
      <table className="w-full border-collapse text-[10px]">
        <thead>
          <tr>
            <th className="border border-ink-border print:border-black px-1 py-0.5">Mitarbeiter</th>
            {tage.map((d) => (
              <th key={d} className="border border-ink-border print:border-black px-1 py-0.5">{tagLabel(d)}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {board.zeilen.map((z) => (
            <tr key={z.mitarbeiter_id}>
              <th className="border border-ink-border print:border-black px-1 py-0.5 text-left">{z.name}</th>
              {tage.map((d) => {
                const es = z.einsaetze.filter((x) => x.datum === d && x.status !== 'abgesagt');
                if (es.length === 0) {
                  const abw = z.abwesenheiten.find((a) => a.von_datum <= d && d <= a.bis_datum);
                  // Aushang: Abwesenheitsgrund bleibt draussen (nur 'Abwesend')
                  return <td key={d} className="border border-ink-border print:border-black px-1 py-0.5 text-center text-ink-muted print:text-black">{abw ? 'Abwesend' : '—'}</td>;
                }
                const text = es.map((x) => `${SLOT_LANG[x.slot] ?? x.slot}${x.auftrag_name ? ` · ${x.auftrag_name}` : ''}`).join(' / ');
                return <td key={d} className="border border-ink-border print:border-black px-1 py-0.5">{text}</td>;
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

/** Dokument 2: Baustellen-Besetzung (je Auftrag: MA x Tage). */
function DokumentBaustellen({ board, von, bis }: { board: BoardResponse; von: string; bis: string }) {
  const tage: string[] = [];
  for (let d = von; d <= bis; d = addTage(d, 1)) tage.push(d);
  const auftraege = new Map<string, string>();
  for (const o of board.optionen.auftraege) auftraege.set(o.id, o.name);
  const einsaetzeJeAuftrag = new Map<string, ZeileOut['einsaetze']>();
  for (const z of board.zeilen) {
    for (const e of z.einsaetze) {
      if (!e.auftrag_id) continue;
      const liste = einsaetzeJeAuftrag.get(e.auftrag_id) ?? [];
      liste.push(e);
      einsaetzeJeAuftrag.set(e.auftrag_id, liste);
    }
  }
  return (
    <section className="print:break-after-page">
      {Kopf('Baustellen-Besetzung', `${von} – ${bis}`)}
      {einsaetzeJeAuftrag.size === 0 && <p className="text-xs text-ink-muted print:text-black">Keine zugeordneten Einsätze im Zeitraum.</p>}
      {Array.from(einsaetzeJeAuftrag.entries()).map(([aid, liste]) => (
        <div key={aid} className="mb-4">
          <h2 className="mb-1 text-sm font-bold">Baustelle: {auftraege.get(aid) ?? 'Unbenannt'}</h2>
          <table className="w-full border-collapse text-[10px]">
            <thead>
              <tr>
                <th className="border border-ink-border print:border-black px-1 py-0.5">Mitarbeiter</th>
                {tage.map((d) => <th key={d} className="border border-ink-border print:border-black px-1 py-0.5">{tagLabel(d)}</th>)}
              </tr>
            </thead>
            <tbody>
              {Array.from(new Set(liste.map((e) => e.mitarbeiter_id))).map((mid) => {
                const zeile = board.zeilen.find((z) => z.mitarbeiter_id === mid);
                return (
                  <tr key={mid}>
                    <th className="border border-ink-border print:border-black px-1 py-0.5 text-left">{zeile?.name ?? mid.slice(0, 8)}</th>
                    {tage.map((d) => {
                      const es = liste.filter((e) => e.mitarbeiter_id === mid && e.datum === d && e.status !== 'abgesagt');
                      return (
                        <td key={d} className="border border-ink-border print:border-black px-1 py-0.5 text-center">
                          {es.map((x) => SLOT_KURZ[x.slot] ?? x.slot).join(', ') || '—'}
                        </td>
                      );
                    })}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      ))}
    </section>
  );
}

const SLOT_KURZ: Record<string, string> = {
  tag: 'T', frueh: 'F', spaet: 'S', nacht: 'N',
};

const SLOT_LANG: Record<string, string> = {
  tag: 'Tag', frueh: 'Früh', spaet: 'Spät', nacht: 'Nacht',
};

/** Dokument 3: Maschinen-Belegung (je Maschine: wer wann). */
function DokumentMaschinen({ board, von, bis }: { board: BoardResponse; von: string; bis: string }) {
  const tage: string[] = [];
  for (let d = von; d <= bis; d = addTage(d, 1)) tage.push(d);
  const maschinen = board.optionen.maschinen;
  const maName = new Map(board.zeilen.map((z) => [z.mitarbeiter_id, z.name]));
  return (
    <section className="print:break-after-page">
      {Kopf('Maschinen-Belegung', `${von} – ${bis}`)}
      {maschinen.length === 0 && <p className="text-xs text-ink-muted print:text-black">Keine Maschinen angelegt.</p>}
      {maschinen.map((m) => {
        const belegung = board.zeilen.flatMap((z) => z.einsaetze)
          .filter((e) => e.maschine_id === m.id && e.status !== 'abgesagt');
        if (belegung.length === 0) return (
          <div key={m.id} className="mb-3">
            <h2 className="text-sm font-bold">{m.name}</h2>
            <p className="text-xs text-ink-muted print:text-black">Im Zeitraum nicht belegt.</p>
          </div>
        );
        return (
          <div key={m.id} className="mb-3">
            <h2 className="mb-1 text-sm font-bold">{m.name}{m.nummer ? ` (${m.nummer})` : ''}</h2>
            <table className="w-full border-collapse text-[10px]">
              <thead>
                <tr>
                  <th className="border border-ink-border print:border-black px-1 py-0.5">Datum</th>
                  <th className="border border-ink-border print:border-black px-1 py-0.5">Slot</th>
                  <th className="border border-ink-border print:border-black px-1 py-0.5">Mitarbeiter</th>
                  <th className="border border-ink-border print:border-black px-1 py-0.5">Auftrag</th>
                </tr>
              </thead>
              <tbody>
                {belegung
                  .sort((a, b) => (a.datum < b.datum ? -1 : a.datum > b.datum ? 1 : 0))
                  .map((e) => (
                    <tr key={`${e.id}-${e.slot}`}>
                      <td className="border border-ink-border print:border-black px-1 py-0.5">{e.datum}</td>
                      <td className="border border-ink-border print:border-black px-1 py-0.5">{SLOT_KURZ[e.slot] ?? e.slot}</td>
                      <td className="border border-ink-border print:border-black px-1 py-0.5">{maName.get(e.mitarbeiter_id) ?? '—'}</td>
                      <td className="border border-ink-border print:border-black px-1 py-0.5">{e.auftrag_name ?? '—'}</td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
        );
      })}
    </section>
  );
}

/** Dokument 4: 4-Schicht-Plan (Tage x Slots, Namen je Slot). */
function DokumentSchichten({ board, von, bis }: { board: BoardResponse; von: string; bis: string }) {
  const tage: string[] = [];
  for (let d = von; d <= bis; d = addTage(d, 1)) tage.push(d);
  const SLOTS: Array<'tag' | 'frueh' | 'spaet' | 'nacht'> = ['tag', 'frueh', 'spaet', 'nacht'];
  const SLOT_LABELS: Record<string, string> = {
    tag: 'Tag', frueh: 'Früh', spaet: 'Spät', nacht: 'Nacht',
  };
  const maName = new Map(board.zeilen.map((z) => [z.mitarbeiter_id, z.name]));
  return (
    <section className="print:break-after-page">
      {Kopf('4-Schicht-Plan', `${von} – ${bis}`)}
      <table className="w-full border-collapse text-[10px]">
        <thead>
          <tr>
            <th className="border border-ink-border print:border-black px-1 py-0.5">Datum</th>
            {SLOTS.map((s) => <th key={s} className="border border-ink-border print:border-black px-1 py-0.5">{SLOT_LABELS[s]}</th>)}
          </tr>
          <tr>
            <th className="border border-ink-border print:border-black px-1 py-0.5" />
            {SLOTS.map((s) => (
              <th key={s} className="border border-ink-border print:border-black px-1 py-0.5 text-[9px] font-normal text-ink-muted print:text-black">
                {s === 'nacht' ? '22–06' : s === 'frueh' ? '06–14' : s === 'spaet' ? '14–22' : '08–17'}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {tage.map((d) => {
            const zeilenJeSlot = SLOTS.map((slot) => ({
              slot,
              names: board.zeilen.flatMap((z) => z.einsaetze)
                .filter((e) => e.datum === d && e.slot === slot && e.status !== 'abgesagt')
                .map((e) => maName.get(e.mitarbeiter_id) ?? '—'),
            }));
            return (
              <tr key={d}>
                <td className="border border-ink-border print:border-black px-1 py-0.5">{d}</td>
                {zeilenJeSlot.map((x) => (
                  <td key={x.slot} className="border border-ink-border print:border-black px-1 py-0.5">
                    {x.names.length ? x.names.join(', ') : '—'}
                  </td>
                ))}
              </tr>
            );
          })}
        </tbody>
      </table>
    </section>
  );
}
