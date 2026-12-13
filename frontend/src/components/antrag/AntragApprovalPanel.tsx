/**
 * AntragApprovalPanel Component
 * Genehmigen / Ablehnen / Gegenvorschlag für Admins und Kolonnenführer per Antrags-ID.
 */

import React, { useState } from 'react';
import { MessageSquare, ShieldCheck } from 'lucide-react';
import { Card, CardHeader, CardTitle, CardContent, Button, InlineAlert } from '../common';
import { useAntrag } from '../../hooks';
import { useI18n } from '../../i18n';
import { getErrorMessage } from '../../services';
import toast from 'react-hot-toast';
import type { ApplicationType } from '../../types';

const COUNTER_TYPES: Array<{ value: ApplicationType; label: string }> = [
  { value: 'urlaub', label: 'Urlaub (U)' },
  { value: 'fza', label: 'Überstundenabbau (ÜA)' },
  { value: 'sonderurlaub', label: 'Sonderurlaub (SF)' },
  { value: 'unbezahlt', label: 'Unbezahlte Freistellung (SF)' },
];

export const AntragApprovalPanel: React.FC = () => {
  const { approve, reject, proposeCounter, isProcessing } = useAntrag();
  const { t } = useI18n();
  const [antragId, setAntragId] = useState('');
  const [ablehnungsgrund, setAblehnungsgrund] = useState('');
  const [showCounter, setShowCounter] = useState(false);
  const [counterTyp, setCounterTyp] = useState<ApplicationType>('urlaub');
  const [counterVon, setCounterVon] = useState('');
  const [counterBis, setCounterBis] = useState('');
  const [counterGrund, setCounterGrund] = useState('');
  const [panelError, setPanelError] = useState<string | null>(null);

  const trimmedId = antragId.trim();
  const idLooksValid = trimmedId.length >= 32;

  const handleApprove = async () => {
    setPanelError(null);
    try {
      const updated = await approve(trimmedId);
      toast.success(`Antrag (${updated.typ}) genehmigt`);
      setAntragId('');
    } catch (error) {
      setPanelError(getErrorMessage(error));
    }
  };

  const handleReject = async () => {
    setPanelError(null);
    if (!ablehnungsgrund.trim()) {
      setPanelError('Ablehnungsgrund ist erforderlich (Backend-Validierung).');
      return;
    }
    try {
      const updated = await reject(trimmedId, ablehnungsgrund.trim());
      toast.success(`Antrag (${updated.typ}) abgelehnt`);
      setAntragId('');
      setAblehnungsgrund('');
    } catch (error) {
      setPanelError(getErrorMessage(error));
    }
  };

  const handleProposeCounter = async () => {
    setPanelError(null);
    if (!counterVon || !counterBis || counterBis < counterVon) {
      setPanelError('Bitte gültigen Gegenvorschlag-Zeitraum angeben.');
      return;
    }
    if (counterGrund.trim().length < 5) {
      setPanelError(t('antraege.counter.reasonMinHint'));
      return;
    }
    try {
      await proposeCounter(trimmedId, {
        von_datum: counterVon,
        bis_datum: counterBis,
        typ: counterTyp,
        grund: counterGrund.trim(),
      });
      toast.success(t('antraege.counter.submitProposal'));
      setAntragId('');
      setCounterVon('');
      setCounterBis('');
      setCounterGrund('');
      setShowCounter(false);
    } catch (error) {
      setPanelError(getErrorMessage(error));
    }
  };

  return (
    <Card variant="elevated">
      <CardHeader>
        <div className="flex items-center gap-2">
          <ShieldCheck className="h-5 w-5 text-primary-600" aria-hidden="true" />
          <CardTitle>Antrag prüfen (Genehmigen / Ablehnen / Gegenvorschlag)</CardTitle>
        </div>
      </CardHeader>
      <CardContent>
        <InlineAlert variant="info" className="mb-4">
          Die Antragsliste zeigt eigene Anträge. Offene Anträge von Mitarbeitern können hier
          direkt über die Antrags-ID (UUID) genehmigt, abgelehnt oder mit einem Gegenvorschlag
          versehen werden. Krankmeldungen sind Anzeigen (§5 EFZG).
        </InlineAlert>

        <div className="space-y-4">
          <div>
            <label htmlFor="approval-id" className="mb-1 block text-sm font-medium text-ink">
              Antrags-ID
            </label>
            <input
              id="approval-id"
              type="text"
              value={antragId}
              onChange={(e) => setAntragId(e.target.value)}
              placeholder="UUID des Antrags"
              className="min-h-[44px] w-full rounded-md border border-ink-strong bg-surface px-3 py-2 font-mono text-sm text-ink"
            />
          </div>

          <div>
            <label htmlFor="approval-grund" className="mb-1 block text-sm font-medium text-ink">
              Ablehnungsgrund (nur bei Ablehnen, Pflicht)
            </label>
            <textarea
              id="approval-grund"
              value={ablehnungsgrund}
              onChange={(e) => setAblehnungsgrund(e.target.value)}
              maxLength={500}
              rows={2}
              className="w-full rounded-md border border-ink-strong bg-surface px-3 py-2 text-sm text-ink"
            />
          </div>

          {showCounter && (
            <div className="zr-schichtkante-akzent space-y-3 rounded-lg border border-ink-border bg-surface-canvas p-3.5">
              <p className="text-sm font-semibold text-ink">{t('antraege.counter.proposeTitle')}</p>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                <label className="flex flex-col gap-1 text-xs font-medium text-ink-muted">
                  <span>{t('antraege.counter.newType')}</span>
                  <select
                    value={counterTyp}
                    onChange={(e) => setCounterTyp(e.target.value as ApplicationType)}
                    className="min-h-[44px] rounded-md border border-ink-strong bg-surface px-2.5 text-sm text-ink"
                  >
                    {COUNTER_TYPES.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="flex flex-col gap-1 text-xs font-medium text-ink-muted">
                  <span>{t('antraege.counter.newFrom')}</span>
                  <input
                    type="date"
                    value={counterVon}
                    onChange={(e) => setCounterVon(e.target.value)}
                    className="min-h-[44px] rounded-md border border-ink-strong bg-surface px-2.5 text-sm tabular-nums text-ink"
                  />
                </label>
                <label className="flex flex-col gap-1 text-xs font-medium text-ink-muted">
                  <span>{t('antraege.counter.newTo')}</span>
                  <input
                    type="date"
                    value={counterBis}
                    min={counterVon || undefined}
                    onChange={(e) => setCounterBis(e.target.value)}
                    className="min-h-[44px] rounded-md border border-ink-strong bg-surface px-2.5 text-sm tabular-nums text-ink"
                  />
                </label>
              </div>
              <label className="flex flex-col gap-1 text-xs font-medium text-ink-muted">
                <span>{t('antraege.counter.reasonLabel')}</span>
                <textarea
                  value={counterGrund}
                  onChange={(e) => setCounterGrund(e.target.value)}
                  rows={2}
                  minLength={5}
                  className="w-full rounded-md border border-ink-strong bg-surface px-3 py-2 text-sm text-ink"
                />
              </label>
              <div className="flex flex-wrap gap-2">
                <Button
                  type="button"
                  variant="primary"
                  size="sm"
                  disabled={!idLooksValid || isProcessing || counterGrund.trim().length < 5}
                  isLoading={isProcessing}
                  onClick={() => void handleProposeCounter()}
                >
                  {t('antraege.counter.submitProposal')}
                </Button>
                <Button type="button" variant="ghost" size="sm" onClick={() => setShowCounter(false)}>
                  {t('common.cancel')}
                </Button>
              </div>
            </div>
          )}

          {panelError && <InlineAlert variant="danger">{panelError}</InlineAlert>}

          <div className="flex flex-wrap gap-2">
            <Button
              variant="success"
              onClick={handleApprove}
              disabled={!idLooksValid || isProcessing}
              isLoading={isProcessing}
            >
              Genehmigen
            </Button>
            <Button
              variant="secondary"
              onClick={() => setShowCounter((v) => !v)}
              disabled={!idLooksValid || isProcessing}
            >
              <MessageSquare className="me-1.5 h-4 w-4" aria-hidden="true" />
              {t('antraege.counter.proposeBtn')}
            </Button>
            <Button
              variant="danger"
              onClick={handleReject}
              disabled={!idLooksValid || isProcessing}
            >
              Ablehnen
            </Button>
          </div>
        </div>
      </CardContent>
    </Card>
  );
};
