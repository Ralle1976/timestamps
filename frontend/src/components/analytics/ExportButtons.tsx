/**
 * ExportButtons
 * 1-Klick-Downloads fuer CSV, PDF und DATEV (touch-tauglich, ohne Chart-Lib).
 */

import React from 'react';
import { Download, FileSpreadsheet, FileText } from 'lucide-react';
import { Button, InfoTooltip } from '../common';
import { DOMAIN_TOOLTIPS } from '../../data/helpContent';
import type { ExportArt } from '../../types/analytics';

interface ExportButtonsProps {
  onExport: (art: ExportArt) => void;
  aktiv: ExportArt | null;
  disabled?: boolean;
}

const EXPORTE: Array<{
  art: ExportArt;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  title: string;
}> = [
  {
    art: 'csv',
    label: 'CSV',
    icon: FileText,
    title: 'Monatsbericht als CSV (Excel-kompatibel)',
  },
  {
    art: 'pdf',
    label: 'PDF',
    icon: Download,
    title: 'Monatsbericht als PDF',
  },
  {
    art: 'datev',
    label: 'DATEV',
    icon: FileSpreadsheet,
    title: 'DATEV-Lohnartenexport (Normal-/Über-/Zuschlagsstunden)',
  },
];

export const ExportButtons: React.FC<ExportButtonsProps> = ({
  onExport,
  aktiv,
  disabled = false,
}) => (
  <div className="flex flex-wrap items-center gap-2" role="group" aria-label="Bericht herunterladen">
    {EXPORTE.map(({ art, label, icon: Icon, title }) => (
      <Button
        key={art}
        variant="secondary"
        size="md"
        onClick={() => onExport(art)}
        isLoading={aktiv === art}
        disabled={disabled || (aktiv !== null && aktiv !== art)}
        title={title}
        aria-label={`${title} herunterladen`}
        className="min-h-[44px] flex-1 sm:flex-none"
      >
        <Icon className="me-1.5 h-4 w-4" aria-hidden="true" />
        {label}
      </Button>
    ))}
    <InfoTooltip
      title={DOMAIN_TOOLTIPS.exportFormate.title}
      text={DOMAIN_TOOLTIPS.exportFormate.text}
      align="right"
    />
  </div>
);
