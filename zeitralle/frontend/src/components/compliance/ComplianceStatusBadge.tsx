import React from 'react';

type ComplianceStatus = 'GREEN' | 'YELLOW' | 'RED';

interface ComplianceStatusBadgeProps {
  status: ComplianceStatus;
  label?: string;
  showIcon?: boolean;
}

const statusConfig = {
  GREEN: {
    bg: 'bg-green-100',
    text: 'text-green-800',
    border: 'border-green-200',
    icon: '\u2713', // Checkmark
    label: 'Konform',
  },
  YELLOW: {
    bg: 'bg-yellow-100',
    text: 'text-yellow-800',
    border: 'border-yellow-200',
    icon: '\u26A0', // Warning
    label: 'Warnung',
  },
  RED: {
    bg: 'bg-red-100',
    text: 'text-red-800',
    border: 'border-red-200',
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
