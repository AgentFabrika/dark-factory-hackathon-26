"""Read-only scorer after stage four. Never use held-out losses in a repair."""

import hashlib
import json
import secrets
import subprocess as sp
import sys
import time


from gates import event, load
from prep import BASE, HOME, OP, REPO, ROOT
from turn import log, save

sys.path.append(str(BASE / "f5-native"))
from promotion import compare_pairs, complete  # noqa: E402
import measurement as compare  # noqa: E402

COMMITMENT = "ffb4184f31740182dfc700a28a09836ebfc31f816aeab5ecd6f33932ab2708c4"
PATH = OP / "reserved-inputs.json"


def prepare():
    assert compare.fingerprint == COMMITMENT and len(compare.rows) == 12
    if not PATH.exists():
        with PATH.open("x") as f:
            json.dump([(n, p, secrets.randbits(31)) for n, p, _ in compare.rows], f)
    fresh = load(PATH)
    assert len(fresh) == 12 and not (
        {e[2] for e in compare.rows} & {e[2] for e in fresh}
    )
    assert [(n, p) for n, p, _ in fresh] == [(n, p) for n, p, _ in compare.rows]
    h = hashlib.sha256(PATH.read_bytes()).hexdigest()
    event("panel-inputs", decision="sealed", matched=COMMITMENT, fresh=h)
    return fresh, h


def available():
    if time.time() + 120 > float((OP / "until").read_text()):
        raise RuntimeError("time budget for new measurements reached")


def run_case(label, k, n, profile, seed, root, rev, digest):
    fn = OP / "panel" / f"{label}-{k:02d}.json"
    if not fn.exists():
        available()
        start = time.monotonic()
        measured = compare.measure(root, rev, n, profile, seed)
        save(
            fn,
            dict(
                index=k,
                stage=n,
                profile=profile,
                rev=rev,
                commitment=digest,
                elapsed_s=round(time.monotonic() - start, 2),
                **measured,
            ),
        )
    row = load(fn)
    assert (
        row["index"],
        row["stage"],
        row["profile"],
        row["rev"],
        row["commitment"],
    ) == (k, n, profile, rev, digest)
    log("panel", label, k, row["passed"])
    return row


def compare_at(label, a, b):
    assert len(a) == len(b) == 12
    if not all(complete(row) for row in a):
        data = dict(
            failed_baseline=[r["index"] for r in a if not complete(r)],
            improved=False,
            loss_delta=None,
        )
    else:
        data = compare_pairs(a, b)
    data["completed"] = sum(complete(row) for row in b)
    data["slower_or_failed_by_stage"] = {
        str(n): sum(
            1
            for ref, trial in zip(a, b)
            if trial["stage"] == n
            and (
                not complete(ref) or not complete(trial) or trial["loss"] > ref["loss"]
            )
        )
        for n in range(1, 5)
    }
    save(OP / "panel" / (label + ".json"), data)
    return data


def panel(frozen):
    assert set(frozen) == {1, 2, 3, 4}
    fresh, digest = prepare()
    (OP / "panel").mkdir(exist_ok=True)
    ui = OP / "panel" / "dashboard.json"
    if not ui.exists():
        available()
        p = sp.run(
            [
                sys.executable,
                "-B",
                (
                    BASE / "check_ui.py"
                    if (BASE / "check_ui.py").is_file()
                    else BASE / "f5-native/check_ui.py"
                ),
                REPO,
                frozen[2],
                ui,
            ],
            capture_output=True,
            timeout=380,
        )
        if p.returncode or not ui.exists():
            save(ui, dict(revision=frozen[2], failed=True))
    old = [load(compare.panel / f"35-{k:02d}.json") for k in range(12)]
    new = []
    for k, (n, profile, seed) in enumerate(compare.rows):
        t = old[k]
        assert (t["run"], t["index"], t["stage"], t["profile"]) == (35, k, n, profile)
        new.append(
            run_case("matched39", k, n, profile, seed, ROOT, frozen[n], COMMITMENT)
        )
    matched = compare_at("matched", old, new)
    # Fresh inputs are used once only on the unchanged finalists.
    if matched["improved"]:
        a, b = [], []
        for k, (n, profile, seed) in enumerate(fresh):
            arms = [
                ("fresh35", HOME / "exposure-dev35", old[k]["rev"], a),
                ("fresh39", ROOT, frozen[n], b),
            ]
            for label, root, rev, out in arms if k % 2 == 0 else reversed(arms):
                out.append(run_case(label, k, n, profile, seed, root, rev, digest))
        compare_at("fresh", a, b)
    event("trial-finished", decision="review", revision=frozen[4], stage=4)
    log("finished, no automatic promotion")


if __name__ == "__main__":
    print(prepare()[1])
