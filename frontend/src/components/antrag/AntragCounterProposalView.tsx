/**
 * AntragCounterProposalView Component
 * Mitarbeiter-Ansicht für einen Arbeitgeber-Gegenvorschlag (Annehmen / Ablehnen mit Grund).
 */

import React from 'react';
import { Check, MessageSquare, X } from 'lucide-react';
import { Button } from '../common';
import { useI18n } from '../../i18n';
import { formatDate } from '../../utils';
import type { AntragResponse } from '../../types';

interface AntragCounterProposalViewProps {
  antrag: AntragResponse;
  typLabels: Record<string, string>;
  isProcessing: boolean;
  isRejectOpen: boolean;
  rejectGrund: string;
  onChangeRejectGrund: (value: string) => void;
  onOpenReject: () => void;
  onCancelReject: () => void;
  onAccept: () => void;
  onConfirmReject: () => void;
}

export const AntragCounterProposalView: React.FC<AntragCounterProposalViewProps> = ({
  antrag,
  typLabels,
  isProcessing,
  isRejectOpen,
  rejectGrund,
  onChangeRejectGrund,
  onOpenReject,
  onCancelReject,
  onAccept,
  onConfirmReject,
}) => {
  const { t } = useI18n();
  const hasCounterDetails =
    Boolean(antrag.gegenvorschlag_von_datum && antrag.gegenvorschlag_bis_datum);

  return (
    <div
      data-testid={`antrag-counter-box-${antrag.id}`}
      className="mt-3 space-y-3 rounded-lg border border-primary-600/30 bg-primary-50/60 p-3 text-sm"
    >
      <p className="flex items-center gap-1.5 font-semibold text-primary-ink">
        <MessageSquare className="h-4 w-4 shrink-0" aria-hidden="true" />
        <span>{t('antraege.counter.employerProposalTitle')}</span>
      </p>

      <div className="grid grid-cols-1 gap-2 text-xs sm:grid-cols-2">
        <div className="rounded border border-ink-border bg-surface p-2.5">
          <p className="font-semibold text-ink-muted">{t('antraege.counter.originalRequest')}</p>
          <p className="mt-1 font-medium text-ink">{typLabels[antrag.typ] ?? antrag.typ}</p>
          <p className="tabular-nums text-ink-muted">
            {formatDate(antrag.von_datum)} – {formatDate(antrag.bis_datum)}
          </p>
        </div>

        <div className="rounded border border-primary-600/40 bg-surface p-2.5">
          <p className="font-semibold text-primary-ink">{t('antraege.counter.proposedRequest')}</p>
          <p className="mt-1 font-semibold text-ink">
            {typLabels[antrag.gegenvorschlag_typ ?? antrag.typ] ??
              antrag.gegenvorschlag_typ ??
              antrag.typ}
          </p>
          <p className="tabular-nums text-ink">
            {hasCounterDetails
              ? `${formatDate(antrag.gegenvorschlag_von_datum!)} – ${formatDate(antrag.gegenvorschlag_bis_datum!)}`
              : '—'}
          </p>
        </div>
      </div>

      {antrag.gegenvorschlag_grund && (
        <p className="text-xs text-ink">
          <strong>{t('common.reason')}:</strong> {antrag.gegenvorschlag_grund}
        </p>
      )}

      {isRejectOpen ? (
        <div className="space-y-2 rounded border border-ink-border bg-surface p-2.5">
          <label
            htmlFor={`reject-counter-${antrag.id}`}
            className="block text-xs font-medium text-ink"
          >
            {t('antraege.counter.rejectReasonLabel')}
          </label>
          <textarea
            id={`reject-counter-${antrag.id}`}
            value={rejectGrund}
            onChange={(e) => onChangeRejectGrund(e.target.value)}
            rows={2}
            minLength={5}
            className="w-full rounded-md border border-ink-strong bg-surface px-3 py-2 text-sm text-ink"
          />
          <div className="flex flex-wrap gap-2">
            <Button
              variant="danger"
              size="sm"
              isLoading={isProcessing}
              disabled={rejectGrund.trim().length < 5}
              onClick={onConfirmReject}
            >
              {t('antraege.counter.confirmReject')}
            </Button>
            <Button variant="ghost" size="sm" onClick={onCancelReject}>
              {t('common.cancel')}
            </Button>
          </div>
        </div>
      ) : (
        <div className="flex flex-wrap gap-2">
          <Button
            variant="success"
            size="sm"
            data-testid={`antrag-accept-counter-${antrag.id}`}
            isLoading={isProcessing}
            onClick={onAccept}
          >
            <Check className="me-1 h-4 w-4" aria-hidden="true" />
            {t('antraege.counter.acceptBtn')}
          </Button>
          <Button
            variant="danger"
            size="sm"
            data-testid={`antrag-reject-counter-${antrag.id}`}
            onClick={onOpenReject}
          >
            <X className="me-1 h-4 w-4" aria-hidden="true" />
            {t('antraege.counter.rejectBtn')}
          </Button>
        </div>
      )}
    </div>
  );
};
