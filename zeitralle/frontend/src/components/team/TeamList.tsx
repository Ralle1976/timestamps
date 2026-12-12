/**
 * TeamList Component
 * Kolonnen-Liste mit CRUD: Bearbeiten, Deaktivieren (Soft-Delete),
 * Mitglieder-Verwaltung. 501-Zustände des Backends werden ehrlich
 * als Info angezeigt.
 */

import React, { useEffect, useState } from 'react';
import { Users, Pencil, Trash2, ChevronDown, ChevronUp, BadgeCheck } from 'lucide-react';
import { Card, CardHeader, CardTitle, CardContent, Spinner, ConfirmDialog } from '../common';
import { TeamForm } from './TeamForm';
import { TeamMembersPanel } from './TeamMembersPanel';
import { useTeam, useAuth } from '../../hooks';
import { getErrorMessage } from '../../services';
import toast from 'react-hot-toast';
import type { KolonneResponse } from '../../types';

interface TeamListProps {
  /** false = deaktivierte Kolonnen anzeigen (Backend-Filter is_active=false) */
  isActive?: boolean;
}

export const TeamList: React.FC<TeamListProps> = ({ isActive = true }) => {
  const { teams, isLoading, isMutating, error, isNotImplemented, fetchTeams, deactivate } = useTeam();
  const { user } = useAuth();
  const [editTeamId, setEditTeamId] = useState<string | null>(null);
  const [membersTeamId, setMembersTeamId] = useState<string | null>(null);
  const [confirmDeactivate, setConfirmDeactivate] = useState<KolonneResponse | null>(null);

  const handleDeactivate = async () => {
    if (!confirmDeactivate) return;
    try {
      await deactivate(confirmDeactivate.id);
      toast.success(`Kolonne "${confirmDeactivate.name}" deaktiviert`);
      setConfirmDeactivate(null);
    } catch (error) {
      toast.error(getErrorMessage(error));
      setConfirmDeactivate(null);
    }
  };

  useEffect(() => {
    fetchTeams(isActive);
  }, [fetchTeams, isActive]);

  if (isLoading && teams.length === 0) {
    return (
      <Card variant="elevated">
        <CardContent>
          <Spinner size="md" />
        </CardContent>
      </Card>
    );
  }

  if (isNotImplemented) {
    return (
      <Card variant="elevated">
        <CardHeader>
          <CardTitle>Kolonnen</CardTitle>
        </CardHeader>
        <CardContent>
          <p className="rounded-lg bg-yellow-50 p-4 text-sm text-yellow-800" role="status">
            Noch nicht verfügbar: {error} — das Kolonnen-CRUD wird serverseitig gerade
            an die Datenbank angebunden. Diese Seite wird automatisch nutzbar, sobald
            die Endpunkte liefern.
          </p>
        </CardContent>
      </Card>
    );
  }

  if (error) {
    return (
      <Card variant="elevated">
        <CardHeader>
          <CardTitle>Kolonnen</CardTitle>
        </CardHeader>
        <CardContent>
          <p className="rounded-lg bg-red-50 p-4 text-sm text-red-700" role="alert">
            {error}
          </p>
        </CardContent>
      </Card>
    );
  }

  if (teams.length === 0) {
    return (
      <Card variant="elevated">
        <CardHeader>
          <CardTitle>Kolonnen</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="py-8 text-center text-gray-500">
            {isActive ? 'Keine aktiven Kolonnen vorhanden' : 'Keine deaktivierten Kolonnen'}
          </div>
        </CardContent>
      </Card>
    );
  }

  return (
    <Card variant="elevated">
      <CardHeader>
        <CardTitle>Kolonnen ({teams.length})</CardTitle>
      </CardHeader>
      <CardContent>
        <div className="space-y-3">
          {teams.map((team) => (
            <div key={team.id} className="rounded-lg border border-gray-200 p-4 hover:bg-gray-50">
              <div className="flex items-start gap-3">
                <Users className="mt-1 h-6 w-6 text-blue-600" />

                <div className="flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <h4 className="font-semibold text-gray-900">{team.name}</h4>
                    <span
                      className={
                        team.is_active
                          ? 'rounded-full bg-green-50 px-2 py-0.5 text-xs text-green-700'
                          : 'rounded-full bg-gray-100 px-2 py-0.5 text-xs text-gray-500'
                      }
                    >
                      {team.is_active ? 'Aktiv' : 'Inaktiv'}
                    </span>
                    {team.id === user?.kolonne_id && (
                      <span className="rounded-full bg-purple-50 px-2 py-0.5 text-xs text-purple-700">
                        Eigene Kolonne
                      </span>
                    )}
                  </div>

                  {team.beschreibung && (
                    <p className="mt-1 text-sm text-gray-600">{team.beschreibung}</p>
                  )}

                  {team.kolonnenführer_id && (
                    <div className="mt-1 flex items-center gap-1 text-xs text-gray-500">
                      <BadgeCheck className="h-3.5 w-3.5" />
                      <span className="font-mono">Führer: {team.kolonnenführer_id}</span>
                    </div>
                  )}
                </div>

                <div className="flex shrink-0 gap-1">
                  <button
                    type="button"
                    onClick={() =>
                      setEditTeamId(editTeamId === team.id ? null : team.id)
                    }
                    aria-label={`Kolonne ${team.name} bearbeiten`}
                    className="inline-flex min-h-[44px] min-w-[44px] items-center justify-center rounded p-2 text-gray-400 transition-colors hover:bg-gray-100 hover:text-blue-600"
                  >
                    <Pencil className="h-4 w-4" />
                  </button>
                  {team.is_active && (
                    <button
                      type="button"
                      onClick={() => setConfirmDeactivate(team)}
                      aria-label={`Kolonne ${team.name} deaktivieren`}
                      className="inline-flex min-h-[44px] min-w-[44px] items-center justify-center rounded p-2 text-gray-400 transition-colors hover:bg-gray-100 hover:text-red-600"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() =>
                      setMembersTeamId(membersTeamId === team.id ? null : team.id)
                    }
                    aria-label={`Mitglieder von ${team.name} anzeigen`}
                    aria-expanded={membersTeamId === team.id}
                    className="inline-flex min-h-[44px] min-w-[44px] items-center justify-center rounded p-2 text-gray-400 transition-colors hover:bg-gray-100 hover:text-blue-600"
                  >
                    {membersTeamId === team.id ? (
                      <ChevronUp className="h-4 w-4" />
                    ) : (
                      <ChevronDown className="h-4 w-4" />
                    )}
                  </button>
                </div>
              </div>

              {editTeamId === team.id && (
                <div className="mt-3">
                  <TeamForm
                    team={team}
                    onDone={() => setEditTeamId(null)}
                    onCancel={() => setEditTeamId(null)}
                  />
                </div>
              )}

              {membersTeamId === team.id && <TeamMembersPanel team={team} />}
            </div>
          ))}
        </div>
      </CardContent>

      <ConfirmDialog
        isOpen={confirmDeactivate !== null}
        title="Kolonne deaktivieren?"
        message={`Die Kolonne "${confirmDeactivate?.name}" wird deaktiviert (Soft-Delete — historische Daten bleiben erhalten).`}
        confirmLabel="Deaktivieren"
        isLoading={isMutating}
        onConfirm={handleDeactivate}
        onCancel={() => setConfirmDeactivate(null)}
      />
    </Card>
  );
};
