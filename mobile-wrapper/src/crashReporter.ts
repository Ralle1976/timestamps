export type ClientErrorSeverity = 'fatal' | 'error' | 'warn' | 'info';

export type ClientErrorSource =
  | 'window_error'
  | 'unhandled_rejection'
  | 'native_bridge'
  | 'react_boundary'
  | 'network'
  | 'manual';

export type ClientErrorPlatform = 'ios' | 'android' | 'web';

export interface ClientDeviceInfo {
  platform: ClientErrorPlatform;
  os_version?: string;
  app_version?: string;
  build_number?: string;
  device_model?: string;
  network_type?: string;
  is_online?: boolean;
  locale?: string;
}

export interface ClientErrorBreadcrumb {
  ts: string;
  category: string;
  message: string;
}

export interface ClientErrorEvent {
  event_id?: string;
  occurred_at: string;
  source: ClientErrorSource;
  severity: ClientErrorSeverity;
  message: string;
  name?: string;
  stack?: string;
  route?: string;
  component?: string;
  release_channel?: string;
  breadcrumbs: ClientErrorBreadcrumb[];
}

export interface ClientErrorBatchPayload {
  device: ClientDeviceInfo;
  events: ClientErrorEvent[];
}

export interface CrashQueueStorage {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
  removeItem(key: string): void;
}

export type FetchLike = (
  input: string,
  init: {
    method: 'POST';
    headers: Record<string, string>;
    body: string;
  }
) => Promise<{ ok: boolean; status: number }>;

export interface CrashReporterOptions {
  endpoint?: string;
  storageKey?: string;
  maxQueueSize?: number;
  maxBatchSize?: number;
  maxBreadcrumbs?: number;
  releaseChannel?: string;
  storage?: CrashQueueStorage;
  fetchImpl?: FetchLike;
  getDeviceInfo?: () => ClientDeviceInfo | Promise<ClientDeviceInfo>;
  getRoute?: () => string | undefined;
  now?: () => Date;
}

const DEFAULT_STORAGE_KEY = 'timestamps:crash_queue:v1';
const DEFAULT_MAX_QUEUE = 50;
const DEFAULT_MAX_BATCH = 20;
const DEFAULT_MAX_BREADCRUMBS = 20;

