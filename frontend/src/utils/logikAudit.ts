/**
 * Logik- & Plausibilitäts-Wächter (logikAudit.ts)
 *
 * Reine Diagnosefunktionen für Planer 2.0, Schichtplan, Kalender Team-Matrix
 * und Wunschbericht. Erklären bei 0 Treffern, teilweisen Kolonnen-Filtern oder
 * fehlenden Stammdaten-Verknüpfungen konkret das „Warum“ + „Nächster Schritt“.
 */
import type {
  BoardFilter,
  BoardResponse,
} from '../services/planungstafelService';
import type { PlanResponse } from '../services/schichtplanService';
import type { Spur, SpurFilter } from '../components/planungstafel/workbench/spuren';

export type LogikAuditSeverity = 'info' | 'warning' | 'error';

export interface LogikAuditAction {
  id: string;
  label: string;
  variant?: 'primary' | 'secondary' | 'link';
  to?: string;
}

export interface LogikAuditFinding {
  id: string;
  bereich: 'planer' | 'schichtplan' | 'kalender' | 'wunschbericht' | 'analytics';
  severity: LogikAuditSeverity;
  titel: string;
  warum: string;
  naechsterSchritt: string;
  wizardSlug?: string;
  wizardLabel?: string;
  actions?: LogikAuditAction[];
}

const SPUR_FILTER_LABEL: Record<SpurFilter, string> = {
  alle: 'Alle',
  mitarbeiter: 'Mitarbeiter',
  kolonne: 'Kolonnen',
  fahrzeug: 'Fahrzeuge',
  maschine: 'Maschinen',
};

function beschreibeBoardFilter(
  filter: BoardFilter,
  optionen?: BoardResponse['optionen'],
): string[] {
  const gruende: string[] = [];
  if (filter.auftrag_id) {
    const auftrag = optionen?.auftraege.find((a) => a.id === filter.auftrag_id);
    const label = auftrag ? `${auftrag.nummer ? `${auftrag.nummer} · ` : ''}${auftrag.name}` : filter.auftrag_id;
    gruende.push(
      `Auftrag „${label}“ (zeigt nur Ressourcen, die in diesem Zeitraum bereits auf Auftrag „${label}“ geplant sind)`,
    );
  }
  if (filter.maschine_id) {
    const maschine = optionen?.maschinen.find((m) => m.id === filter.maschine_id);
    const label = maschine?.name ?? filter.maschine_id;
    gruende.push(
      `Maschine „${label}“ (zeigt nur Ressourcen mit geplantem Einsatz auf dieser Maschine)`,
    );
  }
  if (filter.status) {
    gruende.push(
      `Status „${filter.status}“ (zeigt nur Ressourcen mit Einsätzen in diesem Status)`,
    );
  }
  if (filter.nur_konflikte) {
    gruende.push('„Nur Konflikte“ (blendet alle konfliktfreien Ressourcen aus)');
  }
  if (filter.kolonne_id) {
    const kolonne = optionen?.kolonnen.find((k) => k.id === filter.kolonne_id);
    gruende.push(`Kolonne „${kolonne?.name ?? filter.kolonne_id}“`);
  }
  if (filter.abteilung) {
    gruende.push(`Abteilung „${filter.abteilung}“`);
  }
  if (filter.qualifikation_id) {
    const qual = optionen?.qualifikationen.find((q) => q.id === filter.qualifikation_id);
    gruende.push(`Qualifikation „${qual?.name ?? filter.qualifikation_id}“`);
  }
  return gruende;
}

export function hatAktivenBoardFilter(filter: BoardFilter): boolean {
  return Boolean(
    filter.auftrag_id ||
      filter.maschine_id ||
      filter.status ||
      filter.nur_konflikte ||
      filter.kolonne_id ||
      filter.abteilung ||
      filter.qualifikation_id,
  );
}

export interface PlanerAuditInput {
  board: Pick<BoardResponse, 'zeilen' | 'ressourcen_zeilen' | 'optionen'> | null;
  filter: BoardFilter;
  spurFilter: SpurFilter;
  sichtbareSpuren: ReadonlyArray<
    Pick<Spur, 'id' | 'typ' | 'name' | 'ausgeblendet' | 'mitglieder'>
  >;
}

