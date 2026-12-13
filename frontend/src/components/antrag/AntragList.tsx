/**
 * AntragList Component
 * Liste eigener Anträge mit Status-Badges (inkl. 'angezeigt' & 'gegenvorschlag'),
 * Zurückziehen, Genehmigen/Ablehnen/Gegenvorschlag (Admin/Kolonnenführer)
 * sowie Mitarbeiter-Reaktion (Annehmen / Ablehnen mit Begründung).
 */

import React, { useState } from 'react';
import { CalendarRange, Check, FileText, MessageSquare, X } from 'lucide-react';
import { Card, CardHeader, CardTitle, CardContent, EmptyState, InlineAlert, Spinner, Button } from '../common';
import { AntragStatusBadge } from './AntragStatusBadge';
import { AntragCounterProposalBox } from './AntragCounterProposalBox';
import { useAntrag, useAuth } from '../../hooks';
import { useI18n } from '../../i18n';
import { formatDate } from '../../utils';
import { differenceInCalendarDays, parseISO } from 'date-fns';
import toast from 'react-hot-toast';
import type { AntragResponse, ApplicationStatus, ApplicationType } from '../../types';

const TYP_LABELS: Record<string, string> = {
  urlaub: 'Urlaub (U)',
  krank: 'Krank mit LFZ ≤ 6 W. (K)',
  krank_ohne_lfz: 'Krank ohne LFZ > 6 W. (K0)',
  fza: 'Überstundenabbau (ÜA)',
  gleitzeit: 'Überstundenabbau / Gleitzeit (ÜA)',
  sonderurlaub: 'Sonderurlaub (SF)',
  unbezahlt: 'Unbezahlte Freistellung (SF)',
  kind_krank: 'Kind-Krank (SF)',
  berufsschule: 'Berufsschule (SF)',
  fortbildung: 'Fortbildung (SF)',
  mutterschutz: 'Mutterschutz (SF)',
  elternzeit: 'Elternzeit (SF)',
  kurzarbeit: 'Kurzarbeit (SF)',
  saison_kug: 'Saison-KUG (SF)',
};

const STATUS_OPTIONS: Array<{ value: '' | ApplicationStatus; label: string }> = [
  { value: '', label: 'Alle Status' },
  { value: 'offen', label: 'Offen' },
  { value: 'gegenvorschlag', label: 'Gegenvorschlag' },
  { value: 'genehmigt', label: 'Genehmigt' },
  { value: 'abgelehnt', label: 'Abgelehnt' },
  { value: 'zurückgezogen', label: 'Zurückgezogen' },
  { value: 'angezeigt', label: 'Angezeigt (Krankmeldung)' },
];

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

  const handleApprove = async (antrag: AntragResponse) => {
    try {
      await approve(antrag.id);
      toast.success(`Antrag vom ${formatDate(antrag.von_datum)} genehmigt`);
    } catch {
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
              const isCounter = antrag.status === 'gegenvorschlag';
              const canWithdraw = isOpen && !isKrankmeldung;
              const canProcess = canApprove && isOpen && !isKrankmeldung;
              const hasCounterDetails =
                isCounter && antrag.gegenvorschlag_von_datum && antrag.gegenvorschlag_bis_datum;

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
                  </div>

                  {antrag.ablehnungsgrund && (
                    <InlineAlert variant="danger" className="mt-2">
                      Ablehnungsgrund: {antrag.ablehnungsgrund}
                    </InlineAlert>
                  )}

                  {/* Arbeitgeber-Gegenvorschlag: Gegenüberstellung + Mitarbeiter-Aktionen */}
                  {isCounter && (
                    <div
                      data-testid={`antrag-counter-box-${antrag.id}`}
                      className="mt-3 space-y-3 rounded-lg border border-primary-600/30 bg-primary-50/60 p-3 text-sm"
                    >
                      <p className="flex items-center gap-1.5 font-semibold text-primary-700">
                        <MessageSquare className="h-4 w-4 shrink-0" aria-hidden="true" />
                        <span>{t('antraege.counter.employerProposalTitle')}</span>
                      </p>

                      <div className="grid grid-cols-1 gap-2 text-xs sm:grid-cols-2">
                        <div className="rounded border border-ink-border bg-surface p-2.5">
                          <p className="font-semibold text-ink-muted">
                            {t('antraege.counter.originalRequest')}
                          </p>
                          <p className="mt-1 font-medium text-ink">
                            {TYP_LABELS[antrag.typ] ?? antrag.typ}
                          </p>
                          <p className="tabular-nums text-ink-muted">
                            {formatDate(antrag.von_datum)} – {formatDate(antrag.bis_datum)}
                          </p>
                        </div>

                        <div className="rounded border border-primary-600/40 bg-surface p-2.5">
                          <p className="font-semibold text-primary-700">
                            {t('antraege.counter.proposedRequest')}
                          </p>
                          <p className="mt-1 font-semibold text-ink">
                            {TYP_LABELS[antrag.gegenvorschlag_typ ?? antrag.typ] ??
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

                      {rejectCounterId === antrag.id ? (
                        <div className="space-y-2 rounded border border-ink-border bg-surface p-2.5">
                          <label
                            htmlFor={`reject-counter-${antrag.id}`}
                            className="block text-xs font-medium text-ink"
                          >
                            {t('antraege.counter.rejectReasonLabel')}
                          </label>
                          <textarea
                            id={`reject-counter-${antrag.id}`}
                            value={rejectCounterGrund}
                            onChange={(e) => setRejectCounterGrund(e.target.value)}
                            rows={2}
                            minLength={5}
                            className="w-full rounded-md border border-ink-strong bg-surface px-3 py-2 text-sm text-ink"
                          />
                          <div className="flex flex-wrap gap-2">
                            <Button
                              variant="danger"
                              size="sm"
                              isLoading={isProcessing}
                              disabled={rejectCounterGrund.trim().length < 5}
                              onClick={() => void handleRejectCounter(antrag.id)}
                            >
                              {t('antraege.counter.confirmReject')}
                            </Button>
                            <Button
                              variant="ghost"
                              size="sm"
                              onClick={() => setRejectCounterId(null)}
                            >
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
                            onClick={() => void handleAcceptCounter(antrag.id)}
                          >
                            <Check className="me-1 h-4 w-4" aria-hidden="true" />
                            {t('antraege.counter.acceptBtn')}
                          </Button>
                          <Button
                            variant="danger"
                            size="sm"
                            data-testid={`antrag-reject-counter-${antrag.id}`}
                            onClick={() => {
                              setRejectCounterId(antrag.id);
                              setRejectCounterGrund('');
                            }}
                          >
                            <X className="me-1 h-4 w-4" aria-hidden="true" />
                            {t('antraege.counter.rejectBtn')}
                          </Button>
                        </div>
                      )}
                    </div>
                  )}

                  {(canWithdraw || canProcess) && (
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

                      {canProcess && rejectId !== antrag.id && counterId !== antrag.id && (
                        <>
                          <Button
                            variant="success"
                            size="sm"
                            isLoading={isProcessing}
                            onClick={() => handleApprove(antrag)}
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
    </Card>
  );
};
