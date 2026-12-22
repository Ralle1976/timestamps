/**
 * API Client
 * Axios-Clients für die Backend-API:
 * - apiClient: alle authentifizierten Calls. Request-Interceptor setzt den
 *   Bearer aus dem TokenStorage, Response-Interceptor macht bei 401 EINEN
 *   Refresh-Versuch (Single-Flight: parallele Requests teilen einen Promise)
 *   und loggt erst bei Fehlschlag aus + redirected zum Login-Portal des Kontos.
 * - authClient: plain, ohne Interceptoren — nur für /auth/login, /auth/refresh,
 *   /auth/logout (sonst würde ein 401 beim Login den Refresh triggern).
 */

import axios, { AxiosError, InternalAxiosRequestConfig } from 'axios';
import { getAccessToken, getRefreshToken, setTokens, clearTokens } from './tokenStorage';
import { clearApiCache } from './apiCache';
import { recordApiFailure } from '../utils/telemetry';
import { getLoginPath } from '../utils/adminPortal';
import { validationItemText } from './validationText';
import type { APIError, LoginResponse } from '../types';

const rawApiBase = import.meta.env.VITE_API_BASE_URL as string | undefined;
const API_BASE_URL = rawApiBase === '' ? '' : (rawApiBase || 'http://localhost:8000');
const API_PREFIX = '/api/v1';

function createBaseClient() {
  return axios.create({
    baseURL: `${API_BASE_URL}${API_PREFIX}`,
    withCredentials: true,
    headers: {
      'Content-Type': 'application/json',
    },
    timeout: 30000, // 30 seconds
  });
}

// Authenticated client (with interceptors)
export const apiClient = createBaseClient();

// Plain client for auth endpoints (no interceptors by design)
export const authClient = createBaseClient();

// Single-flight refresh: parallele 401er warten alle auf denselben Promise,
// damit nur EIN /auth/refresh-Call abgesetzt wird (Refresh-Token rotiert!).
let refreshPromise: Promise<string | null> | null = null;

/** Whether a failed refresh says nothing about the refresh token: no answer, timeout, rate limit, server error. */
function refreshFailedInPassing(status: number): boolean {
  return status === 0 || status === 408 || status === 429 || status >= 500;
}

function refreshAccessToken(): Promise<string | null> {
  if (!refreshPromise) {
    const refreshToken = getRefreshToken();
    if (!refreshToken) {
      return Promise.resolve(null);
    }
    refreshPromise = authClient
      .post<LoginResponse>('/auth/refresh', { refresh_token: refreshToken })
      .then((res) => {
        const data = res.data;
        setTokens(data.access_token, data.refresh_token);
        return data.access_token;
      })
      .catch((error) => {
        // #237: only the server rejecting the token is final. A passing failure
        // keeps the token; the caller sees the reason and can try again.
        if (refreshFailedInPassing(getErrorStatus(error))) throw error;
        clearTokens();
        return null;
      })
      .finally(() => {
        refreshPromise = null;
      });
  }
  return refreshPromise;
}

// Rolle des ablaufenden Kontos aus dem persistierten Auth-Store (der Store
// selbst importiert diesen Client, ein Import waere zirkulaer).
function abgelaufeneRolle(): string | null {
  try {
    return JSON.parse(localStorage.getItem('auth-storage') ?? 'null')?.state?.user?.rolle ?? null;
  } catch {
    return null;
  }
}

function forceLogout(): void {
  clearTokens();
  // Die vom Service Worker gecachten API-Antworten enthalten personenbezogene
  // Daten - beim Abmelden muessen sie weg, sonst bleiben sie auf dem Geraet.
  void clearApiCache();
  // Full reload, damit der zustand-persistierte User nicht hängen bleibt.
  const pathname = window.location.pathname;
  if (pathname !== '/login' && pathname !== '/admin/login') {
    // Das Ziel folgt der Rolle, nicht dem Pfad: im Admin-Portal melden sich
    // nur Admins an, alle anderen Rollen weist es mit 403 ab.
    window.location.href = getLoginPath(abgelaufeneRolle() === 'admin');
  }
}

