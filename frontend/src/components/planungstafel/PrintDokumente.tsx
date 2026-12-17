/**
 * PrintDokumente (MS 10 Leitstand): Export fuer A4/A3 Querformat, je
 * Dokument eine Seite (page-break): Wochen-Einsatzplan, Wochen-Einsatzplan
 * Fahrzeuge & Maschinen, Baustellen-Besetzung, Maschinen-Belegung,
 * 4-Schicht-Plan. Ohne Lohn-/Kostensaetze - das Board enthaelt solche Felder nicht.
 */
import type { BoardResponse, ZeileOut } from '../../services/planungstafelService';
import { zeileUntertitel } from './hauptRessource';

const WOCHTAG = ['Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa', 'So'];

const ZELLE = 'border border-ink-border print:border-black px-1 py-0.5';

function addTage(iso: string, n: number): string {
  const d = new Date(`${iso}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
}

function tagLabel(iso: string): string {
  const d = new Date(`${iso}T00:00:00Z`);
  return `${WOCHTAG[(d.getUTCDay() + 6) % 7]} ${iso.slice(8, 10)}.${iso.slice(5, 7)}.`;
}

function tageZwischen(von: string, bis: string): string[] {
  const tage: string[] = [];
  for (let d = von; d <= bis; d = addTage(d, 1)) tage.push(d);
  return tage;
}

const SLOT_KURZ: Record<string, string> = {
  tag: 'T', frueh: 'F', spaet: 'S', nacht: 'N',
};

const SLOT_LANG: Record<string, string> = {
  tag: 'Tag', frueh: 'Früh', spaet: 'Spät', nacht: 'Nacht',
};

export const PrintDokumente: React.FC<{ board: BoardResponse; von: string; bis: string }> = ({ board, von, bis }) => (
  <>
    <DokumentWochenplan von={von} bis={bis} zeilen={board.zeilen} titel="Wochen-Einsatzplan" spalte="Mitarbeiter" />
    {board.ressourcen_zeilen.length > 0 && (
      <DokumentWochenplan
        von={von} bis={bis} zeilen={board.ressourcen_zeilen}
        titel="Wochen-Einsatzplan Fahrzeuge & Maschinen" spalte="Fahrzeug / Maschine"
      />
    )}
    <DokumentBaustellen board={board} von={von} bis={bis} />
    <DokumentMaschinen board={board} von={von} bis={bis} />
    <DokumentSchichten board={board} von={von} bis={bis} />
  </>
);

function Kopf(titel: string, bereich: string): React.ReactNode {
  return (
    <div className="mb-3 border-b-2 border-ink-strong pb-2 print:border-black">
      <h1 className="text-xl font-bold">TimeStamps — {titel}</h1>
      <p className="text-xs text-ink-muted print:text-black">Zeitraum: {bereich} · Erstellt: {new Date().toLocaleString('de-DE')} · Ohne Lohn-/Kostensätze</p>
    </div>
  );
}

/** Dokument 1 (Mitarbeiter) und 2 (Fahrzeuge/Maschinen): Wochen-Einsatzplan (Zeile x Tage, Slot + Baustelle). */
function DokumentWochenplan({ von, bis, zeilen, titel, spalte }: {
  von: string; bis: string; zeilen: ZeileOut[]; titel: string; spalte: string;
}) {
  const tage = tageZwischen(von, bis);
  return (
    <section className="print:break-after-page">
      {Kopf(titel, `${von} – ${bis}`)}
      <table className="w-full border-collapse text-[10px]">
        <thead>
          <tr>
            <th className={ZELLE}>{spalte}</th>
            {tage.map((d) => <th key={d} className={ZELLE}>{tagLabel(d)}</th>)}
          </tr>
        </thead>
        <tbody>
          {zeilen.map((z) => (
            <tr key={z.zeile_id}>
              <th className={`${ZELLE} text-left`}>
                {z.name}
                {z.ressource_typ !== 'mitarbeiter' && (
                  <span className="block whitespace-nowrap text-[9px] font-normal text-ink-muted print:text-black">{zeileUntertitel(z)}</span>
                )}
              </th>
              {tage.map((d) => {
                const es = z.einsaetze.filter((x) => x.datum === d && x.status !== 'abgesagt');
                if (es.length === 0) {
                  const abw = z.abwesenheiten.find((a) => a.von_datum <= d && d <= a.bis_datum);
                  // Aushang: Abwesenheitsgrund bleibt draussen (nur 'Abwesend')
                  return <td key={d} className={`${ZELLE} text-center text-ink-muted print:text-black`}>{abw ? 'Abwesend' : '—'}</td>;
                }
                const text = es.map((x) => `${SLOT_LANG[x.slot] ?? x.slot}${x.auftrag_name ? ` · ${x.auftrag_name}` : ''}`).join(' / ');
                return <td key={d} className={ZELLE}>{text}</td>;
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

/** Dokument 3: Baustellen-Besetzung (je Auftrag: MA x Tage). */
function DokumentBaustellen({ board, von, bis }: { board: BoardResponse; von: string; bis: string }) {
  const tage = tageZwischen(von, bis);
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
                <th className={ZELLE}>Mitarbeiter</th>
                {tage.map((d) => <th key={d} className={ZELLE}>{tagLabel(d)}</th>)}
              </tr>
            </thead>
            <tbody>
              {Array.from(new Set(liste.map((e) => e.mitarbeiter_id ?? ''))).map((mid) => {
                const zeile = board.zeilen.find((z) => z.mitarbeiter_id === mid);
                return (
                  <tr key={mid}>
                    <th className={`${ZELLE} text-left`}>{zeile?.name ?? mid.slice(0, 8)}</th>
                    {tage.map((d) => {
                      const es = liste.filter((e) => e.mitarbeiter_id === mid && e.datum === d && e.status !== 'abgesagt');
                      return (
                        <td key={d} className={`${ZELLE} text-center`}>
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

/** Dokument 4: Maschinen-Belegung (je Maschine: wer wann). */
function DokumentMaschinen({ board, von, bis }: { board: BoardResponse; von: string; bis: string }) {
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
                  <th className={ZELLE}>Datum</th>
                  <th className={ZELLE}>Slot</th>
                  <th className={ZELLE}>Mitarbeiter</th>
                  <th className={ZELLE}>Auftrag</th>
                </tr>
              </thead>
              <tbody>
                {belegung
                  .sort((a, b) => (a.datum < b.datum ? -1 : a.datum > b.datum ? 1 : 0))
                  .map((e) => (
                    <tr key={`${e.id}-${e.slot}`}>
                      <td className={ZELLE}>{e.datum}</td>
                      <td className={ZELLE}>{SLOT_KURZ[e.slot] ?? e.slot}</td>
                      <td className={ZELLE}>{maName.get(e.mitarbeiter_id) ?? '—'}</td>
                      <td className={ZELLE}>{e.auftrag_name ?? '—'}</td>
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

/** Dokument 5: 4-Schicht-Plan (Tage x Slots, Namen je Slot). */
function DokumentSchichten({ board, von, bis }: { board: BoardResponse; von: string; bis: string }) {
  const tage = tageZwischen(von, bis);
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
            <th className={ZELLE}>Datum</th>
            {SLOTS.map((s) => <th key={s} className={ZELLE}>{SLOT_LABELS[s]}</th>)}
          </tr>
          <tr>
            <th className={ZELLE} />
            {SLOTS.map((s) => (
              <th key={s} className={`${ZELLE} text-[9px] font-normal text-ink-muted print:text-black`}>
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
                <td className={ZELLE}>{d}</td>
                {zeilenJeSlot.map((x) => (
                  <td key={x.slot} className={ZELLE}>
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
