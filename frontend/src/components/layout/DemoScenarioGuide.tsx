/**
 * DemoScenarioGuide — Gefuehrtes 1:1 Szenario-Tutorial ("Was willst du jetzt testen?")
 *
 * Bietet 5 echte Praxis-Szenarien (Mitarbeiter, Auftrag, Kolonne, Vergessenes Ausstempeln,
 * Admin A-Z) als schrittweise, nicht-blockierende Live-Begleitung mit Ziel-Links,
 * Schritt-Abhaken und 1-Klick-Simulation fuer vergessenes Ausstempeln vom Vortag.
 */
import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  CheckCircle2,
  ChevronRight,
  Circle,
  Compass,
  Play,
  PlayCircle,
  RotateCcw,
  X,
} from 'lucide-react';
import toast from 'react-hot-toast';
import { simulateForgottenClockout, getErrorMessage, type DemoRolle } from '../../services';
import { useAuth } from '../../hooks';
import {
  DEMO_SCENARIO_EVENT,
  DEMO_TOUR_DISMISS_EVENT,
  needsDemoRoleSwitch,
  useIsDemoMode,
} from './demoUtils';

interface ScenarioStep {
  title: string;
  detail: string;
  route?: string;
  actionLabel?: string;
  targetSelector?: string;
}

interface ScenarioDef {
  id: string;
  title: string;
  roleHint: string;
  demoRolle: DemoRolle;
  summary: string;
  steps: ScenarioStep[];
}

