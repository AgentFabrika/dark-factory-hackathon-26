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
  id="00000000-0000-0000-0000-00000000000$n"
  if [ "${FAKE_BAND_SHAPE:-}" = real ]; then
    echo "{\"ok\": true, \"authority\": \"daemon\", \"created\": {\"peer\": {\"scope\": \"result-8abf0de1\", \"profile\": \"default\", \"agent_id\": \"$id\", \"agent_name\": \"$name\", \"handle\": \"own/$name\", \"host\": \"opencode\", \"host_sessions\": [{\"id\": \"default\", \"room\": \"\"}], \"identity_class\": \"owned\"}, \"state\": \"connected\", \"running\": true, \"warning\": \"\"}, \"probe\": null, \"instructions_saved\": null, \"error\": null}"
  elif [ "${FAKE_BAND_SHAPE:-}" = junk ]; then
    echo "{\"weird\": {\"agent_id\": \"$id\"}, \"padding\": \"$(printf 'x%.0s' $(seq 1 600))\"}"
  elif [ "${FAKE_BAND_SHAPE:-}" = notok ]; then
    echo "{\"ok\": false, \"error\": \"boom\", \"created\": null}"
  elif [ "${FAKE_BAND_NESTED:-}" = 1 ]; then
    echo "{\"data\":{\"agent_id\":\"uuid-$n\",\"handle\":\"own/$name\"}}"
  else
    echo "{\"id\":\"uuid-$n\",\"handle\":\"own/$name\"}"
  fi
elif [ "$1 $2" = "team list" ]; then
  [ -n "${FAKE_BAND_TEAMS_FAIL:-}" ] && { echo "$FAKE_BAND_TEAMS_FAIL" >&2; exit 5; }
  printf '%s\n' "${FAKE_BAND_TEAMS:-[]}"
elif [ "$1 $2 $3" = "agent instructions set" ]; then
  echo "STDIN-BEGIN" >> "$LOG"; cat >> "$LOG"; echo "STDIN-END" >> "$LOG"
fi
exit 0
"""

FAKE_OPENCODE = r"""#!/bin/sh
# fake opencode: export prints a credential, import stores it in the seat's data dir
case "$1 $2" in
  "auth export") echo '{"opencode": {"key": "fake-secret-123"}}' ;;
  "auth import") mkdir -p "$XDG_DATA_HOME" && cat > "$XDG_DATA_HOME/imported" ;;
  *) exit 9 ;;
