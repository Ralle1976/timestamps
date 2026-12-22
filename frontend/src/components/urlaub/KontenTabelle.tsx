/**
 * KontenTabelle — die seitenweise geladene Kontenliste aller Mitarbeiter (#124).
 * Rein darstellend: Seite, Daten und Bearbeitungszustand bleiben bei der
 * UrlaubskontenAdminSection. Die Namenszelle klebt beim waagerechten Scrollen
 * (#230), wie die Mitarbeiterspalte der Abwesenheitsmatrix.
 */
import React, { useEffect, useRef } from 'react';
import { Pencil } from 'lucide-react';
import { Button } from '../common';
import { type KontoMitStand } from '../../services';
import { cn, formatDate } from '../../utils';
import {
  fmtDeTage,
  parseSafeNum,
  verbleibendTon,
  vertreterAnzeige,
} from '../../pages/urlaubskontoUtils';
import { ListenPagingLeiste } from './ListenPagingLeiste';

interface KontenTabelleProps {
  jahr: number;
  konten: KontoMitStand[];
  /** user_id → Klarnamen; Rückfall für den Vertreter-Fuß, solange die Antwort des Kontos keinen Namen trägt. */
  nameLookup: Map<string, string>;
  resolveDisplayName: (zeile: KontoMitStand) => string;
  editId: string | null;
  onStartEdit: (zeile: KontoMitStand) => void;
  total: number;
  page: number;
  pageSize: number;
  /** Aktiver (entprellter) Suchbegriff; steuert den Text der Leerzeile. */
  sucheAktiv: string;
  /** Steht über der Tabelle bereits ein Ladefehler, entfällt die Leerzeile. */
  fehler: boolean;
  onPageChange: (nextPage: number) => void;
  onPageSizeChange: (nextSize: number) => void;
}

