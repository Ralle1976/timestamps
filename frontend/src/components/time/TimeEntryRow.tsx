/**
 * TimeEntryRow Component
 * Einzelner Zeiteintrag mit Inline-Notiz-Bearbeitung und Storno (mit Grund)
 * (nur notiz ist serverseitig editierbar — PATCH /zeiterfassung/entries/{id})
 */

import React, { useState } from 'react';
import { Clock, Copy, FileEdit, FileText, Pencil, Trash2 } from 'lucide-react';
import { Button, ConfirmDialog } from '../common';
import { ObjektHistorieLink } from '../audit';
import { KorrekturDialog, KlonDialog } from '../korrektur';
import { TimezoneBadge } from './TimezoneBadge';
import { useAuth, useTimeEntry } from '../../hooks';
import { formatTime, cn } from '../../utils';
import { getErrorMessage } from '../../services';
import toast from 'react-hot-toast';
import type { ZeitEntry, TimeEntryType } from '../../types';

const HERKUNFT_LABEL: Record<string, string> = {
  geklont: 'Geklont',
  korrektur: 'Korrektur',
  manuell: 'Manuell',
  stempel: '',
};

const getEntryTypeLabel = (typ: TimeEntryType): string => {
  const labels: Record<TimeEntryType, string> = {
    kommen: 'Kommen',
    gehen: 'Gehen',
    pause_start: 'Pause Start',
    pause_ende: 'Pause Ende',
    dienstgang: 'Dienstgang',
  };
  return labels[typ];
};

const getEntryTypeColor = (typ: TimeEntryType): string => {
  const colors: Record<TimeEntryType, string> = {
    kommen: 'bg-green-100 text-green-800 [[data-theme=dark]_&]:bg-success-50 [[data-theme=dark]_&]:text-success-600',
    gehen: 'bg-red-100 text-red-800 [[data-theme=dark]_&]:bg-danger-50 [[data-theme=dark]_&]:text-danger-600',
    pause_start: 'bg-orange-100 text-orange-800 [[data-theme=dark]_&]:bg-warning-50 [[data-theme=dark]_&]:text-warning-600',
    pause_ende: 'bg-primary-100 text-primary-ink',
    dienstgang: 'bg-purple-100 text-purple-800 [[data-theme=dark]_&]:bg-purple-950/60 [[data-theme=dark]_&]:text-purple-200',
  };
  return colors[typ];
};

interface TimeEntryRowProps {
  entry: ZeitEntry;
  showDate?: boolean;
}

