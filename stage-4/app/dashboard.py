"""Server-rendered operations dashboard (GET /dashboard, no token, no external loads)."""

DASHBOARD_HTML = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="icon" href="data:,">
<title>Exposure - Operations Dashboard</title>
<style>
  :root {
    --bg: #f4f6f8;
    --panel: #ffffff;
    --ink: #14212e;
    --muted: #52616f;
    --line: #d5dce3;
    --accent: #0b5cad;
    --accent-ink: #ffffff;
    --error-bg: #fdecec;
    --error-line: #b42318;
    --error-ink: #7a140d;
    --radius: 8px;
    --space: 16px;
  }
  * { box-sizing: border-box; }
  html, body { margin: 0; padding: 0; }
  body {
    background: var(--bg);
    color: var(--ink);
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto,
      Helvetica, Arial, sans-serif;
    font-size: 15px;
    line-height: 1.45;
    overflow-x: hidden;
  }
  .wrap {
    max-width: 1120px;
    margin: 0 auto;
    padding: calc(var(--space) * 1.5) var(--space) calc(var(--space) * 2);
  }
  header h1 {
    font-size: 24px;
    line-height: 1.25;
    margin: 0 0 4px;
    letter-spacing: -0.01em;
  }
  header p { margin: 0; color: var(--muted); }
  .controls {
    display: flex;
    flex-wrap: wrap;
    align-items: flex-end;
    gap: 12px;
    margin: var(--space) 0;
    padding: var(--space);
    background: var(--panel);
    border: 1px solid var(--line);
    border-radius: var(--radius);
  }
  .field { display: flex; flex-direction: column; gap: 4px; min-width: 0; flex: 1 1 200px; }
  label { font-size: 13px; font-weight: 600; color: var(--muted); }
  input, select {
    width: 100%;
    max-width: 100%;
    min-width: 0;
    font: inherit;
    color: var(--ink);
    background: #ffffff;
    border: 1px solid #9aa8b5;
    border-radius: 6px;
    padding: 8px 10px;
    min-height: 38px;
  }
  button {
    font: inherit;
    font-weight: 600;
    border-radius: 6px;
    padding: 8px 14px;
    min-height: 38px;
    cursor: pointer;
    border: 1px solid var(--accent);
    background: var(--accent);
    color: var(--accent-ink);
  }
  button.secondary {
    background: #ffffff;
    color: var(--accent);
  }
  button:hover { filter: brightness(0.96); }
  input:focus-visible, select:focus-visible, button:focus-visible {
    outline: 3px solid #7fb2e5;
    outline-offset: 2px;
  }
  [hidden] { display: none !important; }
  #error-box {
    margin: 0 0 var(--space);
    padding: 12px 14px;
    border-radius: var(--radius);
    border: 1px solid var(--error-line);
    background: var(--error-bg);
    color: var(--error-ink);
    font-weight: 600;
    overflow-wrap: anywhere;
  }
  #status { min-height: 22px; margin: 0 0 8px; color: var(--muted); font-size: 14px; }
  .summary-grid {
    display: grid;
    grid-template-columns: repeat(5, minmax(0, 1fr));
    gap: 12px;
    margin-bottom: var(--space);
  }
  .card {
    background: var(--panel);
    border: 1px solid var(--line);
    border-radius: var(--radius);
    padding: 12px;
    display: flex;
    flex-direction: column;
    gap: 4px;
    min-width: 0;
  }
  .card-label { font-size: 13px; color: var(--muted); }
  .card-value { font-size: 22px; font-weight: 700; overflow-wrap: anywhere; }
  .panel {
    background: var(--panel);
    border: 1px solid var(--line);
    border-radius: var(--radius);
    padding: var(--space);
    min-width: 0;
  }
  .panel h2 { margin: 0 0 12px; font-size: 17px; }
  .exposures { display: flex; flex-direction: column; gap: 8px; min-width: 0; }
  .row {
    display: grid;
    grid-template-columns: minmax(0, 1.6fr) minmax(0, 1fr) minmax(0, 0.7fr) minmax(0, 0.8fr);
    gap: 8px;
    padding: 10px;
    border: 1px solid var(--line);
    border-radius: 6px;
    min-width: 0;
  }
  .cell { display: flex; flex-direction: column; gap: 2px; min-width: 0; }
  .cell-label { font-size: 12px; color: var(--muted); }
  .cell-value { font-weight: 600; overflow-wrap: anywhere; word-break: break-word; }
  .state-open { color: #14532d; }
  .state-overdue { color: #7a4b00; }
  .state-exploited { color: var(--error-ink); }
  #empty-state { margin: 4px 0 0; color: var(--muted); }
  @media (max-width: 760px) {
    .summary-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .row { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  }
  @media (max-width: 420px) {
    .wrap { padding: 12px 10px 24px; }
    .summary-grid { grid-template-columns: 1fr; }
    .row { grid-template-columns: 1fr; }
    .controls { padding: 12px; }
    .field { flex-basis: 100%; }
  }
</style>
</head>
<body>
<main class="wrap">
  <header>
    <h1>Exposure operations</h1>
    <p>Open exposures and daily risk for the fleet.</p>
  </header>
  <section class="controls" aria-label="Fleet controls">
    <div class="field">
      <label for="token-input">Ops token</label>
      <input id="token-input" data-testid="dashboard-token" type="password"
             autocomplete="off" placeholder="Enter ops token">
    </div>
    <button type="button" id="open-button" data-testid="dashboard-open">Open fleet</button>
    <button type="button" id="refresh-button" class="secondary"
            data-testid="dashboard-refresh">Refresh</button>
    <div class="field">
      <label for="eco-select">Ecosystem</label>
      <select id="eco-select" data-testid="exposures-ecosystem">
        <option value="">All ecosystems</option>
        <option value="plain">plain</option>
        <option value="wren">wren</option>
        <option value="heron">heron</option>
        <option value="crane">crane</option>
      </select>
    </div>
  </section>
  <div data-testid="dashboard-error" id="error-box" role="alert" hidden></div>
  <p id="status" role="status" aria-live="polite"></p>
  <section id="fleet" hidden aria-busy="false">
    <div class="summary-grid" id="summary-grid">
      <div class="card">
        <span class="card-label">Day</span>
        <span class="card-value" data-testid="summary-day">0</span>
      </div>
      <div class="card">
        <span class="card-label">Open exposures</span>
        <span class="card-value" data-testid="summary-open-exposures">0</span>
      </div>
      <div class="card">
        <span class="card-label">Overdue</span>
        <span class="card-value" data-testid="summary-overdue">0</span>
      </div>
      <div class="card">
        <span class="card-label">Exploited open</span>
        <span class="card-value" data-testid="summary-exploited-open">0</span>
      </div>
      <div class="card">
        <span class="card-label">Risk</span>
        <span class="card-value" data-testid="summary-risk">0</span>
      </div>
    </div>
    <div class="panel">
      <h2>Open exposures</h2>
      <div data-testid="exposures" id="exposures" class="exposures"></div>
      <p id="empty-state" hidden>No open exposures.</p>
    </div>
  </section>
</main>
<script>
(function () {
  "use strict";
  var tokenInput = document.querySelector('[data-testid="dashboard-token"]');
  var openButton = document.querySelector('[data-testid="dashboard-open"]');
  var refreshButton = document.querySelector('[data-testid="dashboard-refresh"]');
  var ecoSelect = document.querySelector('[data-testid="exposures-ecosystem"]');
  var errorBox = document.querySelector('[data-testid="dashboard-error"]');
  var fleet = document.getElementById("fleet");
  var summaryGrid = document.getElementById("summary-grid");
  var exposuresEl = document.querySelector('[data-testid="exposures"]');
  var statusEl = document.getElementById("status");
  var emptyEl = document.getElementById("empty-state");
  var loaded = false;
  var sequence = 0;

  var summaryFields = {
    "summary-day": document.querySelector('[data-testid="summary-day"]'),
    "summary-open-exposures": document.querySelector('[data-testid="summary-open-exposures"]'),
    "summary-overdue": document.querySelector('[data-testid="summary-overdue"]'),
    "summary-exploited-open": document.querySelector('[data-testid="summary-exploited-open"]'),
    "summary-risk": document.querySelector('[data-testid="summary-risk"]')
  };

  function clearFleet() {
    loaded = false;
    fleet.hidden = true;
    fleet.setAttribute("aria-busy", "false");
    Object.keys(summaryFields).forEach(function (key) {
      summaryFields[key].textContent = "0";
    });
    exposuresEl.replaceChildren();
    emptyEl.hidden = true;
  }

  function hideError() {
    errorBox.textContent = "";
    errorBox.hidden = true;
  }

  function showError(message) {
    clearFleet();
    errorBox.textContent = message || "Could not load the fleet.";
    errorBox.hidden = false;
    statusEl.textContent = "";
  }

  function exposuresPath(ecosystem) {
    var path = "/exposures?limit=50";
    if (ecosystem) {
      path += "&ecosystem=" + encodeURIComponent(ecosystem);
    }
    return path;
  }

  async function getJson(path, token) {
    var response = await fetch(path, {
      headers: { "Authorization": "Bearer " + token },
      cache: "no-store"
    });
    var data = null;
    try {
      data = await response.json();
    } catch (err) {
      data = null;
    }
    if (!response.ok) {
      var message = "Request failed (" + response.status + ")";
      if (data && data.error && typeof data.error.message === "string" &&
          data.error.message) {
        message = data.error.message;
      }
      var failure = new Error(message);
      failure.status = response.status;
      throw failure;
    }
    return data;
  }

  function renderSummary(summary) {
    var values = {
      "summary-day": summary.day,
      "summary-open-exposures": summary.open_exposures,
      "summary-overdue": summary.overdue,
      "summary-exploited-open": summary.exploited_open,
      "summary-risk": summary.risk
    };
    Object.keys(values).forEach(function (key) {
      summaryFields[key].textContent = String(values[key]);
    });
  }

  function renderExposures(exposures) {
    var rows = [];
    for (var i = 0; i < exposures.length; i += 1) {
      var exp = exposures[i];
      var base = "exposure-" + exp.deployment_id + "/" + exp.advisory_id;
      var state = exp.exploited ? "exploited" : (exp.overdue ? "overdue" : "open");
      var row = document.createElement("div");
      row.className = "row";
      row.setAttribute("data-testid", base);
      var fields = [
        ["Package", "package", exp.ecosystem + " " + exp.package],
        ["Version", "version", exp.version],
        ["Due", "due", String(exp.fix_by)],
        ["State", "state", state]
      ];
      for (var j = 0; j < fields.length; j += 1) {
        var label = fields[j][0];
        var suffix = fields[j][1];
        var value = fields[j][2];
        var cell = document.createElement("div");
        cell.className = "cell";
        var caption = document.createElement("span");
        caption.className = "cell-label";
        caption.textContent = label;
        var content = document.createElement("span");
        content.className = "cell-value state-" + state;
        content.setAttribute("data-testid", base + "-" + suffix);
        content.textContent = value;
        cell.appendChild(caption);
        cell.appendChild(content);
        row.appendChild(cell);
      }
      rows.push(row);
    }
    exposuresEl.replaceChildren.apply(exposuresEl, rows);
    emptyEl.hidden = rows.length !== 0;
  }

  async function checkToken(token) {
    var response = await fetch("/dashboard/check", {
      headers: { "Authorization": "Bearer " + token },
      cache: "no-store"
    });
    if (!response.ok) {
      throw new Error("Could not verify the token.");
    }
    var data = await response.json();
    return !!(data && data.ok === true);
  }

  async function loadFleet() {
    sequence += 1;
    var mine = sequence;
    var token = tokenInput.value;
    var ecosystem = ecoSelect.value;
    statusEl.textContent = "Loading the fleet...";
    fleet.setAttribute("aria-busy", "true");
    try {
      var valid = await checkToken(token);
      if (mine !== sequence) {
        return;
      }
      if (!valid) {
        showError("That token is not the ops token.");
        return;
      }
      var results = await Promise.all([
        getJson("/summary", token),
        getJson(exposuresPath(ecosystem), token)
      ]);
      if (mine !== sequence) {
        return;
      }
      hideError();
      renderSummary(results[0]);
      renderExposures(Array.isArray(results[1].exposures) ? results[1].exposures : []);
      fleet.hidden = false;
      loaded = true;
      statusEl.textContent = "Fleet loaded.";
    } catch (err) {
      if (mine !== sequence) {
        return;
      }
      showError(err && err.message ? err.message : "Could not load the fleet.");
    } finally {
      if (mine === sequence) {
        fleet.setAttribute("aria-busy", "false");
      }
    }
  }

  async function reloadExposures() {
    sequence += 1;
    var mine = sequence;
    var token = tokenInput.value;
    var ecosystem = ecoSelect.value;
    statusEl.textContent = "Loading exposures...";
    try {
      var page = await getJson(exposuresPath(ecosystem), token);
      if (mine !== sequence) {
        return;
      }
      hideError();
      renderExposures(Array.isArray(page.exposures) ? page.exposures : []);
      fleet.hidden = false;
      loaded = true;
      statusEl.textContent = "Exposures loaded.";
    } catch (err) {
      if (mine !== sequence) {
        return;
      }
      showError(err && err.message ? err.message : "Could not load exposures.");
    }
  }

  openButton.addEventListener("click", loadFleet);
  refreshButton.addEventListener("click", loadFleet);
  ecoSelect.addEventListener("change", function () {
    if (loaded) {
      reloadExposures();
    }
  });
  tokenInput.addEventListener("keydown", function (event) {
    if (event.key === "Enter") {
      loadFleet();
    }
  });

  clearFleet();
  errorBox.hidden = true;
})();
</script>
</body>
</html>
"""
