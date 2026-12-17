/**
 * Frontend Telemetry: PII-scrubbed 50-item breadcrumb ring buffer,
 * global error/unhandledrejection hooks, and client error reporting.
 */

import { getAccessToken } from '../services/tokenStorage';

export const MAX_BREADCRUMBS = 50;

export type TelemetryBreadcrumbKind = 'route' | 'click' | 'api_error' | 'info';

export interface TelemetryBreadcrumb {
  ts: string;
  kind: TelemetryBreadcrumbKind;
  target: string;
  detail?: string;
  status_code?: number;
  request_id?: string;
}

export type ClientErrorKind =
  | 'react_error_boundary'
  | 'window_error'
  | 'unhandled_rejection'
  | 'api_error';

export interface ClientErrorInput {
  kind?: ClientErrorKind;
  message: string;
  name?: string;
  stack?: string;
  component_stack?: string;
  route?: string;
  request_id?: string;
  release?: string;
}

export interface ClientErrorPayload {
  kind: ClientErrorKind;
  message: string;
  name?: string;
  stack?: string;
  component_stack?: string;
  route?: string;
  request_id?: string;
  release?: string;
  user_agent?: string;
  breadcrumbs: TelemetryBreadcrumb[];
}

export type TelemetryTransport = (
  url: string,
  payload: ClientErrorPayload,
  accessToken: string | null
) => Promise<void> | void;

// eslint-disable-next-line no-control-regex
const CTRL_RE = /[\x00-\x08\x0b-\x1f\x7f]/g;
const EMAIL_RE = /[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}/g;
const JWT_RE = /\beyJ[A-Za-z0-9_-]{6,}\.[A-Za-z0-9_-]{6,}\.[A-Za-z0-9_-]*/g;
const BEARER_RE = /\bBearer\s+[A-Za-z0-9._~+/=-]+/gi;
const SENSITIVE_KV_RE =
  /([?&,\s]|^)(password|passwort|token|secret|api_key|apikey|key|authorization)=([^&\s,;]+)/gi;

let breadcrumbBuffer: TelemetryBreadcrumb[] = [];
let lastRouteRecorded: string | null = null;
let lastFailedRequestId: string | undefined;
let lastReportedSignature = '';
let lastReportedAtMs = 0;

export function scrubPii(
  value: string,
  maxLen = 300,
  singleLine = true
): string {
  let cleaned = String(value ?? '').replace(CTRL_RE, '');
  cleaned = singleLine
    ? cleaned.replace(/[\r\n]+/g, ' ').trim()
    : cleaned.replace(/\r\n?/g, '\n').trim();
  if (!cleaned) {
    return '';
  }
  cleaned = cleaned
    .replace(BEARER_RE, 'Bearer [redacted]')
    .replace(JWT_RE, '[jwt]')
    .replace(EMAIL_RE, '[email]')
    .replace(SENSITIVE_KV_RE, '$1$2=***');
  if (cleaned.length > maxLen) {
    return cleaned.slice(0, maxLen);
  }
  return cleaned;
}

export function sanitizeRoutePath(route: string): string {
  const base = String(route ?? '').split('?')[0].split('#')[0];
  return scrubPii(base, 200, true) || '/';
}

export function recordBreadcrumb(
  entry: Omit<TelemetryBreadcrumb, 'ts'> & { ts?: string }
): TelemetryBreadcrumb {
  const target =
    entry.kind === 'route'
      ? sanitizeRoutePath(entry.target)
      : scrubPii(entry.target, 200, true) || 'unknown';
  const item: TelemetryBreadcrumb = {
    ts: scrubPii(entry.ts || new Date().toISOString(), 40, true),
    kind: entry.kind,
    target,
  };
  if (entry.detail) {
    const cleanDetail = scrubPii(entry.detail, 300, true);
    if (cleanDetail) {
      item.detail = cleanDetail;
    }
  }
  if (
    typeof entry.status_code === 'number' &&
    entry.status_code >= 100 &&
    entry.status_code <= 599
  ) {
    item.status_code = Math.trunc(entry.status_code);
  }
  if (entry.request_id) {
    const cleanReqId = scrubPii(entry.request_id, 64, true);
    if (cleanReqId) {
      item.request_id = cleanReqId;
    }
  }

  if (breadcrumbBuffer.length >= MAX_BREADCRUMBS) {
    breadcrumbBuffer = breadcrumbBuffer.slice(
      breadcrumbBuffer.length - MAX_BREADCRUMBS + 1
    );
  }
  breadcrumbBuffer.push(item);
  return item;
}

