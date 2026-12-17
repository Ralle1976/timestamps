/**
 * SchichtplanPage (MS 8 + Stage-2-UX)
 * Klar strukturierter 4-Tab-Workflow statt ueberladener Stapel-Masken:
 * 1) Schichtplan (Raster + Blocker-Hinweise + Zeitraumwahl)
 * 2) Zuordnung & Ausnahme (ArbZG §5/§6 + TzBfG §12 Guards)
 * 3) Zyklen & Stammdaten (Definitionen, Vorlagen-Editor + 14-Tage-Vorschau, Gruppen)
 * 4) §3b-Zuschlaege (minutengenauer Mitternachts-Split fuer Lohn/DATEV)
 */

import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  CalendarRange,
  ChevronLeft,
  ChevronRight,
  Calculator,
  Layers,
  UserCheck,
} from 'lucide-react';
import { MainLayout } from '../layouts';
import {
  PlanGrid,
  ZuordnungForm,
  StammdatenSektion,
  ZuschlaegeTabelle,
} from '../components/schichtplan';
import { Button, LogikCheckBanner } from '../components/common';
import { ScenarioPickerLauncher } from '../components/hilfe';
import { useAuth } from '../hooks';
import { getActiveTeams, getMitarbeiterListe, getTeamMembers, getErrorMessage } from '../services';
import { auditSchichtplan } from '../utils/logikAudit';
import {
  getDefinitionen,
  getGruppen,
  getPlan,
  getZuschlaege,
  getZyklen,
  type PlanResponse,
  type SchichtDefinition,
  type SchichtGruppe,
  type SchichtZyklus,
  type ZuschlagZeile,
} from '../services/schichtplanService';
import { cn } from '../utils';

const SCHICHT_ZOOMS: { tage: number; label: string }[] = [
  { tage: 7, label: '1W' },
  { tage: 14, label: '2W' },
  { tage: 28, label: '4W' },
  { tage: 30, label: 'Monat' },
];

type SchichtplanTab = 'plan' | 'zuordnung' | 'stammdaten' | 'zuschlaege';

