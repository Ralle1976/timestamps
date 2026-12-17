import { describe, it, expect, beforeEach, vi } from 'vitest';
import axios from 'axios';
import {
  MAX_BREADCRUMBS,
  buildClientErrorPayload,
  clearBreadcrumbs,
  extractInteractionTarget,
  getBreadcrumbs,
  recordApiFailure,
  recordBreadcrumb,
  recordInteraction,
  recordRouteTransition,
  reportClientError,
  sanitizeRoutePath,
  scrubPii,
} from '../telemetry';
import { extractRequestId } from '../../services/api';

describe('telemetry ring buffer & PII scrubbing', () => {
  beforeEach(() => {
    clearBreadcrumbs();
  });

  it('keeps at most 50 breadcrumbs in a FIFO ring buffer', () => {
    for (let i = 0; i < 65; i++) {
      recordBreadcrumb({ kind: 'info', target: `step-${i}` });
    }
    const items = getBreadcrumbs();
    expect(items).toHaveLength(MAX_BREADCRUMBS);
    expect(items[0].target).toBe('step-15');
    expect(items[items.length - 1].target).toBe('step-64');
  });

  it('scrubs emails, JWTs, Bearer tokens, query secrets, and control chars', () => {
    const fakeJwt = 'eyJ' + 'alphaBetaGamma12.deltaEpsilon12.sig1234';
    const raw = `Error for alice@example.com\r\nBearer superSecretToken ${fakeJwt} token=mySecret`;
    const cleaned = scrubPii(raw, 300, true);
    expect(cleaned).not.toContain('alice@example.com');
    expect(cleaned).not.toContain('superSecretToken');
    expect(cleaned).not.toContain(fakeJwt);
    expect(cleaned).not.toContain('mySecret');
    expect(cleaned).not.toContain('\n');
    expect(cleaned).toContain('[email]');
    expect(cleaned).toContain('[jwt]');
    expect(cleaned).toContain('Bearer [redacted]');
    expect(cleaned).toContain('token=***');

    expect(
      sanitizeRoutePath('/passwort-reset?token=secretReset123#frag')
    ).toBe('/passwort-reset');
  });

  it('deduplicates consecutive route transitions and tracks interactions safely', () => {
    expect(recordRouteTransition('/planer?foo=bar')).not.toBeNull();
    expect(recordRouteTransition('/planer?baz=qux')).toBeNull();
    expect(recordRouteTransition('/cockpit')).not.toBeNull();

    const target = extractInteractionTarget({
      tagName: 'SPAN',
      getAttribute: () => null,
      parentElement: {
        tagName: 'BUTTON',
        getAttribute: (attr: string) =>
          attr === 'data-testid' ? 'btn-save-schicht' : null,
        parentElement: null,
      },
    });
    expect(target).toBe('testid:btn-save-schicht');
    recordInteraction(target!);

    const crumbs = getBreadcrumbs();
    expect(crumbs.map((c) => `${c.kind}:${c.target}`)).toEqual([
      'route:/planer',
      'route:/cockpit',
      'click:testid:btn-save-schicht',
    ]);
  });

  it('extracts X-Request-ID and correlates API failures into error payloads', async () => {
    const err = new axios.AxiosError(
      'Request failed with status code 500',
      'ERR_BAD_RESPONSE',
      { method: 'post', url: '/zeiterfassung/clockin' } as never,
      undefined,
      {
        status: 500,
        data: { detail: 'Internal error' },
        headers: { 'x-request-id': 'req-corr-42' },
      } as never
    );

    const reqId = extractRequestId(err);
    expect(reqId).toBe('req-corr-42');

    recordApiFailure({
      method: 'post',
      url: '/zeiterfassung/clockin?token=abc',
      status: 500,
      requestId: reqId,
      detail: 'Serverfehler',
    });

    const payload = buildClientErrorPayload({
      kind: 'window_error',
      message: 'Uncaught crash',
      route: '/dashboard',
    });
    expect(payload.request_id).toBe('req-corr-42');
    expect(payload.breadcrumbs).toHaveLength(1);
    expect(payload.breadcrumbs[0]).toMatchObject({
      kind: 'api_error',
      target: 'POST /zeiterfassung/clockin',
      status_code: 500,
      request_id: 'req-corr-42',
    });

    const sent: Array<{ url: string; body: unknown }> = [];
    const ok = await reportClientError(
      { kind: 'unhandled_rejection', message: 'Promise failed' },
      (url, body) => {
        sent.push({ url, body });
      }
    );
    expect(ok).toBe(true);
    expect(sent).toHaveLength(1);
    expect(sent[0].url).toContain('/api/v1/telemetry/client-errors');

    // Duplicate burst within 2s is suppressed
    const burst = await reportClientError(
      { kind: 'unhandled_rejection', message: 'Promise failed' },
      vi.fn()
    );
    expect(burst).toBe(false);
  });
});
