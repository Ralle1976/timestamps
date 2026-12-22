/**
 * AntragList Component
 * Liste eigener Anträge mit Status-Badges (inkl. 'angezeigt' & 'gegenvorschlag'),
 * Zurückziehen, Genehmigen/Ablehnen/Gegenvorschlag (Admin/Kolonnenführer)
 * sowie Mitarbeiter-Reaktion (Annehmen / Ablehnen mit Begründung).
 */

import React, { useState } from 'react';
import { Ban, CalendarRange, FileText, MessageSquare, X } from 'lucide-react';
import { Card, CardHeader, CardTitle, CardContent, ConfirmDialog, EmptyState, InlineAlert, Spinner, Button } from '../common';
import { AntragStatusBadge } from './AntragStatusBadge';
import { AntragCounterProposalBox } from './AntragCounterProposalBox';
import { AntragCounterProposalView } from './AntragCounterProposalView';
import { AntragStornoBox } from './AntragStornoBox';
import { ANTRAG_TYP_LABELS, STATUS_OPTIONS } from './antragLabels';
import { useAntrag, useAuth } from '../../hooks';
import { useI18n } from '../../i18n';
import { getErrorMessage } from '../../services';
import { formatDate } from '../../utils';
import { differenceInCalendarDays, parseISO } from 'date-fns';
import toast from 'react-hot-toast';
import type { AntragResponse, ApplicationStatus, ApplicationType } from '../../types';

const TYP_LABELS = ANTRAG_TYP_LABELS;

function tage(von: string, bis: string): number {
  return differenceInCalendarDays(parseISO(bis), parseISO(von)) + 1;
}