export function auditPlanerBoard(input: PlanerAuditInput): LogikAuditFinding[] {
  const { board, filter, spurFilter, sichtbareSpuren } = input;
  if (!board) return [];

  const findings: LogikAuditFinding[] = [];
  const aktiveFilter = beschreibeBoardFilter(filter, board.optionen);
  const gesamtRessourcen = board.zeilen.length + board.ressourcen_zeilen.length;

  if (sichtbareSpuren.length === 0) {
    const hatSpurEinschraenkung = spurFilter !== 'alle' && gesamtRessourcen > 0;
    const teile: string[] = [];
    if (aktiveFilter.length > 0) {
      teile.push(`Aktive Filter: ${aktiveFilter.join('; ')}.`);
    }
    if (hatSpurEinschraenkung) {
      teile.push(
        `Die Spurauswahl steht auf „${SPUR_FILTER_LABEL[spurFilter]}“, während insgesamt ${gesamtRessourcen} andere Ressourcen geladen sind.`,
      );
    }
    if (teile.length === 0) {
      teile.push(
        'Im gewählten Zeitraum wurden keine passenden Mitarbeiter, Kolonnen, Fahrzeuge oder Maschinen gefunden.',
      );
    }

    const actions: LogikAuditAction[] = [];
    if (aktiveFilter.length > 0) {
      actions.push({ id: 'reset-filter', label: 'Filter zurücksetzen', variant: 'primary' });
    }
    if (spurFilter !== 'alle') {
      actions.push({ id: 'reset-spur', label: 'Alle Spuren zeigen', variant: 'secondary' });
    }

    findings.push({
      id: 'planer-zero-matches',
      bereich: 'planer',
      severity: aktiveFilter.length > 0 ? 'warning' : 'info',
      titel: '0 Treffer in der Planungstafel',
      warum: teile.join(' '),
      naechsterSchritt: filter.auftrag_id
        ? 'Filter zurücksetzen, wenn Sie neue Mitarbeiter auf den Auftrag einplanen möchten (Auftrag dann links im Auftrags-Dock wählen und auf eine Spur ziehen).'
        : 'Filter zurücksetzen oder Spurauswahl auf „Alle“ umstellen.',
      wizardSlug: 'planer-wochenplaner',
      wizardLabel: 'Planer-Assistent öffnen',
      actions,
    });
  }

  const verdeckteKolonnen = sichtbareSpuren.filter(
    (s) => s.typ === 'kolonne' && s.ausgeblendet > 0,
  );
  if (verdeckteKolonnen.length > 0) {
    const summeAusgeblendet = verdeckteKolonnen.reduce((acc, k) => acc + k.ausgeblendet, 0);
    const kolonnenNamen = verdeckteKolonnen
      .slice(0, 3)
      .map((k) => `${k.name} (${k.ausgeblendet} ausgeblendet)`)
      .join(', ');
    const mehr = verdeckteKolonnen.length > 3 ? ` (+${verdeckteKolonnen.length - 3} weitere)` : '';

    const einzelKolonneId =
      verdeckteKolonnen.length === 1 ? verdeckteKolonnen[0].id.replace(/^k:/, '') : '';
    const keineSichtbarenMitglieder = sichtbareSpuren.every(
      (s) => s.typ === 'kolonne' && s.mitglieder.length === 0,
    );

    findings.push({
      id: 'planer-kolonne-ausgeblendet',
      bereich: 'planer',
      severity: 'warning',
      titel: keineSichtbarenMitglieder
        ? `0 Treffer — ${summeAusgeblendet} Kolonnen-Mitglied${summeAusgeblendet === 1 ? '' : 'er'} ausgeblendet`
        : `${summeAusgeblendet} Kolonnen-Mitglied${summeAusgeblendet === 1 ? '' : 'er'} ausgeblendet`,
      warum: `Betroffen: ${kolonnenNamen}${mehr}. ${
        aktiveFilter.length > 0
          ? `Ursache: ${aktiveFilter.join('; ')}.`
          : 'Durch einen Filter werden nicht alle Mitglieder geladen — Sammel-Zuweisungen könnten unvollständig wirken.'
      }`,
      naechsterSchritt:
        'Kolonne vollständig öffnen, um alle zugehörigen Mitglieder anzuzeigen und vollständig zu verplanen.',
      wizardSlug: 'planer-wochenplaner',
      actions: [
        {
          id: einzelKolonneId ? `open-kolonne:${einzelKolonneId}` : 'open-all-kolonnen',
          label: 'Kolonne vollständig öffnen',
          variant: 'primary',
        },
        ...(aktiveFilter.length > 0
          ? [{ id: 'reset-filter', label: 'Alle Filter zurücksetzen', variant: 'secondary' as const }]
          : []),
      ],
    });
  }

  return findings;
}

