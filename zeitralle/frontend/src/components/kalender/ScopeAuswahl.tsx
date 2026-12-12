/**
 * ScopeAuswahl — Umfang der Team-Matrix: alle Mitarbeiter oder eine Kolonne.
 *
 * Das Backend kennt keinen Filter auf einen einzelnen Mitarbeiter, deshalb
 * bietet die Auswahl nur diese beiden Werte an.
 */

import React from 'react';
import type { MatrixScope, ScopeOption } from './scope';

interface ScopeAuswahlProps {
  scope: MatrixScope;
  optionen: ScopeOption[];
  onChange: (scope: MatrixScope) => void;
  disabled?: boolean;
}

export const ScopeAuswahl: React.FC<ScopeAuswahlProps> = ({
  scope,
  optionen,
  onChange,
  disabled = false,
}) => (
  <label className="flex items-center gap-2 text-sm text-gray-700">
    <span className="whitespace-nowrap">Umfang</span>
    <select
      value={scope.art === 'kolonne' ? scope.kolonneId : ''}
      disabled={disabled}
      onChange={(event) =>
        onChange(
          event.target.value
            ? { art: 'kolonne', kolonneId: event.target.value }
            : { art: 'alle' }
        )
      }
      className="min-h-[44px] rounded-md border border-gray-300 bg-white px-2 text-sm text-gray-900 disabled:opacity-50"
    >
      {optionen.map((option) => (
        <option key={option.id || 'alle'} value={option.id}>
          {option.label}
        </option>
      ))}
    </select>
  </label>
);