export function recordRouteTransition(
  pathname: string
): TelemetryBreadcrumb | null {
  const clean = sanitizeRoutePath(pathname);
  if (clean === lastRouteRecorded) {
    return null;
  }
  lastRouteRecorded = clean;
  return recordBreadcrumb({ kind: 'route', target: clean });
}

export function recordInteraction(
  target: string,
  detail?: string
): TelemetryBreadcrumb | null {
  const clean = scrubPii(target, 200, true);
  if (!clean) {
    return null;
  }
  return recordBreadcrumb({ kind: 'click', target: clean, detail });
}

export function recordApiFailure(info: {
  method?: string;
  url?: string;
  status?: number;
  requestId?: string;
  detail?: string;
}): TelemetryBreadcrumb {
  const method = (info.method || 'REQ').toUpperCase();
  const path = sanitizeRoutePath(info.url || '/');
  if (info.requestId) {
    const cleanId = scrubPii(info.requestId, 64, true);
    if (cleanId) {
      lastFailedRequestId = cleanId;
    }
  }
  return recordBreadcrumb({
    kind: 'api_error',
    target: `${method} ${path}`,
    status_code: info.status,
    request_id: info.requestId,
    detail: info.detail,
  });
}

export function getBreadcrumbs(): TelemetryBreadcrumb[] {
  return breadcrumbBuffer.map((b) => ({ ...b }));
}

export function clearBreadcrumbs(): void {
  breadcrumbBuffer = [];
  lastRouteRecorded = null;
  lastFailedRequestId = undefined;
  lastReportedSignature = '';
  lastReportedAtMs = 0;
}

interface ElementLike {
  tagName?: string;
  getAttribute?: (name: string) => string | null;
  parentElement?: ElementLike | null;
}

export function extractInteractionTarget(target: unknown): string | null {
  let current = (target ?? null) as ElementLike | null;
  for (let depth = 0; depth < 6 && current; depth++) {
    const tag = (current.tagName || '').toLowerCase();
    const testId = current.getAttribute?.('data-testid');
    if (testId) {
      return scrubPii(`testid:${testId}`, 200, true);
    }
    const role = current.getAttribute?.('role');
    const isInteractive =
      tag === 'button' ||
      tag === 'a' ||
      tag === 'select' ||
      role === 'button' ||
      (tag === 'input' && current.getAttribute?.('type') === 'submit');
    if (isInteractive) {
      const id = current.getAttribute?.('id');
      if (id) {
        return scrubPii(`${tag}#${id}`, 200, true);
      }
      const aria = current.getAttribute?.('aria-label');
      if (aria) {
        return scrubPii(`${tag}[aria-label="${aria}"]`, 200, true);
      }
      const name = current.getAttribute?.('name');
      if (name) {
        return scrubPii(`${tag}[name="${name}"]`, 200, true);
      }
      return tag;
    }
    current = current.parentElement ?? null;
  }
  return null;
}

function resolveTelemetryUrl(): string {
  const rawApiBase = import.meta.env.VITE_API_BASE_URL as string | undefined;
  const apiBase =
    rawApiBase === '' ? '' : rawApiBase || 'http://localhost:8000';
  return `${apiBase}/api/v1/telemetry/client-errors`;
}

function resolveRelease(): string | undefined {
  const sha = (import.meta.env.VITE_BUILD_SHA as string | undefined)?.trim();
  return sha ? scrubPii(sha, 64, true) : undefined;
}