export function extractCycleTokens(muster: string): string[] {
  return muster
    .split('-')
    .map((part) => part.trim().toUpperCase())
    .filter(Boolean)
    .map((part) => {
      const m = /^\d*([A-Z]+)$/.exec(part);
      return m ? m[1] : part;
    })
    .filter((token) => token.length > 0);
}

export interface SchichtplanAuditInput {
  definitionen: ReadonlyArray<{ id: string; code: string; name: string }>;
  zyklen: ReadonlyArray<{
    id: string;
    name: string;
    muster: string;
    zyklus_startdatum?: string;
    startdatum?: string;
    zyklus_tokens?: string[];
  }>;
  gruppen: ReadonlyArray<{
    id: string;
    name: string;
    zyklus_id: string;
    kolonne_id: string | null;
  }>;
  plan: Pick<PlanResponse, 'von' | 'bis' | 'tage'> | null;
  kolonnen: ReadonlyArray<{ id: string; name: string }>;
  mitarbeiterOhneKolonne?: ReadonlyArray<{ id: string; name: string }>;
}

export function auditSchichtplan(input: SchichtplanAuditInput): LogikAuditFinding[] {
  const {
    definitionen,
    zyklen,
    gruppen,
    plan,
    mitarbeiterOhneKolonne = [],
  } = input;
  const findings: LogikAuditFinding[] = [];

  const gruppenOhneKolonne = gruppen.filter((g) => !g.kolonne_id);
  if (gruppenOhneKolonne.length > 0) {
    const namen = gruppenOhneKolonne.map((g) => `Gruppe ${g.name}`).join(', ');
    findings.push({
      id: 'schichtplan-gruppe-ohne-kolonne',
      bereich: 'schichtplan',
      severity: 'error',
      titel: `${gruppenOhneKolonne.length} Schichtgruppe${gruppenOhneKolonne.length === 1 ? '' : 'n'} ohne Kolonne`,
      warum: `${namen} ist mit keiner Kolonne verknüpft (kolonne_id fehlt). Dadurch greift der Zyklus für keinen Mitarbeiter und §3b-Zuschläge bleiben leer.`,
      naechsterSchritt:
        'Unter „Zyklen & Stammdaten“ eine neue Gruppe direkt mit einer Kolonne anlegen oder im Tab „Teams & Kolonnen“ die Mitglieder prüfen.',
      wizardSlug: 'schichtplan-zyklus-einrichten',
      wizardLabel: 'Schichtplan-Assistent (4 Schritte)',
      actions: [
        { id: 'goto-stammdaten', label: 'Zu Zyklen & Stammdaten', variant: 'primary' },
        { id: 'goto-teams', label: 'Teams & Kolonnen (/teams)', variant: 'link', to: '/teams' },
      ],
    });
  }

  const bekannteCodes = new Set(definitionen.map((d) => d.code.toUpperCase()));
  bekannteCodes.add('FREI');

  for (const z of zyklen) {
    const tokens =
      z.zyklus_tokens && z.zyklus_tokens.length > 0
        ? z.zyklus_tokens.map((t) => t.toUpperCase())
        : extractCycleTokens(z.muster);
    const fehlende = Array.from(new Set(tokens.filter((t) => !bekannteCodes.has(t))));
    if (fehlende.length > 0) {
      findings.push({
        id: `schichtplan-zyklus-tokens-${z.id}`,
        bereich: 'schichtplan',
        severity: 'warning',
        titel: `Zyklus „${z.name}“ nutzt unbekannte Codes (${fehlende.join(', ')})`,
        warum: `Im Muster „${z.muster}“ fehlen passende Schicht-Definitionen für: ${fehlende.join(', ')}. Betroffene Tage erzeugen keine gültige Schichtzuordnung.`,
        naechsterSchritt:
          'Unter „Zyklen & Stammdaten“ die fehlenden Schicht-Definitionen (z. B. Code & Uhrzeit) anlegen oder das Muster korrigieren.',
        wizardSlug: 'schichtplan-zyklus-einrichten',
        actions: [{ id: 'goto-stammdaten', label: 'Definitionen ergänzen', variant: 'primary' }],
      });
    }
  }

  if (plan) {
    const vorStartZellen = plan.tage.reduce(
      (sum, tag) => sum + tag.zellen.filter((z) => z.quelle === 'vor_start').length,
      0,
    );
    const zyklenNachStart = zyklen.filter((z) => {
      const start = z.zyklus_startdatum ?? z.startdatum ?? '';
      return Boolean(start && start > plan.von);
    });
    const fruehesterStart = zyklenNachStart
      .map((z) => z.zyklus_startdatum ?? z.startdatum ?? '')
      .filter(Boolean)
      .sort()[0];
    if (vorStartZellen > 0 || (fruehesterStart && plan.bis < fruehesterStart)) {
      findings.push({
        id: 'schichtplan-vor-start',
        bereich: 'schichtplan',
        severity: 'info',
        titel: 'Teile des Zeitraums liegen vor dem Zyklus-Startdatum',
        warum: fruehesterStart
          ? `Mindestens ein Schichtzyklus beginnt erst am ${fruehesterStart} (nach dem aktuellen Startdatum ${plan.von}).`
          : `Im Raster ${plan.von} bis ${plan.bis} liegen ${vorStartZellen} Felder vor dem Startdatum des zugeordneten Zyklus.`,
        naechsterSchritt:
          'Zeitraum über „Nächster Zeitraum“ vorblättern oder das Startdatum des Zyklus in den Stammdaten vordatieren.',
        wizardSlug: 'schichtplan-zyklus-einrichten',
        actions: fruehesterStart
          ? [{ id: `jump-date:${fruehesterStart}`, label: `Ab ${fruehesterStart} anzeigen`, variant: 'primary' }]
          : undefined,
      });
    }
  }

  if (mitarbeiterOhneKolonne.length > 0) {
    const namen = mitarbeiterOhneKolonne
      .slice(0, 3)
      .map((m) => m.name)
      .join(', ');
    const rest =
      mitarbeiterOhneKolonne.length > 3
        ? ` (+${mitarbeiterOhneKolonne.length - 3} weitere)`
        : '';
    findings.push({
      id: 'schichtplan-mitarbeiter-ohne-kolonne',
      bereich: 'schichtplan',
      severity: 'info',
      titel: `${mitarbeiterOhneKolonne.length} Mitarbeiter ohne Kolonnen-Zuordnung`,
      warum: `Betroffen: ${namen}${rest}. Zyklische Schichtpläne wirken nur über Kolonnen; außerdem können Mitarbeiter ohne Kolonne dort nicht direkt ausgewählt werden.`,
      naechsterSchritt: 'Mitarbeiter unter Teams & Kolonnen einer passenden Kolonne zuordnen.',
      actions: [{ id: 'goto-teams', label: 'Zu Teams & Kolonnen (/teams)', variant: 'link', to: '/teams' }],
    });
  }

  return findings;
}

