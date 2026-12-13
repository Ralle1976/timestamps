/**
 * TeamsPage
 * Kolonnen-Verwaltung: Anlegen, Bearbeiten, Deaktivieren (Soft-Delete),
 * Mitglieder zuweisen/entfernen. Kolonnenführer sehen ihre eigene
 * Kolonne markiert (Anzeige-Hinweis über user_metadata, display-only).
 */

import React, { useState } from 'react';
import { Info } from 'lucide-react';
import { MainLayout } from '../layouts';
import { BereichsHistorieButton } from '../components/audit';
import { BereichsLeitfaden } from '../components/common';
import { TeamList, TeamForm } from '../components/team';
import { useAuth } from '../hooks';
import { cn } from '../utils';

export const TeamsPage: React.FC = () => {
  const { user, isAdmin, isKolonnenführer } = useAuth();
  const [showInactive, setShowInactive] = useState(false);
  const [showCreate, setShowCreate] = useState(false);

  const canManage = isAdmin || isKolonnenführer;
  const ownKolonneId = user?.kolonne_id;

  return (
    <MainLayout>
      <div className="space-y-8">
        <div>
          <h1 className="text-3xl font-bold text-ink">Kolonnen</h1>
          <p className="mt-1 text-ink-muted">
            Verwalten Sie Kolonnen und Mitglieder
            {ownKolonneId ? ' — Ihre Kolonne ist markiert' : ''}
          </p>
        </div>

        {ownKolonneId && (
          <div className="flex items-start gap-2 rounded-lg bg-primary-50 p-3 text-sm text-primary-700">
            <Info className="mt-0.5 h-4 w-4 shrink-0" />
            <p>
              Die Markierung „Eigene Kolonne" basiert auf Ihren Profil-Metadaten
              (display-only). Welche Kolonne Sie führen, autorisiert der Server allein
              über die Datenbank.
            </p>
          </div>
        )}

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setShowInactive(false)}
            className={cn(
              'rounded-lg px-3 py-1.5 text-sm font-medium transition-colors',
              !showInactive
                ? 'bg-primary-600 text-white'
                : 'bg-surface text-ink-muted hover:bg-surface-sunken border border-ink-border'
            )}
          >
            Aktiv
          </button>
          <button
            type="button"
            onClick={() => setShowInactive(true)}
            className={cn(
              'rounded-lg px-3 py-1.5 text-sm font-medium transition-colors',
              showInactive
                ? 'bg-primary-600 text-white'
                : 'bg-surface text-ink-muted hover:bg-surface-sunken border border-ink-border'
            )}
          >
            Inaktiv
          </button>
        </div>

        {canManage && !showInactive && (
          <div>
            {showCreate ? (
              <TeamForm onDone={() => setShowCreate(false)} onCancel={() => setShowCreate(false)} />
            ) : (
              <button
                type="button"
                onClick={() => setShowCreate(true)}
                className="rounded-lg bg-primary-600 px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-primary-700"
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