// Request interceptor - add auth token
apiClient.interceptors.request.use(
  (config: InternalAxiosRequestConfig) => {
    const token = getAccessToken();
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => {
    return Promise.reject(error);
  }
);

interface RetriableConfig extends InternalAxiosRequestConfig {
  _retry?: boolean;
}

/**
 * Extract X-Request-ID from an Axios error or response headers object.
 */
export function extractRequestId(errorOrResponse: unknown): string | undefined {
  if (!errorOrResponse || typeof errorOrResponse !== 'object') {
    return undefined;
  }
  const rec = errorOrResponse as {
    response?: { headers?: unknown };
    headers?: unknown;
  };
  const headers = rec.response?.headers ?? rec.headers;
  if (!headers || typeof headers !== 'object') {
    return undefined;
  }
  const headerAccessor = headers as {
    get?: (name: string) => unknown;
    [key: string]: unknown;
  };
  const raw =
    typeof headerAccessor.get === 'function'
      ? headerAccessor.get('x-request-id') ?? headerAccessor.get('X-Request-ID')
      : headerAccessor['x-request-id'] ?? headerAccessor['X-Request-ID'];
  if (typeof raw === 'string') {
    const trimmed = raw.trim();
    return trimmed || undefined;
  }
  if (Array.isArray(raw) && raw.length > 0 && typeof raw[0] === 'string') {
    const trimmed = raw[0].trim();
    return trimmed || undefined;
  }
  return undefined;
}

function recordAxiosFailure(error: AxiosError<APIError>): void {
  const config = error.config as RetriableConfig | undefined;
  const detail = detailToMessage(error.response?.data?.detail as unknown);
  recordApiFailure({
    method: config?.method,
    url: config?.url,
    status: error.response?.status,
    requestId: extractRequestId(error),
    detail: detail ?? error.message,
  });
}

// Response interceptor - refresh once on 401, then handle errors
apiClient.interceptors.response.use(
  (response) => {
    return response;
  },
  async (error: AxiosError<APIError>) => {
    const config = error.config as RetriableConfig | undefined;

    // A canceled request (a newer one is running, or the component is gone) is not a failure.
    if (axios.isCancel(error)) return Promise.reject(error);

    if (error.response?.status === 401 && config && !config._retry) {
      let newToken: string | null;
      try {
        newToken = await refreshAccessToken();
      } catch (refreshError) {
        // #237: the refresh failed for a passing reason – tokens stay, nobody
        // is logged out; the request ends with that reason, not with the 401.
        recordAxiosFailure(refreshError as AxiosError<APIError>);
        return Promise.reject(refreshError);
      }
      if (newToken) {
        config._retry = true;
        config.headers.Authorization = `Bearer ${newToken}`;
        return apiClient.request(config);
      }
      recordAxiosFailure(error);
      forceLogout();
      return Promise.reject(error);
    }

    recordAxiosFailure(error);

    // Handle different error status codes
    if (error.response) {
      const status = error.response.status;
      const errorData = error.response.data;

      switch (status) {
        case 401:
          // Refresh already attempted and failed (or impossible) above
          forceLogout();
          break;

        case 403:
          // Forbidden
          console.error('Forbidden:', errorData?.detail);
          break;

        case 404:
          // Not found
          console.error('Not found:', errorData?.detail);
          break;

        case 422:
          // Validation error
          console.error('Validation error:', errorData?.detail);
          break;

        case 429:
          // Rate limit exceeded
          console.error('Rate limit exceeded');
          break;

        case 500:
        case 502:
        case 503:
          // Server errors
          console.error('Server error:', errorData?.detail);
          break;

        default:
          console.error('API error:', errorData?.detail || error.message);
      }
    } else if (error.request) {
      // Request was made but no response received
      console.error('Network error: No response received');
    } else {
      // Something else happened
      console.error('Request error:', error.message);
    }

    return Promise.reject(error);
  }
);

/**
 * Extract a readable message from a FastAPI detail value.
 * detail kann sein: string, {message, regel} (z.B. ArbZG-422) oder eine
 * Pydantic-Validierungsliste [{type, loc, msg}, ...]; deren englische
 * Standardtexte werden übersetzt (validationText.ts). Auch Blob-Exporte nutzen
 * dies (dort muss der Fehler-Body erst gelesen werden, siehe analyticsService).
 */
export function detailToMessage(detail: unknown): string | null {
  if (!detail) return null;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) {
    const msgs = detail
      .map((item) => (typeof item === 'object' && item !== null ? validationItemText(item) : null))
      .filter((m): m is string => m !== null);
    return msgs.length > 0 ? msgs.join('; ') : null;
  }
  if (typeof detail === 'object' && 'message' in detail) {
    return String((detail as { message: unknown }).message);
  }
  return null;
}

