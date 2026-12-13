/**
 * StundenzettelMatrix (MS 13)
 * Die Wochenmatrix Auftrag x Mo-So. Im Entwurf sind die Zellen Eingabefelder
 * (Viertelstunden), sonst steht sie als Beleg da. Die Tagessummen rechnet die
 * Anzeige mit; verbindlich ist, was der Server nach dem Speichern zurueckgibt.
 */
import React, { useEffect, useMemo, useState } from 'react';
import { Plus, Trash2 } from 'lucide-react';
import { Button } from '../common';
import type { Auftrag } from '../../types';
import type { StundenzettelDetail, StundenzettelPositionEingabe } from '../../types';

const TAGE = ['Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa', 'So'];

interface Zeile {
  auftragId: string;
  stunden: string[]; // 7 Werte
}

interface Props {
  detail: StundenzettelDetail;
  auftraege: Auftrag[];
  editierbar: boolean;
  speichert: boolean;
  onSpeichern: (positionen: StundenzettelPositionEingabe[]) => void;
}

function zeilenAusDetail(detail: StundenzettelDetail): Zeile[] {
  const nachAuftrag = new Map<string, string[]>();
  for (const position of detail.positionen) {
    const werte = nachAuftrag.get(position.auftrag_id) ?? ['', '', '', '', '', '', ''];
    werte[position.wochentag] = position.stunden.replace('.', ',');
    nachAuftrag.set(position.auftrag_id, werte);
  }
  return Array.from(nachAuftrag, ([auftragId, stunden]) => ({ auftragId, stunden }));
}

function zahl(wert: string): number {
  const ersetzt = wert.replace(',', '.').trim();
  if (ersetzt === '') return 0;
  const geparst = Number(ersetzt);
  return Number.isFinite(geparst) ? geparst : 0;
}

function summe(werte: string[]): number {
  return werte.reduce((gesamt, wert) => gesamt + zahl(wert), 0);
}

function de(wert: number): string {
  return wert === 0 ? '–' : wert.toFixed(2).replace('.', ',');
}

