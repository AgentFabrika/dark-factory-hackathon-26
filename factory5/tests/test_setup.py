import json
import os
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
SETUP = KIT / "setup.sh"
SEATS = ["Conductor", "Builder", "Optimizer", "Verifier", "Evaluator"]

FAKE_BAND = r"""#!/bin/sh
# fake band: log argv (one call per line, '|' joined) and stdin for instructions set
LOG="$FAKE_BAND_LOG"
line=""
for a in "$@"; do line="$line|$a"; done
echo "CALL$line" >> "$LOG"
if [ "$1 $2" = "agent create" ]; then
  n=0; [ -f "$LOG.count" ] && n=$(cat "$LOG.count"); n=$((n+1)); echo $n > "$LOG.count"
  if [ -n "${FAKE_BAND_FAIL_AT:-}" ] && [ "$n" = "$FAKE_BAND_FAIL_AT" ]; then
    echo "boom" >&2; exit 3
  fi
  name=""
  while [ $# -gt 0 ]; do [ "$1" = "--name" ] && name=$2; shift; done
  if [ "${FAKE_BAND_NESTED:-}" = 1 ]; then
    echo "{\"data\":{\"agent_id\":\"uuid-$n\",\"handle\":\"own/$name\"}}"
  else
    echo "{\"id\":\"uuid-$n\",\"handle\":\"own/$name\"}"
  fi
elif [ "$1 $2 $3" = "agent instructions set" ]; then
  echo "STDIN-BEGIN" >> "$LOG"; cat >> "$LOG"; echo "STDIN-END" >> "$LOG"
fi
exit 0
"""


class SetupTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        t = Path(self.tmp.name)
        self.ws = t / "ws"
        self.log = t / "band.log"
        self.bin = t / "bin"
        self.bin.mkdir()
        fb = self.bin / "band"
        fb.write_text(FAKE_BAND)
        fb.chmod(0o755)
        # copy kit so seats.json lands in a temp dir, not the repo
        self.kit = t / "factory5"
        self.kit.mkdir()
        for item in ("mandates", "seats.example.json", "setup.sh"):
            src = KIT / item
            if src.exists():
                subprocess.run(["cp", "-R", str(src), str(self.kit / item)], check=True)
        self.env = dict(os.environ, PATH=f"{self.bin}:{os.environ['PATH']}", FAKE_BAND_LOG=str(self.log))
        self.env.pop("FAKE_BAND_FAIL_AT", None)

    def run_setup(self, *args, env=None):
        return subprocess.run(["sh", str(self.kit / "setup.sh"), *args], capture_output=True,
                              text=True, env=env or self.env)

    def calls(self):
        if not self.log.exists():
            return []
        return [l for l in self.log.read_text().splitlines() if l.startswith("CALL")]

    def test_dry_run_prints_five_creates(self):
        r = self.run_setup(str(self.ws), "--dry-run")
        self.assertEqual(r.returncode, 0, r.stderr)
        lines = [l for l in r.stdout.splitlines() if "band agent create" in l]
        self.assertEqual(len(lines), 5)
        ex = json.loads((KIT / "seats.example.json").read_text())["seats"]
        for seat, line in zip(SEATS, lines):
            self.assertIn("--transport opencode", line)
            self.assertIn(f"--runtime-model {ex[seat]['model']}", line)
            self.assertIn(f"--runtime-effort {ex[seat]['effort']}", line)
            self.assertIn(f"--name {seat}", line)
            self.assertIn(f"--cwd '{self.ws}/band-work/result'", line)
        self.assertEqual(self.calls(), [])
        self.assertFalse(self.ws.exists())
        self.assertFalse((self.kit / "seats.json").exists())

    def test_installs_instructions(self):
        r = self.run_setup(str(self.ws))
        self.assertEqual(r.returncode, 0, r.stderr)
        calls = self.calls()
        self.assertEqual(sum(c.startswith("CALL|agent|create") for c in calls), 5)
        inst = [c for c in calls if c.startswith("CALL|agent|instructions|set")]
        self.assertEqual(len(inst), 5)
        for c in inst:
            self.assertIn("--instructions-stdin", c)
            self.assertNotIn("--instructions-file", c)
        for n, seat in enumerate(SEATS, 1):
            self.assertTrue(any(f"--as|own/{seat}" in c for c in inst), seat)
        teams = [c for c in calls if c.startswith("CALL|team|create")]
        self.assertEqual(len(teams), 1)
        self.assertIn("|Five-seat factory", teams[0])
        self.assertEqual(teams[0].count("--agent|"), 5)
        for n in range(1, 6):
            self.assertIn(f"--agent|uuid-{n}", teams[0])
        self.assertFalse(any(c.startswith(("CALL|send", "CALL|room")) for c in calls))
        # per-seat stdin blocks: each holds that seat's own mandate
        text = self.log.read_text()
        blocks = text.split("STDIN-BEGIN\n")[1:]
        self.assertEqual(len(blocks), 5)
        for seat, block in zip(SEATS, blocks):
            body = block.split("STDIN-END")[0]
            src = (KIT / "mandates" / f"{seat.lower()}.md").read_text().splitlines()
            self.assertEqual(body.splitlines()[:5], src[:5], seat)
            self.assertIn(f"Effort: {'high' if seat in ('Conductor', 'Verifier') else 'medium'}", body)
        self.assertIn("Harness: OpenCode", text)
        self.assertNotIn("<KIT>", text)
        self.assertNotIn("<WORKSPACE>", text)
        self.assertNotIn("<RESULT>", text)
        self.assertIn(str(self.kit), text)
        self.assertIn(f"{self.ws}/band-work/result", text)
        self.assertIn("<ROOM>", text)
        # repo mandates untouched
        self.assertIn("<KIT>", (KIT / "mandates" / "conductor.md").read_text())

    def test_seats_json_written(self):
        r = self.run_setup(str(self.ws))
        self.assertEqual(r.returncode, 0, r.stderr)
        d = json.loads((self.kit / "seats.json").read_text())
        self.assertIsNone(d["room"])
        self.assertEqual(list(d["seats"]), SEATS)
        c = d["seats"]["Conductor"]
        self.assertEqual(c["id"], "uuid-1")
        self.assertEqual(c["handle"], "own/Conductor")
        self.assertEqual(c["model"], "opencode-go/deepseek-v4-pro")
        self.assertEqual(c["effort"], "high")
        self.assertEqual(d["seats"]["Builder"]["effort"], "medium")
        self.assertIn("Five-seat factory", r.stdout)
        self.assertIn("band team add --room", r.stdout)

    def test_nested_json_keys_tolerated(self):
        r = self.run_setup(str(self.ws), env=dict(self.env, FAKE_BAND_NESTED="1"))
        self.assertEqual(r.returncode, 0, r.stderr)
        d = json.loads((self.kit / "seats.json").read_text())
        self.assertEqual(d["seats"]["Evaluator"]["id"], "uuid-5")

    def test_workspace_layout(self):
        self.run_setup(str(self.ws))
        result = self.ws / "band-work" / "result"
        head = subprocess.run(["git", "-C", str(result), "rev-parse", "HEAD"], capture_output=True, text=True)
        self.assertEqual(head.returncode, 0)
        self.assertEqual(len(head.stdout.strip()), 40)
        count = subprocess.run(["git", "-C", str(result), "rev-list", "--count", "HEAD"],
                               capture_output=True, text=True).stdout.strip()
        self.assertEqual(count, "1")
        for s in ("conductor", "builder", "optimizer", "verifier", "evaluator"):
            p = self.ws / "band-work" / "private" / s
            self.assertTrue(p.is_dir())
            self.assertEqual(stat.S_IMODE(p.stat().st_mode), 0o700)

    def test_refuses_existing_seats_json(self):
        (self.kit / "seats.json").write_text("{}")
        r = self.run_setup(str(self.ws))
        self.assertEqual(r.returncode, 1)
        self.assertEqual(self.calls(), [])
        self.assertEqual((self.kit / "seats.json").read_text(), "{}")

    def test_create_failure_stops_and_lists_created(self):
        r = self.run_setup(str(self.ws), env=dict(self.env, FAKE_BAND_FAIL_AT="3"))
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse((self.kit / "seats.json").exists())
        out = r.stdout + r.stderr
        self.assertIn("uuid-1", out)
        self.assertIn("uuid-2", out)
        self.assertEqual(sum(c.startswith("CALL|agent|create") for c in self.calls()), 3)
        self.assertFalse(any("team" in c for c in self.calls()))

    def test_refusal_names_resume(self):
        (self.kit / "seats.json").write_text("{}")
        r = self.run_setup(str(self.ws))
        self.assertIn("--resume", r.stderr)

    def test_missing_mandate_aborts_without_empty_instructions(self):
        (self.kit / "mandates" / "builder.md").unlink()
        r = self.run_setup(str(self.ws))
        self.assertNotEqual(r.returncode, 0)
        self.assertNotIn("Setup done", r.stdout)
        self.assertIn("seats.json", r.stderr)
        self.assertIn("--resume", r.stderr)
        text = self.log.read_text()
        self.assertEqual(text.count("STDIN-BEGIN"), 1)  # only the conductor, never empty
        self.assertFalse(any(c.startswith("CALL|team") for c in self.calls()))

    def test_resume_skips_creates(self):
        self.assertEqual(self.run_setup(str(self.ws)).returncode, 0)
        before = (self.kit / "seats.json").read_text()
        self.log.unlink()
        r = self.run_setup(str(self.ws), "--resume")
        self.assertEqual(r.returncode, 0, r.stderr)
        calls = self.calls()
        self.assertEqual(sum(c.startswith("CALL|agent|create") for c in calls), 0)
        self.assertEqual(sum(c.startswith("CALL|agent|instructions|set") for c in calls), 5)
        teams = [c for c in calls if c.startswith("CALL|team|create")]
        self.assertEqual(len(teams), 1)
        self.assertEqual(teams[0].count("--agent|"), 5)
        self.assertIn("--agent|uuid-3", teams[0])
        self.assertEqual((self.kit / "seats.json").read_text(), before)

    def _band_team_fails(self, msg):
        fb = self.bin / "band"
        fb.write_text(FAKE_BAND.replace('exit 0\n', '').replace(
            'elif [ "$1 $2 $3" =',
            f'elif [ "$1 $2" = "team create" ]; then echo "{msg}" >&2; exit 4\nelif [ "$1 $2 $3" ='))

    def test_resume_tolerates_existing_team(self):
        self.run_setup(str(self.ws))
        self._band_team_fails("team already exists")
        r = self.run_setup(str(self.ws), "--resume")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("team already exists", r.stderr)

    def test_resume_unrelated_team_error_fails(self):
        self.run_setup(str(self.ws))
        self._band_team_fails("daemon unreachable")
        r = self.run_setup(str(self.ws), "--resume")
        self.assertEqual(r.returncode, 1)
        self.assertNotIn("Setup done", r.stdout)
        self.assertIn("daemon unreachable", r.stderr)
        self.assertIn("--resume", r.stderr)

    def test_empty_mandate_aborts_without_instructions(self):
        (self.kit / "mandates" / "conductor.md").write_text("")
        r = self.run_setup(str(self.ws))
        self.assertNotEqual(r.returncode, 0)
        self.assertNotIn("Setup done", r.stdout)
        self.assertNotIn("STDIN-BEGIN", self.log.read_text())

    def test_dry_run_ignores_existing_seats_json(self):
        (self.kit / "seats.json").write_text("{}")
        r = self.run_setup(str(self.ws), "--dry-run")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.calls(), [])

    def test_resume_without_seats_json_fails(self):
        r = self.run_setup(str(self.ws), "--resume")
        self.assertEqual(r.returncode, 1)
        self.assertEqual(self.calls(), [])

    def test_usage_error(self):
        r = self.run_setup()
        self.assertEqual(r.returncode, 1)
        self.assertEqual(self.calls(), [])


if __name__ == "__main__":
    unittest.main()
