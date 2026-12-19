"""Offline review of a finished local entry. No room access, editing or publication."""

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import advance as a
from advance import need


def read(path):
    return json.loads(path.read_text())


def records(export, cfg):
    need(export.get("scope") == "full" and
         {"messages", "filters", "exportedAt", "room"} <= export.keys(),
         "expected the original full download")
    room = export["room"]
    need((room.get("id") if isinstance(room, dict) else room) == cfg["room"],
         "download does not match binding")
    rows = []
    for m in export["messages"]:
        if m["messageType"] == "system":
            continue
        need(m["messageType"] == "text", "non-text contact needs review")
        tags = {tag[3:-2]: True for tag in a.TAG.findall(m["content"])}
        need(cfg["owner"] not in tags, "owner contacted")
        rows.append(dict(id=m["id"], chat_id=cfg["room"], message_type="text",
                         sender_type=m["senderType"], sender_id=m["senderId"],
                         inserted_at=m["insertedAt"], content=m["content"], mention_names=tags))
    return sorted(rows, key=lambda m: m["inserted_at"])


def validate(repo, cfg, kickoff, evidence):
    """Match the public trees to their actual private reports and room receipts."""
    def git(*args):
        return a.command("git", *args, cwd=repo)

    packet = Path(__file__).resolve().parent
    need(cfg["practice_reuse"] is False and cfg["track"] == "exposure", "practice binding")
    task = a.assignment(packet, Path(cfg["root"]), cfg["track"])
    need(a.digest(task) == cfg["task_digest"], "dispatch changed")
    cfg = dict(cfg, task=task)
    head = git("rev-parse", "HEAD")
    need(not git("status", "--porcelain", "--ignored"), "dirty delivery")
    files = git("ls-tree", "-r", head).splitlines()
    need(all(f.startswith(("100644 blob ", "100755 blob ")) for f in files),
         "link or nested repository")
    original = cfg["starter"]
    need(git("rev-list", "--count", original) == "1", "unexpected starter history")
    mandates = {f"mandates/{r.lower()}.md" for r in a.ROLES}
    need(set(git("ls-tree", "-r", "--name-only", original).splitlines()) == mandates and
         all((repo / name).read_bytes() == (packet / name).read_bytes() for name in mandates)
         and not git("rev-list", "--full-history", "-1", original+"..HEAD", "--", "mandates"),
         "mandate history mismatch")
    allowed = {"README.md", "FACTORY.md", "room.json", "usage.json"}
    need(all(p.name in allowed | {"mandates", ".git", *(f"stage-{i}" for i in range(1,5))}
             for p in repo.iterdir()), "unexpected root artifact")
    need(all((repo / path).is_file() and (repo / path).read_text().strip()
             for path in allowed),
         "required entry files missing")
    usage = read(repo / "usage.json")
    need(isinstance(usage.get("models"), dict) and type(usage.get("sessions")) is int
         and usage["sessions"] >= 0 and usage.get("workspace"), "invalid usage format")
    rows = records(read(repo / "room.json"), cfg)
    events = a.index(rows, cfg)
    closed = [(i, sha) for verb, i, sha in events if verb == "CLOSE"]
    n = len(closed)
    need(1 <= n <= 4 and [i for i, _ in closed] == list(range(1, n+1)),
         "no contiguous closures")
    need({x.name for x in repo.glob("stage-*")} == {f"stage-{i}" for i in range(1, n+1)},
         "stage folders differ from closures")
    # A later unfinished assignment cannot be counted or silently remove a human dispatch.
    last = max(i for i, m in enumerate(rows) if m["content"].strip().startswith("V3 CLOSE "))
    spec = kickoff / "challenges" / cfg["track"] / "spec"

    def frozen(stage, sha):
        git("merge-base", "--is-ancestor", sha, head)
        name = f"stage-{stage}"
        need(git("rev-parse", f"{sha}:{name}") == git("rev-parse", f"{head}:{name}")
             and not git("rev-list", "--full-history", "-1", sha+".."+head, "--", name),
             "stage changed after closure")
        a.check_lineage(repo, original, stage, sha, events)
        a.verify_build(rows, cfg, repo, evidence / "proof", stage, sha)
        a.proof(evidence / "proof", stage, sha, cfg["track"])

    result, _ = a.next_step(cfg, rows[:last+1], closed[-1][1], lambda *_: None,
                            lambda i: (spec / f"stage-{i}.md").read_text(), frozen, through=n)
    need(result == "DONE", "incomplete chain")
    return head, n


def review_reports(out, head, count):
    summary = read(out / "summary.json")
    need(summary["track"] == "exposure" and
         set(summary["folders"]) == {str(i) for i in range(1, count+1)}, "summary coverage")
    for key, row in summary["folders"].items():
        need(row["claimed"] is True and row["share"] == 1 and row["overshoot"] is None
             and row["highest_contiguous"] == int(key), "stage not claimed in replay")
        a.check_report(read(out / f"stage-{key}" / "report.json"), int(key), head)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("package", "binding", "evidence", "kickoff"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--out", type=Path, help="opt into a fresh isolated Docker replay")
    args = parser.parse_args()
    kickoff = args.kickoff.resolve(strict=True)
    source = args.package.resolve(strict=True)
    need(source.is_dir() and (source / ".git").exists(), "local package required")
    need(not a.command("git", "status", "--porcelain", "--ignored", cwd=source),
         "commit the exact release candidate before review")

    def harness(*argv):
        p = subprocess.run([sys.executable, "-B", "-m", "harness", *argv], cwd=kickoff,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        need(p.returncode == 0, "organizer " + argv[0] + " failed")

    with tempfile.TemporaryDirectory() as temp:
        clone = Path(temp) / "entry"
        a.command("git", "clone", "-q", "--no-local", "--", str(source), str(clone))
        head, n = validate(clone, read(args.binding), kickoff, args.evidence)
        harness("check", str(clone), "--track", "exposure")
        print(f"Package and organizer static checks passed for {n} stage(s) at {head}.")
        if args.out:
            out = args.out.resolve()
            need(not out.exists() and not out.is_relative_to(source), "need fresh external output")
            harness("run", "--repo", str(clone), "--all", "--mode", "isolated",
                    "--track", "exposure", "--out", str(out))
            review_reports(out, head, n)
            print("Isolated clone replay passed. Publication remains manual.")
        else:
            print("Isolated clone replay not requested.")


if __name__ == "__main__":
    try:
        main()
    except (KeyError, IndexError, TypeError, AttributeError, OSError, ValueError,
            subprocess.SubprocessError) as exc:
        # Do not echo downloaded content, identifiers, local paths or subprocess output.
        reason = str(exc) if type(exc) is ValueError else "invalid or missing review input"
        raise SystemExit("Entry blocked: " + reason) from None
