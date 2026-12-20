"""Self-contained HTML dashboard for the Stage 2 Exposure service."""

DASHBOARD_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Exposure operations dashboard</title>
<style>
  :root { color-scheme: light; }
  * { box-sizing: border-box; }
  [hidden] { display: none !important; }
  html, body { margin: 0; padding: 0; }
  body {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto,
      Helvetica, Arial, sans-serif;
    background: #f3f5f8;
    color: #172033;
    line-height: 1.45;
  }
  .page {
    width: 100%;
    max-width: 1120px;
    margin: 0 auto;
    padding: 20px 16px 40px;
  }
  h1 { font-size: 1.35rem; margin: 0 0 14px; font-weight: 650; }
  .controls {
    display: flex;
    flex-wrap: wrap;
    gap: 10px 12px;
    align-items: end;
    background: #ffffff;
    border: 1px solid #d7deea;
    border-radius: 10px;
    padding: 14px;
    margin-bottom: 14px;
  }
  .field { display: flex; flex-direction: column; gap: 4px; min-width: 0; }
  .field.token { flex: 1 1 260px; }
  .field label { font-size: 0.8rem; color: #44506a; font-weight: 600; }
  input, select {
    font: inherit;
    min-height: 38px;
    padding: 7px 10px;
    border: 1px solid #b9c4d6;
    border-radius: 7px;
    background: #fff;
    color: #172033;
    max-width: 100%;
  }
  input { width: 100%; }
  button {
    font: inherit;
    font-weight: 600;
    min-height: 38px;
    padding: 7px 16px;
    border: 1px solid #1c5d99;
    border-radius: 7px;
    background: #1c5d99;
    color: #fff;
    cursor: pointer;
  }
  button.secondary { background: #fff; color: #1c5d99; }
  button:hover { filter: brightness(0.96); }
  .error {
    margin: 0 0 14px;
    padding: 11px 14px;
    border: 1px solid #d14343;
    border-radius: 8px;
    background: #fff0f0;
    color: #8c1d1d;
    overflow-wrap: anywhere;
  }
  .summary {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
    gap: 10px;
    margin-bottom: 16px;
  }
  .card {
    background: #fff;
    border: 1px solid #d7deea;
    border-radius: 10px;
    padding: 12px 14px;
    min-width: 0;
  }
  .card .label {
    display: block;
    font-size: 0.78rem;
    color: #55617a;
    margin-bottom: 4px;
  }
  .card .value {
    display: block;
    font-size: 1.35rem;
    font-weight: 650;
    font-variant-numeric: tabular-nums;
    overflow-wrap: anywhere;
  }
  .exposures-panel {
    background: #fff;
    border: 1px solid #d7deea;
    border-radius: 10px;
    padding: 12px;
    min-width: 0;
  }
  .exposures { display: flex; flex-direction: column; gap: 8px; min-width: 0; }
  .exposure-row {
    display: grid;
    grid-template-columns: minmax(0, 2.2fr) minmax(0, 1.5fr) minmax(0, 0.8fr)
      minmax(0, 0.8fr) minmax(0, 0.9fr);
    gap: 10px;
    align-items: center;
    border: 1px solid #e2e8f1;
    border-radius: 8px;
    padding: 9px 10px;
    min-width: 0;
  }
  .exposure-row > span {
    min-width: 0;
    overflow-wrap: anywhere;
    word-break: break-word;
  }
  .exposure-row .package { font-weight: 600; }
  .state { font-weight: 700; }
  .state.exploited { color: #a11d1d; }
  .state.overdue { color: #995c00; }
  .state.open { color: #1b5f8f; }
  @media (max-width: 620px) {
    .page { padding: 14px 10px 28px; }
    .exposure-row {
      grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
    }
    .exposure-row .package { grid-column: 1 / -1; }
  }
</style>
</head>
<body>
<main class="page">
  <h1>Exposure operations dashboard</h1>
  <div class="controls">
    <div class="field token">
      <label for="ops-token">Ops token</label>
      <input id="ops-token" data-testid="dashboard-token" type="text"
             autocomplete="off" spellcheck="false">
    </div>
    <div class="field">
      <label for="ecosystem-filter">Ecosystem</label>
      <select id="ecosystem-filter" data-testid="exposures-ecosystem">
        <option value="">all ecosystems</option>
        <option value="plain">plain</option>
        <option value="wren">wren</option>
        <option value="heron">heron</option>
        <option value="crane">crane</option>
      </select>
    </div>
    <button type="button" data-testid="dashboard-open" id="open-button">Open</button>
    <button type="button" class="secondary" data-testid="dashboard-refresh"
            id="refresh-button">Refresh</button>
  </div>
  <div class="error" data-testid="dashboard-error" id="error-box"
       role="alert" hidden></div>
  <section id="fleet" hidden aria-live="polite">
    <section class="summary" aria-label="Fleet summary">
      <div class="card"><span class="label">Day</span>
        <span class="value" data-testid="summary-day">0</span></div>
      <div class="card"><span class="label">Open exposures</span>
        <span class="value" data-testid="summary-open-exposures">0</span></div>
      <div class="card"><span class="label">Overdue</span>
        <span class="value" data-testid="summary-overdue">0</span></div>
      <div class="card"><span class="label">Exploited open</span>
        <span class="value" data-testid="summary-exploited-open">0</span></div>
      <div class="card"><span class="label">Risk</span>
        <span class="value" data-testid="summary-risk">0</span></div>
    </section>
    <section class="exposures-panel" aria-label="Open exposures">
      <div class="exposures" data-testid="exposures" id="exposures"></div>
    </section>
  </section>
</main>
<script>
(function () {
  "use strict";
  var tokenInput = document.querySelector('[data-testid="dashboard-token"]');
  var openButton = document.querySelector('[data-testid="dashboard-open"]');
  var refreshButton = document.querySelector('[data-testid="dashboard-refresh"]');
  var errorBox = document.querySelector('[data-testid="dashboard-error"]');
  var fleet = document.getElementById('fleet');
  var ecosystemSelect = document.querySelector('[data-testid="exposures-ecosystem"]');
  var exposuresBox = document.querySelector('[data-testid="exposures"]');
  var summaryIds = ['summary-day', 'summary-open-exposures', 'summary-overdue',
    'summary-exploited-open', 'summary-risk'];
  var summaryFields = ['day', 'open_exposures', 'overdue', 'exploited_open', 'risk'];
  var opened = false;
  var generation = 0;

  function summaryElement(testid) {
    return document.querySelector('[data-testid="' + testid + '"]');
  }

  function hideFleet() {
    fleet.hidden = true;
    exposuresBox.textContent = '';
    for (var i = 0; i < summaryIds.length; i += 1) {
      var element = summaryElement(summaryIds[i]);
      if (element) { element.textContent = '0'; }
    }
  }

  function showError(message) {
    opened = false;
    hideFleet();
    errorBox.textContent = message || 'Could not read the fleet with this token.';
    errorBox.hidden = false;
  }

  function clearError() {
    errorBox.hidden = true;
    errorBox.textContent = '';
  }

  function setSummary(summary) {
    for (var i = 0; i < summaryFields.length; i += 1) {
      var element = summaryElement(summaryIds[i]);
      var value = summary[summaryFields[i]];
      element.textContent = (typeof value === 'number' && isFinite(value)) ?
        String(value) : '0';
    }
  }

  function appendText(parent, testid, text, className) {
    var element = document.createElement('span');
    element.setAttribute('data-testid', testid);
    if (className) { element.className = className; }
    element.textContent = text;
    parent.appendChild(element);
    return element;
  }

  function renderRows(rows) {
    exposuresBox.textContent = '';
    for (var i = 0; i < rows.length; i += 1) {
      var row = rows[i];
      var rowEl = document.createElement('div');
      rowEl.className = 'exposure-row';
      var rowId = 'exposure-' + row.deployment_id + '/' + row.advisory_id;
      rowEl.setAttribute('data-testid', rowId);
      appendText(rowEl, rowId + '-package',
        row.ecosystem + ' ' + row.package, 'package');
      appendText(rowEl, rowId + '-version', String(row.version), 'version');
      appendText(rowEl, rowId + '-due', String(row.fix_by), 'due');
      var state = row.exploited ? 'exploited' :
        (row.overdue ? 'overdue' : 'open');
      appendText(rowEl, rowId + '-state', state, 'state ' + state);
      exposuresBox.appendChild(rowEl);
    }
  }

  function fetchJson(path, token) {
    var request;
    try {
      request = fetch(path, {
        method: 'GET',
        cache: 'no-store',
        headers: {'Authorization': 'Bearer ' + token}
      });
    } catch (err) {
      return Promise.reject(err);
    }
    return request.then(function (response) {
      if (!response.ok) {
        throw new Error('request failed with status ' + response.status);
      }
      return response.json();
    });
  }

  function exposuresPath() {
    var ecosystem = ecosystemSelect.value;
    if (ecosystem) {
      return '/exposures?ecosystem=' + encodeURIComponent(ecosystem) + '&limit=50';
    }
    return '/exposures?limit=50';
  }

  function loadFleet(token) {
    var mine = ++generation;
    clearError();
    return Promise.all([
      fetchJson('/summary', token),
      fetchJson(exposuresPath(), token)
    ]).then(function (results) {
      if (mine !== generation) { return; }
      opened = true;
      setSummary(results[0]);
      renderRows(results[1].exposures || []);
      fleet.hidden = false;
      errorBox.hidden = true;
      errorBox.textContent = '';
    }).catch(function () {
      if (mine !== generation) { return; }
      showError('The token is not the ops token, so the fleet was not shown.');
    });
  }

  function loadExposures(token) {
    var mine = ++generation;
    fetchJson(exposuresPath(), token).then(function (data) {
      if (mine !== generation) { return; }
      renderRows(data.exposures || []);
      fleet.hidden = false;
      clearError();
    }).catch(function () {
      if (mine !== generation) { return; }
      showError('The token is not the ops token, so the fleet was not shown.');
    });
  }

  openButton.addEventListener('click', function () {
    loadFleet(tokenInput.value);
  });

  refreshButton.addEventListener('click', function () {
    loadFleet(tokenInput.value);
  });

  ecosystemSelect.addEventListener('change', function () {
    if (!opened) { return; }
    exposuresBox.textContent = '';
    loadExposures(tokenInput.value);
  });
})();
</script>
</body>
</html>
"""
