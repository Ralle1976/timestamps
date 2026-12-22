/**
 * Alle Tabellenstaende des Mandanten: was geladen ist, seit wann es gilt und
 * woher es kommt. Die Reihenfolge liefert der Server, der mitgelieferte Standard zuerst.
 */
import React from 'react';
import type { BmfVersionInfo } from '../../services/bmfService';
import { formatDate } from '../../utils';

const QUELLE: Record<BmfVersionInfo['quelle_typ'], string> = {
  fixture: 'Mitgeliefert',
  upload: 'JSON-Import',
  url: 'Quelle',
};

interface Props {
  versionen: BmfVersionInfo[];
}

export const BmfVersionenListe: React.FC<Props> = ({ versionen }) => (
  <div data-testid="bmf-versionen">
    <p className="text-sm font-medium text-ink">Tabellenstände</p>
    <div
      tabIndex={0}
      role="region"
      aria-label="Tabellenstände der BMF-Pauschalen"
      className="mt-1 overflow-x-auto"
    >
      <table
        className="w-full min-w-[28rem] text-sm"
        aria-label="Tabellenstände der BMF-Pauschalen"
      >
        <thead className="text-left text-xs text-ink-muted">
          <tr>
            <th scope="col" className="py-1.5 pr-3 font-medium">Kennung</th>
            <th scope="col" className="py-1.5 pr-3 font-medium">Gültig ab</th>
            <th scope="col" className="py-1.5 pr-3 font-medium">Stand vom</th>
            <th scope="col" className="py-1.5 pr-3 font-medium">Herkunft</th>
            <th scope="col" className="py-1.5 font-medium">Geladen am</th>
          </tr>
        </thead>
        <tbody>
          {versionen.map((version) => (
            <tr key={version.kennung} className="border-t border-ink-border">
              <td className="py-1.5 pr-3 font-medium text-ink">{version.kennung}</td>
              <td className="py-1.5 pr-3 tabular-nums">{formatDate(version.gueltig_ab)}</td>
              <td className="py-1.5 pr-3 tabular-nums">{formatDate(version.stand_datum)}</td>
              <td className="py-1.5 pr-3">{QUELLE[version.quelle_typ]}</td>
              <td className="py-1.5 tabular-nums text-ink-muted">
                {version.importiert_am ? formatDate(version.importiert_am) : '—'}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  </div>
);