/**
 * Rate limiting (HTTP 429): the backend sends its message in `error`, not in
 * `detail`, so without this branch the user saw the raw axios text
 * "Request failed with status code 429" (found by the browser end-to-end run).
 */
function rateLimitMessage(axiosError: AxiosError): string {
  const raw = axiosError.response?.headers?.['retry-after'];
  const retryAfter = Number(Array.isArray(raw) ? raw[0] : raw);
  const seconds = Number.isFinite(retryAfter) && retryAfter > 0 ? retryAfter : 60;
  return `Zu viele Anfragen. Bitte etwa ${seconds} Sekunden warten und erneut versuchen.`;
}

/**
 * Helper function to handle API errors consistently
 */
export function getErrorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const axiosError = error as AxiosError<APIError>;
    const status = axiosError.response?.status;

    if (status === 429) {
      return rateLimitMessage(axiosError);
    }

    const detail = axiosError.response?.data?.detail as unknown;
    const fallback = (axiosError.response?.data as { error?: unknown } | undefined)?.error;
    const fallbackMessage = typeof fallback === 'string' ? fallback : null;
    // „Internal Server Error“ ist Starlettes Standardtext für 5xx, keine Begründung
    const stockText = status !== undefined && status >= 500 && detail === 'Internal Server Error';
    const backendMessage = stockText ? null : detailToMessage(detail) || fallbackMessage;
    if (backendMessage) {
      return backendMessage;
    }

    // Ohne Backend-Grund nicht den rohen Axios-Text zeigen ("Request failed
    // with status code 500" / "Network Error") - das ist ein englischer
    // Techniktext, den der Mitarbeiter nicht deuten kann.
    if (!axiosError.response) {
      return 'Der Server ist nicht erreichbar. Bitte Verbindung prüfen und erneut versuchen.';
    }
    if (status !== undefined && status >= 500) {
      const dataObj = axiosError.response.data as { request_id?: unknown } | undefined;
      const bodyReqId =
        typeof dataObj?.request_id === 'string' && dataObj.request_id.trim()
          ? dataObj.request_id.trim()
          : undefined;
      const requestId = extractRequestId(axiosError) ?? bodyReqId;
      const ref = requestId ? `, Referenz: ${requestId}` : '';
      return `Der Server hat einen internen Fehler (HTTP ${status}${ref}). Bitte später erneut versuchen.`;
    }

    return axiosError.message || 'Ein Fehler ist aufgetreten';
  }

  if (error instanceof Error) {
    return error.message;
  }

  return 'Ein unbekannter Fehler ist aufgetreten';
}

/**
 * Gehoert das Konto ins andere Portal? Die Login-Endpunkte antworten mit 403
 * und einem code, wenn Passwort oder Passkey stimmen, aber die Rolle nicht in
 * dieses Portal gehoert (auth.py, passkey.py). Jeder andere Fehler: null.
 */
export function getPortalWechsel(error: unknown): 'employee' | 'admin' | null {
  if (!axios.isAxiosError(error) || error.response?.status !== 403) return null;
  const detail = error.response.data?.detail as { code?: unknown } | undefined;
  if (detail?.code === 'admin_portal_required') return 'admin';
  if (detail?.code === 'admin_role_required') return 'employee';
  return null;
}

/**
 * Extract the HTTP status from an error (0 wenn kein Response vorhanden)
 */
export function getErrorStatus(error: unknown): number {
  if (axios.isAxiosError(error)) {
    return error.response?.status ?? 0;
  }
  return 0;
}

export default apiClient;
