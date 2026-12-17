(() => {
  'use strict';

  // Theme switch lives in theme.js.
  const PRESETS = {
    halle: {
      extern_quelle: 'suedwerk-erp-demo',
      extern_id: 'SW-MOCK-2026-01',
      nummer: 'SW-API-101',
      name: 'Logistikhalle Nord — Stahlbau',
      kunde: 'RheinCargo Logistik AG (Beispiel)',
    },
    service: {
      extern_quelle: 'suedwerk-erp-demo',
      extern_id: 'SW-MOCK-2026-02',
      nummer: 'SW-API-102',
      name: '24/7 Anlagenservice Raffinerie Süd',
      kunde: 'RuhrChemie Werke AG (Beispiel)',
    },
    solar: {
      extern_quelle: 'suedwerk-erp-demo',
      extern_id: 'SW-MOCK-2026-03',
      nummer: 'SW-API-103',
      name: 'PV-Großdachanlage 2,4 MW — Modulbau',
      kunde: 'SolarPark Niederrhein GmbH (Beispiel)',
    },
  };

  const sessionBadge = document.getElementById('session-badge');
  const sessionMeta = document.getElementById('session-meta');
  const btnStart = document.getElementById('btn-start-session');
  const btnDelete = document.getElementById('btn-delete-session');
  const btnGuidedTour = document.getElementById('btn-run-guided-tour');
  const btnPush = document.getElementById('btn-push-orders');
  const btnPushBatch = document.getElementById('btn-push-batch');
  const btnRetry = document.getElementById('btn-push-retry');
  const btnPiiTest = document.getElementById('btn-test-pii');
  const pullButtons = Array.from(document.querySelectorAll('.pull-btn'));
  const presetButtons = Array.from(document.querySelectorAll('.preset-btn'));
  const daysChips = Array.from(document.querySelectorAll('.days-chip'));
  const fmtJson = document.getElementById('fmt-json');
  const fmtCsv = document.getElementById('fmt-csv');

  const traceStatus = document.getElementById('trace-status');
  const traceSummary = document.getElementById('trace-summary');
  const tracePreview = document.getElementById('trace-preview');
  const traceEndpoint = document.getElementById('trace-endpoint');
  const traceCurl = document.getElementById('trace-curl');
  const traceBody = document.getElementById('trace-body');

  let currentFormat = 'json';
  let currentDays = 180;
  let sessionActive = false;
  let manuallyDeleted = false;

  function escapeHtml(value) {
    return String(value ?? '')
      .replaceAll('&', '&amp;')
      .replaceAll('<', '&lt;')
      .replaceAll('>', '&gt;')
      .replaceAll('"', '&quot;');
  }

  function setControlsEnabled(active) {
    sessionActive = active;
    btnDelete.disabled = !active;
    btnPush.disabled = !active;
    if (btnPushBatch) btnPushBatch.disabled = !active;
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
      sessionBadge.textContent = manuallyDeleted ? 'Per DSGVO gelöscht' : 'Nicht gestartet';
      sessionMeta.hidden = true;
      sessionMeta.textContent = '';
    }
  }

  function extractRows(resource, data) {
    if (Array.isArray(data)) return data;
    if (!data || typeof data !== 'object') return [];
    if (Array.isArray(data.items)) return data.items;
    if (resource === 'zeitbuchungen') {
      const zb = Array.isArray(data.zeitbuchungen) ? data.zeitbuchungen : [];
      if (zb.length) return zb;
      if (Array.isArray(data.zeiteintraege)) return data.zeiteintraege;
    }
    if (Array.isArray(data[resource])) return data[resource];
    if (Array.isArray(data.eintraege)) return data.eintraege;
    if (Array.isArray(data.datensaetze)) return data.datensaetze;
    return [];
  }

  function renderPreviewTable(resource, data) {
    if (!tracePreview) return;
    if (typeof data === 'string') {
      tracePreview.hidden = true;
      tracePreview.innerHTML = '';
      return;
    }
    const rows = extractRows(resource, data);
    if (!rows.length) {
      tracePreview.hidden = true;
      tracePreview.innerHTML = '';
      return;
    }
    const sample = rows.slice(0, 6);
    const preferredOrder = [
      'nummer',
      'name',
      'kunde',
      'status',
      'vorname',
      'nachname',
      'rolle',
      'abteilung',
      'datum',
      'typ',
      'ist_stunden',
      'soll_stunden',
      'stunden',
      'id',
    ];
    const scalarKeys = Object.keys(sample[0]).filter((k) => {
      const v = sample[0][k];
      return v === null || typeof v !== 'object';
    });
    const nonEmptyKeys = scalarKeys.filter((k) =>
      sample.some((r) => r[k] !== null && r[k] !== undefined && String(r[k]).trim() !== '')
    );
    const pool = nonEmptyKeys.length ? nonEmptyKeys : scalarKeys;
    const cols = [
      ...preferredOrder.filter((k) => pool.includes(k)),
      ...pool.filter((k) => !preferredOrder.includes(k)),
    ].slice(0, 4);

    if (!cols.length) {
      tracePreview.hidden = true;
      tracePreview.innerHTML = '';
      return;
    }

    const head = cols.map((c) => '<th>' + escapeHtml(c) + '</th>').join('');
    const body = sample.map((r) => (
      '<tr>' + cols.map((c) => '<td>' + escapeHtml(r[c] ?? '—') + '</td>').join('') + '</tr>'
    )).join('');

    tracePreview.hidden = false;
    tracePreview.innerHTML =
      '<div class="preview-caption">Vorschau (' + rows.length + ' Datensätze, Auszug):</div>' +
      '<table class="preview-table"><thead><tr>' + head + '</tr></thead><tbody>' + body + '</tbody></table>';
  }

  function renderInspector(opts) {
    const statusOk = opts.status >= 200 && opts.status < 300;
    traceStatus.className = statusOk ? 'badge badge-active' : 'badge badge-error';
    traceStatus.textContent =
      String(opts.status) + (opts.durationMs != null ? ' · ' + opts.durationMs + ' ms' : '');
    if (traceSummary) {
      traceSummary.textContent = opts.summary || (statusOk ? 'API-Aufruf erfolgreich ausgeführt.' : 'Anfrage wurde abgewiesen.');
    }
    traceEndpoint.textContent = (opts.method || 'HTTP') + ' ' + (opts.path || '');
    traceCurl.textContent = opts.curl || '# Kein cURL fuer diesen Schritt';
    const rawText = typeof opts.body === 'string'
      ? opts.body
      : JSON.stringify(opts.body, null, 2);
    if (rawText && rawText.length > 80000) {
      traceBody.textContent =
        rawText.slice(0, 80000) +
        '\n\n... [Vorschau gekürzt bei 80.000 Zeichen — Gesamtlänge: ' +
        rawText.length +
        ' Zeichen]';
    } else {
      traceBody.textContent = rawText;
    }
    renderPreviewTable(opts.resource || '', opts.body);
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

  function applyPreset(key) {
    const p = PRESETS[key];
    if (!p) return;
    document.getElementById('input-quelle').value = p.extern_quelle;
    document.getElementById('input-ext-id').value = p.extern_id;
    document.getElementById('input-nummer').value = p.nummer;
    document.getElementById('input-name').value = p.name;
    document.getElementById('input-kunde').value = p.kunde;
    for (const btn of presetButtons) {
      btn.classList.toggle('chip-active', btn.getAttribute('data-preset') === key);
    }
  }

  function readPushPayload(overridePiiTest) {
    const quelle = document.getElementById('input-quelle').value.trim() || 'suedwerk-erp-demo';
    const externId = document.getElementById('input-ext-id').value.trim() || 'SW-MOCK-2026-01';
    const nummer = document.getElementById('input-nummer').value.trim() || 'SW-API-101';
    const name = document.getElementById('input-name').value.trim() || 'Logistikhalle Nord — Stahlbau';
    const kunde = overridePiiTest
      ? 'real.person@example.com'
      : document.getElementById('input-kunde').value.trim() || 'RheinCargo Logistik AG (Beispiel)';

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

  async function startSessionAndPreview(showDefaultPull, forceNew) {
    manuallyDeleted = false;
    const data = await apiJson('./api/session/start', {
      method: 'POST',
      body: JSON.stringify({ force_new: Boolean(forceNew) }),
    });
    renderSession(data);
    if (showDefaultPull) {
      await executePull('auftraege', 'Sandbox bereit: Testfirma & API-Key aktiv — aktuelle Aufträge geladen.');
    } else {
      const lastTrace = (data.traces && data.traces[data.traces.length - 1]) || {};
      renderInspector({
        status: lastTrace.status || 201,
        durationMs: lastTrace.duration_ms,
        method: 'POST',
        path: '/api/v1/auth/demo-sandbox + /integrations/api-keys',
        summary: 'Isolierte Testfirma (' + data.sandbox_slug + ') mit temporärem X-API-Key gestartet.',
        curl: '# Sandbox + API-Key wurden serverseitig im Showcase-Container erzeugt',
        body: data,
      });
    }
    return data;
  }

  async function executePushPayload(payload, labelHint) {
    try {
      const res = await apiJson('./api/actions/push-orders', {
        method: 'POST',
        body: JSON.stringify(payload),
      });
      const c = (res.result && res.result.anzahl) || {};
      const summary =
        (labelHint ? labelHint + ': ' : 'Auftrags-Sync abgeschlossen: ') +
        (c.angelegt || 0) + ' angelegt, ' +
        (c.aktualisiert || 0) + ' aktualisiert, ' +
        (c.unveraendert || 0) + ' unverändert (Idempotenz).';
      renderInspector({
        status: res.trace.status,
        durationMs: res.trace.duration_ms,
        method: res.trace.method,
        path: res.trace.path,
        summary,
        curl: res.trace.curl,
        body: res.result,
      });
      return res;
    } catch (err) {
      renderInspector({
        status: err.status || 422,
        method: 'POST',
        path: '/api/actions/push-orders',
        summary: 'PII-Guard oder Validierung hat die Anfrage geschützt (kein Schreibvorgang).',
        curl: '# Anfrage vom PII-Schutz oder Backend abgewiesen',
        body: err.payload || { error: err.message },
      });
      return null;
    }
  }

  async function executePull(resource, customSummary) {
    try {
      const limitParam =
        currentFormat === 'json' && (resource === 'zeitbuchungen' || resource === 'abwesenheiten')
          ? '&limit=500'
          : '';
      const res = await apiJson(
        './api/actions/pull/' + encodeURIComponent(resource) +
        '?format=' + encodeURIComponent(currentFormat) +
        '&days=' + encodeURIComponent(String(currentDays)) +
        limitParam,
        { method: 'GET' }
      );
      const rows = extractRows(resource, res.data);
      const summary =
        customSummary ||
        (currentFormat === 'csv'
          ? 'CSV-Export für "' + resource + '" (' + currentDays + ' Tage) erfolgreich geladen.'
          : rows.length + ' Datensätze für "' + resource + '" (' + currentDays + ' Tage) als JSON abgerufen.');
      renderInspector({
        status: res.trace.status,
        durationMs: res.trace.duration_ms,
        method: res.trace.method,
        path: res.trace.path,
        resource,
        summary,
        curl: res.trace.curl,
        body: res.data,
      });
      return res;
    } catch (err) {
      renderInspector({
        status: err.status || 500,
        method: 'GET',
        path: '/api/actions/pull/' + resource,
        summary: 'Abruf fehlgeschlagen (bitte ggf. neue Sandbox starten).',
        body: err.payload || { error: err.message },
      });
      return null;
    }
  }

  async function runGuidedTour() {
    if (btnGuidedTour) btnGuidedTour.disabled = true;
    try {
      if (!sessionActive) {
        await startSessionAndPreview(false);
      }
      const batchPayload = {
        extern_quelle: 'suedwerk-erp-demo',
        auftraege: Object.values(PRESETS).map((p) => ({
          extern_id: p.extern_id,
          nummer: p.nummer,
          name: p.name,
          kunde: p.kunde,
          status: 'aktiv',
        })),
      };
      await executePushPayload(batchPayload, 'Schritt 1/3 (Batch-Push)');
      await executePushPayload(batchPayload, 'Schritt 2/3 (Duplikatschutz / Idempotenz)');
      await executePull(
        'auftraege',
        'Komplett-Test abgeschlossen: 3 SüdWerk-Aufträge eingespielt, Duplikate blockiert & per GET ausgelesen.'
      );
    } finally {
      if (btnGuidedTour) btnGuidedTour.disabled = false;
    }
  }

  async function initOnLoad() {
    try {
      const status = await apiJson('./api/session/status', { method: 'GET' });
      if (status && status.active) {
        renderSession(status);
        await executePull('auftraege', 'Aktive Sandbox wiederhergestellt — aktuelle Aufträge angezeigt.');
        return;
      }
      renderSession({ active: false });
      if (!window.location.search.includes('noauto=1')) {
        await startSessionAndPreview(true);
      }
    } catch (err) {
      renderSession({ active: false });
      renderInspector({
        status: (err && err.status) || 503,
        method: 'POST',
        path: '/api/session/start',
        summary:
          err && err.status === 429
            ? 'Sandbox-Limit pro Stunde kurzzeitig erreicht — bitte Seite gleich neu laden oder bestehende Test-Sitzung nutzen.'
            : 'Automatischer Sandbox-Start vorübergehend nicht erreichbar — bitte unten erneut versuchen.',
        body: (err && err.payload) || { error: (err && err.message) || 'Unbekannter Fehler' },
      });
    }
  }

  btnStart.addEventListener('click', async () => {
    btnStart.disabled = true;
    try {
      await startSessionAndPreview(false, true);
    } catch (err) {
      renderInspector({
        status: err.status || 500,
        method: 'POST',
        path: '/api/session/start',
        summary: 'Sandbox-Start fehlgeschlagen.',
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
      manuallyDeleted = true;
      renderSession({ active: false });
      renderInspector({
        status: (data.trace && data.trace.status) || 200,
        durationMs: data.trace && data.trace.duration_ms,
        method: 'DELETE',
        path: '/api/v1/auth/demo-sandbox',
        summary: 'DSGVO-Sofortlöschung ausgeführt: Mandant und API-Key vollständig entfernt.',
        curl: '# DSGVO-Sofortloeschung ueber DELETE /api/v1/auth/demo-sandbox',
        body: data,
      });
    } catch (err) {
      renderInspector({
        status: err.status || 500,
        method: 'DELETE',
        path: '/api/session/delete',
        summary: 'Löschen fehlgeschlagen.',
        body: err.payload || { error: err.message },
      });
      if (sessionActive) btnDelete.disabled = false;
    }
  });

  if (btnGuidedTour) {
    btnGuidedTour.addEventListener('click', () => { void runGuidedTour(); });
  }
  btnPush.addEventListener('click', () => { void executePushPayload(readPushPayload(false), 'Einzel-Push'); });
  if (btnPushBatch) {
    btnPushBatch.addEventListener('click', () => {
      void executePushPayload({
        extern_quelle: 'suedwerk-erp-demo',
        auftraege: Object.values(PRESETS).map((p) => ({
          extern_id: p.extern_id,
          nummer: p.nummer,
          name: p.name,
          kunde: p.kunde,
          status: 'aktiv',
        })),
      }, 'SüdWerk 3er-Batch');
    });
  }
  btnRetry.addEventListener('click', () => { void executePushPayload(readPushPayload(false), 'Idempotenz-Prüfung'); });
  btnPiiTest.addEventListener('click', () => { void executePushPayload(readPushPayload(true), 'PII-Schutz-Test'); });

  for (const btn of presetButtons) {
    btn.addEventListener('click', () => applyPreset(btn.getAttribute('data-preset')));
  }

  for (const btn of pullButtons) {
    btn.addEventListener('click', () => {
      void executePull(btn.getAttribute('data-resource'));
    });
  }

  for (const chip of daysChips) {
    chip.addEventListener('click', () => {
      currentDays = Number(chip.getAttribute('data-days') || '180');
      for (const c of daysChips) {
        c.classList.toggle('chip-active', c === chip);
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

  void initOnLoad();
})();
