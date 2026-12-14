/**
 * EmployeeAvatar — DSGVO-konformer Mitarbeiter-Avatar (Profilfoto oder Initialen-Fallback).
 *
 * Lädt Profilfotos ausschließlich über authentifizierte Axios-Blob-Requests
 * (JWT-Bearer oder Kiosk-Session-Token) — niemals als offene ungeschützte Bild-URL.
 */
import React, { useEffect, useState } from 'react';
import { fetchMitarbeiterFotoBlob } from '../../services/mitarbeiterService';
import { fetchKioskFotoBlob } from '../../services/kioskService';
import { cn } from '../../utils';

export interface EmployeeAvatarProps {
  mitarbeiterId: string;
  name: string;
  namenskuerzel?: string | null;
  hatFoto?: boolean;
  fotoVersion?: string | null;
  kioskToken?: string | null;
  size?: 'sm' | 'md' | 'lg' | 'xl';
  className?: string;
}

const SIZE_CLASSES: Record<NonNullable<EmployeeAvatarProps['size']>, string> = {
  sm: 'h-9 w-9 text-xs',
  md: 'h-11 w-11 text-sm',
  lg: 'h-16 w-16 text-base',
  xl: 'h-20 w-20 text-lg',
};

function computeInitials(name: string, namenskuerzel?: string | null): string {
  const k = (namenskuerzel || '').trim();
  if (k) return k.slice(0, 3).toUpperCase();
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length >= 2) {
    return `${parts[0][0] ?? ''}${parts[parts.length - 1][0] ?? ''}`.toUpperCase();
  }
  return (parts[0] || 'MA').slice(0, 2).toUpperCase();
}

export const EmployeeAvatar: React.FC<EmployeeAvatarProps> = ({
  mitarbeiterId,
  name,
  namenskuerzel,
  hatFoto = false,
  fotoVersion,
  kioskToken,
  size = 'md',
  className,
}) => {
  const [objectUrl, setObjectUrl] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    setFailed(false);
    if (!hatFoto || !mitarbeiterId) {
      setObjectUrl(null);
      return;
    }

    let cancelled = false;
    let createdUrl: string | null = null;

    const loader = kioskToken
      ? fetchKioskFotoBlob(kioskToken)
      : fetchMitarbeiterFotoBlob(mitarbeiterId);

    void loader
      .then((blob) => {
        if (cancelled) return;
        if (typeof URL !== 'undefined' && typeof URL.createObjectURL === 'function') {
          createdUrl = URL.createObjectURL(blob);
          setObjectUrl(createdUrl);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setObjectUrl(null);
          setFailed(true);
        }
      });

    return () => {
      cancelled = true;
      if (createdUrl && typeof URL !== 'undefined' && typeof URL.revokeObjectURL === 'function') {
        URL.revokeObjectURL(createdUrl);
      }
    };
  }, [mitarbeiterId, hatFoto, fotoVersion, kioskToken]);

  const initials = computeInitials(name, namenskuerzel);

  if (hatFoto && objectUrl && !failed) {
    return (
      <img
        src={objectUrl}
        alt={`Profilfoto ${name}`}
        onError={() => setFailed(true)}
        className={cn(
          'shrink-0 rounded-full border border-ink-border bg-surface-sunken object-cover',
          SIZE_CLASSES[size],
          className
        )}
      />
    );
  }

  return (
    <span
      aria-label={`Initialen ${name}`}
      className={cn(
        'inline-flex shrink-0 items-center justify-center rounded-full border border-ink-border bg-primary-50 font-semibold text-primary-800 select-none',
        SIZE_CLASSES[size],
        className
      )}
    >
      {initials}
    </span>
  );
};