const BEARER_RE = /\b(bearer|basic)\s+[A-Za-z0-9._~+/=-]{6,}/gi;
const JWT_RE = /\beyJ[A-Za-z0-9_-]{4,}\.[A-Za-z0-9_-]{4,}\.[A-Za-z0-9_-]*\b/g;
const EMAIL_RE = /\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b/g;
const SECRET_KV_RE =
  /\b(password|passwort|passwd|pin|secret|token|access_token|refresh_token|api_key|apikey|authorization|cookie)\s*([:=])\s*([^\s,&;"']+)/gi;
const QUERY_SECRET_RE =
  /([?&](?:token|access_token|refresh_token|code|secret|password|pin|key|auth)=)[^&#\s]+/gi;
const USER_PATH_RE = /(?:[A-Za-z]:\\Users\\[^\\\s]+|\/(?:home|Users)\/[^/\s]+)/g;

export function redactSensitiveText(value: string | undefined, maxLen?: number): string | undefined {
  if (value === undefined) return undefined;
  let cleaned = value
    .replace(BEARER_RE, '$1 [REDACTED]')
    .replace(JWT_RE, '[REDACTED_JWT]')
    .replace(QUERY_SECRET_RE, '$1[REDACTED]')
    .replace(SECRET_KV_RE, '$1$2[REDACTED]')
    .replace(EMAIL_RE, '[REDACTED_EMAIL]')
    .replace(USER_PATH_RE, '[REDACTED_PATH]');

  if (maxLen !== undefined && cleaned.length > maxLen) {
    cleaned = cleaned.slice(0, maxLen);
  }
  return cleaned;
}

export function sanitizeRoutePath(route: string | undefined): string | undefined {
  if (!route) return undefined;
  const base = route.split('?', 1)[0]?.split('#', 1)[0];
  return redactSensitiveText(base, 256);
}

class MemoryStorage implements CrashQueueStorage {
  private readonly store = new Map<string, string>();
  getItem(key: string): string | null {
    return this.store.get(key) ?? null;
  }
  setItem(key: string, value: string): void {
    this.store.set(key, value);
  }
  removeItem(key: string): void {
    this.store.delete(key);
  }
}

function resolveDefaultStorage(): CrashQueueStorage {
  try {
    const ls = (globalThis as { localStorage?: CrashQueueStorage }).localStorage;
    if (ls && typeof ls.getItem === 'function' && typeof ls.setItem === 'function') {
      return ls;
    }
  } catch {
    // Ignore storage access restriction and fall back to memory queue
  }
  return new MemoryStorage();
}

function createEventId(now: Date): string {
  const randomUuid = (globalThis as { crypto?: { randomUUID?: () => string } }).crypto?.randomUUID;
  if (typeof randomUuid === 'function') {
    return randomUuid.call((globalThis as { crypto: { randomUUID: () => string } }).crypto);
  }
  return `evt-${now.getTime()}-${Math.random().toString(36).slice(2, 10)}`;
}

export class CrashReporter {
  private readonly endpoint: string;
  private readonly storageKey: string;
  private readonly maxQueueSize: number;
  private readonly maxBatchSize: number;
  private readonly maxBreadcrumbs: number;
  private readonly releaseChannel?: string;
  private readonly storage: CrashQueueStorage;
  private readonly fetchImpl?: FetchLike;
  private readonly getDeviceInfo: () => ClientDeviceInfo | Promise<ClientDeviceInfo>;
  private readonly getRoute: () => string | undefined;
  private readonly now: () => Date;

  private breadcrumbs: ClientErrorBreadcrumb[] = [];
  private flushing = false;
  private cleanupHooks: Array<() => void> = [];

  constructor(options: CrashReporterOptions = {}) {
    this.endpoint = options.endpoint ?? '/api/v1/client-errors';
    this.storageKey = options.storageKey ?? DEFAULT_STORAGE_KEY;
    this.maxQueueSize = Math.max(1, options.maxQueueSize ?? DEFAULT_MAX_QUEUE);
    this.maxBatchSize = Math.min(20, Math.max(1, options.maxBatchSize ?? DEFAULT_MAX_BATCH));
    this.maxBreadcrumbs = Math.min(20, Math.max(0, options.maxBreadcrumbs ?? DEFAULT_MAX_BREADCRUMBS));
    this.releaseChannel = options.releaseChannel;
    this.storage = options.storage ?? resolveDefaultStorage();
    this.fetchImpl =
      options.fetchImpl ??
      (typeof globalThis.fetch === 'function'
        ? (input, init) => globalThis.fetch(input, init)
        : undefined);
    this.getDeviceInfo =
      options.getDeviceInfo ??
      (() => ({
        platform: 'web',
        is_online:
          typeof globalThis.navigator !== 'undefined' ? globalThis.navigator.onLine : undefined,
        locale:
          typeof globalThis.navigator !== 'undefined' ? globalThis.navigator.language : undefined,
      }));
    this.getRoute =
      options.getRoute ??
      (() => {
        const loc = (globalThis as { location?: { pathname?: string } }).location;
        return loc?.pathname;
      });
    this.now = options.now ?? (() => new Date());
  }

  addBreadcrumb(category: string, message: string): void {
    if (this.maxBreadcrumbs === 0) return;
    const entry: ClientErrorBreadcrumb = {
      ts: this.now().toISOString(),
      category: (redactSensitiveText(category, 48) ?? 'app').slice(0, 48),
      message: (redactSensitiveText(message, 300) ?? '').slice(0, 300),
    };
    this.breadcrumbs.push(entry);
    if (this.breadcrumbs.length > this.maxBreadcrumbs) {
      this.breadcrumbs = this.breadcrumbs.slice(-this.maxBreadcrumbs);
    }
  }

  getQueuedEvents(): ClientErrorEvent[] {
    const raw = this.storage.getItem(this.storageKey);
    if (!raw) return [];
    try {
      const parsed = JSON.parse(raw);
      return Array.isArray(parsed) ? (parsed as ClientErrorEvent[]) : [];
    } catch {
      this.storage.removeItem(this.storageKey);
      return [];
    }
  }

  private saveQueue(events: ClientErrorEvent[]): void {
    if (events.length === 0) {
      this.storage.removeItem(this.storageKey);
      return;
    }
    const bounded = events.slice(-this.maxQueueSize);
    this.storage.setItem(this.storageKey, JSON.stringify(bounded));
  }

  captureError(
    err: unknown,
    context: {
      source?: ClientErrorSource;
      severity?: ClientErrorSeverity;
      component?: string;
      route?: string;
    } = {}
  ): ClientErrorEvent {
    const timestamp = this.now();
    let errorName: string | undefined;
    let rawMessage: string;
    let rawStack: string | undefined;

    if (err instanceof Error) {
      errorName = err.name;
      rawMessage = err.message || err.name || 'Error';
      rawStack = err.stack;
    } else if (typeof err === 'string') {
      rawMessage = err;
    } else {
      try {
        rawMessage = JSON.stringify(err) || 'Unknown client error';
      } catch {
        rawMessage = String(err);
      }
    }

    const sanitizedMessage = redactSensitiveText(rawMessage, 1000) || 'Unknown client error';
    const event: ClientErrorEvent = {
      event_id: createEventId(timestamp),
      occurred_at: timestamp.toISOString(),
      source: context.source ?? 'manual',
      severity: context.severity ?? 'error',
      message: sanitizedMessage,
      name: redactSensitiveText(errorName, 128),
      stack: redactSensitiveText(rawStack, 4000),
      route: sanitizeRoutePath(context.route ?? this.getRoute()),
      component: redactSensitiveText(context.component, 128),
      release_channel: redactSensitiveText(this.releaseChannel, 64),
      breadcrumbs: this.breadcrumbs.slice(-this.maxBreadcrumbs),
    };

    const queue = this.getQueuedEvents();
    queue.push(event);
    this.saveQueue(queue);
    return event;
  }

  async flush(): Promise<{ sent: number; remaining: number; skippedOffline?: boolean }> {
    if (this.flushing) {
      return { sent: 0, remaining: this.getQueuedEvents().length };
    }
    const initialQueue = this.getQueuedEvents();
    if (initialQueue.length === 0) {
      return { sent: 0, remaining: 0 };
    }
    if (!this.fetchImpl) {
      return { sent: 0, remaining: initialQueue.length };
    }

    this.flushing = true;
    let sentTotal = 0;

    try {
      const device = await this.getDeviceInfo();
      if (device.is_online === false) {
        return { sent: 0, remaining: initialQueue.length, skippedOffline: true };
      }

      while (true) {
        const currentQueue = this.getQueuedEvents();
        if (currentQueue.length === 0) break;

        const batch = currentQueue.slice(0, this.maxBatchSize);
        const payload: ClientErrorBatchPayload = {
          device,
          events: batch,
        };

        const response = await this.fetchImpl(this.endpoint, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        });

        if (!response.ok) {
          break;
        }

        sentTotal += batch.length;
        const latestQueue = this.getQueuedEvents();
        const batchIds = new Set(batch.map((item) => item.event_id));
        const remaining = latestQueue.filter(
          (item, index) => !(index < batch.length && batchIds.has(item.event_id))
        );
        this.saveQueue(remaining);

        if (batch.length < this.maxBatchSize) {
          break;
        }
      }

      return { sent: sentTotal, remaining: this.getQueuedEvents().length };
    } catch {
      return { sent: sentTotal, remaining: this.getQueuedEvents().length };
    } finally {
      this.flushing = false;
    }
  }

  installGlobalHandlers(target?: {
    addEventListener?: (type: string, listener: (event: unknown) => void) => void;
    removeEventListener?: (type: string, listener: (event: unknown) => void) => void;
  }): () => void {
    this.uninstallGlobalHandlers();
    const host =
      target ??
      (globalThis as unknown as {
        addEventListener?: (type: string, listener: (event: unknown) => void) => void;
        removeEventListener?: (type: string, listener: (event: unknown) => void) => void;
      });

    if (!host || typeof host.addEventListener !== 'function') {
      return () => undefined;
    }

    const onError = (rawEvent: unknown) => {
      const evt = rawEvent as { error?: unknown; message?: string; filename?: string; lineno?: number };
      const err =
        evt?.error ??
        new Error(
          evt?.message
            ? `${evt.message}${evt.filename ? ` (${evt.filename}:${evt.lineno ?? 0})` : ''}`
            : 'Uncaught window error'
        );
      this.captureError(err, { source: 'window_error', severity: 'error' });
      void this.flush();
    };

    const onRejection = (rawEvent: unknown) => {
      const evt = rawEvent as { reason?: unknown };
      this.captureError(evt?.reason ?? 'Unhandled promise rejection', {
        source: 'unhandled_rejection',
        severity: 'error',
      });
      void this.flush();
    };

    const onOnline = () => {
      this.addBreadcrumb('network', 'Connection restored');
      void this.flush();
    };

    host.addEventListener('error', onError);
    host.addEventListener('unhandledrejection', onRejection);
    host.addEventListener('online', onOnline);

    const teardown = () => {
      host.removeEventListener?.('error', onError);
      host.removeEventListener?.('unhandledrejection', onRejection);
      host.removeEventListener?.('online', onOnline);
    };

    this.cleanupHooks.push(teardown);
    return teardown;
  }

  uninstallGlobalHandlers(): void {
    while (this.cleanupHooks.length > 0) {
      const cleanup = this.cleanupHooks.pop();
      cleanup?.();
    }
  }
}
