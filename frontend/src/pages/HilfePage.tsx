/**
 * HilfePage
 * Zentrale Hilfe-, Schnellstart-, Rollen-, Compliance- und FAQ-Ansicht (/hilfe).
 * Alle Inhalte stammen aus src/data/helpContent.ts (Single Source of Truth).
 */

import React, { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  BookOpen,
  ChevronDown,
  ChevronUp,
  HelpCircle,
  PlayCircle,
  Search,
  ShieldCheck,
  Users,
  ArrowRight,
} from 'lucide-react';
import { MainLayout } from '../layouts';
import { Card, CardContent, CardHeader, CardTitle } from '../components/common';
import {
  DOMAIN_TOOLTIPS,
  FAQ_ITEMS,
  MODULE_GUIDES,
  ROLE_GUIDES,
} from '../data/helpContent';
import { useModuleFlags } from '../hooks';

export const HilfePage: React.FC = () => {
  const [query, setQuery] = useState('');
  const [openFaqIndex, setOpenFaqIndex] = useState<number | null>(0);
  const { istAktiv } = useModuleFlags();

  const normalizedQuery = query.trim().toLowerCase();

  // Anleitungen zu Modulen, die das Branchen-Preset des Mandanten abschaltet,
  // gehoeren nicht in die Hilfe.
  const sichtbareModule = useMemo(
    () => MODULE_GUIDES.filter((m) => !m.flag || istAktiv(m.flag)),
    [istAktiv],
  );

  const filteredModules = useMemo(() => {
    if (!normalizedQuery) return sichtbareModule;
    return sichtbareModule.filter(
      (m) =>
        m.title.toLowerCase().includes(normalizedQuery) ||
        m.description.toLowerCase().includes(normalizedQuery) ||
        m.steps.some((s) => s.toLowerCase().includes(normalizedQuery))
    );
  }, [normalizedQuery, sichtbareModule]);

  const filteredFaqs = useMemo(() => {
    if (!normalizedQuery) return FAQ_ITEMS;
    return FAQ_ITEMS.filter(
      (f) =>
        f.question.toLowerCase().includes(normalizedQuery) ||
        f.answer.toLowerCase().includes(normalizedQuery)
    );
  }, [normalizedQuery]);

  return (
    <MainLayout>
      <div className="space-y-8">
        {/* Header + Search */}
        <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-ink sm:text-3xl">
              Hilfe & Schnellstart
            </h1>
            <p className="mt-1 text-sm text-ink-muted sm:text-base">
              Rollen, Arbeitsabläufe, gesetzliche Regeln (ArbZG, JArbSchG, GoBD) und häufige Fragen.
            </p>
          </div>
          <div className="relative w-full sm:w-80">
            <Search
              className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted"
              aria-hidden="true"
            />
            <input
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Thema oder Frage suchen..."
              aria-label="Hilfe durchsuchen"
              className="min-h-[44px] w-full rounded-md border border-ink-border bg-surface pl-9 pr-3 text-sm text-ink placeholder:text-ink-muted focus:border-primary-600 focus:outline-none focus:ring-2 focus:ring-primary-100"
            />
          </div>
        </div>

        {/* Rollen-Übersicht */}
        <section aria-labelledby="rollen-heading" className="space-y-3">
          <div className="flex items-center gap-2">
            <Users className="h-5 w-5 text-primary-600" aria-hidden="true" />
            <h2 id="rollen-heading" className="text-lg font-semibold text-ink">
              Rollen & Berechtigungen
            </h2>
          </div>
          <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
            {ROLE_GUIDES.map((item) => (
              <Card key={item.role} className="border border-ink-border bg-surface">
                <CardHeader className="pb-2">
                  <div className="flex items-center justify-between gap-2">
                    <CardTitle className="text-base">{item.role}</CardTitle>
                    <span className="rounded-md border border-ink-border bg-surface-sunken px-2 py-0.5 text-xs font-medium text-ink">
                      {item.badge}
                    </span>
                  </div>
                </CardHeader>
                <CardContent className="space-y-3">
                  <p className="text-sm text-ink-muted">{item.summary}</p>
                  <ul className="space-y-1.5 text-xs text-ink">
                    {item.permissions.map((perm) => (
                      <li key={perm} className="flex items-start gap-2">
                        <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-primary-600" />
                        <span>{perm}</span>
                      </li>
                    ))}
                  </ul>
                </CardContent>
              </Card>
            ))}
          </div>
        </section>

        {/* Compliance-Glossar */}
        <section aria-labelledby="compliance-heading" className="space-y-3">
          <div className="flex items-center gap-2">
            <ShieldCheck className="h-5 w-5 text-primary-600" aria-hidden="true" />
            <h2 id="compliance-heading" className="text-lg font-semibold text-ink">
              Compliance-Regeln auf einen Blick
            </h2>
          </div>
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {Object.entries(DOMAIN_TOOLTIPS).map(([key, item]) => (
              <div
                key={key}
                className="rounded-lg border border-ink-border bg-surface p-4"
              >
                <h3 className="text-sm font-semibold text-ink">{item.title}</h3>
                <p className="mt-1.5 text-sm leading-relaxed text-ink-muted">{item.text}</p>
              </div>
            ))}
          </div>
        </section>

        {/* Video-Anleitungen (echte Walkthroughs aus dem Praxistest) */}
        <section aria-labelledby="video-guides-heading" className="space-y-3" data-testid="hilfe-video-section">
          <div className="flex items-center gap-2">
            <PlayCircle className="h-5 w-5 text-primary-600" aria-hidden="true" />
            <h2 id="video-guides-heading" className="text-lg font-semibold text-ink">
              Video-Anleitungen (Schritt für Schritt)
            </h2>
          </div>
          <p className="text-sm text-ink-muted">
            Alle Arbeitsabläufe direkt aus dem Live-System aufgenommen — vom ersten Einstempeln bis zum kompletten Admin-Ablauf.
          </p>
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {[
              {
                src: '/videos/01-mitarbeiter-stempeln.webm',
                title: '1. Mitarbeiter: Kommen, Pause, Schnellwahl-Stern (★) & Dienstgang',
                desc: 'Einstieg am Smartphone & Desktop: Tagesschicht starten, Schnellwahl-Stern frei belegen, Pause und Dienstgang buchen.',
              },
              {
                src: '/videos/02-auftrag-und-vortag.webm',
                title: '2. Auftragsbezogen buchen, umbuchen & vergessenen Vortag nachholen',
                desc: 'Projektwechsel mitten am Tag, automatisches Auftrag-Ende bei Feierabend und Korrektur eines vergessenen Ausstempelns.',
              },
              {
                src: '/videos/03-kolonne-team-stempeln.webm',
                title: '3. Kolonnenführer: Sammelstempeln, Multikolonne & Anträge prüfen',
                desc: 'Ganze Kolonne gemeinsam einstempeln, einzelne Mitarbeiter abmelden, auf Kolonnen-Auftrag umbuchen und Urlaubs-/Zeitkorrekturen prüfen.',
              },
              {
                src: '/videos/04-admin-komplettablauf.webm',
                title: '4. Admin: Zeitmodell, Schichtplan, Mitarbeiter & Kolonne anlegen',
                desc: 'Kompletter Verwaltungs-Durchlauf: Zeitmodell mit Mitarbeiterzuweisung, Schichtplan, Mitarbeiterverwaltung (/mitarbeiter) und neue Kolonne.',
              },
            ].map((vid) => (
              <Card key={vid.src} className="overflow-hidden border border-ink-border bg-surface">
                <CardHeader className="pb-2">
                  <CardTitle className="text-base">{vid.title}</CardTitle>
                </CardHeader>
                <CardContent className="space-y-2">
                  <p className="text-xs text-ink-muted">{vid.desc}</p>
                  <video
                    controls
                    preload="metadata"
                    playsInline
                    className="aspect-video w-full rounded-md border border-ink-border bg-black"
                  >
                    <source src={vid.src} type="video/webm" />
                  </video>
                </CardContent>
              </Card>
            ))}
          </div>
        </section>

        {/* Modul-Schnellstart */}
        <section aria-labelledby="module-heading" className="space-y-3">
          <div className="flex items-center gap-2">
            <BookOpen className="h-5 w-5 text-primary-600" aria-hidden="true" />
            <h2 id="module-heading" className="text-lg font-semibold text-ink">
              Module & Schritt-für-Schritt-Anleitungen
            </h2>
          </div>

          {filteredModules.length === 0 ? (
            <div className="rounded-lg border border-ink-border bg-surface p-6 text-center text-sm text-ink-muted">
              Keine Modulanleitung für „{query}“ gefunden.
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              {filteredModules.map((mod) => (
                <Card key={mod.route} className="border border-ink-border bg-surface">
                  <CardHeader className="pb-2">
                    <div className="flex items-center justify-between gap-2">
                      <CardTitle className="text-base">{mod.title}</CardTitle>
                      <Link
                        to={mod.route}
                        className="inline-flex items-center gap-1 text-xs font-medium text-primary-600 transition-colors duration-150 hover:text-primary-700"
                      >
                        Öffnen
                        <ArrowRight className="h-3.5 w-3.5" />
                      </Link>
                    </div>
                  </CardHeader>
                  <CardContent className="space-y-3">
                    <p className="text-sm text-ink-muted">{mod.description}</p>
                    <ol className="list-decimal space-y-1 pl-4 text-xs text-ink">
                      {mod.steps.map((step) => (
                        <li key={step}>{step}</li>
                      ))}
                    </ol>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}
        </section>

        {/* FAQ */}
        <section aria-labelledby="faq-heading" className="space-y-3">
          <div className="flex items-center gap-2">
            <HelpCircle className="h-5 w-5 text-primary-600" aria-hidden="true" />
            <h2 id="faq-heading" className="text-lg font-semibold text-ink">
              Häufige Fragen (FAQ)
            </h2>
          </div>

          {filteredFaqs.length === 0 ? (
            <div className="rounded-lg border border-ink-border bg-surface p-6 text-center text-sm text-ink-muted">
              Keine FAQ-Einträge für „{query}“ gefunden.
            </div>
          ) : (
            <div className="divide-y divide-gray-200 rounded-lg border border-ink-border bg-surface">
              {filteredFaqs.map((faq, idx) => {
                const isOpen = openFaqIndex === idx;
                return (
                  <div key={faq.question}>
                    <button
                      type="button"
                      onClick={() => setOpenFaqIndex(isOpen ? null : idx)}
                      aria-expanded={isOpen}
                      className="flex min-h-[44px] w-full items-center justify-between gap-4 px-4 py-3 text-left text-sm font-medium text-ink transition-colors duration-150 hover:bg-surface-sunken focus:outline-none focus:ring-2 focus:ring-inset focus:ring-primary-500"
                    >
                      <span>{faq.question}</span>
                      {isOpen ? (
                        <ChevronUp className="h-4 w-4 shrink-0 text-ink-muted" />
                      ) : (
                        <ChevronDown className="h-4 w-4 shrink-0 text-ink-muted" />
                      )}
                    </button>
                    {isOpen && (
                      <div className="border-t border-ink-border/70 bg-surface-sunken/60 px-4 py-3 text-sm leading-relaxed text-ink">
                        {faq.answer}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </section>
      </div>
    </MainLayout>
  );
};
