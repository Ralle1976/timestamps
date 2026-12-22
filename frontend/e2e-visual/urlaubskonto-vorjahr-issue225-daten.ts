/**
 * Answers of the real backend for urlaubskonto-vorjahr-issue225.spec.ts (#225):
 * two transcripts (18 Dec 2026, the workflow over the real routes against an
 * empty test database, kept in
 * docs/qa/urlaubskonto-vorjahr-225/job-mxsuy3cz-074fe2/results/
 * live-api-mitschnitt.json and live-api-mitschnitt-original.json) with
 * made-up names and addresses. The rule itself – a closed year counts its
 * transfer until the year ends – is not modelled here: every step answers
 * with a recorded answer. The dates follow today, so the recordings stay
 * the same next year.
 */
import { ALEX, NINA } from './urlaubskonto-fenster-issue117-daten';

type Person = Record<string, unknown>;

export const LAUFEND = new Date().getFullYear();
export const VORJAHR = LAUFEND - 1;
export const VERFALL_AKTUELL = `${LAUFEND + 1}-03-31`;
export const VERFALL_VORJAHR = `${LAUFEND}-03-31`;
export const NINA_KONTO_ID = '7c2a9e41-5d6b-4f3a-9e21-0b58c3d7a104';

const TENANT = '87654321-4321-4321-4321-210987654321';
const GESETZT = '2026-12-18T10:28:22.672687Z';

/** Account row with its balance, as the API returns it. `zaehlt` only picks
 * one of the two recordings: the transfer counted or not. */
function zeile(
  id: string,
  who: Person,
  jahr: number,
  anspruch: number,
  uebertrag: number,
  verbraucht: number,
  zaehlt: boolean
) {
  const verfall = `${jahr + 1}-03-31`;
  const wirksam = zaehlt ? uebertrag : 0;
  return {
    konto: {
      tenant_id: TENANT,
      created_at: GESETZT,
      updated_at: GESETZT,
      id,
      user_id: who.id,
      mitarbeiter_name: who.name,
      personalnummer: null,
      mitarbeiter_aktiv: true,
      vertreter_id: null,
      jahr,
      jahresanspruch_tage: anspruch,
      uebertrag_tage: uebertrag,
      eintrittsdatum: null,
      austrittsdatum: null,
      verfallen_am: verfall,
      verreichte_tage_snapshot: null,
      notiz: null,
    },
    stand: {
      jahr,
      jahresanspruch_tage: anspruch,
      anspruch_anteilig_tage: anspruch,
      uebertrag_tage: uebertrag,
      uebertrag_verfallen: !zaehlt,
      verfallen_am: verfall,
      verbraucht_tage: verbraucht,
      bewegungen_tage: 0,
      verbleibend_tage: anspruch + wirksam - verbraucht,
      gesamtkontingent_tage: anspruch + wirksam,
    },
  };
}

const ALEX_AKTUELL = zeile('7c2a9e41-5d6b-4f3a-9e21-0b58c3d7a101', ALEX, LAUFEND, 30, 0, 0, true);
const NINA_AKTUELL = zeile('7c2a9e41-5d6b-4f3a-9e21-0b58c3d7a102', NINA, LAUFEND, 20, 0, 0, true);
const ALEX_VORJAHR = zeile('7c2a9e41-5d6b-4f3a-9e21-0b58c3d7a103', ALEX, VORJAHR, 30, 3, 0, true);
const NINA_VORJAHR = zeile(NINA_KONTO_ID, NINA, VORJAHR, 20, 5, 5, true);

/** Account list of the admin per year; the third list is the recording of
 * the backend before the fix (closed year counted with today's date). */
export const KONTEN = {
  laufend: [ALEX_AKTUELL, NINA_AKTUELL],
  vorjahr: [ALEX_VORJAHR, NINA_VORJAHR],
  vorjahrVorDemFix: [
    zeile('7c2a9e41-5d6b-4f3a-9e21-0b58c3d7a103', ALEX, VORJAHR, 30, 3, 0, false),
    zeile(NINA_KONTO_ID, NINA, VORJAHR, 20, 5, 5, false),
  ],
};

/** PATCH answer of step 3: the account of Nina, saved unchanged. */
export const NINA_GESPEICHERT = {
  ...NINA_VORJAHR,
  konto: { ...NINA_VORJAHR.konto, notiz: 'Jahresendestand geprueft' },
};