export function buildClientErrorPayload(
  input: ClientErrorInput
): ClientErrorPayload {
  const cleanMessage =
    scrubPii(input.message || 'Unbekannter Client-Fehler', 500, true) ||
    'Unbekannter Client-Fehler';
  const currentRoute =
    input.route ??
    (typeof window !== 'undefined' ? window.location.pathname : '/');
  const reqId = input.request_id ?? lastFailedRequestId;

  const payload: ClientErrorPayload = {
    kind: input.kind ?? 'window_error',
    message: cleanMessage,
    route: sanitizeRoutePath(currentRoute),
    breadcrumbs: getBreadcrumbs(),
  };

  if (input.name) {
    const cleanName = scrubPii(input.name, 120, true);
    if (cleanName) payload.name = cleanName;
  }
  if (input.stack) {
    const cleanStack = scrubPii(input.stack, 4000, false);
    if (cleanStack) payload.stack = cleanStack;
  }
  if (input.component_stack) {
    const cleanComp = scrubPii(input.component_stack, 2000, false);
    if (cleanComp) payload.component_stack = cleanComp;
  }
  if (reqId) {
    const cleanReqId = scrubPii(reqId, 64, true);
    if (cleanReqId) payload.request_id = cleanReqId;
  }
  const rel = input.release ?? resolveRelease();
  if (rel) {
    payload.release = scrubPii(rel, 64, true);
  }
  if (typeof navigator !== 'undefined' && navigator.userAgent) {
    payload.user_agent = scrubPii(navigator.userAgent, 256, true);
  }
  return payload;
}

async function defaultTransport(
  url: string,
  payload: ClientErrorPayload,
  accessToken: string | null
): Promise<void> {
  if (typeof fetch !== 'function') {
    return;
  }
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
  };
  if (accessToken) {
    headers.Authorization = `Bearer ${accessToken}`;
  }
  await fetch(url, {
    method: 'POST',
    headers,
    body: JSON.stringify(payload),
    keepalive: true,
    credentials: 'include',
  });
}

export async function reportClientError(
  input: ClientErrorInput,
  transport: TelemetryTransport = defaultTransport
): Promise<boolean> {
  try {
    const payload = buildClientErrorPayload(input);
    const sig = `${payload.kind}:${payload.name ?? ''}:${payload.message}`;
    const now = Date.now();
    if (sig === lastReportedSignature && now - lastReportedAtMs < 2000) {
      return false;
    }
    lastReportedSignature = sig;
    lastReportedAtMs = now;

    const token =
      typeof window !== 'undefined' ? getAccessToken() : null;
    await transport(resolveTelemetryUrl(), payload, token);
    return true;
  } catch {
    return false;
  }
}

export function installGlobalErrorHandlers(
  transport?: TelemetryTransport
): () => void {
  if (typeof window === 'undefined' || typeof document === 'undefined') {
    return () => {};
  }

  const onWindowError = (event: ErrorEvent) => {
    const msg = event.message || event.error?.message || 'Unhandled window error';
    if (msg.includes('ResizeObserver loop')) {
      return;
    }
    void reportClientError(
      {
        kind: 'window_error',
        name: event.error?.name || 'Error',
        message: msg,
        stack: event.error?.stack,
      },
      transport
    );
  };

  const onUnhandledRejection = (event: PromiseRejectionEvent) => {
    const reason = event.reason;
    const isErr = reason instanceof Error;
    const message = isErr
      ? reason.message || reason.name
      : typeof reason === 'string'
        ? reason
        : 'Unhandled promise rejection';
    void reportClientError(
      {
        kind: 'unhandled_rejection',
        name: isErr ? reason.name : 'UnhandledRejection',
        message,
        stack: isErr ? reason.stack : undefined,
      },
      transport
    );
  };

  const onDocumentClick = (event: MouseEvent) => {
    const target = extractInteractionTarget(event.target);
    if (target) {
      recordInteraction(target);
    }
  };

  window.addEventListener('error', onWindowError);
  window.addEventListener('unhandledrejection', onUnhandledRejection);
  document.addEventListener('click', onDocumentClick, {
    capture: true,
    passive: true,
  });

  return () => {
    window.removeEventListener('error', onWindowError);
    window.removeEventListener('unhandledrejection', onUnhandledRejection);
    document.removeEventListener('click', onDocumentClick, { capture: true });
  };
}
