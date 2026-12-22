/**
 * Laendersaetze des wirksamen Tabellenstands mit Suche nach Land oder Stadt.
 * Die Tabelle scrollt, statt Eintraege zu verschweigen; alle Betraege stehen in
 * Spaltenschrift, die Einheit (EUR) in der Spaltenueberschrift.
 */
import React, { useId, useState } from 'react';
import { Search } from 'lucide-react';
import type { BmfPauschaleLand, BmfVersionInfo } from '../../services/bmfService';
import { formatDate } from '../../utils';
import { filterPauschalen, formatBetrag, schnellVergleichLaender } from './bmfFormat';

const SPALTEN = ['VMA ≥ 24 h', 'VMA ≥ 8 h / An- und Abreise', 'Übernachtung'] as const;
const BETRAEGE: Record<(typeof SPALTEN)[number], 'vma_24h_eur' | 'vma_8h_eur' | 'uebernachtung_eur'> = {
  'VMA ≥ 24 h': 'vma_24h_eur',
  'VMA ≥ 8 h / An- und Abreise': 'vma_8h_eur',
  Übernachtung: 'uebernachtung_eur',
};

interface Props {
  pauschalen: BmfPauschaleLand[];
  /** Der Stand, den die Ueberschrift nennt; ohne Angabe entfaellt sie. */
  stand?: Pick<BmfVersionInfo, 'stand_datum' | 'gueltig_ab'> | null;
}

export const BmfPauschalenTabelle: React.FC<Props> = ({ pauschalen, stand = null }) => {
  const [suche, setSuche] = useState('');
  const zaehlerId = useId();
  const zeilen = filterPauschalen(pauschalen, suche);
  const schnellVergleich = schnellVergleichLaender(pauschalen);
  const standText = stand
    ? `Tabellenstand vom ${formatDate(stand.stand_datum)} · gültig ab ${formatDate(
        stand.gueltig_ab
      )} · Beträge in EUR`
    : null;

  return (
    <div data-testid="bmf-pauschalen-tabelle">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <div>
          <p className="text-sm font-medium text-ink">Ländersätze</p>
          {standText && <p className="text-xs text-ink-muted">{standText}</p>}
        </div>
        <div className="relative">
          <Search
            className="pointer-events-none absolute left-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted"
            aria-hidden="true"
          />
          <input
            type="search"
            value={suche}
            onChange={(e) => setSuche(e.target.value)}
            placeholder="Land oder Stadt suchen"
            aria-label="Land oder Stadt suchen"
            aria-describedby={zaehlerId}
            className="min-h-[36px] w-56 rounded-md border border-ink-border bg-surface py-1.5 pl-8 pr-2.5 text-sm text-ink placeholder:text-ink-muted focus:border-primary-600 focus:outline-none focus:ring-2 focus:ring-primary-200"
          />
        </div>
      </div>
      <p id={zaehlerId} className="mt-1 text-xs tabular-nums text-ink-muted">
        {zeilen.length} von {pauschalen.length} Einträgen
      </p>

      {schnellVergleich.length > 0 && (
        <div className="mt-3" data-testid="bmf-schnellvergleich">
          <p className="text-xs font-medium text-ink-muted">
            Schnell-Vergleich DACH &amp; Frankreich (24 h / &gt;8 h &amp; An-/Abreise / Übernachtung)
          </p>
          <div className="mt-1.5 grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-4">
            {schnellVergleich.map(({ code, label, primary, varianten }) => (
              <div
                key={code}
                className="rounded-md border border-ink-border bg-surface-sunken/40 px-3 py-2 text-xs"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-ink">{label}</span>
                  <span className="rounded bg-surface px-1.5 py-0.5 font-mono text-[11px] text-ink-muted">
                    {primary.code}
                  </span>
                </div>
                <dl className="mt-1.5 space-y-0.5 tabular-nums">
                  <div className="flex justify-between gap-2">
                    <dt className="text-ink-muted">Pauschale 24 h</dt>
                    <dd className="font-medium text-ink">{formatBetrag(primary.vma_24h_eur)} €</dd>
                  </div>
                  <div className="flex justify-between gap-2">
                    <dt className="text-ink-muted">&gt;8 h / An-/Abreise</dt>
                    <dd className="font-medium text-ink">{formatBetrag(primary.vma_8h_eur)} €</dd>
                  </div>
                  <div className="flex justify-between gap-2">
                    <dt className="text-ink-muted">Übernachtung</dt>
                    <dd className="font-medium text-ink">
                      {formatBetrag(primary.uebernachtung_eur)} €
                    </dd>
                  </div>
                </dl>
                {varianten.length > 0 && (
                  <p className="mt-1.5 border-t border-ink-border pt-1 text-[11px] tabular-nums text-ink-muted">
                    {varianten
                      .map(
                        (v) =>
                          `${v.stadt ?? v.code}: ${formatBetrag(v.vma_24h_eur)} / ${formatBetrag(
                            v.vma_8h_eur
                          )} / ${formatBetrag(v.uebernachtung_eur)} €`
                      )
                      .join(' · ')}
                  </p>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      <div
        tabIndex={0}
        role="region"
        aria-label="Ländersätze der BMF-Pauschalen"
        className="mt-2 max-h-[22rem] overflow-auto rounded-md border border-ink-border"
      >
        <table
          className="w-full min-w-[30rem] text-sm"
          aria-label="Ländersätze der BMF-Pauschalen"
        >
          <thead className="sticky top-0 bg-surface-sunken text-left text-xs text-ink-muted">
            <tr>
              <th scope="col" className="px-3 py-2 font-medium">
                Land / Stadt
              </th>
              {SPALTEN.map((spalte) => (
                <th key={spalte} scope="col" className="whitespace-nowrap px-3 py-2 text-right font-medium">
                  {spalte}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {zeilen.map((satz) => (
              <tr key={satz.code} className="border-t border-ink-border">
                <th scope="row" className="px-3 py-1.5 text-left font-medium text-ink">
                  {satz.land}
                  {satz.stadt && (
                    <span className="block text-xs font-normal text-ink-muted">{satz.stadt}</span>
                  )}
                </th>
                {SPALTEN.map((spalte) => (
                  <td key={spalte} className="px-3 py-1.5 text-right tabular-nums">
                    {formatBetrag(satz[BETRAEGE[spalte]])}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
        {zeilen.length === 0 && (
          <p className="border-t border-ink-border px-3 py-4 text-sm text-ink-muted">
            {pauschalen.length === 0
              ? 'Kein Tabellenstand für dieses Datum geladen.'
              : 'Kein Land und keine Stadt passt zur Suche.'}
          </p>
        )}
      </div>

      <div
        className="mt-2.5 flex flex-col gap-0.5 rounded-md border border-ink-border bg-surface-sunken/40 px-3 py-2 text-xs text-ink-muted"
        data-testid="bmf-sachbearbeiter-hinweis"
      >
        <p>
          Mahlzeitenkürzung vom 24h-Satz: <strong className="font-medium text-ink">20 %</strong>{' '}
          Frühstück · <strong className="font-medium text-ink">40 %</strong> Mittagessen ·{' '}
          <strong className="font-medium text-ink">40 %</strong> Abendessen.
        </p>
        <p className="font-medium text-ink">
          Kein Lohnprogramm — steuerlicher Richtwert zur Auswertung/Erstattung.
        </p>
      </div>
    </div>
  );
};
