/**
 * TeamMembersPanel Component
 * Mitglieder einer Kolonne: anzeigen, per Mitarbeiter-Auswahl zuweisen, entfernen.
 */

import React, { useCallback, useEffect, useState } from 'react';
import { UserMinus, UserPlus } from 'lucide-react';
import { Button, Spinner } from '../common';
import { useAuth } from '../../hooks';
import {
  assignUserToTeam,
  getErrorMessage,
  getMitarbeiterListe,
  getTeamMembers,
  removeUserFromTeam,
  type MitarbeiterSummary,
} from '../../services';
import toast from 'react-hot-toast';
import { ROLE_LABELS, type KolonneResponse, type KolonneMember } from '../../types';

interface TeamMembersPanelProps {
  team: KolonneResponse;
}

export const TeamMembersPanel: React.FC<TeamMembersPanelProps> = ({ team }) => {
  const { isAdmin } = useAuth();
  const [members, setMembers] = useState<KolonneMember[] | null>(null);
  const [staff, setStaff] = useState<MitarbeiterSummary[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [isMutating, setIsMutating] = useState(false);
  const [panelError, setPanelError] = useState<string | null>(null);
  const [newMemberId, setNewMemberId] = useState('');
  const [memberRole, setMemberRole] = useState<'mitglied' | 'fuehrer'>('mitglied');

  const loadMembers = useCallback(async () => {
    setIsLoading(true);
    setPanelError(null);
    try {
      const [list, staffList] = await Promise.all([
        getTeamMembers(team.id),
        isAdmin ? getMitarbeiterListe() : Promise.resolve([] as MitarbeiterSummary[]),
      ]);
      setMembers(list);
      setStaff(staffList);
    } catch (error) {
      setPanelError(getErrorMessage(error));
      setMembers(null);
    } finally {
      setIsLoading(false);
    }
  }, [isAdmin, team.id]);

  useEffect(() => {
    void loadMembers();
  }, [loadMembers]);

  const handleAssign = async () => {
    const userId = newMemberId.trim();
    if (!userId) return;
    setIsMutating(true);
    setPanelError(null);
    try {
      await assignUserToTeam(userId, team.id, { rolle: memberRole, ist_haupt: true });
      toast.success('Mitglied zugewiesen');
      setNewMemberId('');
      await loadMembers();
    } catch (error) {
      setPanelError(getErrorMessage(error));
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
      toast.error(getErrorMessage(error));
    } finally {
      setIsMutating(false);
    }
  };

  const assignedIds = new Set(
    (members ?? []).map((m) => m.user_id ?? m.mitarbeiter_id ?? m.id).filter(Boolean)
  );
  const availableStaff = staff.filter((s) => !assignedIds.has(s.id));

  return (
    <div className="mt-3 space-y-3 rounded-lg bg-surface-sunken p-3">
      <div className="flex items-center justify-between">
        <h5 className="text-sm font-semibold text-ink">Mitglieder</h5>
        <button
          type="button"
          onClick={loadMembers}
          className="min-h-[36px] text-xs font-medium text-primary-ink hover:underline"
        >
          Neu laden
        </button>
      </div>

      {isLoading ? (
        <Spinner size="sm" />
      ) : (
        <>
          {panelError && (
            <p className="rounded-lg bg-danger-50 p-2 text-xs text-danger-700" role="alert">
              {panelError}
            </p>
          )}

          {members && members.length > 0 ? (
            <ul className="space-y-1.5">
              {members.map((member, index) => {
                const memberId = member.user_id ?? member.mitarbeiter_id ?? member.id;
                return (
                  <li
                    key={memberId ?? index}
                    className="flex items-center justify-between rounded border border-ink-border bg-surface px-2.5 py-2 text-sm"
                  >
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-medium text-ink">
                        {member.name ?? member.email ?? (
                          <span className="font-mono text-xs text-ink-muted">{memberId}</span>
                        )}
                      </span>
                      {member.rolle === 'fuehrer' && (
                        <span className="rounded bg-primary-50 px-1.5 py-0.5 text-[11px] font-semibold text-primary-ink">
                          Kolonnenführer
                        </span>
                      )}
                      {member.ist_haupt && (
                        <span className="rounded bg-surface-sunken px-1.5 py-0.5 text-[11px] text-ink-muted">
                          Hauptkolonne
                        </span>
                      )}
                    </div>
                    {isAdmin && memberId && (
                      <button
                        type="button"
                        onClick={() => void handleRemove(memberId)}
                        disabled={isMutating}
                        aria-label="Mitglied entfernen"
                        className="inline-flex min-h-[36px] min-w-[36px] items-center justify-center rounded text-ink-muted transition-colors hover:bg-surface-sunken hover:text-danger-600 disabled:opacity-50"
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

          {isAdmin && (
            <div className="flex flex-col gap-2 sm:flex-row">
              <select
                value={newMemberId}
                onChange={(e) => setNewMemberId(e.target.value)}
                aria-label="Mitarbeiter auswählen"
                className="min-h-[44px] flex-1 rounded-lg border border-ink-border bg-surface px-3 py-1.5 text-sm text-ink focus:border-primary-600 focus:outline-none"
              >
                <option value="">
                  {availableStaff.length === 0
                    ? 'Alle aktiven Mitarbeiter bereits zugewiesen'
                    : 'Mitarbeiter zur Zuweisung wählen…'}
                </option>
                {availableStaff.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                    {s.personalnummer ? ` (#${s.personalnummer})` : ''} · {ROLE_LABELS[s.rolle] ?? s.rolle}
                  </option>
                ))}
              </select>
              <select
                value={memberRole}
                onChange={(e) => setMemberRole(e.target.value as 'mitglied' | 'fuehrer')}
                aria-label="Rolle in der Kolonne"
                className="min-h-[44px] rounded-lg border border-ink-border bg-surface px-3 py-1.5 text-sm text-ink"
              >
                <option value="mitglied">Als Mitglied</option>
                <option value="fuehrer">Als Führer</option>
              </select>
              <Button size="sm" onClick={handleAssign} disabled={!newMemberId.trim() || isMutating} isLoading={isMutating}>
                <UserPlus className="me-1 h-4 w-4" />
                Zuweisen
              </Button>
            </div>
          )}
        </>
      )}
    </div>
  );
};
