/**
 * Sitzungs-Status für das Branchen-Onboarding (MS 13 / #301).
 * Ausgelagert aus der Komponente für sauberes Vite Fast Refresh.
 */
const AUSGELASSEN_KEY = 'timestamps-preset-onboarding-ausgelassen';

export function isPresetOnboardingDismissed(): boolean {
  try {
    return sessionStorage.getItem(AUSGELASSEN_KEY) === '1';
  } catch {
    return false;
  }
}

export function dismissPresetOnboarding(): void {
  try {
    sessionStorage.setItem(AUSGELASSEN_KEY, '1');
  } catch {
    // sessionStorage kann blockiert sein - dann fragt der Dialog erneut.
  }
}
