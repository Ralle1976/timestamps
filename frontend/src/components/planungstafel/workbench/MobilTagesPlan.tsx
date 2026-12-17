/**
 * MobilTagesPlan (Issue #19 — Smartphone-Kombi)
 * Touch-optimierte Tageskarten-Ansicht (< 768 px) mit Vor-/Zurück-Tagesnavigation,
 * 44-px-Tippflächen je Einsatz, Konflikt-/Abwesenheits-Symbolik + Label und
 * Direktanlage für diesen Tag.
 */
import React, { useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  CalendarDays,
  CalendarOff,
  ChevronLeft,
  ChevronRight,
  Clock,
  Plus,
  Wrench,
} from 'lucide-react';
import type { AbwesenheitOut, EinsatzOut, KonfliktOut } from '../../../services/planungstafelService';
import { ResourceTypeIcon } from '../ResourceIcons';
import { formatTagTitel, waehleStartTag } from './mobilPlanerHelpers';
import type { Spur } from './spuren';

const SLOT_LABELS: Record<EinsatzOut['slot'], string> = {
  tag: 'Tag',
  frueh: 'Früh',
  spaet: 'Spät',
  nacht: 'Nacht',
};

const STATUS_LABELS: Record<EinsatzOut['status'], string> = {
  geplant: 'Entwurf',
  bestaetigt: 'Bestätigt',
  abgesagt: 'Abgesagt',
};

function abwesenheitAmTag(abwesenheiten: AbwesenheitOut[], tag: string): AbwesenheitOut | null {
  for (const abw of abwesenheiten) {
    if (abw.von_datum <= tag && tag <= abw.bis_datum) return abw;
  }
  return null;
}

function konflikteFuerEinsatz(
  konflikte: KonfliktOut[],
  einsatz: EinsatzOut,
  tag: string,
): KonfliktOut[] {
  return konflikte.filter((k) => k.datum === tag && k.slot === einsatz.slot);
}

export interface MobilTagesPlanProps {
  tage: string[];
  heute: string;
  spuren: Spur[];
  onEinsatzKlick: (einsatz: EinsatzOut, spur: Spur) => void;
  onNeuEinsatz?: (datum: string, spur: Spur) => void;
}