export const TimeEntryRow: React.FC<TimeEntryRowProps> = ({ entry, showDate = false }) => {
  const { updateEntryNotiz, removeEntry, isMutatingEntry, refresh } = useTimeEntry();
  const { isAdmin, isKolonnenführer } = useAuth();
  const [isEditing, setIsEditing] = useState(false);
  const [notizDraft, setNotizDraft] = useState(entry.notiz ?? '');
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [korrekturOpen, setKorrekturOpen] = useState(false);
  const [klonOpen, setKlonOpen] = useState(false);
  const herkunftLabel = HERKUNFT_LABEL[entry.herkunft ?? ''] ?? '';

  const handleSave = async () => {
    try {
      await updateEntryNotiz(entry.id, notizDraft.trim());
      toast.success('Notiz gespeichert');
      setIsEditing(false);
    } catch (error) {
      toast.error(getErrorMessage(error));
    }
  };

  const handleDelete = async (reason?: string) => {
    try {
      await removeEntry(entry.id, reason ?? '');
      toast.success('Eintrag storniert');
      setConfirmDelete(false);
    } catch (error) {
      toast.error(getErrorMessage(error));
      setConfirmDelete(false);
    }
  };

  return (
    <div className="flex items-start gap-3 rounded-lg border border-ink-border p-3 hover:bg-surface-sunken">
      {/* Time */}
      <div className="flex flex-col items-center">
        <Clock className="h-5 w-5 text-ink-muted" />
        <span className="text-sm font-medium">
          {formatTime(entry.timestamp_gerundet || entry.timestamp)}
        </span>
        {entry.timestamp_gerundet && entry.timestamp !== entry.timestamp_gerundet && (
          <span className="text-xs text-ink-muted">({formatTime(entry.timestamp)})</span>
        )}
        {showDate && (
          <span className="text-xs text-ink-muted">
            {formatTime(entry.timestamp, 'dd.MM.yyyy')}
          </span>
        )}
      </div>

      {/* Content */}
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2">
          <span
            className={cn(
              'inline-block rounded-full px-2 py-1 text-xs font-medium',
              getEntryTypeColor(entry.typ)
            )}
          >
            {getEntryTypeLabel(entry.typ)}
          </span>
          {entry.is_manual && (
            <span className="inline-block rounded-full bg-surface-sunken px-2 py-1 text-xs text-ink-muted">
              Manuell
            </span>
          )}
          {herkunftLabel && (
            <span className="inline-block rounded-full border border-primary-200 bg-primary-50 px-2 py-1 text-xs font-medium text-primary-ink">
              {herkunftLabel}
            </span>
          )}
          <TimezoneBadge
            timezone={entry.event_timezone}
            timestamp={entry.timestamp}
            showDomestic={isAdmin || isKolonnenführer}
            compact
          />
        </div>

        {/* Note */}
        {isEditing ? (
          <div className="mt-2 flex flex-col gap-2 sm:flex-row">
            <input
              type="text"
              value={notizDraft}
              onChange={(e) => setNotizDraft(e.target.value)}
              maxLength={500}
              aria-label="Notiz bearbeiten"
              className="flex-1 rounded-lg border border-ink-border px-3 py-1.5 text-sm focus:border-primary-600 focus:outline-none focus:ring-2 focus:ring-primary-200"
            />
            <div className="flex gap-2">
              <Button size="sm" onClick={handleSave} isLoading={isMutatingEntry}>
                Speichern
              </Button>
              <Button size="sm" variant="ghost" onClick={() => setIsEditing(false)}>
                Abbrechen
              </Button>
            </div>
          </div>
        ) : (
          <div className="mt-1 flex items-start gap-1 text-sm text-ink-muted">
            {entry.notiz ? (
              <>
                <FileText className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{entry.notiz}</span>
              </>
            ) : (
              <span className="italic text-ink-muted">Keine Notiz</span>
            )}
          </div>
        )}
      </div>

      {/* Actions */}
      {!isEditing && (
        <div className="flex shrink-0 gap-1">
          <button
            type="button"
            onClick={() => setKorrekturOpen(true)}
            aria-label="Korrektur beantragen"
            title="Korrektur beantragen (Original bleibt unverändert, Sachbearbeiter entscheidet)"
            className="inline-flex min-h-[44px] min-w-[44px] items-center justify-center rounded p-2 text-ink-muted transition-colors hover:bg-surface-sunken hover:text-primary-ink"
          >
            <FileEdit className="h-4 w-4" />
          </button>
          {(isAdmin || isKolonnenführer) && (
            <button
              type="button"
              onClick={() => setKlonOpen(true)}
              aria-label="Eintrag auf Kollegen klonen"
              title="Eintrag klonen (GoBD, mit Konflikt-Vorschau und Pflichtgrund)"
              className="inline-flex min-h-[44px] min-w-[44px] items-center justify-center rounded p-2 text-ink-muted transition-colors hover:bg-surface-sunken hover:text-primary-ink"
            >
              <Copy className="h-4 w-4" />
            </button>
          )}
          {isAdmin && (
            <ObjektHistorieLink entitaetTyp="zeiteintrag" entitaetId={entry.id} />
          )}
          <button
            type="button"
            onClick={() => {
              setNotizDraft(entry.notiz ?? '');
              setIsEditing(true);
            }}
            aria-label="Notiz bearbeiten"
            title="Notiz bearbeiten (nur Notiz ist änderbar)"
            className="inline-flex min-h-[44px] min-w-[44px] items-center justify-center rounded p-2 text-ink-muted transition-colors hover:bg-surface-sunken hover:text-primary-ink"
          >
            <Pencil className="h-4 w-4" />
          </button>
          <button
            type="button"
            onClick={() => setConfirmDelete(true)}
            aria-label="Eintrag stornieren"
            title="Eintrag stornieren (GoBD, mit Grund)"
            className="inline-flex min-h-[44px] min-w-[44px] items-center justify-center rounded p-2 text-ink-muted transition-colors hover:bg-surface-sunken hover:text-red-600"
          >
            <Trash2 className="h-4 w-4" />
          </button>
        </div>
      )}

      <ConfirmDialog
        isOpen={confirmDelete}
        title="Eintrag stornieren?"
        message={`Der Zeiteintrag (${getEntryTypeLabel(entry.typ)} um ${formatTime(
          entry.timestamp_gerundet || entry.timestamp
        )} Uhr) wird storniert (GoBD): er bleibt auditierbar erhalten, wird aber aus History und Wertungen ausgeschlossen. Ein Grund ist erforderlich.`}
        confirmLabel="Stornieren"
        reasonRequired
        reasonLabel="Storno-Grund"
        reasonPlaceholder="z.B. Fehlstempel, Korrektur…"
        isLoading={isMutatingEntry}
        onConfirm={handleDelete}
        onCancel={() => setConfirmDelete(false)}
      />

      <KorrekturDialog
        entry={entry}
        isOpen={korrekturOpen}
        onClose={() => setKorrekturOpen(false)}
      />

      <KlonDialog
        entry={entry}
        isOpen={klonOpen}
        onClose={() => setKlonOpen(false)}
        onCloned={() => {
          void refresh();
        }}
      />
    </div>
  );
};
