import toast from 'react-hot-toast';

// Toaster in MainLayout unter dem Header: mehrzeilige Hinweise dürfen dessen Stempel-Buttons nicht verdecken.
export const HINWEIS_TOASTER_ID = 'zr-hinweis';

// Schwellen bewertet allein der Server; feste id gegen Stapeln bei Stempeln in Folge.
export function toastClockDriftWarnung(warnung: string | null | undefined): void {
  if (!warnung) return;
  // 6 s statt App-Standard 4 s: der Text hat auf dem Smartphone drei Zeilen.
  toast(warnung, { id: 'clock-drift-warnung', icon: '⚠️', duration: 6_000, toasterId: HINWEIS_TOASTER_ID });
}
