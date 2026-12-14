(() => {
  'use strict';

  const sessionBadge = document.getElementById('session-badge');
  const sessionMeta = document.getElementById('session-meta');
  const btnStart = document.getElementById('btn-start-session');
  const btnDelete = document.getElementById('btn-delete-session');
  const btnPush = document.getElementById('btn-push-orders');
  const btnRetry = document.getElementById('btn-push-retry');
  const btnPiiTest = document.getElementById('btn-test-pii');
  const pullButtons = Array.from(document.querySelectorAll('.pull-btn'));
  const fmtJson = document.getElementById('fmt-json');
  const fmtCsv = document.getElementById('fmt-csv');

  const traceStatus = document.getElementById('trace-status');
  const traceEndpoint = document.getElementById('trace-endpoint');
  const traceCurl = document.getElementById('trace-curl');
  const traceBody = document.getElementById('trace-body');

  let currentFormat = 'json';
  let sessionActive = false;

  function setControlsEnabled(active) {
    sessionActive = active;
    btnDelete.disabled = !active;
    btnPush.disabled = !active;
    btnRetry.disabled = !active;
    for (const btn of pullButtons) {
      btn.disabled = !active;
    }
  }

  function renderSession(data) {
    if (data && data.active) {
      setControlsEnabled(true);
      sessionBadge.className = 'badge badge-active';
      sessionBadge.textContent = 'Sandbox aktiv (' + Math.ceil((data.ttl_sec || 3600) / 60) + ' Min.)';
      sessionMeta.hidden = false;
      sessionMeta.innerHTML =
        '<strong>Mandant-Slug:</strong> <code>' + escapeHtml(data.sandbox_slug) + '</code> &middot; ' +
        '<strong>API-Key:</strong> <code>' + escapeHtml(data.api_key_masked) + '</code> ' +
        '(Scope: <code>' + escapeHtml(data.scope) + '</code>)';
    } else {
      setControlsEnabled(false);
      sessionBadge.className = 'badge badge-idle';
      sessionBadge.textContent = 'Nicht gestartet';
      sessionMeta.hidden = true;
      sessionMeta.textContent = '';
    }
  }

  function escapeHtml(value) {
    return String(value ?? '')
      .replaceAll('&', '&amp;')
      .replaceAll('<', '&lt;')
      .replaceAll('>', '&gt;')
      .replaceAll('"', '&quot;');
  }

  function renderInspector(opts) {
    const statusOk = opts.status >= 200 && opts.status < 300;
    traceStatus.className = statusOk ? 'badge badge-active' : 'badge badge-error';
    traceStatus.textContent =
      String(opts.status) + (opts.durationMs != null ? ' · ' + opts.durationMs + ' ms' : '');
    traceEndpoint.textContent = (opts.method || 'HTTP') + ' ' + (opts.path || '');
    traceCurl.textContent = opts.curl || '# Kein cURL fuer diesen Schritt';
    if (typeof opts.body === 'string') {
      traceBody.textContent = opts.body;
    } else {
      traceBody.textContent = JSON.stringify(opts.body, null, 2);
    }
  }

  async function apiJson(url, options) {
    const res = await fetch(url, {
      credentials: 'same-origin',
      ...options,
      headers: {
        'Content-Type': 'application/json',
        ...(options && options.headers ? options.headers : {}),
      },
    });
    const text = await res.text();
    let parsed = text;
    try {
      parsed = JSON.parse(text);
    } catch {
      // plain string
    }
    if (!res.ok) {
      const err = new Error('HTTP ' + res.status);
      err.status = res.status;
      err.payload = parsed;
      throw err;
    }
    return parsed;
  }

  async function refreshStatus() {
    try {
      const status = await apiJson('./api/session/status', { method: 'GET' });
      renderSession(status);
    } catch {
      renderSession({ active: false });
    }
  }

  function readPushPayload(overridePiiTest) {
    const quelle = document.getElementById('input-quelle').value.trim() || 'api-showcase-erp';
    const externId = document.getElementById('input-ext-id').value.trim() || 'MOCK-BAU-2026-01';
    const nummer = document.getElementById('input-nummer').value.trim() || 'API-DEMO-101';
    const name = document.getElementById('input-name').value.trim() || 'Bauhof Sued Sanierung';
    const kunde = overridePiiTest
      ? 'real.person@example.com'
      : document.getElementById('input-kunde').value.trim() || 'Kommunaler Bauhof Beispielstadt';

    return {
      extern_quelle: quelle,
      auftraege: [
        {
          extern_id: externId,
          nummer,
          name,
          kunde,
          status: 'aktiv',
        },
      ],
    };
  }

  async function executePush(overridePiiTest) {
    const payload = readPushPayload(overridePiiTest);
    try {
      const res = await apiJson('./api/actions/push-orders', {
        method: 'POST',
        body: JSON.stringify(payload),
      });
      renderInspector({
        status: res.trace.status,
        durationMs: res.trace.duration_ms,
        method: res.trace.method,
        path: res.trace.path,
        curl: res.trace.curl,
        body: res.result,
      });
    } catch (err) {
      renderInspector({
        status: err.status || 422,
        method: 'POST',
        path: '/api/actions/push-orders',
        curl: '# Anfrage vom PII-Schutz oder Backend abgewiesen',
        body: err.payload || { error: err.message },
      });
    }
  }

  btnStart.addEventListener('click', async () => {
    btnStart.disabled = true;
    try {
      const data = await apiJson('./api/session/start', { method: 'POST', body: '{}' });
      renderSession(data);
      const lastTrace = (data.traces && data.traces[data.traces.length - 1]) || {};
      renderInspector({
        status: lastTrace.status || 201,
        durationMs: lastTrace.duration_ms,
        method: 'POST',
        path: '/api/v1/auth/demo-sandbox + /integrations/api-keys',
        curl: '# Sandbox + API-Key wurden serverseitig im Showcase-Container erzeugt',
        body: data,
      });
    } catch (err) {
      renderInspector({
        status: err.status || 500,
        method: 'POST',
        path: '/api/session/start',
        body: err.payload || { error: err.message },
      });
    } finally {
      btnStart.disabled = false;
    }
  });

  btnDelete.addEventListener('click', async () => {
    btnDelete.disabled = true;
    try {
      const data = await apiJson('./api/session/delete', { method: 'DELETE' });
      renderSession({ active: false });
      renderInspector({
        status: (data.trace && data.trace.status) || 200,
        durationMs: data.trace && data.trace.duration_ms,
        method: 'DELETE',
        path: '/api/v1/auth/demo-sandbox',
        curl: '# DSGVO-Sofortloeschung ueber DELETE /api/v1/auth/demo-sandbox',
        body: data,
      });
    } catch (err) {
      renderInspector({
        status: err.status || 500,
        method: 'DELETE',
        path: '/api/session/delete',
        body: err.payload || { error: err.message },
      });
      if (sessionActive) btnDelete.disabled = false;
    }
  });

  btnPush.addEventListener('click', () => executePush(false));
  btnRetry.addEventListener('click', () => executePush(false));
  btnPiiTest.addEventListener('click', () => executePush(true));

  for (const btn of pullButtons) {
    btn.addEventListener('click', async () => {
      const resource = btn.getAttribute('data-resource');
      try {
        const res = await apiJson(
          './api/actions/pull/' + encodeURIComponent(resource) + '?format=' + encodeURIComponent(currentFormat),
          { method: 'GET' }
        );
        renderInspector({
          status: res.trace.status,
          durationMs: res.trace.duration_ms,
          method: res.trace.method,
          path: res.trace.path,
          curl: res.trace.curl,
          body: res.data,
        });
      } catch (err) {
        renderInspector({
          status: err.status || 500,
          method: 'GET',
          path: '/api/actions/pull/' + resource,
          body: err.payload || { error: err.message },
        });
      }
    });
  }

  fmtJson.addEventListener('click', () => {
    currentFormat = 'json';
    fmtJson.classList.add('chip-active');
    fmtCsv.classList.remove('chip-active');
  });
  fmtCsv.addEventListener('click', () => {
    currentFormat = 'csv';
    fmtCsv.classList.add('chip-active');
    fmtJson.classList.remove('chip-active');
  });

  refreshStatus();
})();