export const KontenTabelle: React.FC<KontenTabelleProps> = ({
  jahr,
  konten,
  nameLookup,
  resolveDisplayName,
  editId,
  onStartEdit,
  total,
  page,
  pageSize,
  sucheAktiv,
  fehler,
  onPageChange,
  onPageSizeChange,
}) => {
  const scrollRef = useRef<HTMLDivElement>(null);

  // Nach Jahres-, Such- oder Seitenwechsel wieder links beginnen (#312).
  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollLeft = 0;
    }
  }, [jahr, sucheAktiv, page, pageSize]);

  return (
    <div className="overflow-hidden rounded-md border border-ink-border">
      <div
        ref={scrollRef}
        tabIndex={0}
        role="region"
        aria-label="Urlaubskonten-Tabelle"
        className="max-h-[460px] overflow-auto"
        data-testid="urlaubskonten-admin-scroll"
      >
        <table className="min-w-full border-collapse text-sm">
        <thead className="sticky top-0 z-20 bg-surface-sunken">
          <tr className="border-b border-ink-border text-left text-xs font-semibold text-ink">
            <th className="sticky left-0 z-30 border-r border-ink-border bg-surface-sunken px-3.5 py-2.5">
              Mitarbeiter
            </th>
            <th className="px-3 py-2.5 text-right">Anspruch</th>
            <th className="px-3 py-2.5 text-right">Anteilig</th>
            <th className="px-3 py-2.5 text-right">Übertrag</th>
            <th className="px-3 py-2.5 text-right">Korrekturen</th>
            <th className="px-3 py-2.5 text-right">Verbraucht</th>
            <th className="px-3 py-2.5 text-right">Verbleibend</th>
            <th className="px-3 py-2.5 text-right">Verfall</th>
            <th className="px-3.5 py-2.5 text-right">Aktion</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-ink-border">
          {konten.map((zeile) => {
            const displayName = resolveDisplayName(zeile);
            const bewTage = parseSafeNum(zeile.stand.bewegungen_tage);
            const vertreter = vertreterAnzeige(zeile.konto, nameLookup);
            const isEditing = editId === zeile.konto.id;

            return (
              <tr
                key={zeile.konto.id}
                className={cn('group', isEditing ? 'bg-primary-50/40' : 'hover:bg-surface-canvas')}
              >
                {/* Klebt links (#230) und muss deshalb selbst deckend sein und den Ton der
                    Zeile tragen: durch eine halbtransparente Zelle schiene der gescrollte
                    Inhalt hindurch. */}
                <td
                  className={cn(
                    'sticky left-0 z-10 border-r border-ink-border bg-surface px-3.5 py-2.5',
                    isEditing
                      ? 'bg-gradient-to-r from-primary-50/40 to-primary-50/40'
                      : 'group-hover:bg-surface-canvas',
                  )}
                >
                  <div>
                    <span className="font-medium text-ink">{displayName}</span>
                    {zeile.konto.personalnummer && (
                      <span className="ms-2 whitespace-nowrap text-xs text-ink-muted tabular-nums">
                        #{zeile.konto.personalnummer}
                      </span>
                    )}{' '}
                    {zeile.konto.mitarbeiter_aktiv === false && (
                      <span
                        title="Mitarbeiter ist ausgeschieden – Resturlaub prüfen (Auszahlung oder Verfall)"
                        className="ms-2 rounded border border-warning-600/40 bg-warning-50 px-2 py-0.5 text-xs font-semibold text-warning-600"
                      >
                        Ausgeschieden
                      </span>
                    )}
                  </div>
                  {(vertreter || zeile.konto.eintrittsdatum || zeile.konto.austrittsdatum) && (
                    <div className="mt-0.5 flex flex-wrap gap-x-3 gap-y-0.5 text-xs text-ink-muted">
                      {vertreter && (
                        <span>
                          Vertreter: {vertreter.name}
                          {/* als Satzteil statt als Chip: „Ausgeschieden“ kennzeichnet schon den Kontoinhaber (#125) */}
                          {vertreter.ausgeschieden && (
                            <span
                              title="Der Vertreter ist ausgeschieden – eine andere Person als Vertreter wählen"
                              className="font-semibold text-warning-600"
                            >
                              {' '}
                              (ausgeschieden)
                            </span>
                          )}
                        </span>
                      )}
                      {zeile.konto.eintrittsdatum && (
                        <span className="tabular-nums">
                          Eintritt: {formatDate(zeile.konto.eintrittsdatum)}
                        </span>
                      )}
                      {zeile.konto.austrittsdatum && (
                        <span className="tabular-nums">
                          Austritt: {formatDate(zeile.konto.austrittsdatum)}
                        </span>
                      )}
                    </div>
                  )}
                </td>
                <td className="px-3 py-2.5 text-right tabular-nums">
                  {fmtDeTage(zeile.stand.jahresanspruch_tage)}
                </td>
                <td className="px-3 py-2.5 text-right tabular-nums">
                  {fmtDeTage(zeile.stand.anspruch_anteilig_tage)}
                </td>
                <td className="px-3 py-2.5 text-right tabular-nums">
                  {fmtDeTage(zeile.stand.uebertrag_tage)}
                </td>
                <td className="px-3 py-2.5 text-right tabular-nums">
                  {bewTage === 0 ? '0,0 Tage' : fmtDeTage(bewTage, true)}
                </td>
                <td className="px-3 py-2.5 text-right tabular-nums">
                  {fmtDeTage(zeile.stand.verbraucht_tage)}
                </td>
                <td
                  className={cn(
                    'px-3 py-2.5 text-right font-semibold tabular-nums',
                    verbleibendTon(zeile.stand.verbleibend_tage)
                  )}
                >
                  {fmtDeTage(zeile.stand.verbleibend_tage)}
                </td>
                <td className="px-3 py-2.5 text-right text-xs text-ink-muted tabular-nums">
                  {formatDate(zeile.stand.verfallen_am)}
                </td>
                <td className="px-3.5 py-2.5 text-right">
                  <Button
                    type="button"
                    variant="secondary"
                    size="sm"
                    onClick={() => onStartEdit(zeile)}
                    aria-label={`Urlaubskonto von ${displayName} bearbeiten`}
                    data-konto-id={zeile.konto.id}
                  >
                    <Pencil className="me-1.5 h-3.5 w-3.5" aria-hidden="true" />
                    Bearbeiten
                  </Button>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
      {konten.length === 0 && !fehler && (
        <div
          data-testid="konten-leer-hinweis"
          className="sticky left-0 px-4 py-4 text-center text-sm text-ink-muted"
        >
          {sucheAktiv
            ? `Keine Urlaubskonten passend zu „${sucheAktiv}“ gefunden.`
            : `Noch keine Urlaubskonten für ${jahr} angelegt.`}
        </div>
      )}
    </div>
    {total > 0 && (
      <ListenPagingLeiste
        total={total}
        page={page}
        pageSize={pageSize}
        onPageChange={onPageChange}
        onPageSizeChange={onPageSizeChange}
        unitLabel="Konten"
        testIdPrefix="konten-paging"
      />
    )}
  </div>
  );
};
