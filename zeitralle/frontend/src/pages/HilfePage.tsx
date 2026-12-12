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
            <h1 className="text-2xl font-bold tracking-tight text-gray-900 sm:text-3xl">
              Hilfe & Schnellstart
            </h1>
            <p className="mt-1 text-sm text-gray-600 sm:text-base">
              Rollen, Arbeitsabläufe, gesetzliche Regeln (ArbZG, JArbSchG, GoBD) und häufige Fragen.
            </p>
          </div>
          <div className="relative w-full sm:w-80">
            <Search
              className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-gray-400"
              aria-hidden="true"
            />
            <input
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Thema oder Frage suchen..."
              aria-label="Hilfe durchsuchen"
              className="min-h-[44px] w-full rounded-md border border-gray-300 bg-white pl-9 pr-3 text-sm text-gray-900 placeholder:text-gray-400 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-100"
            />
          </div>
        </div>

        {/* Rollen-Übersicht */}
        <section aria-labelledby="rollen-heading" className="space-y-3">
          <div className="flex items-center gap-2">
            <Users className="h-5 w-5 text-blue-600" aria-hidden="true" />
            <h2 id="rollen-heading" className="text-lg font-semibold text-gray-900">
              Rollen & Berechtigungen
            </h2>
          </div>
          <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
            {ROLE_GUIDES.map((item) => (
              <Card key={item.role} className="border border-gray-200 bg-white">
                <CardHeader className="pb-2">
                  <div className="flex items-center justify-between gap-2">
                    <CardTitle className="text-base">{item.role}</CardTitle>
                    <span className="rounded-md border border-gray-200 bg-gray-50 px-2 py-0.5 text-xs font-medium text-gray-700">
                      {item.badge}
                    </span>
                  </div>
                </CardHeader>
                <CardContent className="space-y-3">
                  <p className="text-sm text-gray-600">{item.summary}</p>
                  <ul className="space-y-1.5 text-xs text-gray-700">
                    {item.permissions.map((perm) => (
                      <li key={perm} className="flex items-start gap-2">
                        <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-blue-600" />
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
            <ShieldCheck className="h-5 w-5 text-blue-600" aria-hidden="true" />
            <h2 id="compliance-heading" className="text-lg font-semibold text-gray-900">
              Compliance-Regeln auf einen Blick
            </h2>
          </div>
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {Object.entries(DOMAIN_TOOLTIPS).map(([key, item]) => (
              <div
                key={key}
                className="rounded-lg border border-gray-200 bg-white p-4"
              >
                <h3 className="text-sm font-semibold text-gray-900">{item.title}</h3>
                <p className="mt-1.5 text-sm leading-relaxed text-gray-600">{item.text}</p>
              </div>
            ))}
          </div>
        </section>

        {/* Modul-Schnellstart */}
        <section aria-labelledby="module-heading" className="space-y-3">
          <div className="flex items-center gap-2">
            <BookOpen className="h-5 w-5 text-blue-600" aria-hidden="true" />
            <h2 id="module-heading" className="text-lg font-semibold text-gray-900">
              Module & Schritt-für-Schritt-Anleitungen
            </h2>
          </div>

          {filteredModules.length === 0 ? (
            <div className="rounded-lg border border-gray-200 bg-white p-6 text-center text-sm text-gray-500">
              Keine Modulanleitung für „{query}“ gefunden.
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              {filteredModules.map((mod) => (
                <Card key={mod.route} className="border border-gray-200 bg-white">
                  <CardHeader className="pb-2">
                    <div className="flex items-center justify-between gap-2">
                      <CardTitle className="text-base">{mod.title}</CardTitle>
                      <Link
                        to={mod.route}
                        className="inline-flex items-center gap-1 text-xs font-medium text-blue-600 transition-colors duration-150 hover:text-blue-700"
                      >
                        Öffnen
                        <ArrowRight className="h-3.5 w-3.5" />
                      </Link>
                    </div>
                  </CardHeader>
                  <CardContent className="space-y-3">
                    <p className="text-sm text-gray-600">{mod.description}</p>
                    <ol className="list-decimal space-y-1 pl-4 text-xs text-gray-700">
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
            <HelpCircle className="h-5 w-5 text-blue-600" aria-hidden="true" />
            <h2 id="faq-heading" className="text-lg font-semibold text-gray-900">
              Häufige Fragen (FAQ)
            </h2>
          </div>

          {filteredFaqs.length === 0 ? (
            <div className="rounded-lg border border-gray-200 bg-white p-6 text-center text-sm text-gray-500">
              Keine FAQ-Einträge für „{query}“ gefunden.
            </div>
          ) : (
            <div className="divide-y divide-gray-200 rounded-lg border border-gray-200 bg-white">
              {filteredFaqs.map((faq, idx) => {
                const isOpen = openFaqIndex === idx;
                return (
                  <div key={faq.question}>
                    <button
                      type="button"
                      onClick={() => setOpenFaqIndex(isOpen ? null : idx)}
                      aria-expanded={isOpen}
                      className="flex min-h-[44px] w-full items-center justify-between gap-4 px-4 py-3 text-left text-sm font-medium text-gray-900 transition-colors duration-150 hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-inset focus:ring-blue-500"
                    >
                      <span>{faq.question}</span>
                      {isOpen ? (
                        <ChevronUp className="h-4 w-4 shrink-0 text-gray-500" />
                      ) : (
                        <ChevronDown className="h-4 w-4 shrink-0 text-gray-500" />
                      )}
                    </button>
                    {isOpen && (
                      <div className="border-t border-gray-100 bg-gray-50/60 px-4 py-3 text-sm leading-relaxed text-gray-700">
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
