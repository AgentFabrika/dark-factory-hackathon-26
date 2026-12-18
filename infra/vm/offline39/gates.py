"""Local adapter for the 3.6 gates. No BAND messages or simulated room records."""

import json
import shutil
import sys


from prep import BASE, OP, REPO, ROOT, git
from turn import log, save, utc, work

sys.path.insert(0, str(BASE))
if (BASE.parents[1] / "factory" / "advance.py").exists():
    sys.path.append(str(BASE.parents[1] / "factory"))
import advance  # noqa: E402
import evaluate  # noqa: E402

TRACE = OP / "records"


def load(p):
    return json.loads(p.read_text())


def event(key, **values):
    path = TRACE / (key + ".json")
    if path.exists():
        data = load(path)
        if any(data.get(k) != v for k, v in values.items()):
            raise ValueError("record changed: " + key)
        return data
    data = dict(at=utc(), **values)
    save(path, data)
    log(key, values.get("decision", ""), values.get("revision", "")[:10])
    return data


def head():
    return git(REPO, "rev-parse", "HEAD")


def fresh(n, rev, earlier, events):
    advance.check_lineage(REPO, (OP / "starter").read_text().strip(), n, rev, events)
    advance.check_tree(REPO, n, rev, earlier)


def confirm(n, rev, earlier, events):
    fresh(n, rev, earlier, events)
    advance.gate(REPO, ROOT / "proof", n, rev, earlier)
    for name in ["RUN.md", "Dockerfile", "planner.py"]:
        assert (REPO / f"stage-{n}" / name).is_file()


def integration(key, r, n):
    """Integrate only assigned files. Keep each author's commit separately."""
    p = TRACE / (key + ".json")
    if p.exists():
        return load(p)["revision"]
    src = work(r) / f"stage-{n}"
    dst = REPO / f"stage-{n}"
    assert src.is_dir() and not src.is_symlink()
    dst.mkdir(exist_ok=True)
    ignore = {
        ".git",
        ".venv",
        "node_modules",
        ".pytest_cache",
        "__pycache__",
        ".mypy_cache",
        ".ruff_cache",
        ".cache",
    }

    def wanted(path):
        return not (
            set(path.parts) & ignore
            or path.suffix.lower()
            in {
                ".pyc",
                ".log",
                ".sqlite",
                ".sqlite3",
                ".db",
                ".pem",
                ".key",
                ".wal",
                ".pyo",
            }
            or path.name.startswith((".env", ".gitconfig"))
            or path.name == "data.db"
        ) and ((path.as_posix() == "planner.py") == (r == "tune"))

    incoming = {}
    for f in src.rglob("*"):
        if f.is_symlink():
            raise ValueError("symlink in author tree")
        relative = f.relative_to(src)
        if not f.is_file() or not wanted(relative):
            continue
        if f.stat().st_size > 4 * 1024 * 1024:
            raise ValueError("oversize deliverable")
        incoming[relative] = f
    if r == "core" and not incoming:
        raise ValueError("core produced no files")
    if r == "tune" and not incoming:
        raise ValueError("missing decision module")
    for f in dst.rglob("*"):
        if (
            f.is_file()
            and wanted(f.relative_to(dst))
            and f.relative_to(dst) not in incoming
        ):
            f.unlink()
    for relative, f in incoming.items():
        (dst / relative).parent.mkdir(exist_ok=True, parents=True)
        shutil.copy2(f, dst / relative)
    git(REPO, "add", "--force", "-A", "--", dst.name)
    changed = git(REPO, "diff", "--cached", "--name-only")
    if changed:
        git(
            REPO,
            "-c",
            "user.name=ML" + r.title(),
            "-c",
            f"user.email={r}@example.invalid",
            "commit",
            "-qm",
            key + " local development changes",
        )
    rev = head()
    event(
        key,
        stage=n,
        role=r,
        decision="integrate",
        revision=rev,
        files=len(changed.splitlines()),
    )
    return rev


def result_code(text, allowed):
    for line in reversed(text.strip().splitlines()):
        value = line.strip().strip("* `#.:").upper()
        if value in allowed:
            return value
        if value:
            break
    return "UNCONFIRMED"


def approved(rev, report, build, measurement, review, closure):
    return bool(
        report.get("ready") is True
        and report.get("revision") == rev
        and all(
            r["revision"] == rev and r["decision"] == expected and r["role"] == role
            for r, role, expected in (
                (build, "core", "BUILD"),
                (measurement, "tune", "MEASURE"),
                (review, "proof", "ACCEPT"),
                (closure, "flow", "CLOSE"),
            )
        )
    )


def check(n, rev):
    root = ROOT
    dest = root / "proof" / f"{n}-{rev}" / "report.json"
    if not dest.exists():
        log("isolated-start", n, rev[:9])
        req = root / "requests" / f"{n}-{rev}"
        req.touch()
        evaluate.check(root, req)
    report = load(dest)
    if report["ready"]:
        advance.proof(root / "proof", n, rev)
    return report


def tests():
    rev = "a" * 40
    rep = dict(ready=True, revision=rev)
    ok = [
        dict(role=r, decision=v, revision=rev)
        for r, v in zip(
            ["core", "tune", "proof", "flow"], ["BUILD", "MEASURE", "ACCEPT", "CLOSE"]
        )
    ]
    assert approved(rev, rep, *ok)
    for i in range(4):
        for patch in (
            dict(revision="b" * 40),
            dict(role="another"),
            dict(decision="REJECT"),
        ):
            bad = ok.copy()
            bad[i] = dict(ok[i], **patch)
            assert not approved(rev, rep, *bad)
    for patch in (dict(ready=False), dict(revision="b" * 40)):
        assert not approved(rev, dict(rep, **patch), *ok)
    assert result_code("did not ACCEPT", ("ACCEPT",)) == "UNCONFIRMED"
    assert result_code("failed\n**REJECT**", ("ACCEPT", "REJECT")) == "REJECT"
    print("17 decision checks passed")


if __name__ == "__main__":
    tests()
