/**
 * KorrekturenPage — Nachkorrektur-Workflow (MS3).
 *
 * Mitarbeiter sehen ihre eigenen Anträge (Status, Diff, Rückfragen).
 * Sachbearbeiter haben zusaetzlich die Inbox mit Diff „Alt vs. Neu",
 * ArbZG-Auswirkung und den Entscheidungen Freigeben/Rückfrage/Ablehnen.
 */

import React, { useState } from 'react';
import { ClipboardCheck, Inbox, ShieldCheck } from 'lucide-react';
import { MainLayout } from '../layouts';
import { InfoTooltip } from '../components/common';
import { KorrekturInbox, MeineKorrekturen } from '../components/korrektur';
import { NachbearbeitungCard } from '../components/antraege/NachbearbeitungCard';
import { useAuth } from '../hooks';
import { cn } from '../utils';

type Tab = 'meine' | 'inbox';

export const KorrekturenPage: React.FC = () => {
  const { isAdmin, isKolonnenführer } = useAuth();
  const sachbearbeiter = isAdmin || isKolonnenführer;
  const [tab, setTab] = useState<Tab>('meine');

  return (
    <MainLayout>
      <div className="space-y-6">
        <div className="zr-schichtkante-akzent flex flex-wrap items-start justify-between gap-3 rounded-lg border border-ink-border bg-surface px-4 py-4 shadow-sm sm:px-5">
          <div>
            <h1 className="flex items-center gap-2 text-2xl font-semibold tracking-tight text-ink sm:text-3xl">
              <ClipboardCheck className="h-6 w-6 text-primary-ink" aria-hidden />
              Nachkorrekturen
            </h1>
            <p className="mt-1 max-w-2xl text-sm text-ink-muted">
              Der Original-Stempel bleibt unveränderlich. Ein Antrag durchläuft die Prüfung durch
              die Sachbearbeitung; erst die Freigabe erzeugt einen korrigierten Eintrag und
              storniert das Original — beides atomar und im Audit-Log nachweisbar.
            </p>
          </div>
          <InfoTooltip
            title="GoBD-Nachkorrektur"
            text="Korrekturen überschreiben keine Buchung: Der alte Eintrag wird mit Begründung storniert, der neue Eintrag verweist über korrektur_von_id auf das Original. Sachbearbeiter sehen vor der Entscheidung die ArbZG-Auswirkung (§3/§4/§5) der Änderung."
            align="right"
          />
        </div>

        <div
          role="tablist"
          aria-label="Korrektur-Ansichten"
          className="flex flex-wrap gap-1 rounded-lg border border-ink-border bg-surface-sunken p-1"
        >
          <button
            type="button"
            role="tab"
            aria-selected={tab === 'meine'}
            onClick={() => setTab('meine')}
            className={cn(
              'inline-flex min-h-[44px] items-center gap-2 rounded-md px-3.5 py-2 text-sm font-medium transition-colors',
              tab === 'meine'
                ? 'bg-primary-600 text-primary-contrast'
                : 'text-ink hover:bg-surface'
            )}
          >
            <ShieldCheck className="h-4 w-4" aria-hidden />
            Meine Anträge
          </button>
          {sachbearbeiter && (
            <button
              type="button"
              role="tab"
              aria-selected={tab === 'inbox'}
              onClick={() => setTab('inbox')}
              className={cn(
                'inline-flex min-h-[44px] items-center gap-2 rounded-md px-3.5 py-2 text-sm font-medium transition-colors',
                tab === 'inbox'
                  ? 'bg-primary-600 text-primary-contrast'
                  : 'text-ink hover:bg-surface'
              )}
            >
              <Inbox className="h-4 w-4" aria-hidden />
              Sachbearbeiter-Inbox
            </button>
          )}
        </div>

        {tab === 'meine' ? (
          <div className="space-y-6">
            <MeineKorrekturen />
            <NachbearbeitungCard />
          </div>
        ) : (
          <KorrekturInbox />
        )}
      </div>
    </MainLayout>
  );
};