function iso(d: Date): string {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

export const SchichtplanPage: React.FC = () => {
  const { isAdmin } = useAuth();
  const [activeTab, setActiveTab] = useState<SchichtplanTab>('plan');
  const [zeitraumTage, setZeitraumTage] = useState<number>(14);
  const [start, setStart] = useState(() => {
    const heute = new Date();
    return new Date(heute.getFullYear(), heute.getMonth(), heute.getDate());
  });
  const [plan, setPlan] = useState<PlanResponse | null>(null);
  const [definitionen, setDefinitionen] = useState<SchichtDefinition[]>([]);
  const [zyklen, setZyklen] = useState<SchichtZyklus[]>([]);
  const [gruppen, setGruppen] = useState<SchichtGruppe[]>([]);
  const [mitarbeiter, setMitarbeiter] = useState<{ id: string; name: string }[]>([]);
  const [mitarbeiterOhneKolonne, setMitarbeiterOhneKolonne] = useState<{ id: string; name: string }[]>([]);
  const [kolonnen, setKolonnen] = useState<{ id: string; name: string }[]>([]);
  const [zuschlaege, setZuschlaege] = useState<ZuschlagZeile[]>([]);
  const [zuschlaegeGeladen, setZuschlaegeGeladen] = useState(false);
  const [error, setError] = useState('');

  const ende = new Date(start);
  ende.setDate(ende.getDate() + zeitraumTage - 1);

  const laden = useCallback(async () => {
    setError('');
    try {
      const von = iso(start);
      const bis = iso(ende);
      const [planData, defs, zyk, grps] = await Promise.all([
        getPlan(von, bis),
        getDefinitionen(),
        getZyklen(),
        getGruppen(),
      ]);
      setPlan(planData);
      setDefinitionen(defs);
      setZyklen(zyk);
      setGruppen(grps);
      const teams = await getActiveTeams();
      setKolonnen(teams.map((t) => ({ id: t.id, name: t.name })));
      const liste: { id: string; name: string }[] = [];
      for (const team of teams) {
        try {
          const mitglieder = await getTeamMembers(team.id);
          for (const m of mitglieder) {
            const id = m.mitarbeiter_id ?? m.id;
            if (id && !liste.some((x) => x.id === id)) {
              liste.push({ id, name: m.name ?? id.slice(0, 8) });
            }
          }
        } catch {
          // Kolonne ohne Mitgliederlistenzugriff überspringen
        }
      }
      setMitarbeiter(liste);
      if (isAdmin) {
        try {
          const alleMa = await getMitarbeiterListe(false);
          setMitarbeiterOhneKolonne(
            alleMa
              .filter((emp) => !emp.kolonne_id && !liste.some((x) => x.id === emp.id))
              .map((emp) => ({ id: emp.id, name: emp.name })),
          );
        } catch {
          setMitarbeiterOhneKolonne([]);
        }
      } else {
        setMitarbeiterOhneKolonne([]);
      }
    } catch (err) {
      setError(getErrorMessage(err));
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [iso(start), iso(ende)]);

  useEffect(() => {
    void laden();
  }, [laden]);

  async function ladeZuschlaege() {
    setError('');
    try {
      const response = await getZuschlaege(iso(start), iso(ende));
      setZuschlaege(response.zeilen);
      setZuschlaegeGeladen(true);
      setActiveTab('zuschlaege');
    } catch (err) {
      setError(getErrorMessage(err));
    }
  }

  const periodeLabel = `${new Intl.DateTimeFormat('de-DE', { day: '2-digit', month: '2-digit' }).format(start)} – ${new Intl.DateTimeFormat('de-DE', { day: '2-digit', month: '2-digit', year: 'numeric' }).format(ende)}`;
  const blocker = plan?.blocker ?? [];
  const logikFindings = auditSchichtplan({
    definitionen,
    zyklen,
    gruppen,
    plan,
    kolonnen,
    mitarbeiterOhneKolonne,
  });

  const tabs: { id: SchichtplanTab; label: string; icon: React.ComponentType<{ className?: string }>; adminOnly?: boolean }[] = [
    { id: 'plan', label: 'Schichtraster', icon: CalendarRange },
    { id: 'zuordnung', label: 'Zuordnung & Ausnahme', icon: UserCheck, adminOnly: true },
    { id: 'stammdaten', label: 'Zyklen & Vorlagen', icon: Layers },
    { id: 'zuschlaege', label: '§3b-Zuschläge', icon: Calculator, adminOnly: true },
  ];

  const sichtbareTabs = tabs.filter((t) => !t.adminOnly || isAdmin);

  return (
    <MainLayout>
      <div className="space-y-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight text-ink sm:text-3xl">Schichtplan</h1>
            <p className="mt-1 text-sm text-ink-muted sm:text-base">
              Zyklus-Vorlagen mit Konfliktprüfung, Schichtraster, ArbZG-Schutzregeln und §3b-Zuschläge.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div
              role="group"
              aria-label="Schichtplan Zeitraum"
              className="inline-flex overflow-hidden rounded-md border border-ink-border bg-surface"
            >
              {SCHICHT_ZOOMS.map((z) => (
                <button
                  key={z.tage}
                  type="button"
                  onClick={() => setZeitraumTage(z.tage)}
                  aria-pressed={zeitraumTage === z.tage}
                  className={cn(
                    'min-h-[44px] px-2.5 py-1 text-xs font-semibold transition-colors duration-150',
                    zeitraumTage === z.tage
                      ? 'bg-primary-600 text-white'
                      : 'text-ink hover:bg-surface-sunken'
                  )}
                >
                  {z.label}
                </button>
              ))}
            </div>
            <button
              type="button"
              onClick={() => setStart(new Date(start.getFullYear(), start.getMonth(), start.getDate() - zeitraumTage))}
              className="inline-flex min-h-[44px] min-w-[44px] items-center justify-center rounded-md border border-ink-strong bg-surface text-ink transition-colors duration-150 hover:bg-surface-sunken"
              aria-label={`${zeitraumTage} Tage zurück`}
            >
              <ChevronLeft className="h-4 w-4" aria-hidden="true" />
            </button>
            <span className="min-w-[11rem] text-center text-sm font-semibold tabular-nums text-ink">
              {periodeLabel}
            </span>
            <button
              type="button"
              onClick={() => setStart(new Date(start.getFullYear(), start.getMonth(), start.getDate() + zeitraumTage))}
              className="inline-flex min-h-[44px] min-w-[44px] items-center justify-center rounded-md border border-ink-strong bg-surface text-ink transition-colors duration-150 hover:bg-surface-sunken"
              aria-label={`${zeitraumTage} Tage vor`}
            >
              <ChevronRight className="h-4 w-4" aria-hidden="true" />
            </button>
            <Button
              type="button"
              variant="secondary"
              size="sm"
              onClick={() => setStart(new Date(new Date().getFullYear(), new Date().getMonth(), new Date().getDate()))}
            >
              Heute
            </Button>
            <ScenarioPickerLauncher variant="compact" initialCategory="planer" buttonLabel="Assistent" />
          </div>
        </div>

        {/* Klare Tab-Leiste statt überladener Stapel-Masken */}
        <div
          role="tablist"
          aria-label="Schichtplan-Bereiche"
          data-testid="schichtplan-tabs"
          className="flex flex-wrap gap-1.5 border-b border-ink-border pb-2"
        >
          {sichtbareTabs.map((tab) => {
            const Icon = tab.icon;
            const aktiv = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                role="tab"
                data-testid={`schichtplan-tab-${tab.id}`}
                aria-selected={aktiv}
                onClick={() => {
                  if (tab.id === 'zuschlaege') {
                    void ladeZuschlaege();
                  } else {
                    setActiveTab(tab.id);
                  }
                }}
                className={cn(
                  'inline-flex min-h-[44px] items-center gap-2 rounded-md px-3.5 py-2 text-sm font-medium transition-colors duration-150',
                  aktiv
                    ? 'bg-primary-600 text-white'
                    : 'border border-ink-border bg-surface text-ink hover:bg-surface-sunken'
                )}
              >
                <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span>{tab.label}</span>
              </button>
            );
          })}
        </div>

        {error && (
          <div
            role="alert"
            className="rounded-lg border border-danger-600/30 bg-danger-50 px-4 py-3 text-sm text-danger-600"
          >
            {error}
          </div>
        )}

        {blocker.length > 0 && (
          <div
            role="status"
            className="zr-schichtkante-pause rounded-lg border border-warning-600/30 bg-warning-50 px-4 py-3 text-sm text-ink"
          >
            <div className="flex items-center gap-2 font-semibold text-warning-600">
              <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>Hinweise im Schichtplan ({blocker.length})</span>
            </div>
            <ul className="mt-1.5 space-y-1 text-xs text-ink-muted">
              {blocker.map((b, i) => (
                <li key={`${b.fehler_code}-${i}`}>
                  <strong className="text-ink">{b.name}:</strong> {b.hinweis}
                </li>
              ))}
            </ul>
          </div>
        )}

        <LogikCheckBanner
          findings={logikFindings}
          onAction={(actionId) => {
            if (actionId === 'goto-stammdaten') {
              setActiveTab('stammdaten');
            } else if (actionId.startsWith('jump-date:')) {
              const isoStr = actionId.slice('jump-date:'.length);
              const parsed = new Date(`${isoStr}T00:00:00`);
              if (!Number.isNaN(parsed.getTime())) {
                setStart(new Date(parsed.getFullYear(), parsed.getMonth(), parsed.getDate()));
              }
            }
          }}
        />

        <div data-testid="schichtplan-inhalt">
        {activeTab === 'plan' && (
          <div className="space-y-4">
            {plan && (
              <p className="text-xs text-ink-muted">
                Beginn-Tag-Prinzip (Arbeitszeitkonto):{' '}
                <strong className="text-ink">
                  {plan.beginntag_prinzip === 'kalendertag' ? 'Kalendertag' : 'Schichtbeginn'}
                </strong>{' '}
                — der §3b-Steuer-Split ist immer minutengenau.
              </p>
            )}
            {plan && <PlanGrid plan={plan} definitionen={definitionen} />}
          </div>
        )}

        {activeTab === 'zuordnung' && isAdmin && (
          <section aria-label="Zuordnung" className="rounded-lg border border-ink-border bg-surface p-5">
            <h2 className="mb-1 text-lg font-semibold text-ink">Manuelle Zuordnung &amp; Ausnahme</h2>
            <p className="mb-4 text-sm text-ink-muted">
              Jede Einzelzuordnung wird serverseitig gegen ArbZG §5 (11 h Ruhezeit), ArbZG §6 und
              TzBfG §12 (4-Tage-Frist) geprüft.
            </p>
            {mitarbeiter.length > 0 && definitionen.length > 0 ? (
              <ZuordnungForm
                mitarbeiter={mitarbeiter}
                mitarbeiterOhneKolonne={mitarbeiterOhneKolonne}
                definitionen={definitionen}
                defaultDatum={iso(start)}
                onSaved={laden}
                isAdmin={isAdmin}
              />
            ) : (
              <p className="text-sm text-ink-muted">
                Für manuelle Zuordnungen werden mindestens eine Schicht-Definition und zugeordnete
                Kolonnen-Mitarbeiter benötigt.
              </p>
            )}
          </section>
        )}

        {activeTab === 'stammdaten' && (
          <StammdatenSektion
            definitionen={definitionen}
            zyklen={zyklen}
            gruppen={gruppen}
            kolonnen={kolonnen}
            isAdmin={isAdmin}
            onStammdatenChanged={laden}
          />
        )}

        {activeTab === 'zuschlaege' && isAdmin && (
          <section aria-label="Zuschläge" className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-lg font-semibold text-ink">
                §3b-EStG-Zuschläge ({periodeLabel})
              </h2>
              <Button type="button" variant="secondary" size="sm" onClick={() => void ladeZuschlaege()}>
                <Calculator className="mr-1.5 h-4 w-4" aria-hidden="true" />
                Neu berechnen
              </Button>
            </div>
            {zuschlaegeGeladen ? (
              <ZuschlaegeTabelle zeilen={zuschlaege} />
            ) : (
              <p className="text-sm text-ink-muted">Zuschläge werden geladen…</p>
            )}
          </section>
        )}
        </div>
      </div>
    </MainLayout>
  );
};
