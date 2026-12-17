/**
 * Pruefung vor jedem Export: Sind die BMF-Pauschalen des Zeitraums nicht
 * bestaetigt, steht der Hinweis als Toast neben dem Download. Der Export
 * laeuft immer - die Fussnote im Dokument nennt denselben Stand. Wie im
 * Banner (BmfStatusBanner) zeigt der Toast die ISO-Daten des Servers als
 * deutsche Datumsangaben.
 */
import { createElement } from 'react';
import { AlertTriangle } from 'lucide-react';
import toast from 'react-hot-toast';
import { fetchBmfAktualitaet } from '../../services/bmfService';
import { formatiereDatumsangaben } from './bmfFormat';

export async function warneBmfVorExport(von: string, bis: string): Promise<void> {
  let warnung: string | null = null;
  try {
    const aktualitaet = await fetchBmfAktualitaet({ von_datum: von, bis_datum: bis });
    if (aktualitaet.status !== 'bestaetigt') warnung = aktualitaet.warnung;
  } catch {
    warnung =
      'Aktualität der BMF-Auslandspauschalen konnte nicht geprüft werden — Standard ohne Gewähr.';
  }
  if (warnung) {
    toast(formatiereDatumsangaben(warnung), {
      id: 'bmf-vor-export',
      duration: 10000,
      icon: createElement(AlertTriangle, {
        className: 'h-4 w-4 text-warning-600',
        'aria-hidden': 'true',
      }),
    });
  }
}
