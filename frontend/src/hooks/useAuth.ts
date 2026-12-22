/**
 * useAuth Hook
 * Custom hook for authentication functionality.
 *
 * Einheitliches Selbst-Stempeln (D-R1): darfStempeln() spiegelt das Backend
 * (app/models/rollen.py). Jede schreibberechtigte Rolle inkl. Admin,
 * Projektleiter und Sachbearbeiter Lohn darf bei aktiviertem Flag direkt
 * im eigenen Workspace stempeln; nur pruefer_readonly bleibt ausgeschlossen.
 */

import { useAuthStore } from '../store';
import { darfAuswertungExportieren, darfStempeln, isBackofficeRolle, startrouteFor } from '../types';

export function useAuth() {
  const {
    user,
    isAuthenticated,
    isLoading,
    error,
    checkAuthError,
    checkAuthPending,
    login,
    adminLogin,
    loginWithPasskey,
    demoLogin,
    logout,
    setUser,
    clearError,
    checkAuth,
  } = useAuthStore();

  const backoffice = isBackofficeRolle(user?.rolle);
  const readOnly = user?.rolle === 'pruefer_readonly';
  const admin = user?.rolle === 'admin';

  return {
    user,
    isAuthenticated,
    isLoading,
    error,
    checkAuthError,
    checkAuthPending,
    login,
    adminLogin,
    loginWithPasskey,
    demoLogin,
    logout,
    setUser,
    clearError,
    checkAuth,
    isAdmin: admin,
    isKolonnenführer: user?.rolle === 'kolonnenführer',
    isMitarbeiter: user?.rolle === 'mitarbeiter',
    isBackoffice: backoffice,
    isReadOnly: readOnly,
    canToggleOwnStamping: !!user && !readOnly && !admin,
    // Strikte Trennung: Flag UND weder admin noch pruefer_readonly.
    canStampTime: darfStempeln(user?.rolle, user?.erfasst_eigene_zeit),
    canExportAnalytics: darfAuswertungExportieren(user),
    startroute: startrouteFor(user),
  };
}
