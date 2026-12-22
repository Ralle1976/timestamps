/**
 * ZeugenEditor Component (MS 15)
 * Namensliste der Zeugen einer Unfall-Dokumentation mit Hinzufügen und
 * Entfernen; Namen unter 2 Zeichen weist das Backend ohnehin ab.
 */

import React, { useState } from 'react';
import toast from 'react-hot-toast';
import { Plus, X } from 'lucide-react';

import { Button } from '../common';

interface Props {
  zeugen: string[];
  onChange: (zeugen: string[]) => void;
}

export const ZeugenEditor: React.FC<Props> = ({ zeugen, onChange }) => {
  const [name, setName] = useState('');

  const hinzufuegen = () => {
    const gekuerzt = name.trim();
    if (gekuerzt.length < 2) {
      toast.error('Zeugen-Namen brauchen mindestens 2 Zeichen.');
      return;
    }
    onChange([...zeugen, gekuerzt]);
    setName('');
  };

  return (
    <div>
      <label className="mb-1 block text-sm font-medium text-ink">Zeugen</label>
      {zeugen.length > 0 && (
        <ul className="mb-2 space-y-1">
          {zeugen.map((z, i) => (
            <li key={i} className="flex items-center gap-2 text-sm text-ink">
              <span>{z}</span>
              <button
                type="button"
                aria-label={`Zeuge ${z} entfernen`}
                onClick={() => onChange(zeugen.filter((_, j) => j !== i))}
                className="rounded p-0.5 text-ink-muted hover:bg-surface-sunken hover:text-red-600"
              >
                <X className="h-4 w-4" />
              </button>
            </li>
          ))}
        </ul>
      )}
      <div className="flex gap-2">
        <input
          type="text"
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Name eines Zeugen"
          maxLength={200}
          aria-label="Name eines Zeugen"
          className="max-w-xs flex-1 rounded-md border border-ink-border px-3 py-2 text-sm focus:border-primary-600 focus:outline-none focus:ring-1 focus:ring-primary-500"
        />
        <Button type="button" variant="secondary" size="sm" onClick={hinzufuegen}>
          <Plus className="me-1 h-4 w-4" />
          Zeuge
        </Button>
      </div>
    </div>
  );
};
