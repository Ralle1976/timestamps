/**
 * AuditPage — GoBD-Audit- und Integritaets-Viewer (Backoffice, Admin).
 *
 * Drei Bloecke: Integritaetspruefung der Hash-Chain, die Kette selbst und
 * die Objekt-Historie („Wer hat das geaendert?") inkl. Deep-Link
 * /audit?objekt=<typ>&id=<uuid> von Eintraegen/Auftraegen/Mitarbeitern.
 */

import React from 'react';
import { useSearchParams } from 'react-router-dom';
import { ScrollText, ShieldCheck } from 'lucide-react';
import { MainLayout } from '../layouts';
import { InfoTooltip } from '../components/common';
import { ScenarioPickerLauncher } from '../components/hilfe';
import { AuditKette, AuditSuchePanel, ForensikTimeline, IntegritaetsKarte, ObjektHistorieAnsicht, VerfahrensdokuKarte } from '../components/audit';

export const AuditPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const objektTyp = searchParams.get('objekt') ?? 'zeiteintrag';
  const objektId = searchParams.get('id') ?? '';

  return (
    <MainLayout>
      <div className="space-y-6">
        <div className="zr-schichtkante-akzent flex flex-wrap items-start justify-between gap-3 rounded-lg border border-ink-border bg-surface px-4 py-4 shadow-sm sm:px-5">
          <div>
            <h1 className="flex items-center gap-2 text-2xl font-semibold tracking-tight text-ink sm:text-3xl">
              <ShieldCheck className="h-6 w-6 text-primary-600" aria-hidden="true" />
              Audit &amp; Integrität
            </h1>
            <p className="mt-1 max-w-2xl text-sm text-ink-muted">
              Revisionssichere Sicht auf jede Änderung: Hash-Chain-Integrität, die vollständige
              Kette und die Historie einzelner Objekte („Wer hat das geändert?“).
            </p>
          </div>
          <div className="flex items-center gap-2">
            <ScenarioPickerLauncher variant="compact" initialCategory="admin" buttonLabel="Assistent" />
            <InfoTooltip
              title="GoBD-Audit-Log"
              text="Jeder Eintrag ist über SHA-256 mit dem vorherigen verkettet. Eine nachträgliche Änderung oder Löschung bricht die Kette — die Integritätsprüfung findet die erste ungültige Sequenz. Die Objekt-Historie zeigt Alt- und Neuwert je Änderung."
              align="right"
            />
          </div>
        </div>

        <IntegritaetsKarte />

        <VerfahrensdokuKarte />

        <AuditSuchePanel />

        <ForensikTimeline />

        <div className="grid gap-6 xl:grid-cols-5">
          <div className="space-y-6 xl:col-span-2">
            <ObjektHistorieAnsicht initialTyp={objektTyp} initialId={objektId} />
          </div>
          <div className="space-y-6 xl:col-span-3">
            <AuditKette />
          </div>
        </div>

        <p className="flex items-center gap-1.5 text-xs text-ink-muted">
          <ScrollText className="h-3.5 w-3.5" aria-hidden="true" />
          Audit-Einträge sind append-only (GoBD/HGB §257): Die App-Rolle darf sie lesen und
          schreiben, aber nicht ändern oder löschen.
        </p>
      </div>
    </MainLayout>
  );
};