export const StundenzettelMatrix: React.FC<Props> = ({
  detail,
  auftraege,
  editierbar,
  speichert,
  onSpeichern,
}) => {
  const [zeilen, setZeilen] = useState<Zeile[]>(() => zeilenAusDetail(detail));
  const [neu, setNeu] = useState('');

  useEffect(() => {
    setZeilen(zeilenAusDetail(detail));
  }, [detail]);

  const label = useMemo(() => {
    const karte = new Map(auftraege.map((auftrag) => [auftrag.id, auftrag]));
    for (const position of detail.positionen) {
      if (!karte.has(position.auftrag_id)) {
        karte.set(position.auftrag_id, {
          id: position.auftrag_id,
          nummer: position.auftrag_nummer ?? undefined,
          name: position.auftrag_name,
        } as Auftrag);
      }
    }
    return karte;
  }, [auftraege, detail.positionen]);

  const tagessummen = TAGE.map((_, index) =>
    zeilen.reduce((gesamt, zeile) => gesamt + zahl(zeile.stunden[index]), 0),
  );
  const gesamt = summe(tagessummen.map((wert) => String(wert)));

  const setzeZelle = (zeilenIndex: number, tag: number, wert: string) => {
    setZeilen((alt) =>
      alt.map((zeile, index) =>
        index === zeilenIndex
          ? { ...zeile, stunden: zeile.stunden.map((s, i) => (i === tag ? wert : s)) }
          : zeile,
      ),
    );
  };

  const zeileLoeschen = (index: number) =>
    setZeilen((alt) => alt.filter((_, i) => i !== index));

  const zeileHinzufuegen = () => {
    if (!neu) return;
    setZeilen((alt) =>
      alt.some((zeile) => zeile.auftragId === neu)
        ? alt
        : [...alt, { auftragId: neu, stunden: ['', '', '', '', '', '', ''] }],
    );
    setNeu('');
  };

  const speichern = () => {
    const positionen: StundenzettelPositionEingabe[] = [];
    zeilen.forEach((zeile) => {
      zeile.stunden.forEach((wert, tag) => {
        const stunden = zahl(wert);
        if (stunden > 0) {
          positionen.push({
            auftrag_id: zeile.auftragId,
            wochentag: tag,
            stunden: stunden.toFixed(2),
          });
        }
      });
    });
    onSpeichern(positionen);
  };

  const offeneAuftraege = auftraege.filter(
    (auftrag) => !zeilen.some((zeile) => zeile.auftragId === auftrag.id),
  );

  return (
    <div className="space-y-3">
      <div className="overflow-x-auto">
        <table className="w-full min-w-[720px] border-collapse text-sm">
          <thead>
            <tr className="border-b border-ink-border text-left text-xs uppercase tracking-wide text-ink-muted">
              <th className="py-2 pr-3 font-medium">Auftrag</th>
              {TAGE.map((tag) => (
                <th key={tag} className="px-1 py-2 text-right font-medium">
                  {tag}
                </th>
              ))}
              <th className="py-2 pl-3 text-right font-medium">Summe</th>
              {editierbar && <th className="w-10" aria-label="Zeile entfernen" />}
            </tr>
          </thead>
          <tbody>
            {zeilen.length === 0 && (
              <tr>
                <td colSpan={editierbar ? 10 : 9} className="py-6 text-center text-sm text-ink-muted">
                  Noch keine Zeile – fügen Sie unten einen Auftrag hinzu.
                </td>
              </tr>
            )}
            {zeilen.map((zeile, zeilenIndex) => {
              const auftrag = label.get(zeile.auftragId);
              return (
                <tr key={zeile.auftragId} className="border-b border-ink-border/70">
                  <td className="py-1.5 pr-3">
                    <div className="font-medium text-ink">{auftrag?.name ?? 'Auftrag'}</div>
                    {auftrag?.nummer && (
                      <div className="text-xs text-ink-muted">{auftrag.nummer}</div>
                    )}
                  </td>
                  {zeile.stunden.map((wert, tag) => (
                    <td key={tag} className="px-1 py-1.5 text-right">
                      {editierbar ? (
                        <input
                          inputMode="decimal"
                          aria-label={`${auftrag?.name ?? 'Auftrag'} ${TAGE[tag]}`}
                          value={wert}
                          onChange={(event) => setzeZelle(zeilenIndex, tag, event.target.value)}
                          className="w-16 rounded-md border border-ink-border px-2 py-1 text-right tabular-nums focus:border-primary-600 focus:outline-none focus:ring-1 focus:ring-blue-600"
                        />
                      ) : (
                        <span className="tabular-nums text-ink">{wert ? `${wert}` : '–'}</span>
                      )}
                    </td>
                  ))}
                  <td className="py-1.5 pl-3 text-right font-semibold tabular-nums text-ink">
                    {de(summe(zeile.stunden))}
                  </td>
                  {editierbar && (
                    <td className="py-1.5 text-right">
                      <button
                        type="button"
                        aria-label={`Zeile ${auftrag?.name ?? ''} entfernen`}
                        onClick={() => zeileLoeschen(zeilenIndex)}
                        className="rounded p-1 text-ink-muted hover:bg-surface-sunken hover:text-red-600"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </td>
                  )}
                </tr>
              );
            })}
          </tbody>
          <tfoot>
            <tr className="border-t border-ink-border font-semibold">
              <td className="py-2 pr-3 text-ink">Summe</td>
              {tagessummen.map((wert, index) => (
                <td key={index} className="px-1 py-2 text-right tabular-nums text-ink">
                  {de(wert)}
                </td>
              ))}
              <td className="py-2 pl-3 text-right tabular-nums text-primary-700">{de(gesamt)}</td>
              {editierbar && <td />}
            </tr>
          </tfoot>
        </table>
      </div>

      {editierbar && (
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={neu}
            onChange={(event) => setNeu(event.target.value)}
            aria-label="Auftrag hinzufügen"
            className="min-h-[44px] min-w-[240px] rounded-md border border-ink-border px-3 py-2 text-sm"
          >
            <option value="">Auftrag wählen …</option>
            {offeneAuftraege.map((auftrag) => (
              <option key={auftrag.id} value={auftrag.id}>
                {auftrag.nummer ? `${auftrag.nummer} · ` : ''}
                {auftrag.name}
              </option>
            ))}
          </select>
          <Button variant="secondary" size="sm" onClick={zeileHinzufuegen} disabled={!neu}>
            <Plus className="mr-2 h-4 w-4" />
            Zeile
          </Button>
          <div className="flex-1" />
          <Button size="sm" onClick={speichern} isLoading={speichert}>
            Entwurf speichern
          </Button>
        </div>
      )}
    </div>
  );
};
