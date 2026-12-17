/**
 * TeamsPage
 * Kolonnen-Verwaltung: Anlegen, Bearbeiten, Deaktivieren (Soft-Delete),
 * Mitglieder zuweisen/entfernen. Kolonnenführer sehen ihre eigene
 * Kolonne markiert (Anzeige-Hinweis über user_metadata, display-only).
 */

import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { Info } from 'lucide-react';
import { MainLayout } from '../layouts';
import { BereichsHistorieButton } from '../components/audit';
import { BereichsLeitfaden } from '../components/common';
import { KolonnenStempelPanel } from '../components/team/KolonnenStempelPanel';
import { TeamList, TeamForm } from '../components/team';
import { useAuth } from '../hooks';
import { cn } from '../utils';

export const TeamsPage: React.FC = () => {
  const { user, isAdmin, isKolonnenführer } = useAuth();
  const [showInactive, setShowInactive] = useState(false);
  const [showCreate, setShowCreate] = useState(false);

  const canCreateOrEdit = isAdmin;
  const canStampTeam = isAdmin || isKolonnenführer;
  const ownKolonneId = user?.kolonne_id;

  return (
    <MainLayout>
      <div className="space-y-8">
        <div>
          <h1 className="text-3xl font-bold text-ink">Kolonnen</h1>
          <p className="mt-1 text-ink-muted">
            Verwalten Sie Kolonnen, Mitglieder und gemeinsame Stempelzeiten
            {ownKolonneId ? ' — Ihre zugewiesene Kolonne ist markiert' : ''}
          </p>
        </div>

        <div className="flex items-start gap-2 rounded-lg border border-primary-600/25 bg-primary-50/50 p-3 text-sm text-ink">
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-primary-ink" />
          <div className="space-y-1 text-xs text-ink-muted">
            <p className="font-semibold text-ink">
              Wer führt die Kolonne und wie werden Mitarbeiter Mitglied?
            </p>
            <p>
              Der verantwortliche Kolonnenführer wird direkt in der Kolonne bestimmt; weitere
              Kolonnen-Mitglieder wählen Admins hier direkt per Namensliste aus (oder in{' '}
              {isAdmin ? (
                <Link to="/mitarbeiter" className="font-medium text-primary-ink underline">
                  Mitarbeiter &amp; Rollen
                </Link>
              ) : (
                'Mitarbeiter & Rollen'
              )}
              ). Kolonnenführer können ihre gesamte Mannschaft hier gemeinsam ein- oder ausstempeln.
            </p>
          </div>
        </div>

        {canStampTeam && !showInactive && <KolonnenStempelPanel />}

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setShowInactive(false)}
            className={cn(
              'min-h-[44px] rounded-lg px-3 py-1.5 text-sm font-medium transition-colors',
              !showInactive
                ? 'bg-primary-600 text-primary-contrast'
                : 'bg-surface text-ink-muted hover:bg-surface-sunken border border-ink-border'
            )}
          >
            Aktiv
          </button>
          <button
            type="button"
            onClick={() => setShowInactive(true)}
            className={cn(
              'min-h-[44px] rounded-lg px-3 py-1.5 text-sm font-medium transition-colors',
              showInactive
                ? 'bg-primary-600 text-primary-contrast'
                : 'bg-surface text-ink-muted hover:bg-surface-sunken border border-ink-border'
            )}
          >
            Inaktiv
          </button>
        </div>

        {canCreateOrEdit && !showInactive && (
          <div>
            {showCreate ? (
              <TeamForm onDone={() => setShowCreate(false)} onCancel={() => setShowCreate(false)} />
            ) : (
              <button
                type="button"
                onClick={() => setShowCreate(true)}
                className="min-h-[44px] rounded-lg bg-primary-600 px-4 py-2 text-sm font-medium text-primary-contrast transition-colors hover:bg-primary-700"
              >
                + Neue Kolonne
              </button>
            )}
          </div>
        )}

        <TeamList isActive={!showInactive} />

        <BereichsLeitfaden
          kurzbeschreibung="Kolonnen bündeln Mitarbeiter für Baustellen- und Team-Einsätze. Inaktive Kolonnen bleiben für historische Auswertungen erhalten."
          schritte={[
            'Über „+ Neue Kolonne“ Team anlegen und einen Kolonnenführer benennen.',
            'Mitglieder lassen sich direkt in der Kolonnenkarte zuweisen oder entfernen.',
            'Statt endgültigem Löschen werden Kolonnen deaktiviert, damit alte Zeitbuchungen sauber auswertbar bleiben.',
          ]}
        />

        <BereichsHistorieButton bereich="kolonnen" label="Änderungshistorie Kolonnen" />
      </div>
    </MainLayout>
  );
};
