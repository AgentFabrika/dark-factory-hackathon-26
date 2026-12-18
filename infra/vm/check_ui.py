"""Exercise a frozen dashboard with the organizer's public synthetic fleet. Keep auth values in memory."""

import json
import sys
import subprocess as sp
import tempfile
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

home = Path.home()
base = home / "df36-operator"
sys.path[:0] = [str(base / "kickoff"), str(base / "comparison/sim")]
from harness import docker_driver as docker  # noqa: E402
import world_2 as world  # noqa: E402


def measure(repo, revision):
    with tempfile.TemporaryDirectory() as tmp:
        clone = Path(tmp) / "service"
        sp.run(
            ["git", "clone", "-q", "--no-local", "--no-checkout", repo, clone],
            check=True,
        )
        sp.run(
            [
                "git",
                "-C",
                clone,
                "-c",
                "core.hooksPath=/dev/null",
                "checkout",
                "-q",
                "--detach",
                revision,
            ],
            check=True,
        )
        with docker.service(clone / "stage-2", mode=docker.HOST) as (url, _):
            client = world.Http(url)
            try:
                sim = world.World(world.make_quarter(12182026), client, 2)
                for _ in range(10):
                    sim.step()

                def expected(ecosystem):
                    params = {"limit": 50}
                    if ecosystem:
                        params["ecosystem"] = ecosystem
                    rows = client.get("/exposures", sim.ops, **params)["exposures"]
                    return [
                        f"exposure-{r['deployment_id']}/{r['advisory_id']}"
                        for r in rows
                    ]

                refs = {k: expected(k) for k in ("", "plain", "heron", "wren", "crane")}
                assert refs[""]
                results = []
                with sync_playwright() as play:
                    browser = play.chromium.launch(headless=True)
                    for width in (320, 390, 768, 1440):
                        page = browser.new_page(
                            viewport={"width": width, "height": 900}
                        )
                        page.set_default_timeout(5000)
                        failed = []
                        page.on("pageerror", lambda e: failed.append("error"))
                        page.route(
                            "**/*",
                            lambda r: r.continue_()
                            if r.request.url.startswith(url + "/")
                            else r.abort(),
                        )
                        page.goto(url + "/dashboard")
                        page.evaluate("document.fonts.ready")
                        token = page.get_by_test_id("dashboard-token")
                        fleet = page.locator(
                            '[data-testid^="summary-"]:visible, [data-testid^="exposure-"]:visible'
                        )
                        res = {"width": width, "initial_hidden": fleet.count() == 0}

                        def gap():
                            return page.evaluate(
                                "Math.max(0,document.documentElement.scrollWidth-innerWidth)"
                            )

                        res["initial_overflow_px"] = gap()

                        def open_token(value):
                            token.fill(value)
                            page.get_by_test_id("dashboard-open").click()

                        open_token(sim.ops)
                        page.get_by_test_id("summary-day").wait_for()
                        page.wait_for_timeout(100)
                        res["populated_overflow_px"] = gap()
                        res["rows"] = page.locator(
                            '[data-testid="exposures"] > *'
                        ).count()
                        res["offscreen_states"] = page.locator(
                            '[data-testid^="exposure-"][data-testid$="-state"]'
                        ).evaluate_all(
                            "(els)=>els.filter(e=>e.getBoundingClientRect().right>innerWidth+1).length"
                        )

                        def match(k):
                            page.wait_for_timeout(120)
                            return (
                                page.locator(
                                    '[data-testid="exposures"] > *'
                                ).evaluate_all("(xs)=>xs.map(x=>x.dataset.testid)")
                                == refs[k]
                            )

                        res["matching_filters"] = {"all": match("")}
                        filt = page.get_by_test_id("exposures-ecosystem")
                        for k in list(refs)[1:]:
                            with page.expect_response(lambda r: "/exposures?" in r.url):
                                filt.select_option(k)
                            res["matching_filters"][k] = match(k)
                        with page.expect_response(lambda r: "/exposures?" in r.url):
                            page.get_by_test_id("dashboard-refresh").click()
                        res["refresh_preserves_filter"] = (
                            filt.input_value() == k
                            and token.input_value() == sim.ops
                            and match(k)
                        )
                        open_token("invalid-test-credential")
                        page.get_by_test_id("dashboard-error").wait_for()
                        res["invalid_hides_fleet"] = fleet.count() == 0
                        res["page_errors"] = len(failed)
                        page.close()
                        results.append(res)
                        print(res, flush=True)
                    browser.close()
                return dict(
                    revision=revision, stage=2, simulated_days=10, viewports=results
                )
            finally:
                client.close()


if __name__ == "__main__":
    os.umask(0o077)
    info = measure(Path(sys.argv[1]), sys.argv[2])
    Path(sys.argv[3]).write_text(json.dumps(info, indent=2) + "\n")
