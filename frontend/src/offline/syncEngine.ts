/**
 * Sync-Engine — spielt Outbox-Operationen nach, sobald wieder Netz da ist.
 *
 * FIFO. 403/409/422 markiert das Op als Konflikt (bleibt sichtbar, der Rest
 * der Queue laeuft weiter) - eine Ablehnung des Servers aendert sich durch
 * Wiederholen nicht, z. B. wenn der Mandant die Stempeluhr inzwischen
 * abgeschaltet hat.
 * 404 gilt als erledigt (Ziel existiert serverseitig schon
 * nicht mehr). Netzfehler/5xx stoppen den Drain — der Rest bleibt pending
 * für den nächsten Online-Moment. Rein ohne DOM/Storage, damit die Engine
 * auch im node-Test ohne Browser laeuft.
 */
import { getErrorMessage, getErrorStatus } from '../services/api';
import { clockIn, deleteTimeEntry, updateTimeEntry } from '../services/timeEntryService';
import { startZeitbuchung, beendeZeitbuchung, umstempelnZeitbuchung } from '../services/zeitbuchungService';
import { entferneOp, holeOps, markiereKonflikt, zaehlePending } from './outbox';
import type { OutboxOp } from './outbox';
import type {
  ClockInRequest,
  GpsCaptureFields,
  ZeitbuchungStartPayload,
  ZeitbuchungUmstempelnPayload,
} from '../types';

export interface DrainErgebnis {
  gesendet: number;
  konflikte: number;
  offen: number;
  /** Drift-Warnungen der nachgespielten Stempel, jeder Text nur einmal. */
  warnungen: string[];
}

async function spieleOpNach(op: OutboxOp): Promise<string | undefined> {
  if (op.typ === 'clockin') {
    const base = op.payload as unknown as ClockInRequest;
    const response = await clockIn({
      ...base,
      occurred_at_utc: base.occurred_at_utc ?? op.createdAt,
      client_sent_at_utc: new Date().toISOString(),
    });
    return response?.clock_drift_warnung ?? undefined;
  } else if (op.typ === 'update_notiz') {
    await updateTimeEntry(String(op.payload.id), String(op.payload.notiz ?? ''));
  } else if (op.typ === 'auftrag_start') {
    await startZeitbuchung(op.payload as unknown as ZeitbuchungStartPayload);
  } else if (op.typ === 'auftrag_stop') {
    await beendeZeitbuchung(
      String(op.payload.id),
      op.payload.end ? String(op.payload.end) : op.createdAt,
      op.payload.gps as Partial<GpsCaptureFields> | undefined
    );
  } else if (op.typ === 'auftrag_umstempeln') {
    await umstempelnZeitbuchung(op.payload as unknown as ZeitbuchungUmstempelnPayload);
  } else {
    await deleteTimeEntry(String(op.payload.id), String(op.payload.grund ?? ''));
  }
}

export async function drainOutbox(): Promise<DrainErgebnis> {
  const ergebnis: DrainErgebnis = { gesendet: 0, konflikte: 0, offen: 0, warnungen: [] };
  const ops = (await holeOps()).filter((op) => op.status === 'pending');

  for (const op of ops) {
    try {
      const warnung = await spieleOpNach(op);
      if (warnung && !ergebnis.warnungen.includes(warnung)) {
        ergebnis.warnungen.push(warnung);
      }
      await entferneOp(op.id);
      ergebnis.gesendet += 1;
    } catch (error) {
      const status = getErrorStatus(error);
      if (status === 403 || status === 409 || status === 422) {
        await markiereKonflikt(op.id, getErrorMessage(error));
        ergebnis.konflikte += 1;
      } else if (status === 404) {
        await entferneOp(op.id);
        ergebnis.gesendet += 1;
      } else {
        // Netz weg (Status 0) oder Server-Fehler: stoppen, Rest bleibt pending.
        break;
      }
    }
  }

  ergebnis.offen = await zaehlePending();
  return ergebnis;
}
