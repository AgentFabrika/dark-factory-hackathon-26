// Operator-only browser checks against the generated world. No real user tokens.
const { chromium } = require("/pw");
const { ops } = JSON.parse(require("node:fs").readFileSync(0, "utf8"));
const url = "http://127.0.0.1:8080";
async function run() {
  const browser = await chromium.launch({ headless: true });
  try {
    const ctx = await browser.newContext({
      viewport: { width: 1366, height: 850 },
    });
    const page = await ctx.newPage();
    page.setDefaultTimeout(4000);
    const out = { external: 0, js_errors: 0 };
    page.on("pageerror", () => out.js_errors++);
    await page.route("**/*", (r) => {
      if (new URL(r.request().url()).origin === url) return r.continue();
      out.external++;
      return r.abort();
    });
    const t = (id) => page.getByTestId(id);
    const api = async (path) => {
      const r = await ctx.request.get(url + path, {
        headers: { Authorization: "Bearer " + ops },
      });
      if (!r.ok()) throw new Error("fixture read");
      return r.json();
    };
    const hidden = async () =>
      !(await page
        .locator(
          '[data-testid^="summary-"]:visible,[data-testid^="exposure-"]:visible',
        )
        .count());
    const opening = async (token) => {
      await t("dashboard-token").fill(token);
      await t("dashboard-open").click();
    };
    async function rows(eco) {
      const apiRows = (
        await api("/exposures?limit=50" + (eco ? "&ecosystem=" + eco : ""))
      ).exposures;
      const data = apiRows.map((r) => [
        "exposure-" + r.deployment_id + "/" + r.advisory_id,
        r.ecosystem + " " + r.package,
        r.version,
        String(r.fix_by),
        r.exploited ? "exploited" : r.overdue ? "overdue" : "open",
      ]);
      await page.waitForFunction((data) => {
        const el = document.querySelector('[data-testid="exposures"]');
        return (
          !!el &&
          data.length === el.children.length &&
          data.every(([id, ...v], i) => {
            const row = el.children[i];
            return (
              row.dataset.testid === id &&
              ["package", "version", "due", "state"].every(
                (key, j) =>
                  row
                    .querySelector('[data-testid="' + id + "-" + key + '"]')
                    ?.innerText.trim() === v[j],
              )
            );
          })
        );
      }, data);
      return data.length;
    }
    await page.goto(url + "/dashboard");
    out.hidden_before_open = await hidden();
    await opening("invalid-fixture");
    await t("dashboard-error").waitFor();
    out.hidden_wrong = await hidden();
    await opening(ops);
    await t("summary-day").waitFor();
    const summary = await api("/summary");
    out.summary = true;
    for (const k of [
      "day",
      "open_exposures",
      "overdue",
      "exploited_open",
      "risk",
    ]) {
      if (
        (await t("summary-" + k.replaceAll("_", "-")).innerText()).trim() !==
        String(summary[k])
      )
        out.summary = false;
    }
    out.rows = { all: await rows("") };
    out.widths = [];
    for (const [width, height] of [
      [1366, 850],
      [768, 1024],
      [390, 844],
      [360, 800],
    ]) {
      await page.setViewportSize({ width, height });
      const metrics = await page.evaluate(() => {
        const r = document.querySelector('[data-testid="exposures"]');
        const cells = Array.from(r.children).flatMap((el) =>
          Array.from(el.children),
        );
        return {
          width: innerWidth,
          extra: document.documentElement.scrollWidth - innerWidth,
          offscreen: cells.filter(
            (c) => c.getBoundingClientRect().right > innerWidth + 1,
          ).length,
          headers: document.querySelectorAll('th,[role="columnheader"]').length,
          minButton: Math.min(
            ...Array.from(
              document.querySelectorAll("button"),
              (n) => n.getBoundingClientRect().height,
            ),
          ),
        };
      });
      out.widths.push(metrics);
    }
    for (const ecosystem of ["plain", "wren", "heron", "crane"]) {
      await t("exposures-ecosystem").selectOption(ecosystem);
      out.rows[ecosystem] = await rows(ecosystem);
    }
    const done = page.waitForResponse(
      (r) => new URL(r.url()).pathname === "/summary",
    );
    await t("dashboard-refresh").click();
    await done;
    out.refresh =
      (await rows("crane")) === out.rows.crane &&
      (await t("exposures-ecosystem").inputValue()) === "crane" &&
      (await t("dashboard-token").inputValue()) === ops;
    await opening("invalid-again");
    await t("dashboard-error").waitFor();
    out.hidden_after = await hidden();
    // A second synthetic state with legal maximum-length identifiers and package names.
    const deployment_id = "d".repeat(64),
      advisory_id = "a".repeat(64);
    const pkg = { ecosystem: "plain", package: "p".repeat(64) };
    const send = async (path, body, actor, status) => {
      const reply = await ctx.request.post(url + path, {
        data: body,
        headers: actor
          ? {
              Authorization: "Bearer " + actor,
              "Idempotency-Key": "fixture-" + status + path,
            }
          : {},
      });
      if (reply.status() !== status)
        throw Error("fixture failed " + path + " " + reply.status());
    };
    await send(
      "/_test/reset",
      {
        teams: [{ team_id: "T", token: "local-team" }],
        deployments: [
          { deployment_id, team_id: "T", windows: [0], criticality: 5 },
        ],
        feed_token: "local-feed",
        scanner_token: "local-scanner",
        ops_token: ops,
      },
      null,
      204,
    );
    await send(
      "/releases",
      { ...pkg, version: "1.0.0", day: 0 },
      "local-feed",
      201,
    );
    await send(
      "/advisories",
      {
        ...pkg,
        advisory_id,
        severity: 90,
        likelihood: 10,
        day: 0,
        ranges: [{ introduced: "1.0.0", fixed: "2.0.0" }],
      },
      "local-feed",
      201,
    );
    await send(
      "/deployments/" + deployment_id + "/scans",
      { day: 0, packages: [{ ...pkg, version: "1.0.0" }] },
      "local-scanner",
      200,
    );
    await page.reload();
    await opening(ops);
    await t("summary-day").waitFor();
    if ((await rows("")) !== 1) throw Error("missing long-id row");
    // Diagnostic in this browser only. Measure the same DOM before and after reflow.
    const readWidths = async () => {
      const widths = [];
      for (const width of [1366, 768, 390, 360]) {
        await page.setViewportSize({ width, height: 844 });
        widths.push(
          await page.evaluate(() => ({
            width: innerWidth,
            extra: document.documentElement.scrollWidth - innerWidth,
            statusVisible:
              document
                .querySelector('[data-testid$="-state"]')
                .getBoundingClientRect().right <=
              innerWidth + 1,
          })),
        );
      }
      return widths;
    };
    out.long_ids = await readWidths();

    await page.addStyleTag({
      content: `
    #exposures .exposure-row {overflow-wrap:anywhere}
    @media(max-width:900px) {
      #exposures .exposure-row {grid-template-columns:minmax(0,1fr) auto auto}
      #exposures .exposure-row > :nth-child(-n+2) {grid-column:1/-1}
    }`,
    });
    out.reflow = await readWidths();
    if ((await rows("")) !== 1) throw Error("reflow changed content");

    console.log(JSON.stringify(out));
  } finally {
    await browser.close();
  }
}
run().catch((e) => {
  console.error(e.name, String(e.message).split("\n")[0].slice(0, 130));
  process.exitCode = 1;
});
