/**
 * TeamSelector Component
 * Dropdown for selecting a team/kolonne
 */

import React from 'react';
import { Users } from 'lucide-react';
import { useTeam } from '../../hooks';
import { cn } from '../../utils';

interface TeamSelectorProps {
  value?: string;
  onChange?: (teamId: string | null) => void;
  className?: string;
}

export const TeamSelector: React.FC<TeamSelectorProps> = ({
  value,
  onChange,
  className,
}) => {
  const { activeTeams, isLoading, selectTeam } = useTeam();

  const handleChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const teamId = e.target.value || null;
    selectTeam(teamId);
    onChange?.(teamId);
  };

  return (
    <div className={cn('flex w-full min-w-0 items-center gap-2', className)}>
      <Users className="h-5 w-5 shrink-0 text-gray-400" />
      <select
        value={value || ''}
        onChange={handleChange}
        disabled={isLoading}
        className="min-w-0 w-full flex-1 rounded-lg border border-gray-300 px-4 py-2 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-200 disabled:opacity-50"
      >
        <option value="">Keine Kolonne</option>
        {activeTeams.map((team) => (
          <option key={team.id} value={team.id}>
            {team.name}
          </option>
        ))}
      </select>
    </div>
  );
};
