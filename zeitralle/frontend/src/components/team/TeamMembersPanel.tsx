/**
 * TeamMembersPanel Component
 * Mitglieder einer Kolonne: anzeigen, per Mitarbeiter-ID zuweisen, entfernen.
 * GET /kolonnen/{id}/members ist serverseitig noch 501 — wird ehrlich als
 * Info-State angezeigt, keine Fake-Daten.
 */

import React, { useCallback, useEffect, useState } from 'react';
import { UserMinus, UserPlus } from 'lucide-react';
import { Button, Spinner } from '../common';
import { getTeamMembers, assignUserToTeam, removeUserFromTeam, getErrorMessage, getErrorStatus } from '../../services';
import toast from 'react-hot-toast';
import type { KolonneResponse, KolonneMember } from '../../types';

interface TeamMembersPanelProps {
  team: KolonneResponse;
}

export const TeamMembersPanel: React.FC<TeamMembersPanelProps> = ({ team }) => {
  const [members, setMembers] = useState<KolonneMember[] | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [isMutating, setIsMutating] = useState(false);
  const [panelError, setPanelError] = useState<string | null>(null);
  const [notImplemented, setNotImplemented] = useState(false);
  const [newMemberId, setNewMemberId] = useState('');

  const loadMembers = useCallback(async () => {
    setIsLoading(true);
    setPanelError(null);
    setNotImplemented(false);
    try {
      const list = await getTeamMembers(team.id);
      setMembers(list);
    } catch (error) {
      setPanelError(getErrorMessage(error));
      setNotImplemented(getErrorStatus(error) === 501);
      setMembers(null);
    } finally {
      setIsLoading(false);
    }
  }, [team.id]);

  useEffect(() => {
    loadMembers();
  }, [loadMembers]);

  const handleAssign = async () => {
    const userId = newMemberId.trim();
    if (!userId) return;
    setIsMutating(true);
    setPanelError(null);
    try {
      await assignUserToTeam(userId, team.id);
      toast.success('Mitglied zugewiesen');
      setNewMemberId('');
      await loadMembers();
    } catch (error) {
      setPanelError(getErrorMessage(error));
      setNotImplemented(getErrorStatus(error) === 501);
      toast.error(getErrorMessage(error));
    } finally {
      setIsMutating(false);
    }
  };

  const handleRemove = async (userId: string) => {
    setIsMutating(true);
    setPanelError(null);
    try {
      await removeUserFromTeam(userId, team.id);
      toast.success('Mitglied entfernt');
      await loadMembers();
    } catch (error) {
      setPanelError(getErrorMessage(error));
      setNotImplemented(getErrorStatus(error) === 501);
      toast.error(getErrorMessage(error));
    } finally {
      setIsMutating(false);
    }
  };

  return (
    <div className="mt-3 space-y-3 rounded-lg bg-surface-sunken p-3">
      <div className="flex items-center justify-between">
        <h5 className="text-sm font-semibold text-ink">Mitglieder</h5>
        <button
          type="button"
          onClick={loadMembers}
          className="text-xs text-primary-600 hover:underline"
        >
          Neu laden
        </button>
      </div>

      {isLoading ? (
        <Spinner size="sm" />
      ) : notImplemented ? (
        <p className="rounded-lg bg-yellow-50 p-2 text-xs text-yellow-800">
          Noch nicht verfügbar: {panelError} — die Mitglieder-Verwaltung ist serverseitig
          noch nicht an die Datenbank angebunden.
        </p>
      ) : (
        <>
          {panelError && (
            <p className="rounded-lg bg-red-50 p-2 text-xs text-red-700" role="alert">
              {panelError}
            </p>
          )}

          {members && members.length > 0 ? (
            <ul className="space-y-1">
              {members.map((member, index) => {
                const memberId = member.id ?? member.mitarbeiter_id;
                return (
                  <li
                    key={memberId ?? index}
                    className="flex items-center justify-between rounded border border-ink-border bg-surface px-2 py-1.5 text-sm"
                  >
                    <span>
                      {member.name ?? member.email ?? (
                        <span className="font-mono text-xs text-ink-muted">{memberId}</span>
                      )}
                    </span>
                    {memberId && (
                      <button
                        type="button"
                        onClick={() => handleRemove(memberId)}
                        disabled={isMutating}
                        aria-label="Mitglied entfernen"
                        className="rounded p-1 text-ink-muted transition-colors hover:bg-surface-sunken hover:text-red-600 disabled:opacity-50"
                      >
                        <UserMinus className="h-4 w-4" />
                      </button>
                    )}
                  </li>
                );
              })}
            </ul>
          ) : (
            <p className="text-xs text-ink-muted">Keine Mitglieder vorhanden.</p>
          )}

          <div className="flex gap-2">
            <input
              type="text"
              value={newMemberId}
              onChange={(e) => setNewMemberId(e.target.value)}
              placeholder="Mitarbeiter-ID (UUID) zuweisen"
              aria-label="Mitarbeiter-ID zuweisen"
              className="flex-1 rounded-lg border border-ink-border px-3 py-1.5 font-mono text-xs focus:border-primary-600 focus:outline-none focus:ring-2 focus:ring-primary-200"
            />
            <Button size="sm" onClick={handleAssign} disabled={!newMemberId.trim() || isMutating} isLoading={isMutating}>
              <UserPlus className="mr-1 h-4 w-4" />
              Zuweisen
            </Button>
          </div>
        </>
      )}
    </div>
  );
};
