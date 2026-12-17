/**
 * Gemeinsame Null-Safety- und Request-Sequenz-/Abort-Guards fuer Analytics-Panels (#66).
 */
import { useCallback, useEffect, useRef } from 'react';

export function safeNumber(value: number | null | undefined, fallback = 0): number {
  return typeof value === 'number' && Number.isFinite(value) ? value : fallback;
}

export function formatFixedOrDash(
  value: number | null | undefined,
  digits = 1,
  suffix = '',
  fallback = '–',
): string {
  if (typeof value !== 'number' || !Number.isFinite(value)) return fallback;
  return `${value.toFixed(digits)}${suffix}`;
}

export function safeArray<T>(value: readonly T[] | null | undefined): T[] {
  return Array.isArray(value) ? [...value] : [];
}

export function isAbortError(err: unknown): boolean {
  if (!err || typeof err !== 'object') return false;
  const candidate = err as { name?: unknown; code?: unknown; __CANCEL__?: unknown };
  return (
    candidate.name === 'AbortError' ||
    candidate.name === 'CanceledError' ||
    candidate.code === 'ERR_CANCELED' ||
    candidate.__CANCEL__ === true
  );
}

export interface RequestGuardToken {
  readonly signal: AbortSignal;
  isCurrent: () => boolean;
}

export interface RequestGuard {
  next: () => RequestGuardToken;
  abort: () => void;
}

/**
 * Erzeugt einen Request-Sequenz- & AbortController-Guard gegen Race-Conditions.
 * Jeder neue Request bricht den vorherigen ab und entwertet spaete Alt-Antworten.
 */
export function createRequestGuard(): RequestGuard {
  let seq = 0;
  let controller: AbortController | null = null;

  const abort = () => {
    seq += 1;
    if (controller) {
      controller.abort();
      controller = null;
    }
  };

  const next = (): RequestGuardToken => {
    if (controller) {
      controller.abort();
    }
    const mySeq = ++seq;
    controller = new AbortController();
    const myController = controller;
    return {
      signal: myController.signal,
      isCurrent: () => mySeq === seq && !myController.signal.aborted,
    };
  };

  return { next, abort };
}

export function useRequestGuard(): RequestGuard {
  const guardRef = useRef<RequestGuard | null>(null);
  if (!guardRef.current) {
    guardRef.current = createRequestGuard();
  }

  useEffect(() => {
    const guard = guardRef.current;
    return () => {
      guard?.abort();
    };
  }, []);

  return guardRef.current;
}

export function useGuardedRequest() {
  const guard = useRequestGuard();
  return useCallback(
    async <T>(
      task: (signal: AbortSignal) => Promise<T>,
      handlers: {
        onStart: () => void;
        onSuccess: (result: T) => void;
        onError: (err: unknown) => void;
        onFinally: () => void;
      },
    ): Promise<void> => {
      const token = guard.next();
      handlers.onStart();
      try {
        const result = await task(token.signal);
        if (!token.isCurrent()) return;
        handlers.onSuccess(result);
      } catch (err) {
        if (!token.isCurrent() || isAbortError(err)) return;
        handlers.onError(err);
      } finally {
        if (token.isCurrent()) {
          handlers.onFinally();
        }
      }
    },
    [guard],
  );
}
