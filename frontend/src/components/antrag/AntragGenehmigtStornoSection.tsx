/**
 * AntragGenehmigtStornoSection Component
 * Admin-Ansicht in AntragApprovalPanel zum Aufheben / Stornieren genehmigter Anträge (GoBD).
 */

import React, { useCallback, useEffect, useState } from 'react';
import { RefreshCw } from 'lucide-react';
import toast from 'react-hot-toast';
import { InlineAlert, Spinner } from '../common';
import { useAntrag } from '../../hooks';
import { getAntraege, getErrorMessage } from '../../services';
import { formatDate } from '../../utils';
import type { AntragResponse } from '../../types';
import { ANTRAG_TYP_LABELS } from './antragLabels';
import { AntragAuswahl } from './AntragAuswahl';
import { AntragStornoBox } from './AntragStornoBox';

export const AntragGenehmigtStornoSection: React.FC = () => {
  const { stornieren, isProcessing } = useAntrag();
  const [approvedRequests, setApprovedRequests] = useState<AntragResponse[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedId, setSelectedId] = useState('');
  const [stornoGrund, setStornoGrund] = useState('');
  const [error, setError] = useState<string | null>(null);

  const loadApproved = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await getAntraege({ alle: true, statusFilter: 'genehmigt' });
      setApprovedRequests(list);
      setSelectedId((prev) => {
        if (prev && list.some((r) => r.id === prev)) return prev;
        return list.length > 0 ? list[0].id : '';
      });
    } catch (err) {
      setApprovedRequests([]);
      setSelectedId('');
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadApproved();
  }, [loadApproved]);

  const selected = approvedRequests.find((r) => r.id === selectedId) ?? null;

  const handleStorno = async () => {
    if (!selected) return;
    setError(null);
    if (stornoGrund.trim().length < 5) {
      setError('Bitte Stornierungsbegründung mit mindestens 5 Zeichen eingeben.');
      return;
    }
    try {
      await stornieren(selected.id, stornoGrund.trim());
      toast.success(
        `Genehmigung aufgehoben: ${selected.mitarbeiter_name ?? 'Mitarbeiter'} (${formatDate(selected.von_datum)})`
      );
      setStornoGrund('');
      await loadApproved();
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  return (
    <div className="space-y-4" data-testid="approval-genehmigt-section">
      <div>
        <div className="mb-1.5 flex items-center justify-between">
          <label htmlFor="approval-select" className="block text-sm font-medium text-ink">
            Genehmigte Anträge ({approvedRequests.length})
          </label>
          <button
            type="button"
            onClick={() => void loadApproved()}
            className="inline-flex min-h-[36px] items-center gap-1 text-xs font-medium text-primary-ink hover:underline"
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            Aktualisieren
          </button>
        </div>

        {loading ? (
          <Spinner size="sm" />
        ) : approvedRequests.length > 0 ? (
          <AntragAuswahl
            openRequests={approvedRequests}
            value={selectedId}
            onChange={(id) => {
              setSelectedId(id);
              setError(null);
            }}
          />
        ) : (
          <p className="rounded-md border border-ink-border bg-surface-canvas px-3 py-2 text-xs text-ink-muted">
            Aktuell liegen keine genehmigten Anträge vor.
          </p>
        )}
      </div>

      {selected && (
        <div className="rounded-lg border border-ink-border bg-surface-canvas p-3 text-sm">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="font-semibold text-ink">
              {selected.mitarbeiter_name ?? 'Mitarbeiter'} ·{' '}
              {ANTRAG_TYP_LABELS[selected.typ] ?? selected.typ}
            </span>
            <span className="text-xs tabular-nums text-ink-muted">
              {formatDate(selected.von_datum)} – {formatDate(selected.bis_datum)}
            </span>
          </div>
          {selected.grund && (
            <p className="mt-1 text-xs text-ink-muted">Antragsgrund: {selected.grund}</p>
          )}
          {selected.genehmigt_am && (
            <p className="mt-1 text-xs tabular-nums text-ink-muted">
              Genehmigt am {formatDate(selected.genehmigt_am, 'dd.MM.yyyy HH:mm')}
            </p>
          )}
        </div>
      )}

      {error && <InlineAlert variant="danger">{error}</InlineAlert>}

      {selected && (
        <AntragStornoBox
          antragId={selected.id}
          grund={stornoGrund}
          isProcessing={isProcessing}
          onChangeGrund={setStornoGrund}
          onConfirm={() => void handleStorno()}
          onCancel={() => {
            setStornoGrund('');
            setError(null);
          }}
          confirmLabel="Genehmigung aufheben (Stornieren)"
          title="Begründung für Aufhebung der Genehmigung (Pflicht, mind. 5 Zeichen)"
        />
      )}
    </div>
  );
};