export const MobilTagesPlan: React.FC<MobilTagesPlanProps> = ({
  tage,
  heute,
  spuren,
  onEinsatzKlick,
  onNeuEinsatz,
}) => {
  const [aktiverTag, setAktiverTag] = useState<string>(() => waehleStartTag(tage, heute));

  useEffect(() => {
    if (tage.length > 0 && !tage.includes(aktiverTag)) {
      setAktiverTag(waehleStartTag(tage, heute));
    }
  }, [tage, aktiverTag, heute]);

  const tagIndex = tage.indexOf(aktiverTag);
  const hatVorher = tagIndex > 0;
  const hatNaechsten = tagIndex >= 0 && tagIndex < tage.length - 1;

  const tagesSummen = useMemo(() => {
    let einsaetzeCount = 0;
    let abwesendCount = 0;
    let konflikteCount = 0;

    for (const spur of spuren) {
      const zeilen = spur.zeile ? [spur.zeile] : spur.mitglieder;
      for (const z of zeilen) {
        if (abwesenheitAmTag(z.abwesenheiten, aktiverTag)) abwesendCount += 1;
        einsaetzeCount += z.einsaetze.filter((e) => e.datum === aktiverTag).length;
        konflikteCount += z.konflikte.filter((k) => k.datum === aktiverTag && k.hart !== false).length;
      }
    }
    return { einsaetzeCount, abwesendCount, konflikteCount };
  }, [spuren, aktiverTag]);

  return (
    <div className="space-y-3" data-testid="planer-mobile-tageskarten">
      {/* Kompakte Tages-Navigation (44 px Touch-Targets) */}
      <div className="flex items-center justify-between gap-2 rounded-xl border border-ink-border bg-surface p-2">
        <button
          type="button"
          disabled={!hatVorher}
          onClick={() => hatVorher && setAktiverTag(tage[tagIndex - 1])}
          aria-label="Vorheriger Tag"
          data-testid="planer-mobile-tag-zurueck"
          className="inline-flex min-h-[44px] min-w-[44px] items-center justify-center rounded-lg border border-ink-border bg-canvas px-2 text-ink disabled:opacity-40"
        >
          <ChevronLeft className="h-5 w-5" aria-hidden="true" />
        </button>

        <div className="min-w-0 flex-1 text-center">
          <div className="flex items-center justify-center gap-1.5 text-sm font-semibold text-ink">
            <CalendarDays className="h-4 w-4 text-primary-600" aria-hidden="true" />
            <span data-testid="planer-mobile-tag-titel">{formatTagTitel(aktiverTag)}</span>
            {aktiverTag === heute && (
              <span className="rounded-full bg-primary-100 px-2 py-0.5 text-[11px] font-semibold text-primary-800 dark:bg-primary-900/40 dark:text-primary-200">
                Heute
              </span>
            )}
          </div>
          {aktiverTag !== heute && tage.includes(heute) && (
            <button
              type="button"
              onClick={() => setAktiverTag(heute)}
              className="mt-0.5 text-xs font-medium text-primary-700 underline dark:text-primary-300"
            >
              Zu Heute springen
            </button>
          )}
        </div>

        <button
          type="button"
          disabled={!hatNaechsten}
          onClick={() => hatNaechsten && setAktiverTag(tage[tagIndex + 1])}
          aria-label="Nächster Tag"
          data-testid="planer-mobile-tag-vor"
          className="inline-flex min-h-[44px] min-w-[44px] items-center justify-center rounded-lg border border-ink-border bg-canvas px-2 text-ink disabled:opacity-40"
        >
          <ChevronRight className="h-5 w-5" aria-hidden="true" />
        </button>
      </div>

      {/* Kompakte Tages-Kennzahlen */}
      <div className="flex flex-wrap gap-2 text-xs">
        <span className="inline-flex items-center gap-1.5 rounded-full border border-ink-border bg-surface px-3 py-1 font-medium text-ink">
          <Clock className="h-3.5 w-3.5 text-primary-600" aria-hidden="true" />
          <span>{tagesSummen.einsaetzeCount} Einsätze</span>
        </span>
        {tagesSummen.abwesendCount > 0 && (
          <span className="inline-flex items-center gap-1.5 rounded-full border border-sky-300 bg-sky-50 px-3 py-1 font-medium text-sky-900 dark:border-sky-700 dark:bg-sky-900/30 dark:text-sky-100">
            <CalendarOff className="h-3.5 w-3.5" aria-hidden="true" />
            <span>{tagesSummen.abwesendCount} Abwesend</span>
          </span>
        )}
        {tagesSummen.konflikteCount > 0 && (
          <span className="inline-flex items-center gap-1.5 rounded-full border border-amber-300 bg-amber-50 px-3 py-1 font-medium text-amber-900 dark:border-amber-700 dark:bg-amber-900/30 dark:text-amber-100">
            <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
            <span>{tagesSummen.konflikteCount} Konflikte</span>
          </span>
        )}
      </div>

      {/* Ressourcen-Tageskarten */}
      {spuren.length === 0 ? (
        <div className="rounded-xl border border-ink-border bg-surface p-4 text-center text-sm text-ink-muted">
          Keine Ressourcen in der aktuellen Auswahl.
        </div>
      ) : (
        <div className="space-y-2.5">
          {spuren.map((spur) => {
            const z = spur.zeile;
            const quellen = z ? [z] : spur.mitglieder;
            const abw = z ? abwesenheitAmTag(z.abwesenheiten, aktiverTag) : null;
            const kolonneAbwesend = !z
              ? spur.mitglieder.filter((m) => abwesenheitAmTag(m.abwesenheiten, aktiverTag)).length
              : 0;
            const rohEinsaetze = quellen.flatMap((q) =>
              q.einsaetze.filter((e) => e.datum === aktiverTag),
            );
            const seenEinsatz = new Set<string>();
            const einsaetze = rohEinsaetze.filter((e) => {
              const key = z ? e.id : `${e.auftrag_id ?? 'none'}|${e.slot}|${e.status}`;
              if (seenEinsatz.has(key)) return false;
              seenEinsatz.add(key);
              return true;
            });
            const dayKonflikte = quellen.flatMap((q) => q.konflikte);

            return (
              <article
                key={spur.id}
                data-testid={`planer-mobile-karte-${spur.id}`}
                className="rounded-xl border border-ink-border bg-surface p-3 shadow-xs"
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="flex min-w-0 items-center gap-2">
                    <ResourceTypeIcon
                      typ={spur.typ === 'kolonne' ? 'mitarbeiter' : spur.typ}
                      name={spur.name}
                      kennzeichen={z?.kennzeichen}
                      className="h-4 w-4 shrink-0 text-primary-600"
                    />
                    <div className="min-w-0">
                      <h3 className="truncate text-sm font-semibold text-ink">{spur.name}</h3>
                      {spur.untertitel && (
                        <p className="truncate text-xs text-ink-muted">{spur.untertitel}</p>
                      )}
                    </div>
                  </div>
                  {abw && (
                    <span className="inline-flex shrink-0 items-center gap-1 rounded-md border border-sky-300 bg-sky-50 px-2 py-1 text-xs font-medium text-sky-900 dark:border-sky-700 dark:bg-sky-900/30 dark:text-sky-100">
                      <CalendarOff className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>{abw.typ_label || abw.typ}</span>
                    </span>
                  )}
                  {!z && kolonneAbwesend > 0 && (
                    <span className="inline-flex shrink-0 items-center gap-1 rounded-md border border-sky-300 bg-sky-50 px-2 py-1 text-xs font-medium text-sky-900 dark:border-sky-700 dark:bg-sky-900/30 dark:text-sky-100">
                      <CalendarOff className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>{kolonneAbwesend} abwesend</span>
                    </span>
                  )}
                </div>

                {einsaetze.length > 0 && (
                  <div className="mt-2.5 space-y-1.5">
                    {einsaetze.map((ein) => {
                      const einKonflikte = konflikteFuerEinsatz(dayKonflikte, ein, aktiverTag);
                      const hatKonflikt = einKonflikte.length > 0;
                      return (
                        <button
                          key={ein.id}
                          type="button"
                          onClick={() => onEinsatzKlick(ein, spur)}
                          data-testid={`planer-mobile-einsatz-${ein.id}`}
                          className={`flex min-h-[44px] w-full flex-col gap-1 rounded-lg border px-3 py-2 text-left transition ${
                            hatKonflikt
                              ? 'border-amber-400 bg-amber-50/70 hover:bg-amber-50 dark:border-amber-700 dark:bg-amber-950/30'
                              : ein.status === 'abgesagt'
                                ? 'border-ink-border bg-canvas opacity-70'
                                : 'border-ink-border bg-canvas hover:bg-surface-sunken'
                          }`}
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="truncate text-sm font-semibold text-ink">
                              {ein.auftrag_name || 'Ohne Auftrag'}
                            </span>
                            <span className="shrink-0 rounded bg-surface px-1.5 py-0.5 text-[11px] font-medium text-ink-muted border border-ink-border">
                              {SLOT_LABELS[ein.slot]} · {STATUS_LABELS[ein.status]}
                            </span>
                          </div>
                          <div className="flex flex-wrap items-center gap-2 text-xs text-ink-muted">
                            {ein.start_zeit && ein.end_zeit && (
                              <span>
                                {ein.start_zeit.slice(0, 5)}–{ein.end_zeit.slice(0, 5)}
                              </span>
                            )}
                            {ein.maschine_name && (
                              <span className="inline-flex items-center gap-1">
                                <Wrench className="h-3 w-3" aria-hidden="true" />
                                {ein.maschine_name}
                              </span>
                            )}
                            {hatKonflikt && (
                              <span className="inline-flex items-center gap-1 font-medium text-amber-800 dark:text-amber-300">
                                <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
                                {einKonflikte[0].text}
                              </span>
                            )}
                          </div>
                        </button>
                      );
                    })}
                  </div>
                )}

                {onNeuEinsatz && !abw && (
                  <div className="mt-2">
                    <button
                      type="button"
                      onClick={() => onNeuEinsatz(aktiverTag, spur)}
                      data-testid={`planer-mobile-neu-${spur.id}`}
                      className="inline-flex min-h-[44px] w-full items-center justify-center gap-1.5 rounded-lg border border-dashed border-ink-border px-3 py-2 text-xs font-medium text-ink-muted transition hover:border-primary-500 hover:text-primary-700"
                    >
                      <Plus className="h-4 w-4" aria-hidden="true" />
                      <span>Einsatz am {formatTagTitel(aktiverTag)} planen</span>
                    </button>
                  </div>
                )}
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
};
