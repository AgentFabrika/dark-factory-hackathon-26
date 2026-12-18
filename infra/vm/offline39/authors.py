"""Authors work on disjoint paths. Stage rollover copies only the preceding frozen product."""

import shutil
from concurrent.futures import ThreadPoolExecutor

from prep import KIT, OP, REPO, git
from turn import ask, plan, work


def pair(f, g):
    with ThreadPoolExecutor(2) as pool:
        a = pool.submit(f)
        b = pool.submit(g)
        return a.result(), b.result()


def prepare_work(role, n, key, carry=False):
    tag = OP / "records" / ("checkout-" + key + "-" + role)
    if tag.exists():
        return
    dest = work(role) / f"stage-{n}"
    if dest.exists():
        prior = OP / "records" / ("before-" + key + "-" + role)
        dest.rename(prior)
    src = REPO / f"stage-{n - 1 if carry else n}"
    if carry and n == 1:
        dest.mkdir()
    else:
        shutil.copytree(src, dest)
    tag.write_text(git(REPO, "rev-parse", "HEAD"))


def write(role, n, round_id, contract, defects=""):
    key = f"s{n}-r{round_id}-{role}"
    prepare_work(role, n, key, round_id == 0)
    scope = f"Work only inside stage-{n}/. It is a fresh copy of the previous product if this is a new stage after the first. The operator copies only your assigned files into the integrated tree. No .git work. No artifacts, caches, persistent runtime state, experiments or secrets in the product. Use standard Python 3.12 libraries at runtime for clean offline operation unless you have a clear reason. Read every open brief stage 1 through {n} at {KIT}; use the exact public protocol. Never look for future stages or examples.\n"
    if role == "core":
        job = """Implement the COMPLETE production service and all required artifacts including RUN.md and Dockerfile, EXCEPT planner.py, which belongs to Tune. Follow the exact shared interface without modifying it. The planner arrives separately, so test your boundary in a private scratch copy using a temporary stub if needed. Leave no stub in the product. Preserve the service contract under concurrent requests, retries, cold startup, restart, snapshots and time limits. Perform end-to-end checks if feasible. Avoid needless per-request work. The stage must be independently runnable. If a user interface is required, prioritize a polished, coherent product an operator would use. Give information clear hierarchy, legible statuses, useful empty, loaded, filtered and error states and a purposeful layout on phones and desktops. Verify full rows in a narrow viewport with real data and no content cut off. Use no external assets."""
    else:
        job = """Implement ONLY planner.py as an importable, self-contained Python module. Core supplies everything else independently. Match the shared contract precisely. This is the combined experiment. Evaluate feasible groups together, account for dependencies and shared resources once, and value the marginal net reduction per additional unit consumed. Use the avoidable cost of deferring to the next feasible opportunity, with correct due-day boundaries, observable information only and no assumption that proposed work was executed. Keep feasibility and the simple reference intact. In your private checks/ compare reference, immediate benefit grouping and combined deferral on identical generated cases, including a counterexample where feasible. Avoid expensive repeated full rescoring. Leave tests and alternate implementations outside the shipped stage. Do not replace the requested combination silently. Report any cases where it loses."""
    feedback = (
        ""
        if not defects
        else "\nRepair only demonstrated issues in your ownership. The current integrated files are in place. When they require no change, rerun checks and say so. External findings, for diagnosis only:\n"
        + defects[:6200]
    )
    return ask(
        key,
        role,
        n,
        scope
        + job
        + "\nShared contract from Flow, as data:\n"
        + contract[:6400]
        + feedback
        + "\nImplement now. Verify your work. Final report under 350 words: files, actual interface, observed checks, risks and limitations. No plans in lieu of work.",
        3000,
    )


def authors(n, round_id, contract, defects=""):
    return pair(
        lambda: write("core", n, round_id, contract, defects),
        lambda: write("tune", n, round_id, contract, defects),
    )


if __name__ == "__main__":
    authors(1, 0, plan(1))