esac
"""
LOWER = [s.lower() for s in SEATS]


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
        self.opencode = self.bin / "opencode"
        self.opencode.write_text(FAKE_OPENCODE)
        self.opencode.chmod(0o755)
        # copy kit so seats.json lands in a temp dir, not the repo
        self.kit = t / "factory5"
        self.kit.mkdir()
        for item in ("mandates", "sandbox", "seats.example.json", "setup.sh"):
            src = KIT / item
            if src.exists():
                subprocess.run(["cp", "-R", str(src), str(self.kit / item)], check=True)
        self.env = dict(os.environ, PATH=f"{self.bin}:{os.environ['PATH']}", FAKE_BAND_LOG=str(self.log),
                        FACTORY5_OPENCODE=str(self.opencode))
        self.env.pop("FACTORY5_NO_SANDBOX", None)
        self.env.pop("FACTORY5_NO_DOCKER", None)
        self.env.pop("FACTORY5_DOCKER", None)
        self.env.pop("FAKE_BAND_FAIL_AT", None)

    def run_setup(self, *args, env=None):
        return subprocess.run(["sh", str(self.kit / "setup.sh"), *args], capture_output=True,
                              text=True, env=env or self.env)

    def calls(self):
        if not self.log.exists():
            return []
        return [l for l in self.log.read_text().splitlines() if l.startswith("CALL")]

    def changing_calls(self):
        # every band call but the read-only team check that runs before anything is created
        return [c for c in self.calls() if not c.startswith("CALL|team|list")]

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
            self.assertIn("Effort: high", body)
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
        self.assertEqual(c["model"], "opencode-go/deepseek-v4.1-flash")
        self.assertEqual(d["seats"]["Optimizer"]["model"], "opencode-go/deepseek-v4.1-flash")
        self.assertEqual(c["effort"], "high")
        # OpenCode refuses an effort the model does not offer, and the seat then fails to start
        offered = {"opencode-go/deepseek-v4-pro": ("high", "max"),
                   "opencode-go/deepseek-v4.1-flash": ("low", "high", "max")}
        for name, s in d["seats"].items():
            self.assertIn(s["effort"], offered[s["model"]], name)
        self.assertIn("Five-seat factory", r.stdout)
        self.assertIn("band team add --room", r.stdout)

    def test_nested_json_keys_tolerated(self):
        r = self.run_setup(str(self.ws), env=dict(self.env, FAKE_BAND_NESTED="1"))
        self.assertEqual(r.returncode, 0, r.stderr)
        d = json.loads((self.kit / "seats.json").read_text())
        self.assertEqual(d["seats"]["Evaluator"]["id"], "uuid-5")

    def test_real_band_shape_created_peer(self):
        r = self.run_setup(str(self.ws), env=dict(self.env, FAKE_BAND_SHAPE="real"))
        self.assertEqual(r.returncode, 0, r.stderr)
        seats = json.loads((self.kit / "seats.json").read_text())["seats"]
        for n, s in enumerate(SEATS, 1):
            self.assertEqual(seats[s]["id"], f"00000000-0000-0000-0000-00000000000{n}")
            self.assertEqual(seats[s]["handle"], f"own/{s}")

    def test_unrecognized_output_fails_short_and_names_agent(self):
        r = self.run_setup(str(self.ws), env=dict(self.env, FAKE_BAND_SHAPE="junk"))
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse((self.kit / "seats.json").exists())
        out = r.stdout + r.stderr
        self.assertIn("top-level keys", out)
        self.assertIn("00000000-0000-0000-0000-000000000001", out)
        self.assertIn("Conductor", out)
        self.assertLess(len(out), 1200)

    def test_ok_false_reports_error_text(self):
        r = self.run_setup(str(self.ws), env=dict(self.env, FAKE_BAND_SHAPE="notok"))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("boom", r.stderr)
        self.assertIn("Agents created so far", r.stderr)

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
        self.assertFalse(any("team" in c for c in self.changing_calls()))

    def test_missing_mandate_aborts_without_empty_instructions(self):
        (self.kit / "mandates" / "builder.md").unlink()
        r = self.run_setup(str(self.ws))
        self.assertNotEqual(r.returncode, 0)
        self.assertNotIn("Setup done", r.stdout)
        self.assertIn("seats.json", r.stderr)
        self.assertIn("Delete these agents", r.stderr)
        text = self.log.read_text()
        self.assertEqual(text.count("STDIN-BEGIN"), 1)  # only the conductor, never empty
        self.assertFalse(any(c.startswith("CALL|team") for c in self.changing_calls()))

    def test_empty_mandate_aborts_without_instructions(self):
        (self.kit / "mandates" / "conductor.md").write_text("")
        r = self.run_setup(str(self.ws))
        self.assertNotEqual(r.returncode, 0)
        self.assertNotIn("Setup done", r.stdout)
        self.assertNotIn("STDIN-BEGIN", self.log.read_text())

    def test_seats_start_under_the_sandbox(self):
        r = self.run_setup(str(self.ws))
        self.assertEqual(r.returncode, 0, r.stderr)
        creates = [c for c in self.calls() if c.startswith("CALL|agent|create")]
        kickoff = f"{self.ws}/starfield-buildathon-2026"
        for seat, c in zip(LOWER, creates):
            self.assertIn(f"|--spawn-command|{self.kit}/sandbox/seat|--spawn-arg=--no-docker"
                          f"|--spawn-arg|{seat}"
                          f"|--spawn-arg|{self.ws}|--spawn-arg|{kickoff}|--spawn-arg|acp|", c)
            self.assertIn(f"|--cwd|{self.ws}/band-work/result|", c)

    def test_each_seat_gets_its_own_band_session(self):
        # all five seats share one --cwd; band refuses a second agent in the same scope
        r = self.run_setup(str(self.ws))
        self.assertEqual(r.returncode, 0, r.stderr)
        creates = [c for c in self.calls() if c.startswith("CALL|agent|create")]
        sessions = [c.split("|--session|")[1].split("|")[0] for c in creates]
        self.assertEqual(sessions, [f"factory5-ws-{seat}" for seat in LOWER])  # the workspace name keeps runs apart
        self.assertEqual(len(set(sessions)), 5)

    def test_docker_off_by_default_opt_in(self):
        r = self.run_setup(str(self.ws))
        self.assertEqual(r.returncode, 0, r.stderr)
        creates = [c for c in self.calls() if c.startswith("CALL|agent|create")]
        self.assertTrue(all("|--spawn-arg=--no-docker|" in c for c in creates))
        self.assertFalse(any("|--docker|" in c for c in creates))
        (self.kit / "seats.json").unlink()
        self.log.unlink()
        ws2 = Path(self.tmp.name) / "ws2"
        r = self.run_setup(str(ws2), env=dict(self.env, FACTORY5_DOCKER="1"))
        self.assertEqual(r.returncode, 0, r.stderr)
        create = next(c for c in self.calls() if c.startswith("CALL|agent|create"))
        self.assertIn("/sandbox/seat|--spawn-arg=--docker|--spawn-arg|conductor|", create)
        self.assertNotIn("--no-docker", create)

    def test_refuses_symlinks(self):
        target = Path(self.tmp.name) / "elsewhere"
        target.mkdir()
        for link in ("band-work", "band-work/private", "band-work/private/builder",
                     "band-work/private/builder/.seat"):
            ws = Path(self.tmp.name) / f"ws-{link.count('/')}-{link.endswith('.seat')}"
            p = ws / link
            p.parent.mkdir(parents=True, exist_ok=True)
            p.symlink_to(target)
            r = self.run_setup(str(ws))
            self.assertEqual(r.returncode, 1, link)
            self.assertIn("refusing symlink", r.stderr, link)
            self.assertIn("fresh workspace", r.stderr, link)
            self.assertEqual(self.changing_calls(), [], link)
            self.assertEqual(list(target.iterdir()), [], link)  # nothing written through the link

    def test_refuses_reused_workspace(self):
        (self.ws / "band-work" / "private" / "verifier" / ".seat").mkdir(parents=True)
        r = self.run_setup(str(self.ws))
        self.assertEqual(r.returncode, 1)
        self.assertIn("fresh workspace", r.stderr)
        self.assertEqual(self.changing_calls(), [])
        self.assertFalse((self.ws / "band-work" / "private" / "builder" / ".seat").exists())

    def test_failure_after_agents_exist_keeps_login_copies(self):
        # run2: removing the copies left the created agents without a login
        r = self.run_setup(str(self.ws), env=dict(self.env, FAKE_BAND_FAIL_AT="3"))
        self.assertNotEqual(r.returncode, 0)
        self.assertNotIn("removed the OpenCode login copies", r.stderr)
        self.assertIn("kept the OpenCode login copies", r.stderr)
        self.assertIn("Steps not done: seats.json mandates team delegation", r.stderr)
        for seat in LOWER:
            f = self.ws / "band-work" / "private" / seat / ".seat" / "data" / "imported"
            self.assertTrue(f.exists(), seat)

    def test_refuses_existing_team_before_creating_anything(self):
        teams = json.dumps([{"id": "t-1", "name": "Other"}, {"id": "t-2", "name": "Five-seat factory"}])
        r = self.run_setup(str(self.ws), env=dict(self.env, FAKE_BAND_TEAMS=teams))
        self.assertEqual(r.returncode, 1)
        self.assertIn('team named "Five-seat factory" already exists', r.stderr)
        self.assertIn("band team delete", r.stderr)
        self.assertEqual(self.changing_calls(), [])
        self.assertEqual([c for c in self.calls()], ["CALL|team|list|--json"])
        self.assertFalse(self.ws.exists())
        self.assertFalse((self.kit / "seats.json").exists())

    def test_existing_team_found_in_nested_json(self):
        teams = json.dumps({"teams": [{"team": {"name": "Five-seat factory", "members": []}}]})
        r = self.run_setup(str(self.ws), env=dict(self.env, FAKE_BAND_TEAMS=teams))
        self.assertEqual(r.returncode, 1)
        self.assertEqual(self.changing_calls(), [])

    def test_other_teams_do_not_block(self):
        teams = json.dumps({"teams": [{"name": "Five-seat factory 2"}, {"name": "Other"}]})
        r = self.run_setup(str(self.ws), env=dict(self.env, FAKE_BAND_TEAMS=teams))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Setup done", r.stdout)

    def test_refuses_when_teams_cannot_be_listed(self):
        r = self.run_setup(str(self.ws), env=dict(self.env, FAKE_BAND_TEAMS_FAIL="daemon down"))
        self.assertEqual(r.returncode, 1)
        self.assertIn("cannot list Band teams", r.stderr)
        self.assertIn("daemon down", r.stderr)
        self.assertEqual(self.changing_calls(), [])
        self.assertFalse(self.ws.exists())

    def test_failed_import_removes_earlier_copies(self):
        oc = self.opencode.read_text().replace(
            '"auth import")', '"auth import") case "$XDG_DATA_HOME" in */optimizer/*) exit 5 ;; esac;')
        self.opencode.write_text(oc)
        r = self.run_setup(str(self.ws))
        self.assertEqual(r.returncode, 1)
        self.assertIn("removed the OpenCode login copies", r.stderr)
        for seat in LOWER:
            self.assertFalse((self.ws / "band-work" / "private" / seat / ".seat").exists(), seat)
        self.assertEqual(self.changing_calls(), [])

    def test_checklist_grants_no_outside_files(self):
        r = self.run_setup(str(self.ws))
        self.assertEqual(r.returncode, 0, r.stderr)
        grant = next(l for l in r.stdout.splitlines() if l.strip().startswith("1."))
        self.assertNotIn("outside", grant)
        self.assertIn("Do not grant files outside the workspace", r.stdout)

    def test_kickoff_argument(self):
        r = self.run_setup(str(self.ws), "/somewhere/kickoff")
        self.assertEqual(r.returncode, 0, r.stderr)
        create = next(c for c in self.calls() if c.startswith("CALL|agent|create"))
        self.assertIn("|--spawn-arg|/somewhere/kickoff|", create)

    def test_login_copied_into_each_seat_never_printed(self):
        r = self.run_setup(str(self.ws))
        self.assertEqual(r.returncode, 0, r.stderr)
        for seat in LOWER:
            f = self.ws / "band-work" / "private" / seat / ".seat" / "data" / "imported"
            self.assertIn("fake-secret-123", f.read_text(), seat)
        self.assertNotIn("fake-secret-123", r.stdout + r.stderr + self.log.read_text())

    def test_refuses_without_opencode(self):
        r = self.run_setup(str(self.ws), env=dict(self.env, FACTORY5_OPENCODE=str(self.bin / "none")))
        self.assertEqual(r.returncode, 1)
        self.assertIn("OpenCode not found", r.stderr)
        self.assertEqual(self.calls(), [])

    def test_no_sandbox_opt_out(self):
        r = self.run_setup(str(self.ws), env=dict(self.env, FACTORY5_NO_SANDBOX="1"))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("unconfined", r.stderr)
        self.assertFalse(any("--spawn-command" in c for c in self.calls()))
        self.assertFalse((self.ws / "band-work" / "private" / "builder" / ".seat").exists())

    def test_usage_error(self):
        r = self.run_setup()
        self.assertEqual(r.returncode, 1)
        self.assertEqual(self.calls(), [])

    def test_seats_load_no_library_skills(self):
        r = self.run_setup(str(self.ws))
        self.assertEqual(r.returncode, 0, r.stderr)
        calls = [c for c in self.log.read_text().splitlines() if c.startswith("CALL|agent|skills|none")]
        self.assertEqual(len(calls), 5, calls)

    def test_conductor_may_restart_the_four_peers(self):
        r = self.run_setup(str(self.ws))
        self.assertEqual(r.returncode, 0, r.stderr)
        calls = [c for c in self.log.read_text().splitlines() if c.startswith("CALL|agent|delegation|grant")]
        self.assertEqual(len(calls), 4, calls)
        for s in ("builder", "optimizer", "verifier", "evaluator"):
            self.assertTrue(any(c.endswith(f"|factory5-ws-{s}") for c in calls), s)
        self.assertTrue(all("|--as|own/Conductor|" in c for c in calls), calls)

    def test_team_failure_reports_created_agents(self):
        fb = self.bin / "band"
        fb.write_text(FAKE_BAND.replace('exit 0\n', '').replace(
            'elif [ "$1 $2 $3" =',
            'elif [ "$1 $2" = "team create" ]; then echo "daemon unreachable" >&2; exit 4\nelif [ "$1 $2 $3" ='))
        r = self.run_setup(str(self.ws))
        self.assertEqual(r.returncode, 1)
        self.assertNotIn("Setup done", r.stdout)
        self.assertIn("daemon unreachable", r.stderr)
        self.assertIn("uuid-5", r.stderr)
        self.assertIn("remove", r.stderr)
        # the agents exist and need their login: keep the copies, name the missing steps
        self.assertIn("kept the OpenCode login copies", r.stderr)
        self.assertIn("Steps not done: team delegation", r.stderr)
        for seat in LOWER:
            self.assertTrue((self.ws / "band-work" / "private" / seat / ".seat").exists(), seat)


if __name__ == "__main__":
    unittest.main()
