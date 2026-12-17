/**
 * LandingPillars — the four product modules of the landing page ("Vier tragende Module").
 * The cards open their area of the demo; the page owns the opening state.
 */

import React from 'react';
import { ArrowRight, Boxes, Layers, ShieldCheck, Users } from 'lucide-react';
import type { DemoRolle } from '../../services';

interface LandingPillarsProps {
  openingKey: string | null;
  onOpen: (key: string, demoRolle: DemoRolle, targetRoute: string) => void;
}

export const LandingPillars: React.FC<LandingPillarsProps> = ({ openingKey, onOpen }) => (
    <section id="funktionen" className="mx-auto max-w-6xl px-4 py-10">
      <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-ink sm:text-2xl">
            Vier tragende Module — technisch im Code verifiziert
          </h2>
          <p className="text-sm text-ink-muted">
            Keine unvalidierten Versprechen: Jedes Modul verweist auf überprüfbare Endpunkte,
            Tests oder öffentliche Dokumentation.
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-12">
        <article className="flex flex-col justify-between rounded-xl border border-ink-border bg-surface p-4 md:col-span-7">
          <div>
            <Users className="h-5 w-5 text-primary-ink" aria-hidden="true" />
            <h3 className="mt-2 text-sm font-bold text-ink">Erfassung &amp; Kolonnen</h3>
            <p className="mt-1 text-xs leading-relaxed text-ink-muted">
              Mitarbeiter, Monteure, Kolonnen &amp; Terminal-Kiosk. Funktioniert auch im
              Funkloch auf der Baustelle und prüft Pausen sowie Jugendschutz automatisch.
            </p>
          </div>
          <button
            type="button"
            data-testid="landing-pillar-erfassung"
            disabled={openingKey !== null}
            onClick={() =>
              void onOpen('pillar-erfassung', 'mitarbeiter', '/dashboard?modus=kommen_gehen')
            }
            className="mt-3 inline-flex min-h-[36px] items-center gap-1 self-start text-xs font-semibold text-primary-ink hover:underline disabled:opacity-60"
          >
            <span>
              {openingKey === 'pillar-erfassung'
                ? 'Demo-Rolle wird geöffnet…'
                : 'Stempeluhr direkt öffnen'}
            </span>
            <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        </article>

        <article className="flex flex-col justify-between rounded-xl border border-ink-border bg-surface p-4 md:col-span-5">
          <div>
            <Layers className="h-5 w-5 text-primary-ink" aria-hidden="true" />
            <h3 className="mt-2 text-sm font-bold text-ink">Einsatz- &amp; Ressourcenplaner</h3>
            <p className="mt-1 text-xs leading-relaxed text-ink-muted">
              Plantafel für Mitarbeiter, Kolonnen, Fahrzeuge und Maschinen mit Wochen- bis
              Quartalsblick, Konfliktwarnung und Aushang-Druck.
            </p>
          </div>
          <button
            type="button"
            data-testid="landing-pillar-planer"
            disabled={openingKey !== null}
            onClick={() => void onOpen('pillar-planer', 'admin', '/planer')}
            className="mt-3 inline-flex min-h-[36px] items-center gap-1 self-start text-xs font-semibold text-primary-ink hover:underline disabled:opacity-60"
          >
            <span>
              {openingKey === 'pillar-planer'
                ? 'Demo-Rolle wird geöffnet…'
                : 'Einsatzplaner direkt öffnen'}
            </span>
            <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        </article>

        <article className="flex flex-col justify-between rounded-xl border border-ink-border bg-surface p-4 md:col-span-5">
          <div>
            <Boxes className="h-5 w-5 text-primary-ink" aria-hidden="true" />
            <h3 className="mt-2 text-sm font-bold text-ink">3D-Leitstand &amp; Live-KPIs</h3>
            <p className="mt-1 text-xs leading-relaxed text-ink-muted">
              Räumliche Tagesübersicht (/cockpit/vr) mit Live-Kennzahlen und 3D-Statusansicht —
              direkt im Browser oder optional mit VR-Brille.
            </p>
          </div>
          <button
            type="button"
            data-testid="landing-pillar-vr"
            disabled={openingKey !== null}
            onClick={() => void onOpen('pillar-vr', 'admin', '/cockpit/vr')}
            className="mt-3 inline-flex min-h-[36px] items-center gap-1 self-start text-xs font-semibold text-primary-ink hover:underline disabled:opacity-60"
          >
            <span>
              {openingKey === 'pillar-vr'
                ? 'Demo-Rolle wird geöffnet…'
                : '3D-Leitstand direkt öffnen'}
            </span>
            <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        </article>

        <article className="flex flex-col justify-between rounded-xl border border-ink-border bg-surface p-4 md:col-span-7">
          <div>
            <ShieldCheck className="h-5 w-5 text-primary-ink" aria-hidden="true" />
            <h3 className="mt-2 text-sm font-bold text-ink">GoBD-Abschluss &amp; DATEV</h3>
            <p className="mt-1 text-xs leading-relaxed text-ink-muted">
              3-Stufen-Monatsabschluss, lückenlose Änderungshistorie, Reisekosten-Rechner und
              fertige Exporte für DATEV LODAS, LuG &amp; Lexware.
            </p>
          </div>
          <div className="mt-3 flex flex-wrap items-center gap-3 text-xs font-semibold">
            <button
              type="button"
              data-testid="landing-pillar-audit"
              disabled={openingKey !== null}
              onClick={() => void onOpen('pillar-audit', 'admin', '/audit')}
              className="inline-flex min-h-[36px] items-center gap-1 text-primary-ink hover:underline disabled:opacity-60"
            >
              <span>
                {openingKey === 'pillar-audit'
                  ? 'Demo-Rolle wird geöffnet…'
                  : 'GoBD-Audit öffnen'}
              </span>
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
            <a href="/api-sandbox/" className="text-ink-muted hover:text-ink hover:underline">
              Schnittstellen-Test →
            </a>
          </div>
        </article>
      </div>
    </section>
);
