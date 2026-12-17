import React from 'react';

type ComplianceStatus = 'GREEN' | 'YELLOW' | 'RED';

interface ComplianceStatusBadgeProps {
  status: ComplianceStatus;
  label?: string;
  showIcon?: boolean;
}

const statusConfig = {
  GREEN: {
    bg: 'bg-success-50',
    text: 'text-success-600',
    border: 'border-success-600/35',
    icon: '\u2713', // Checkmark
    label: 'Konform',
  },
  YELLOW: {
    bg: 'bg-warning-50',
    text: 'text-warning-600',
    border: 'border-warning-600/35',
    icon: '\u26A0', // Warning
    label: 'Warnung',
  },
  RED: {
    bg: 'bg-danger-50',
    text: 'text-danger-600',
    border: 'border-danger-600/35',
    icon: '\u2717', // X
    label: 'Kritisch',
  },
};

export const ComplianceStatusBadge: React.FC<ComplianceStatusBadgeProps> = ({
  status,
  label,
  showIcon = true,
}) => {
  const config = statusConfig[status];

  return (
    <span
      className={`inline-flex items-center px-3 py-1 rounded-full text-sm font-medium border ${config.bg} ${config.text} ${config.border}`}
    >
      {showIcon && <span className="mr-1.5">{config.icon}</span>}
      {label || config.label}
    </span>
  );
};
