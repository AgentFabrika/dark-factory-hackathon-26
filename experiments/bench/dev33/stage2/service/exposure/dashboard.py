"""Browser dashboard served by GET /dashboard (stage-2 spec: Dashboard)."""
from __future__ import annotations

DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Exposure dashboard</title>
<style>
  body { font-family: system-ui, sans-serif; margin: 1.5rem; color: #1f2937; }
  h1 { font-size: 1.4rem; margin-top: 0; }
  .row { display: flex; gap: 0.75rem; align-items: center; flex-wrap: wrap; margin: 0.75rem 0; }
  input, select, button { font: inherit; padding: 0.35rem 0.5rem; }
  button { cursor: pointer; }
  #fleet-summary { display: flex; gap: 1.25rem; flex-wrap: wrap; margin: 1rem 0; }
  #fleet-summary .metric { border: 1px solid #d1d5db; border-radius: 0.4rem; padding: 0.6rem 0.8rem; min-width: 6rem; }
  #fleet-summary .label { display: block; font-size: 0.75rem; color: #6b7280; text-transform: uppercase; letter-spacing: 0.03em; }
  #fleet-summary .value { font-size: 1.3rem; font-variant-numeric: tabular-nums; }
  #exposures .exposure-row { display: grid; grid-template-columns: 1.2fr 1.4fr 1fr 0.7fr 0.9fr; gap: 0.5rem; padding: 0.45rem 0.5rem; border-bottom: 1px solid #e5e7eb; }
  #exposures .head { font-weight: 600; background: #f3f4f6; }
  #dashboard-error { color: #b91c1c; background: #fef2f2; border: 1px solid #fecaca; padding: 0.5rem 0.75rem; border-radius: 0.4rem; margin: 0.75rem 0; }
  [hidden] { display: none !important; }
</style>
</head>
<body>
<h1>Exposure dashboard</h1>
<div class="row">
  <label for="dashboard-token">Ops token</label>
  <input id="dashboard-token" data-testid="dashboard-token" type="password" autocomplete="off">
  <button id="dashboard-open" data-testid="dashboard-open" type="button">Open</button>
  <button id="dashboard-refresh" data-testid="dashboard-refresh" type="button">Refresh</button>
  <label for="exposures-ecosystem">Ecosystem</label>
  <select id="exposures-ecosystem" data-testid="exposures-ecosystem">
    <option value="">Every ecosystem</option>
    <option value="plain">plain</option>
    <option value="wren">wren</option>
    <option value="heron">heron</option>
    <option value="crane">crane</option>
  </select>
</div>
<div id="dashboard-error" data-testid="dashboard-error" hidden></div>
<div id="fleet-summary"></div>
<div id="exposures" data-testid="exposures"></div>
<script>
(function () {
  "use strict";
  var tokenInput = document.getElementById("dashboard-token");
  var openButton = document.getElementById("dashboard-open");
  var refreshButton = document.getElementById("dashboard-refresh");
  var ecosystemSelect = document.getElementById("exposures-ecosystem");
  var errorBox = document.getElementById("dashboard-error");
  var summaryBox = document.getElementById("fleet-summary");
  var exposuresBox = document.getElementById("exposures");
  var hasOpened = false;
  var requestSerial = 0;

  function clearFleet() {
    while (summaryBox.firstChild) {
      summaryBox.removeChild(summaryBox.firstChild);
    }
    while (exposuresBox.firstChild) {
      exposuresBox.removeChild(exposuresBox.firstChild);
    }
  }

  function showError(message) {
    errorBox.textContent = message;
    errorBox.hidden = false;
  }

  function hideError() {
    errorBox.textContent = "";
    errorBox.hidden = true;
  }

  function renderSummary(summary) {
    while (summaryBox.firstChild) {
      summaryBox.removeChild(summaryBox.firstChild);
    }
    var fields = [
      ["summary-day", "Day", summary.day],
      ["summary-open-exposures", "Open exposures", summary.open_exposures],
      ["summary-overdue", "Overdue", summary.overdue],
      ["summary-exploited-open", "Exploited open", summary.exploited_open],
      ["summary-risk", "Risk", summary.risk]
    ];
    fields.forEach(function (field) {
      var box = document.createElement("div");
      box.className = "metric";
      var label = document.createElement("span");
      label.className = "label";
      label.textContent = field[1];
      var value = document.createElement("span");
      value.className = "value";
      value.setAttribute("data-testid", field[0]);
      value.textContent = String(field[2]);
      box.appendChild(label);
      box.appendChild(value);
      summaryBox.appendChild(box);
    });
  }

  function renderExposures(rows) {
    while (exposuresBox.firstChild) {
      exposuresBox.removeChild(exposuresBox.firstChild);
    }
    rows.forEach(function (exp) {
      var row = document.createElement("div");
      row.className = "exposure-row";
      var prefix = "exposure-" + exp.deployment_id + "/" + exp.advisory_id;
      row.setAttribute("data-testid", prefix);

      var packageEl = document.createElement("span");
      packageEl.setAttribute("data-testid", prefix + "-package");
      packageEl.textContent = exp.ecosystem + " " + exp.package;

      var versionEl = document.createElement("span");
      versionEl.setAttribute("data-testid", prefix + "-version");
      versionEl.textContent = String(exp.version);

      var dueEl = document.createElement("span");
      dueEl.setAttribute("data-testid", prefix + "-due");
      dueEl.textContent = String(exp.fix_by);

      var stateEl = document.createElement("span");
      stateEl.setAttribute("data-testid", prefix + "-state");
      stateEl.textContent = exp.exploited ? "exploited" : (exp.overdue ? "overdue" : "open");

      var idsEl = document.createElement("span");
      idsEl.textContent = exp.deployment_id + " / " + exp.advisory_id;

      row.appendChild(idsEl);
      row.appendChild(packageEl);
      row.appendChild(versionEl);
      row.appendChild(dueEl);
      row.appendChild(stateEl);
      exposuresBox.appendChild(row);
    });
  }

  function fetchJson(path, token) {
    return fetch(path, {
      method: "GET",
      cache: "no-store",
      headers: { "Authorization": "Bearer " + token }
    }).then(function (response) {
      return response.text().then(function (text) {
        var payload = null;
        try { payload = text ? JSON.parse(text) : null; } catch (err) { payload = null; }
        if (!response.ok) {
          var detail = payload && payload.error && payload.error.message
            ? payload.error.message : ("HTTP " + response.status);
          throw new Error(detail);
        }
        return payload;
      });
    });
  }

  function exposuresPath() {
    var chosen = ecosystemSelect.value;
    var query = "limit=50";
    if (chosen !== "") {
      query += "&ecosystem=" + encodeURIComponent(chosen);
    }
    return "/exposures?" + query;
  }

  function loadExposuresOnly(token, serial) {
    return fetchJson(exposuresPath(), token).then(function (data) {
      if (serial !== requestSerial) { return; }
      renderExposures((data && data.exposures) || []);
    });
  }

  function loadFleet() {
    var token = tokenInput.value;
    var serial = ++requestSerial;
    clearFleet();
    Promise.all([
      fetchJson("/summary", token),
      fetchJson(exposuresPath(), token)
    ]).then(function (results) {
      if (serial !== requestSerial) { return; }
      hasOpened = true;
      renderSummary(results[0]);
      renderExposures((results[1] && results[1].exposures) || []);
      hideError();
    }).catch(function (err) {
      if (serial !== requestSerial) { return; }
      hasOpened = false;
      clearFleet();
      showError(err && err.message ? err.message : "Request failed");
    });
  }

  openButton.addEventListener("click", function () {
    loadFleet();
  });

  refreshButton.addEventListener("click", function () {
    if (!hasOpened) { return; }
    loadFleet();
  });

  ecosystemSelect.addEventListener("change", function () {
    if (!hasOpened) { return; }
    var token = tokenInput.value;
    var serial = ++requestSerial;
    loadExposuresOnly(token, serial).catch(function (err) {
      if (serial !== requestSerial) { return; }
      hasOpened = false;
      clearFleet();
      showError(err && err.message ? err.message : "Request failed");
    });
  });
})();
</script>
</body>
</html>
"""