const SCENARIOS: ScenarioDef[] = [
  {
    id: 'mitarbeiter',
    title: '1. Mitarbeiter-Tag (Kommen → Pause → Dienstgang → Feierabend)',
    roleHint: 'Empfohlen: Mitarbeiter (Lukas Becker)',
    demoRolle: 'mitarbeiter',
    summary: 'Der klassische Arbeitstag am Smartphone oder Desktop inklusive Schnellwahl-Sternchen (★).',
    steps: [
      {
        title: 'Arbeit starten (Kommen)',
        detail: 'Tippen Sie auf „Arbeit starten (Kommen)“ oder unten rechts auf das ★-Sternchen.',
        route: '/dashboard?modus=zeit',
        actionLabel: 'Zur Stempeluhr',
        targetSelector: '[data-tour="stamp-panel"]',
      },
      {
        title: 'Pause & Dienstgang testen',
        detail: 'Buchen Sie „Pause starten“ / „Pause beenden“ oder nutzen Sie „Dienstgang“ für Behörden-/Materialfahrt.',
        route: '/dashboard?modus=zeit',
        actionLabel: 'Stempeluhr fokussieren',
        targetSelector: '[data-tour="stamp-panel"]',
      },
      {
        title: 'Feierabend (Gehen) & Tagesnachweis prüfen',
        detail: 'Mit „Feierabend (Gehen)“ schließen Sie die Schicht ab (aktive Auftragsbuchungen enden gleich mit).',
        route: '/time-tracking',
        actionLabel: 'Zur Stempelhistorie',
      },
    ],
  },
  {
    id: 'auftrag',
    title: '2. Auftragsbezogen arbeiten & 1-Klick-Umstempeln',
    roleHint: 'Empfohlen: Mitarbeiter oder Kolonnenführer',
    demoRolle: 'mitarbeiter_auftrag',
    summary: 'Direkt auf eine Baustelle stempeln, nahtlos zwischen Aufträgen wechseln und Fahrtkosten/VMA erfassen.',
    steps: [
      {
        title: 'Zum Reiter „Auftragsbezogen“ wechseln',
        detail: 'Schalten Sie auf „Auftragsbezogen (Auftrag starten)“ um und wählen Sie „Neubau Kita Sonnenblume“.',
        route: '/dashboard?modus=auftrag',
        actionLabel: 'Auftrags-Stempeluhr öffnen',
      },
      {
        title: '1-Klick-Umstempeln ausprobieren',
        detail: 'Tippen Sie im laufenden Einsatz auf einen zweiten Auftrag („Sanierung Hauptstraße 12“) — der alte endet exakt nahtlos.',
      },
      {
        title: 'Außendienst (Fahrt, Kilometer & VMA) + Bauakte ansehen',
        detail: 'Tragen Sie Fahrzeit/Kilometer direkt unter der laufenden Buchung ein oder öffnen Sie die Auftrags-Bauakte.',
        route: '/auftraege',
        actionLabel: 'Bauakte & Aufträge',
      },
    ],
  },
  {
    id: 'kolonne',
    title: '3. Kolonne führen (Team einstempeln, umbuchen, Feierabend)',
    roleHint: 'Rolle: Kolonnenführer (Markus Weber)',
    demoRolle: 'kolonnenfuehrer',
    summary: 'Als Kolonnenführer die Mannschaft gemeinsam einstempeln, auf einen Auftrag buchen und gezielt einzeln oder komplett in Feierabend schicken.',
    steps: [
      {
        title: 'Als Kolonnenführer anmelden',
        detail: 'Nutzen Sie oben im Banner den 1-Klick-Wechsel auf „Kolonnenführer“.',
      },
      {
        title: 'Mannschaft geschlossen einstempeln',
        detail: 'Im Bereich „Kolonne geschlossen stempeln“ unter /teams (oder Dashboard) Mitglieder anhaken → „Auswahl einstempeln“.',
        route: '/teams',
        actionLabel: 'Zur Kolonnen-Steuerung',
      },
      {
        title: 'Kolonne auf Auftrag umbuchen (Kolonne / Multikolonne)',
        detail: 'Unter Auftragsbuchung „Kolonne“ oder „Multikolonne“ wählen und Auftrag anklicken.',
        route: '/dashboard?modus=auftrag',
        actionLabel: 'Auftrags-Stempeluhr öffnen',
      },
      {
        title: 'Einzelnen Mitarbeiter, ganze Kolonne & sich selbst abmelden',
        detail: 'Pro Zeile „Einzeln Feierabend“ testen, danach „Ganze Kolonne Feierabend“ und zuletzt im Header für sich selbst „Feierabend“ klicken.',
        route: '/teams',
        actionLabel: 'Zu den Kolonnen',
      },
    ],
  },
  {
    id: 'vortag',
    title: '4. Vergessenes Ausstempeln vom Vortag nachholen',
    roleHint: 'Rolle: Mitarbeiter oder Kolonnenführer',
    demoRolle: 'mitarbeiter',
    summary: 'Simuliert ein offenes „Kommen“ von gestern ohne „Gehen“ — die App erkennt es automatisch und führt Sie zum Nachholen.',
    steps: [
      {
        title: 'Vortag-Vergessen simulieren & Warnbanner sehen',
        detail: 'Klicken Sie unten auf „Vortag simulieren“ — auf der Stempel-Seite erscheint sofort das Nachhol-Banner.',
        route: '/dashboard?modus=zeit',
        actionLabel: 'Zur Stempeluhr',
        targetSelector: '[data-tour="stamp-panel"]',
      },
      {
        title: 'Nachbearbeitung / Feierabend nachtragen',
        detail: 'Über den Button im Warnbanner gelangen Sie direkt in „Anträge → Zeit / Pause nachbearbeiten“, reichen den fehlenden Feierabend ein und prüfen ihn als Admin in der Inbox.',
        route: '/antraege?tab=zeit',
        actionLabel: 'Zur Nachbearbeitung',
      },
    ],
  },
  {
    id: 'admin',
    title: '5. Admin von A–Z (Zeitmodell → Schichtplan → Mitarbeiter → Kolonne)',
    roleHint: 'Rolle: Admin (Sabine Mustermann)',
    demoRolle: 'admin',
    summary: 'Das komplette Backoffice-Setup ohne versteckte IDs oder Datenbankeingriffe.',
    steps: [
      {
        title: 'Zeitmodell anlegen & Mitarbeiter zuweisen',
        detail: 'Unter „Zeitmodelle & Regeln“ Wochen-/Gleitzeit-Regeln anlegen und per Namensliste zuweisen.',
        route: '/zeitmodelle',
        actionLabel: 'Zeitmodelle öffnen',
      },
      {
        title: 'Mitarbeiter & Rollen (Kolonnenführer definieren)',
        detail: 'Unter „Mitarbeiter & Rollen“ neue Personen anlegen, die Rolle „Kolonnenführer“ setzen und die Haupt-Kolonne wählen.',
        route: '/mitarbeiter',
        actionLabel: 'Mitarbeiter & Rollen',
      },
      {
        title: 'Kolonnen-Mitglieder verwalten & Schichtplan prüfen',
        detail: 'Unter „Kolonnen“ weitere Mitglieder per Dropdown hinzufügen und anschließend im „Schichtplan“ verplanen.',
        route: '/schichtplan',
        actionLabel: 'Schichtplan öffnen',
      },
    ],
  },
];

