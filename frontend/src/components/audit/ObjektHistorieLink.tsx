/**
 * ObjektHistorieLink — kleiner Einstieg „Wer hat das geändert?" an einem
 * Eintrag/Auftrag/Mitarbeiter. Nur für Sachbearbeiter sichtbar (der
 * Audit-Viewer ist Admin-Sicht), deshalb prueft der Aufrufer die Rolle.
 */

import React from 'react';
import { Link } from 'react-router-dom';
import { History } from 'lucide-react';
import { cn } from '../../utils';

interface ObjektHistorieLinkProps {
  entitaetTyp: string;
  entitaetId: string;
  label?: string;
  className?: string;
}

export const ObjektHistorieLink: React.FC<ObjektHistorieLinkProps> = ({
  entitaetTyp,
  entitaetId,
  label = 'Änderungshistorie',
  className,
}) => (
  <Link
    to={`/audit?objekt=${encodeURIComponent(entitaetTyp)}&id=${encodeURIComponent(entitaetId)}`}
    title={label}
    aria-label={label}
    className={cn(
      'inline-flex min-h-[44px] min-w-[44px] items-center justify-center rounded p-2 text-ink-muted transition-colors hover:bg-surface-sunken hover:text-primary-ink focus:outline-none focus:ring-2 focus:ring-primary-500',
      className
    )}
  >
    <History className="h-4 w-4" aria-hidden />
  </Link>
);