export interface TeamMatrixAuditInput {
  gesamtMitarbeiter: number;
  sichtbareMitarbeiter: number;
  kolonneFilter: string;
  abteilungFilter: string;
  mitarbeiterFilter: string;
  suchtext: string;
  mitarbeiterOhneKolonneAnzahl: number;
  eintraegeAnzahl?: number;
  maxEintraege?: number;
}

export function auditTeamMatrix(input: TeamMatrixAuditInput): LogikAuditFinding[] {
  const findings: LogikAuditFinding[] = [];
  const {
    gesamtMitarbeiter,
    sichtbareMitarbeiter,
    kolonneFilter,
    abteilungFilter,
    mitarbeiterFilter,
    suchtext,
    mitarbeiterOhneKolonneAnzahl,
    eintraegeAnzahl,
    maxEintraege,
  } = input;

  if (
    eintraegeAnzahl !== undefined &&
    maxEintraege !== undefined &&
    eintraegeAnzahl >= maxEintraege
  ) {
    findings.push({
      id: 'kalender-max-eintraege',
      bereich: 'kalender',
      severity: 'warning',
      titel: `Eintragslimit (${maxEintraege}) im Zeitraum erreicht`,
      warum: `Es wurden maximal ${maxEintraege} Stempelungen für die persönliche Auswertung geladen; ältere Tage können fehlen.`,
      naechsterSchritt: 'Zeitraum verkleinern (z. B. auf 1 Woche oder einen einzelnen Monat).',
    });
  }

  if (gesamtMitarbeiter > 0 && sichtbareMitarbeiter === 0) {
    const aktiv: string[] = [];
    if (kolonneFilter === '__ohne__') aktiv.push('Kolonne: „Ohne Kolonne“');
    else if (kolonneFilter) aktiv.push('Kolonnenfilter');
    if (abteilungFilter) aktiv.push(`Abteilung „${abteilungFilter}“`);
    if (mitarbeiterFilter) aktiv.push('Mitarbeiter-Auswahl');
    if (suchtext.trim()) aktiv.push(`Suche „${suchtext.trim()}“`);

    findings.push({
      id: 'kalender-team-matrix-zero',
      bereich: 'kalender',
      severity: 'warning',
      titel: '0 Mitarbeiter in der gefilterten Team-Matrix',
      warum:
        aktiv.length > 0
          ? `Alle ${gesamtMitarbeiter} geladenen Mitarbeiter wurden durch ${aktiv.join(', ')} ausgeblendet.`
          : 'Keine passenden Mitarbeiter für diese Filterkombination.',
      naechsterSchritt: 'Matrix-Filter zurücksetzen, um wieder alle Mitarbeiter im Zeitraum zu sehen.',
      actions: [{ id: 'reset-matrix-filter', label: 'Matrix-Filter zurücksetzen', variant: 'primary' }],
    });
  } else if (kolonneFilter === '__ohne__' && mitarbeiterOhneKolonneAnzahl === 0) {
    findings.push({
      id: 'kalender-keine-ohne-kolonne',
      bereich: 'kalender',
      severity: 'info',
      titel: 'Keine Mitarbeiter ohne Kolonne',
      warum: 'Alle aktiven Mitarbeiter in diesem Team-Scope sind bereits einer Kolonne zugewiesen.',
      naechsterSchritt: 'Auf „Alle Kolonnen“ wechseln oder einzelne Mitarbeiter filtern.',
      actions: [{ id: 'reset-matrix-filter', label: 'Alle anzeigen', variant: 'secondary' }],
    });
  }

  return findings;
}

