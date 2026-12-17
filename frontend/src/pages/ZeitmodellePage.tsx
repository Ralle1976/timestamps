/**
 * ZeitmodellePage (MS 7, Admin): Verwaltung der Zeitmodelle (Woche/Monat/
 * Jahr/Saison/Gleitzeit) mit Zuweisungen und Soll-Stunden-Prognose.
 */

import React, { useCallback, useEffect, useState } from 'react';
import toast from 'react-hot-toast';
import { MainLayout } from '../layouts';
import { AuditChangeHistoryPanel } from '../components/audit';
import { Button, Spinner } from '../components/common';
import { RegelSimulatorD2Panel, ZeitmodellForm, ZuweisungenCard } from '../components/zeitmodelle';
import { useAuth } from '../hooks';
import { useI18n } from '../i18n';
import { deleteZeitmodell, fetchPrognose, fetchZeitmodelle, getErrorMessage, getMitarbeiterOptionen, type MitarbeiterOption } from '../services';
import type { Zeitmodell } from '../types';

export const ZeitmodellePage: React.FC = () => {
  const { isAdmin } = useAuth();
  const { t } = useI18n();
  const [activeTab, setActiveTab] = useState<'simulator' | 'modelle' | 'historie'>('simulator');
  const [modelle, setModelle] = useState<Zeitmodell[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [formOffen, setFormOffen] = useState(false);
  const [editModell, setEditModell] = useState<Zeitmodell | null>(null);
  const [zuweisungenId, setZuweisungenId] = useState<string | null>(null);

  // Prognose-Box
  const [mitarbeiterOptionen, setMitarbeiterOptionen] = useState<MitarbeiterOption[]>([]);
  const [prognoseId, setPrognoseId] = useState('');
  const [prognoseVon, setPrognoseVon] = useState('');
  const [prognoseBis, setPrognoseBis] = useState('');
  const [prognose, setPrognose] = useState<string | null>(null);

  const laden = useCallback(async () => {
    setIsLoading(true);
    setLoadError(null);
    try {
      setModelle(await fetchZeitmodelle());
    } catch (err) {
      setLoadError(getErrorMessage(err));
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void laden();
    void getMitarbeiterOptionen()
      .then((list) => setMitarbeiterOptionen(list))
      .catch(() => {});
  }, [laden]);

  const loeschen = async (modell: Zeitmodell) => {
    try {
      await deleteZeitmodell(modell.id);
      toast.success('Zeitmodell gelöscht');
      await laden();
    } catch (err) {
      toast.error(getErrorMessage(err));
    }
  };

  const prognoseBerechnen = async () => {
    if (!prognoseId.trim() || !prognoseVon || !prognoseBis) return;
    try {
      const res = await fetchPrognose(prognoseId.trim(), prognoseVon, prognoseBis);
      setPrognose(`${res.soll_stunden} Stunden`);
    } catch (err) {
      setPrognose(null);
      toast.error(getErrorMessage(err));
    }
  };

  const inputCls = 'w-full rounded border border-ink-border px-2 py-1 text-sm';

  return (
    <MainLayout>
      <div className="mx-auto max-w-6xl space-y-6" data-testid="zeitmodelle-d2-page">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-3xl font-bold text-ink">{t('d2.title')}</h1>
            <p className="mt-1 text-sm text-ink-muted">{t('d2.subtitle')}</p>
          </div>
          {activeTab === 'modelle' && isAdmin && (
            <Button onClick={() => { setEditModell(null); setFormOffen(true); }}>
              Neues Zeitmodell
            </Button>
          )}
        </div>

        <div className="flex flex-wrap gap-2 border-b border-ink-border pb-2" role="tablist">
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === 'simulator'}
            onClick={() => setActiveTab('simulator')}
            className={`min-h-[44px] rounded-md px-4 py-2 text-sm font-medium transition-colors ${
              activeTab === 'simulator'
                ? 'bg-primary-600 text-primary-contrast'
                : 'bg-surface text-ink hover:bg-surface-sunken'
            }`}
          >
            {t('d2.simulator')}
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === 'modelle'}
            onClick={() => setActiveTab('modelle')}
            className={`min-h-[44px] rounded-md px-4 py-2 text-sm font-medium transition-colors ${
              activeTab === 'modelle'
                ? 'bg-primary-600 text-primary-contrast'
                : 'bg-surface text-ink hover:bg-surface-sunken'
            }`}
          >
            {t('nav.items.zeitmodelle')} ({modelle.length})
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === 'historie'}
            onClick={() => setActiveTab('historie')}
            className={`min-h-[44px] rounded-md px-4 py-2 text-sm font-medium transition-colors ${
              activeTab === 'historie'
                ? 'bg-primary-600 text-primary-contrast'
                : 'bg-surface text-ink hover:bg-surface-sunken'
            }`}
          >
            {t('audit.title')}
          </button>
        </div>

        {activeTab === 'simulator' && (
          <RegelSimulatorD2Panel modelle={modelle} onVersionSaved={() => void laden()} />
        )}

        {activeTab === 'historie' && (
          <AuditChangeHistoryPanel entityType="time_model" title="Zeitmodell- & Regel-Historie" />
        )}

        {activeTab === 'modelle' && (
          <div className="space-y-6">

        {formOffen && (
          <ZeitmodellForm
            modell={editModell}
            onGespeichert={() => { setFormOffen(false); void laden(); }}
            onAbbrechen={() => setFormOffen(false)}
          />
        )}

        {isLoading && <Spinner size="lg" className="py-12" />}

        {loadError && (
          <div role="alert" className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
            {loadError}
          </div>
        )}

        {!isLoading && !loadError && modelle.length === 0 && (
          <p className="text-sm text-ink-muted">Noch keine Zeitmodelle angelegt.</p>
        )}

        <div className="space-y-3">
          {modelle.map((m) => (
            <div key={m.id} className="rounded-lg border border-ink-border bg-surface p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <p className="font-medium text-ink">
                    {m.name}
                    {!m.is_active && (
                      <span className="ml-2 rounded-full bg-surface-sunken px-2 py-0.5 text-xs text-ink-muted">inaktiv</span>
                    )}
                  </p>
                  <p className="text-xs text-ink-muted">Typ: {m.typ}</p>
                </div>
                <div className="flex gap-2">
                  <Button size="sm" variant="secondary" onClick={() => setZuweisungenId(zuweisungenId === m.id ? null : m.id)}>
                    Zuweisungen
                  </Button>
                  {isAdmin && (
                    <>
                      <Button size="sm" variant="secondary" onClick={() => { setEditModell(m); setFormOffen(true); }}>
                        Bearbeiten
                      </Button>
                      <Button size="sm" variant="danger" onClick={() => void loeschen(m)}>
                        Löschen
                      </Button>
                    </>
                  )}
                </div>
              </div>
              {zuweisungenId === m.id && <div className="mt-4"><ZuweisungenCard modellId={m.id} /></div>}
            </div>
          ))}
        </div>

        <div className="rounded-lg border border-ink-border bg-surface p-4">
          <p className="font-medium text-ink">Soll-Stunden-Prognose</p>
          <p className="mb-3 text-xs text-ink-muted">Berechnet die Sollstunden eines Mitarbeiters für einen Zeitraum aus seinen zugewiesenen Modellen.</p>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div>
              <label className="text-xs font-medium text-ink" htmlFor="pg-id">Mitarbeiter wählen</label>
              <select
                id="pg-id"
                className={inputCls}
                value={prognoseId}
                onChange={(e) => setPrognoseId(e.target.value)}
              >
                <option value="">-- Mitarbeiter wählen --</option>
                {mitarbeiterOptionen.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="text-xs font-medium text-ink" htmlFor="pg-von">Von</label>
              <input id="pg-von" type="date" className={inputCls} value={prognoseVon} onChange={(e) => setPrognoseVon(e.target.value)} />
            </div>
            <div>
              <label className="text-xs font-medium text-ink" htmlFor="pg-bis">Bis</label>
              <input id="pg-bis" type="date" className={inputCls} value={prognoseBis} onChange={(e) => setPrognoseBis(e.target.value)} />
            </div>
          </div>
          <div className="mt-3 flex items-center gap-3">
            <Button size="sm" disabled={!prognoseId.trim() || !prognoseVon || !prognoseBis} onClick={() => void prognoseBerechnen()}>
              Berechnen
            </Button>
            {prognose && <p className="text-sm text-ink">Ergebnis: <strong>{prognose}</strong></p>}
          </div>
        </div>
          </div>
        )}
      </div>
    </MainLayout>
  );
};