export const AntragList: React.FC = () => {
  const {
    antraege,
    statusFilter,
    isLoading,
    isProcessing,
    error,
    filterByStatus,
    withdraw,
    stornieren,
    approve,
    reject,
    proposeCounter,
    acceptCounter,
    rejectCounter,
  } = useAntrag();
  const { isAdmin, isKolonnenführer } = useAuth();
  const { t } = useI18n();
  const canApprove = isAdmin || isKolonnenführer;

  const [confirmWithdrawId, setConfirmWithdrawId] = useState<string | null>(null);
  const [stornoId, setStornoId] = useState<string | null>(null);
  const [stornoGrund, setStornoGrund] = useState('');
  const [confirmApproveAntrag, setConfirmApproveAntrag] = useState<AntragResponse | null>(null);
  const [rejectId, setRejectId] = useState<string | null>(null);
  const [ablehnungsgrund, setAblehnungsgrund] = useState('');

  const [counterId, setCounterId] = useState<string | null>(null);
  const [counterVon, setCounterVon] = useState('');
  const [counterBis, setCounterBis] = useState('');
  const [counterTyp, setCounterTyp] = useState<ApplicationType>('urlaub');
  const [counterGrund, setCounterGrund] = useState('');

  const [rejectCounterId, setRejectCounterId] = useState<string | null>(null);
  const [rejectCounterGrund, setRejectCounterGrund] = useState('');

  const handleWithdraw = async (id: string) => {
    try {
      await withdraw(id);
      toast.success('Antrag zurückgezogen');
      setConfirmWithdrawId(null);
    } catch {
      toast.error('Zurückziehen fehlgeschlagen');
    }
  };

  const handleStorno = async (id: string) => {
    if (stornoGrund.trim().length < 5) {
      toast.error('Bitte Stornierungsbegründung mit mindestens 5 Zeichen eingeben');
      return;
    }
    try {
      await stornieren(id, stornoGrund.trim());
      toast.success('Genehmigung aufgehoben (Antrag storniert)');
      setStornoId(null);
      setStornoGrund('');
    } catch (err) {
      toast.error(getErrorMessage(err));
    }
  };

  const handleApprove = async (antrag: AntragResponse) => {
    try {
      await approve(antrag.id);
      setConfirmApproveAntrag(null);
      toast.success(`Antrag vom ${formatDate(antrag.von_datum)} genehmigt`);
    } catch {
      setConfirmApproveAntrag(null);
      toast.error('Genehmigen fehlgeschlagen');
    }
  };

  const handleReject = async (id: string) => {
    if (!ablehnungsgrund.trim()) {
      toast.error('Ablehnungsgrund ist erforderlich');
      return;
    }
    try {
      await reject(id, ablehnungsgrund.trim());
      toast.success('Antrag abgelehnt');
      setRejectId(null);
      setAblehnungsgrund('');
    } catch {
      toast.error('Ablehnen fehlgeschlagen');
    }
  };

  const openCounterForm = (antrag: AntragResponse) => {
    setRejectId(null);
    setCounterId(antrag.id);
    setCounterVon(antrag.von_datum);
    setCounterBis(antrag.bis_datum);
    setCounterTyp(antrag.typ);
    setCounterGrund('');
  };

  const handleProposeCounter = async (id: string) => {
    if (!counterVon || !counterBis || counterBis < counterVon) {
      toast.error('Bitte gültiges Von-/Bis-Datum wählen');
      return;
    }
    if (counterGrund.trim().length < 5) {
      toast.error(t('antraege.counter.reasonMinHint'));
      return;
    }
    try {
      await proposeCounter(id, {
        von_datum: counterVon,
        bis_datum: counterBis,
        typ: counterTyp,
        grund: counterGrund.trim(),
      });
      toast.success(t('antraege.counter.submitProposal'));
      setCounterId(null);
      setCounterGrund('');
    } catch {
      toast.error('Gegenvorschlag fehlgeschlagen');
    }
  };

  const handleAcceptCounter = async (id: string) => {
    try {
      await acceptCounter(id);
      toast.success('Gegenvorschlag angenommen');
    } catch {
      toast.error('Annehmen fehlgeschlagen');
    }
  };

  const handleRejectCounter = async (id: string) => {
    if (rejectCounterGrund.trim().length < 5) {
      toast.error(t('antraege.counter.reasonMinHint'));
      return;
    }
    try {
      await rejectCounter(id, rejectCounterGrund.trim());
      toast.success('Gegenvorschlag abgelehnt');
      setRejectCounterId(null);
      setRejectCounterGrund('');
    } catch {
      toast.error('Ablehnen fehlgeschlagen');
    }
  };

  if (isLoading && antraege.length === 0) {
    return (
      <Card variant="elevated">
        <CardContent>
          <Spinner size="md" />
        </CardContent>
      </Card>
    );
  }

  return (
    <Card variant="elevated">
      <CardHeader className="flex flex-wrap items-center justify-between gap-2">
        <CardTitle>Meine Anträge</CardTitle>
        <select
          aria-label="Status filtern"
          value={statusFilter ?? ''}
          onChange={(e) => filterByStatus((e.target.value || null) as ApplicationStatus | null)}
          className="min-h-[44px] rounded-md border border-ink-strong bg-surface px-3 py-1.5 text-sm text-ink"
        >
          {STATUS_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      </CardHeader>
      <CardContent>
        {error && <InlineAlert variant="danger" className="mb-3">{error}</InlineAlert>}

        {antraege.length === 0 ? (
          <EmptyState
            icon={CalendarRange}
            title="Keine Anträge vorhanden"
            description="Reichen Sie links einen neuen Urlaubsantrag oder eine Krankmeldung ein."
          />
        ) : (
          <div className="space-y-3">
            {antraege.map((antrag) => {
              const isKrankmeldung = antrag.typ === 'krank' || antrag.typ === 'krank_ohne_lfz';
              const isOpen = antrag.status === 'offen';
              const isApproved = antrag.status === 'genehmigt';
              const isCounter = antrag.status === 'gegenvorschlag';
              const canWithdraw = isOpen && !isKrankmeldung;
              const canStorno = isApproved && !isKrankmeldung;
              const canProcess = canApprove && isOpen && !isKrankmeldung;

              return (
                <div
                  key={antrag.id}
                  data-testid={`antrag-card-${antrag.id}`}
                  className={
                    isCounter
                      ? 'zr-schichtkante-akzent rounded-lg border border-primary-600/30 bg-surface p-4'
                      : 'zr-schichtkante-ruht rounded-lg border border-ink-border bg-surface p-4'
                  }
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <CalendarRange className="h-5 w-5 shrink-0 text-ink-muted" aria-hidden="true" />
                      <div>
                        <span className="font-semibold text-ink">
                          {TYP_LABELS[antrag.typ] ?? antrag.typ}
                        </span>
                        <span className="ms-2 text-sm tabular-nums text-ink-muted">
                          {formatDate(antrag.von_datum)} – {formatDate(antrag.bis_datum)}{' '}
                          ({tage(antrag.von_datum, antrag.bis_datum)}{' '}
                          {tage(antrag.von_datum, antrag.bis_datum) === 1 ? 'Tag' : 'Tage'})
                        </span>
                      </div>
                    </div>
                    <AntragStatusBadge status={antrag.status} />
                  </div>

                  {antrag.grund && (
                    <div className="mt-2 flex items-start gap-1.5 text-sm text-ink-muted">
                      <FileText className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                      <span>{antrag.grund}</span>
                    </div>
                  )}

                  <div className="mt-2 text-xs tabular-nums text-ink-muted">
                    Eingereicht am {formatDate(antrag.created_at, 'dd.MM.yyyy HH:mm')}
                    {antrag.genehmigt_am && (
                      <> · Bearbeitet am {formatDate(antrag.genehmigt_am, 'dd.MM.yyyy HH:mm')}</>
                    )}
                    {antrag.storniert_am && (
                      <> · Storniert am {formatDate(antrag.storniert_am, 'dd.MM.yyyy HH:mm')}</>
                    )}
                  </div>

                  {antrag.ablehnungsgrund && (
                    <InlineAlert variant="danger" className="mt-2">
                      Ablehnungsgrund: {antrag.ablehnungsgrund}
                    </InlineAlert>
                  )}

                  {antrag.storno_grund && (
                    <InlineAlert variant="warning" className="mt-2">
                      Stornierungsbegründung: {antrag.storno_grund}
                    </InlineAlert>
                  )}

                  {/* Arbeitgeber-Gegenvorschlag: Gegenüberstellung + Mitarbeiter-Aktionen */}
                  {isCounter && (
                    <AntragCounterProposalView
                      antrag={antrag}
                      typLabels={TYP_LABELS}
                      isProcessing={isProcessing}
                      isRejectOpen={rejectCounterId === antrag.id}
                      rejectGrund={rejectCounterGrund}
                      onChangeRejectGrund={setRejectCounterGrund}
                      onOpenReject={() => {
                        setRejectCounterId(antrag.id);
                        setRejectCounterGrund('');
                      }}
                      onCancelReject={() => setRejectCounterId(null)}
                      onAccept={() => void handleAcceptCounter(antrag.id)}
                      onConfirmReject={() => void handleRejectCounter(antrag.id)}
                    />
                  )}

                  {(canWithdraw || canStorno || canProcess) && (
                    <div className="mt-3 flex flex-wrap gap-2">
                      {canWithdraw && (
                        confirmWithdrawId === antrag.id ? (
                          <div className="flex flex-wrap items-center gap-2 text-sm text-ink-muted">
                            <span>Wirklich zurückziehen?</span>
                            <Button
                              variant="danger"
                              size="sm"
                              isLoading={isProcessing}
                              onClick={() => handleWithdraw(antrag.id)}
                            >
                              Ja, zurückziehen
                            </Button>
                            <Button variant="ghost" size="sm" onClick={() => setConfirmWithdrawId(null)}>
                              Abbrechen
                            </Button>
                          </div>
                        ) : (
                          <Button
                            variant="secondary"
                            size="sm"
                            onClick={() => setConfirmWithdrawId(antrag.id)}
                          >
                            <X className="me-1 h-4 w-4" aria-hidden="true" />
                            Zurückziehen
                          </Button>
                        )
                      )}

                      {canStorno && stornoId !== antrag.id && (
                        <Button
                          variant="danger"
                          size="sm"
                          data-testid={`antrag-storno-btn-${antrag.id}`}
                          onClick={() => {
                            setConfirmWithdrawId(null);
                            setStornoId(antrag.id);
                            setStornoGrund('');
                          }}
                        >
                          <Ban className="me-1.5 h-4 w-4" aria-hidden="true" />
                          Stornieren
                        </Button>
                      )}

                      {canProcess && rejectId !== antrag.id && counterId !== antrag.id && (
                        <>
                          <Button
                            variant="success"
                            size="sm"
                            isLoading={isProcessing}
                            onClick={() => setConfirmApproveAntrag(antrag)}
                          >
                            Genehmigen
                          </Button>
                          <Button
                            variant="secondary"
                            size="sm"
                            data-testid={`antrag-open-counter-${antrag.id}`}
                            onClick={() => openCounterForm(antrag)}
                          >
                            <MessageSquare className="me-1 h-4 w-4" aria-hidden="true" />
                            {t('antraege.counter.proposeBtn')}
                          </Button>
                          <Button
                            variant="danger"
                            size="sm"
                            onClick={() => {
                              setRejectId(antrag.id);
                              setAblehnungsgrund('');
                            }}
                          >
                            Ablehnen
                          </Button>
                        </>
                      )}
                    </div>
                  )}

                  {canStorno && stornoId === antrag.id && (
                    <AntragStornoBox
                      antragId={antrag.id}
                      grund={stornoGrund}
                      isProcessing={isProcessing}
                      onChangeGrund={setStornoGrund}
                      onConfirm={() => void handleStorno(antrag.id)}
                      onCancel={() => setStornoId(null)}
                    />
                  )}

                  {canProcess && counterId === antrag.id && (
                    <AntragCounterProposalBox
                      typ={counterTyp}
                      von={counterVon}
                      bis={counterBis}
                      grund={counterGrund}
                      typLabels={TYP_LABELS}
                      isProcessing={isProcessing}
                      onChangeTyp={setCounterTyp}
                      onChangeVon={setCounterVon}
                      onChangeBis={setCounterBis}
                      onChangeGrund={setCounterGrund}
                      onSubmit={() => void handleProposeCounter(antrag.id)}
                      onCancel={() => setCounterId(null)}
                    />
                  )}

                  {canProcess && rejectId === antrag.id && (
                    <div className="mt-3 space-y-2 rounded-lg border border-ink-border bg-surface-canvas p-3">
                      <label
                        htmlFor={`ablehnungsgrund-${antrag.id}`}
                        className="block text-sm font-medium text-ink"
                      >
                        Ablehnungsgrund (Pflicht)
                      </label>
                      <textarea
                        id={`ablehnungsgrund-${antrag.id}`}
                        value={ablehnungsgrund}
                        onChange={(e) => setAblehnungsgrund(e.target.value)}
                        maxLength={500}
                        rows={2}
                        className="w-full rounded-md border border-ink-strong bg-surface px-3 py-2 text-sm text-ink"
                      />
                      <div className="flex gap-2">
                        <Button
                          variant="danger"
                          size="sm"
                          isLoading={isProcessing}
                          onClick={() => handleReject(antrag.id)}
                        >
                          Endgültig ablehnen
                        </Button>
                        <Button variant="ghost" size="sm" onClick={() => setRejectId(null)}>
                          Abbrechen
                        </Button>
                      </div>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </CardContent>

      <ConfirmDialog
        isOpen={confirmApproveAntrag !== null}
        title="Antrag endgültig genehmigen?"
        message={
          confirmApproveAntrag
            ? `${TYP_LABELS[confirmApproveAntrag.typ] ?? confirmApproveAntrag.typ} vom ${formatDate(confirmApproveAntrag.von_datum)} bis ${formatDate(confirmApproveAntrag.bis_datum)} (${tage(confirmApproveAntrag.von_datum, confirmApproveAntrag.bis_datum)} ${tage(confirmApproveAntrag.von_datum, confirmApproveAntrag.bis_datum) === 1 ? 'Tag' : 'Tage'}) wirklich genehmigen?`
            : ''
        }
        confirmLabel="Ja, genehmigen"
        cancelLabel="Abbrechen"
        confirmVariant="success"
        isLoading={isProcessing}
        onConfirm={() => {
          if (confirmApproveAntrag) void handleApprove(confirmApproveAntrag);
        }}
        onCancel={() => setConfirmApproveAntrag(null)}
      />
    </Card>
  );
};