export interface WunschberichtDropNotice {
  fromQuelle: string;
  toQuelle: string;
  droppedColumns: string[];
  droppedGroupings: string[];
  droppedFilters: string[];
}

export interface WunschberichtAuditInput {
  dropNotice: WunschberichtDropNotice | null;
  ergebnisZeilenCount: number | null;
  activeFilterCount: number;
  quelleLabel: string;
}

export function auditWunschbericht(input: WunschberichtAuditInput): LogikAuditFinding[] {
  const findings: LogikAuditFinding[] = [];
  const { dropNotice, ergebnisZeilenCount, activeFilterCount, quelleLabel } = input;

  if (dropNotice) {
    const teile: string[] = [];
    if (dropNotice.droppedColumns.length > 0) {
      teile.push(`Spalten (${dropNotice.droppedColumns.join(', ')})`);
    }
    if (dropNotice.droppedGroupings.length > 0) {
      teile.push(`Gruppierungen (${dropNotice.droppedGroupings.join(', ')})`);
    }
    if (dropNotice.droppedFilters.length > 0) {
      teile.push(`Filter (${dropNotice.droppedFilters.join(', ')})`);
    }
    if (teile.length > 0) {
      findings.push({
        id: 'wunschbericht-quellenwechsel-drop',
        bereich: 'wunschbericht',
        severity: 'info',
        titel: `Felder nach Quellenwechsel (${dropNotice.fromQuelle} → ${dropNotice.toQuelle}) angepasst`,
        warum: `Folgende Einstellungen existieren in der Zielquelle nicht und wurden entfernt: ${teile.join(' · ')}.`,
        naechsterSchritt:
          'Wählen Sie gewünschte Spalten/Filter für die neue Quelle neu aus und starten Sie „Bericht berechnen“.',
        actions: [{ id: 'dismiss-drop-notice', label: 'Verstanden', variant: 'secondary' }],
      });
    }
  }

  if (ergebnisZeilenCount === 0) {
    findings.push({
      id: 'wunschbericht-zero-matches',
      bereich: 'wunschbericht',
      severity: 'warning',
      titel: 'Wunschbericht liefert 0 Zeilen',
      warum:
        activeFilterCount > 0
          ? `Auf Quelle „${quelleLabel}“ sind ${activeFilterCount} Filter aktiv, für die im gewählten Zeitraum keine Datensätze vorliegen.`
          : `Für die Quelle „${quelleLabel}“ liegen im gewählten Zeitraum keine Datensätze vor.`,
      naechsterSchritt:
        activeFilterCount > 0
          ? 'Mindestens einen Filter lockern oder Zeitraum erweitern.'
          : 'Zeitraum auf Wochen/Monate mit gebuchten Daten verschieben.',
      actions:
        activeFilterCount > 0
          ? [{ id: 'clear-wb-filters', label: 'Filter leeren', variant: 'primary' }]
          : undefined,
    });
  }

  return findings;
}
