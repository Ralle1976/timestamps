/**
 * ScenarioPickerLauncher (Pillar 4)
 * „Was möchten Sie tun? / Szenario-Assistent“:
 * - `variant="compact"`: Kompakter Button in Header & Modul-Werkzeugleisten, öffnet Auswahl-Dialog
 * - `variant="panel"`: Direkte Übersichtskarte (z. B. auf /hilfe) mit Kategoriefilter & Suche
 */
import React, { useEffect, useMemo, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { Clock, Compass, Play, Search, Sparkles, X } from 'lucide-react';
import { useAuth, useModuleFlags } from '../../hooks';
import {
  fetchHelpScenarios,
  type HelpScenarioSummary,
} from '../../services/helpScenarioService';
import type { ModuleFlag } from '../../types';
import {
  categoryLabel,
  startHelpWizard,
  suggestCategoryForPath,
} from './helpWizardUtils';

export interface ScenarioPickerLauncherProps {
  variant?: 'compact' | 'panel';
  initialCategory?: string | null;
  buttonLabel?: string;
  className?: string;
}

export const ScenarioPickerLauncher: React.FC<ScenarioPickerLauncherProps> = ({
  variant = 'compact',
  initialCategory = null,
  buttonLabel = 'Szenario-Assistent',
  className = '',
}) => {
  const location = useLocation();
  const { user, isAuthenticated } = useAuth();
  const { istAktiv } = useModuleFlags();

  const contextCategory = useMemo(
    () => initialCategory ?? suggestCategoryForPath(location.pathname),
    [initialCategory, location.pathname]
  );

  const [open, setOpen] = useState(variant === 'panel');
  const [loading, setLoading] = useState(false);
  const [scenarios, setScenarios] = useState<HelpScenarioSummary[]>([]);
  const [activeCategory, setActiveCategory] = useState<string>('alle');
  const [query, setQuery] = useState('');

  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    setLoading(true);
    void fetchHelpScenarios()
      .then(({ scenarios: loaded }) => {
        if (!cancelled) {
          setScenarios(loaded);
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [open, isAuthenticated]);

  useEffect(() => {
    if (variant !== 'compact' || !open || typeof window === 'undefined') return;
    const onKey = (ev: KeyboardEvent) => {
      if (ev.key === 'Escape') setOpen(false);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [variant, open]);

  const roleFiltered = useMemo(() => {
    const userRole = user?.rolle;
    return scenarios.filter((sc) => {
      if (sc.module_flag && !istAktiv(sc.module_flag as ModuleFlag)) return false;
      if (userRole && sc.role_scope.length > 0 && !sc.role_scope.includes(userRole)) {
        return false;
      }
      return true;
    });
  }, [scenarios, user?.rolle, istAktiv]);

  const categories = useMemo(() => {
    const cats = Array.from(new Set(roleFiltered.map((s) => s.category)));
    return cats;
  }, [roleFiltered]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    const list = roleFiltered.filter((sc) => {
      if (activeCategory === 'kontext' && contextCategory && sc.category !== contextCategory) {
        return false;
      }
      if (
        activeCategory !== 'alle' &&
        activeCategory !== 'kontext' &&
        sc.category !== activeCategory
      ) {
        return false;
      }
      if (!q) return true;
      return (
        sc.title.toLowerCase().includes(q) ||
        sc.description.toLowerCase().includes(q) ||
        sc.slug.toLowerCase().includes(q)
      );
    });
    return [...list].sort((a, b) => {
      const aMatch = contextCategory && a.category === contextCategory ? 0 : 1;
      const bMatch = contextCategory && b.category === contextCategory ? 0 : 1;
      if (aMatch !== bMatch) return aMatch - bMatch;
      return a.sort_order - b.sort_order;
    });
  }, [roleFiltered, activeCategory, contextCategory, query]);

  const handleLaunch = (sc: HelpScenarioSummary) => {
    if (variant === 'compact') {
      setOpen(false);
    }
    startHelpWizard(sc.slug, 0);
  };

  const renderPickerContent = () => (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <div className="relative min-w-[200px] flex-1">
          <Search
            className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted"
            aria-hidden="true"
          />
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Was möchten Sie tun? (z. B. Phase, Serie, DATEV…)"
            aria-label="Szenario suchen"
            data-testid="scenario-picker-search"
            className="min-h-[44px] w-full rounded-md border border-ink-border bg-surface-canvas pl-9 pr-3 text-xs text-ink placeholder:text-ink-muted focus:border-primary-600 focus:outline-none sm:text-sm"
          />
        </div>
      </div>

      <div className="flex flex-wrap gap-1.5" role="tablist" aria-label="Szenario-Kategorie">
        <button
          type="button"
          role="tab"
          aria-selected={activeCategory === 'alle'}
          onClick={() => setActiveCategory('alle')}
          className={`min-h-[36px] rounded-full border px-3 py-1 text-xs font-semibold transition-colors ${
            activeCategory === 'alle'
              ? 'border-primary-600 bg-primary-600 text-primary-contrast'
              : 'border-ink-border bg-surface-canvas text-ink hover:bg-surface-sunken'
          }`}
        >
          Alle ({roleFiltered.length})
        </button>
        {contextCategory && (
          <button
            type="button"
            role="tab"
            aria-selected={activeCategory === 'kontext'}
            onClick={() => setActiveCategory('kontext')}
            className={`inline-flex min-h-[36px] items-center gap-1 rounded-full border px-3 py-1 text-xs font-semibold transition-colors ${
              activeCategory === 'kontext'
                ? 'border-primary-600 bg-primary-600 text-primary-contrast'
                : 'border-primary-600/40 bg-primary-50/70 text-primary-ink hover:bg-primary-100'
            }`}
          >
            <Sparkles className="h-3 w-3" aria-hidden="true" />
            <span>Empfohlen: {categoryLabel(contextCategory)}</span>
          </button>
        )}
        {categories.map((cat) => (
          <button
            key={cat}
            type="button"
            role="tab"
            aria-selected={activeCategory === cat}
            onClick={() => setActiveCategory(cat)}
            className={`min-h-[36px] rounded-full border px-3 py-1 text-xs font-semibold transition-colors ${
              activeCategory === cat
                ? 'border-primary-600 bg-primary-600 text-primary-contrast'
                : 'border-ink-border bg-surface-canvas text-ink hover:bg-surface-sunken'
            }`}
          >
            {categoryLabel(cat)}
          </button>
        ))}
      </div>

      {loading && scenarios.length === 0 ? (
        <div className="rounded-lg border border-ink-border bg-surface-canvas p-4 text-center text-xs text-ink-muted">
          Szenarien werden geladen…
        </div>
      ) : filtered.length === 0 ? (
        <div className="rounded-lg border border-ink-border bg-surface-canvas p-4 text-center text-xs text-ink-muted">
          Keine passenden Assistenten gefunden.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-2.5 md:grid-cols-2">
          {filtered.map((sc) => {
            const minutes = Math.max(1, Math.round((sc.estimated_sec || 120) / 60));
            return (
              <div
                key={sc.id}
                data-testid={`scenario-card-${sc.slug}`}
                className="flex flex-col justify-between gap-2 rounded-lg border border-ink-border bg-surface-canvas p-3 transition-colors hover:border-primary-600/60"
              >
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center justify-between gap-1.5 text-[11px]">
                    <span className="rounded border border-ink-border bg-surface px-1.5 py-0.5 font-semibold text-primary-ink">
                      {categoryLabel(sc.category)}
                    </span>
                    <span className="inline-flex items-center gap-1 text-ink-muted tabular-nums">
                      <Clock className="h-3 w-3" aria-hidden="true" />
                      ca. {minutes} Min.
                      {sc.step_count ? ` · ${sc.step_count} Schritte` : ''}
                    </span>
                  </div>
                  <h3 className="text-sm font-semibold text-ink">{sc.title}</h3>
                  <p className="text-xs leading-relaxed text-ink-muted">{sc.description}</p>
                </div>

                <button
                  type="button"
                  onClick={() => handleLaunch(sc)}
                  data-testid={`scenario-launch-${sc.slug}`}
                  className="inline-flex min-h-[44px] w-full items-center justify-center gap-1.5 rounded-md bg-primary-600 px-3 py-2 text-xs font-semibold text-primary-contrast transition-colors hover:bg-primary-700"
                >
                  <Play className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Schritt-für-Schritt starten</span>
                </button>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );

  if (variant === 'panel') {
    return (
      <section
        aria-labelledby="scenario-picker-heading"
        data-testid="scenario-picker-panel"
        className={`zr-schichtkante-akzent space-y-4 rounded-xl border border-ink-border bg-surface p-5 shadow-sm ${className}`}
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Compass className="h-5 w-5 text-primary-ink" aria-hidden="true" />
            <div>
              <h2 id="scenario-picker-heading" className="text-lg font-bold text-ink">
                Was möchten Sie tun? · Interaktiver Szenario-Assistent
              </h2>
              <p className="text-xs text-ink-muted sm:text-sm">
                Wählen Sie einen Ablauf — der Assistent führt Sie mit Spotlight &amp; Richtungspfeilen live durch die Masken.
              </p>
            </div>
          </div>
        </div>
        {renderPickerContent()}
      </section>
    );
  }

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        data-testid="scenario-picker-trigger"
        title="Was möchten Sie tun? — Szenario-Assistent öffnen"
        aria-label="Was möchten Sie tun? Szenario-Assistent öffnen"
        className={`inline-flex min-h-[44px] shrink-0 items-center gap-1.5 rounded-md border border-ink-strong bg-surface-canvas px-2.5 text-xs font-semibold text-ink transition-colors hover:bg-surface-sunken ${className}`}
      >
        <Compass className="h-4 w-4 shrink-0 text-primary-ink" aria-hidden="true" />
        <span className="hidden lg:inline">{buttonLabel}</span>
      </button>

      {open && (
        <div
          className="fixed inset-0 z-[1440] flex items-start justify-center overflow-y-auto bg-black/45 p-3 pt-12 sm:items-center sm:p-4"
          role="dialog"
          aria-modal="true"
          aria-label="Was möchten Sie tun? Szenario-Assistent"
          data-testid="scenario-picker-dialog"
          onClick={(e) => {
            if (e.target === e.currentTarget) setOpen(false);
          }}
        >
          <div className="max-h-[85dvh] w-full max-w-2xl overflow-y-auto rounded-xl border border-ink-strong bg-surface p-4 shadow-2xl sm:p-5">
            <div className="mb-3 flex items-start justify-between gap-2 border-b border-ink-border pb-3">
              <div className="flex items-center gap-2">
                <Compass className="h-5 w-5 shrink-0 text-primary-ink" aria-hidden="true" />
                <div>
                  <h2 className="text-base font-bold text-ink">
                    Was möchten Sie tun? (Szenario-Assistent)
                  </h2>
                  <p className="text-xs text-ink-muted">
                    Live-Spotlight mit Pfeilen auf die passenden Schaltflächen
                  </p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setOpen(false)}
                aria-label="Szenario-Assistent schließen"
                data-testid="scenario-picker-close"
                className="inline-flex min-h-[36px] min-w-[36px] items-center justify-center rounded-md text-ink-muted hover:bg-surface-sunken hover:text-ink"
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </button>
            </div>
            {renderPickerContent()}
          </div>
        </div>
      )}
    </>
  );
};