export const DemoScenarioGuide: React.FC = () => {
  const { user, isAuthenticated, canStampTime, isAdmin, demoLogin } = useAuth();
  const demoMode = useIsDemoMode();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [doneSteps, setDoneSteps] = useState<Record<string, boolean>>({});
  const [simBusy, setSimBusy] = useState(false);

  useEffect(() => {
    const handler = (ev: Event) => {
      const custom = ev as CustomEvent<{ scenarioId?: string }>;
      setOpen(true);
      if (custom.detail?.scenarioId) setActiveId(custom.detail.scenarioId);
    };
    window.addEventListener(DEMO_SCENARIO_EVENT, handler);
    return () => window.removeEventListener(DEMO_SCENARIO_EVENT, handler);
  }, []);

  const openScenarioTarget = async (
    route: string,
    targetSelector?: string,
    targetRolle?: DemoRolle
  ) => {
    if (typeof window !== 'undefined') {
      window.dispatchEvent(new CustomEvent(DEMO_TOUR_DISMISS_EVENT));
      if (window.innerWidth < 768) {
        setOpen(false);
      }
    }
    if (demoMode && !isAuthenticated && route.startsWith('/hilfe')) {
      navigate('/demo-videos');
      return;
    }
    if (demoMode && targetRolle) {
      const authUser = isAuthenticated ? user : null;
      if (needsDemoRoleSwitch(authUser, canStampTime, targetRolle)) {
        try {
          await demoLogin(targetRolle);
          if (typeof window !== 'undefined') {
            window.dispatchEvent(new CustomEvent('timestamps:sandbox-changed'));
          }
        } catch (err) {
          toast.error(getErrorMessage(err));
          return;
        }
      }
    }
    navigate(route);
    if (typeof window !== 'undefined') {
      window.setTimeout(() => {
        const sel = targetSelector || (route.startsWith('/dashboard') ? '[data-tour="stamp-panel"]' : null);
        if (!sel) return;
        const el = document.querySelector<HTMLElement>(sel);
        if (!el) return;
        el.scrollIntoView({ behavior: 'smooth', block: 'center' });
        el.classList.add('ring-4', 'ring-primary-500/70', 'transition-shadow');
        window.setTimeout(() => {
          el.classList.remove('ring-4', 'ring-primary-500/70');
        }, 1800);
      }, 120);
    }
  };

  if (!open) return null;

  const active = SCENARIOS.find((s) => s.id === activeId) ?? null;

  const toggleDone = (scenarioId: string, idx: number) => {
    const k = `${scenarioId}:${idx}`;
    setDoneSteps((prev) => ({ ...prev, [k]: !prev[k] }));
  };

  const handleSimForgotten = async () => {
    if (!canStampTime || isAdmin) {
      toast.error('Bitte zuerst als Mitarbeiter oder Kolonnenführer anmelden.');
      return;
    }
    setSimBusy(true);
    try {
      const res = await simulateForgottenClockout();
      toast.success(res.hinweis);
      window.dispatchEvent(new CustomEvent('timestamps:sandbox-changed'));
      navigate('/dashboard');
      window.location.reload();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setSimBusy(false);
    }
  };

  return (
    <aside
      role="dialog"
      aria-label="Interaktives Szenario-Tutorial"
      data-testid="demo-scenario-guide"
      className="fixed bottom-20 start-3 z-50 max-h-[75dvh] w-[min(94vw,420px)] overflow-y-auto rounded-xl border border-ink-strong bg-surface p-4 shadow-2xl md:bottom-6 md:start-6"
    >
      <div className="flex items-start justify-between gap-2 border-b border-ink-border pb-2.5">
        <div className="flex items-center gap-2">
          <Compass className="h-5 w-5 shrink-0 text-primary-600" aria-hidden="true" />
          <div>
            <h2 className="text-sm font-bold text-ink">
              {active ? active.title : 'Was willst du jetzt in der Demo testen?'}
            </h2>
            <p className="text-[11px] text-ink-muted">
              {active ? active.roleHint : 'Szenario wählen — Schritt für Schritt live durchführen'}
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={() => setOpen(false)}
          aria-label="Szenario-Guide schließen"
          className="inline-flex min-h-[36px] min-w-[36px] items-center justify-center rounded text-ink-muted hover:bg-surface-sunken"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      {!active ? (
        <div className="mt-3 space-y-2">
          <button
            type="button"
            onClick={() => void openScenarioTarget('/hilfe#video-guides-heading')}
            data-testid="scenario-guide-videos-btn"
            className="flex w-full items-center justify-between gap-2 rounded-lg border border-primary-600/40 bg-primary-50/70 px-3 py-2 text-start text-xs font-semibold text-primary-700 transition-colors hover:bg-primary-100"
          >
            <span className="inline-flex items-center gap-2">
              <PlayCircle className="h-4 w-4 shrink-0 text-primary-600" />
              <span>Walkthrough-Videos direkt ansehen (/hilfe)</span>
            </span>
            <ChevronRight className="h-4 w-4 shrink-0 text-primary-600" />
          </button>
          {SCENARIOS.map((sc) => (
            <button
              key={sc.id}
              type="button"
              onClick={() => setActiveId(sc.id)}
              data-testid={`scenario-pick-${sc.id}`}
              className="flex w-full items-center justify-between gap-2 rounded-lg border border-ink-border bg-surface-canvas px-3 py-2.5 text-start transition-colors hover:border-primary-600 hover:bg-primary-50/40"
            >
              <div className="min-w-0">
                <div className="text-xs font-semibold text-ink">{sc.title}</div>
                <div className="text-[11px] text-ink-muted">{sc.roleHint}</div>
              </div>
              <ChevronRight className="h-4 w-4 shrink-0 text-primary-600" />
            </button>
          ))}
        </div>
      ) : (
        <div className="mt-3 space-y-3">
          <p className="text-xs text-ink-muted">{active.summary}</p>
          <ol className="space-y-2">
            {active.steps.map((st, idx) => {
              const checked = Boolean(doneSteps[`${active.id}:${idx}`]);
              return (
                <li
                  key={st.title}
                  className="rounded-lg border border-ink-border bg-surface-canvas p-2.5"
                >
                  <div className="flex items-start gap-2">
                    <button
                      type="button"
                      onClick={() => toggleDone(active.id, idx)}
                      aria-label={`Schritt ${idx + 1} abhaken`}
                      className="mt-0.5 shrink-0 text-primary-600"
                    >
                      {checked ? (
                        <CheckCircle2 className="h-4 w-4 text-success-600" />
                      ) : (
                        <Circle className="h-4 w-4" />
                      )}
                    </button>
                    <div className="min-w-0 flex-1 space-y-1">
                      <div className="text-xs font-semibold text-ink">
                        {idx + 1}. {st.title}
                      </div>
                      <p className="text-[11px] leading-relaxed text-ink-muted">{st.detail}</p>
                      {st.route && (
                        <button
                          type="button"
                          onClick={() =>
                            void openScenarioTarget(st.route!, st.targetSelector, active.demoRolle)
                          }
                          className="inline-flex min-h-[32px] items-center gap-1 rounded bg-primary-600 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-primary-700"
                        >
                          <Play className="h-3 w-3" />
                          {st.actionLabel ?? 'Bereich öffnen'}
                        </button>
                      )}
                    </div>
                  </div>
                </li>
              );
            })}
          </ol>

          {active.id === 'vortag' && (
            <button
              type="button"
              disabled={simBusy}
              onClick={() => void handleSimForgotten()}
              data-testid="simulate-vortag-btn"
              className="flex min-h-[40px] w-full items-center justify-center gap-1.5 rounded-md border border-warning-600 bg-warning-50 px-3 py-2 text-xs font-semibold text-ink hover:bg-warning-100 disabled:opacity-50"
            >
              <RotateCcw className="h-3.5 w-3.5 text-warning-700" />
              {simBusy ? 'Erzeuge Test-Schicht…' : 'Vortag-Vergessen jetzt simulieren'}
            </button>
          )}

          <button
            type="button"
            onClick={() => setActiveId(null)}
            className="text-xs font-medium text-primary-700 hover:underline"
          >
            ← Alle Szenarien anzeigen
          </button>
        </div>
      )}
    </aside>
  );
};
