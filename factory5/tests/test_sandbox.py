"""The seat launcher and its Seatbelt profile, run for real on this Mac."""
import json
import os
import select
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
SEAT = KIT / "sandbox" / "seat"
SB = "/usr/bin/sandbox-exec"
HOME = Path.home().resolve()
OPENCODE = Path(os.environ.get("FACTORY5_OPENCODE") or HOME / ".opencode" / "bin" / "opencode")
PATH = os.pathsep.join([str(HOME / ".local" / "bin"), "/opt/homebrew/bin", "/usr/local/bin",
                        "/usr/bin", "/bin", "/usr/sbin", "/sbin"])
DENIED = "Operation not permitted"


@unittest.skipUnless(sys.platform == "darwin" and os.path.exists(SB), "needs macOS sandbox-exec")
class SandboxTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name).resolve()
        self.ws = root / "ws"
        for seat in ("builder", "verifier"):
            (self.ws / "band-work" / "private" / seat).mkdir(parents=True)
        (self.ws / "band-work" / "private" / "verifier" / "held.txt").write_text("held\n")
        self.root = root
        self.kick = root / "kickoff"
        self.kick.mkdir()
        (self.kick / "spec.md").write_text("spec\n")
        self.outside = root / "outside"
        self.outside.mkdir()

    def env(self, **extra):
        env = {"HOME": str(HOME), "PATH": PATH, "USER": os.environ.get("USER", ""), "LANG": "C"}
        env.update(extra)
        return env

    def seat(self, *args, seat="builder", stdin=subprocess.DEVNULL, **extra):
        return subprocess.run(["sh", str(SEAT), seat, str(self.ws), str(self.kick), *args],
                              stdin=stdin, capture_output=True, text=True, timeout=120,
                              env=self.env(**extra))

    def sh(self, cmd, **extra):
        """Run a shell command under the seat's profile."""
        return self.seat("-c", cmd, FACTORY5_OPENCODE="/bin/sh", **extra)

    def allowed(self, cmd, **extra):
        r = self.sh(cmd, **extra)
        self.assertEqual(r.returncode, 0, f"{cmd}: {r.stderr}")
        return r.stdout

    def denied(self, cmd, **extra):
        r = self.sh(cmd, **extra)
        self.assertNotEqual(r.returncode, 0, f"{cmd} was allowed: {r.stdout[:200]}")
        self.assertIn(DENIED, r.stderr, cmd)

    # launcher arguments

    def test_launcher_rejects_bad_arguments(self):
        self.assertEqual(self.seat(seat="../x").returncode, 2)
        r = subprocess.run(["sh", str(SEAT), "builder", str(self.ws / "missing"), str(self.kick)],
                           capture_output=True, text=True, env=self.env())
        self.assertEqual(r.returncode, 2)
        self.assertEqual(r.stdout, "")

    def test_launcher_refuses_symlinks(self):
        private = self.ws / "band-work" / "private"
        (private / "builder").rmdir()
        (private / "builder").symlink_to(self.outside)
        r = self.seat("-c", "true", FACTORY5_OPENCODE="/bin/sh")
        self.assertEqual(r.returncode, 2)
        self.assertIn("refusing symlink", r.stderr)
        self.assertEqual(list(self.outside.iterdir()), [])  # nothing created through the link
        # a symlinked private folder (pointing at a copy) is refused too
        (private / "builder").unlink()
        shutil.move(str(private), str(self.outside / "p"))
        private.symlink_to(self.outside / "p")
        r = self.seat("-c", "true", FACTORY5_OPENCODE="/bin/sh")
        self.assertEqual(r.returncode, 2)
        self.assertIn("refusing symlink", r.stderr)

    def test_launcher_refuses_wide_kickoff(self):
        for ro in (HOME, HOME.parent, HOME / "Library", HOME / "Library" / "Caches",
                   HOME / ".ssh", self.root / "missing"):
            r = subprocess.run(["sh", str(SEAT), "builder", str(self.ws), str(ro), "-c", "true"],
                               capture_output=True, text=True,
                               env=self.env(FACTORY5_OPENCODE="/bin/sh"))
            self.assertEqual(r.returncode, 2, ro)
            self.assertIn("seat:", r.stderr, ro)

    def test_launcher_needs_home(self):
        r = subprocess.run(["/bin/sh", str(SEAT), "builder", str(self.ws), str(self.kick), "-c", "true"],
                           capture_output=True, text=True, env={"FACTORY5_OPENCODE": "/bin/sh"})
        self.assertEqual(r.returncode, 2)
        self.assertIn("HOME is not set", r.stderr)

    def test_clean_environment(self):
        hostile = f".:{self.outside}::/usr/bin:/bin"
        r = self.seat(FACTORY5_OPENCODE="/usr/bin/env", PATH=hostile,
                      FACTORY5_CANARY_TOKEN="x", JAM_PROBE="kept", LANG="C")
        self.assertEqual(r.returncode, 0, r.stderr)
        names = {line.split("=", 1)[0] for line in r.stdout.splitlines() if "=" in line}
        self.assertNotIn("FACTORY5_CANARY_TOKEN", names)
        self.assertIn("JAM_PROBE=kept", r.stdout.splitlines())
        path = next(l for l in r.stdout.splitlines() if l.startswith("PATH=")).split("=", 1)[1]
        parts = path.split(":")
        self.assertNotIn(".", parts)
        self.assertNotIn("", parts)
        self.assertNotIn(str(self.outside), parts)
        self.assertIn(str(HOME / ".local" / "bin"), parts)
        self.assertLessEqual(names, {"HOME", "USER", "LANG", "PATH", "TMPDIR", "TMP", "TEMP",
                                     "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME",
                                     "XDG_CACHE_HOME", "PYTHONDONTWRITEBYTECODE",
                                     "OPENCODE_DISABLE_AUTOUPDATE", "OPENCODE_DISABLE_CLAUDE_CODE",
                                     "OPENCODE_DISABLE_FILEWATCHER", "OPENCODE_CONFIG_CONTENT",
                                     "GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL", "GIT_COMMITTER_NAME",
                                     "GIT_COMMITTER_EMAIL", "FACTORY5_BROWSER",
                                     "JAM_PROBE", "__CF_USER_TEXT_ENCODING"})

    def test_git_author_is_the_seat(self):
        out = self.allowed("cd \"$TMPDIR\" && git init -q r && cd r && git commit -q --allow-empty -m x"
                           " && git log -1 --format='%an <%ae>|%cn <%ce>'")
        who = "Builder <builder@factory5.invalid>"
        self.assertEqual(out.strip().splitlines()[-1], f"{who}|{who}")

    def test_browser_python_is_named_when_present(self):
        names = lambda r: dict(l.split("=", 1) for l in r.stdout.splitlines() if "=" in l)
        r = self.seat(FACTORY5_OPENCODE="/usr/bin/env")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("FACTORY5_BROWSER", names(r))
        py = self.kick / ".venv" / "bin" / "python"
        py.parent.mkdir(parents=True)
        py.write_text("#!/bin/sh\n")
        py.chmod(0o755)
        r = self.seat(FACTORY5_OPENCODE="/usr/bin/env")
        self.assertEqual(names(r)["FACTORY5_BROWSER"], str(py))

    def test_question_tool_denied_in_config(self):
        r = self.seat(FACTORY5_OPENCODE="/usr/bin/env")
        self.assertEqual(r.returncode, 0, r.stderr)
        line = next(l for l in r.stdout.splitlines() if l.startswith("OPENCODE_CONFIG_CONTENT="))
        conf = json.loads(line.split("=", 1)[1])
        self.assertEqual(conf["permission"]["question"], "deny")
        self.assertEqual(conf["permission"]["external_directory"], "allow")
        self.assertEqual(conf["permission"]["jam-runtime_AskUserQuestion"], "deny")

    def test_existing_config_is_merged(self):
        r = self.seat(FACTORY5_OPENCODE="/usr/bin/env",
                      OPENCODE_CONFIG_CONTENT='{"model":"x","permission":{"bash":"allow","question":"allow"}}')
        self.assertEqual(r.returncode, 0, r.stderr)
        line = next(l for l in r.stdout.splitlines() if l.startswith("OPENCODE_CONFIG_CONTENT="))
        conf = json.loads(line.split("=", 1)[1])
        self.assertEqual(conf["model"], "x")
        self.assertEqual(conf["permission"]["bash"], "allow")
        self.assertEqual(conf["permission"]["question"], "deny")
        self.assertEqual(conf["permission"]["jam-runtime_AskUserQuestion"], "deny")
        self.assertEqual(conf["permission"]["external_directory"], "allow")

    def test_invalid_config_is_refused(self):
        for bad in ("{not json", "[1]"):
            r = self.seat(FACTORY5_OPENCODE="/usr/bin/env", OPENCODE_CONFIG_CONTENT=bad)
            self.assertEqual(r.returncode, 2, bad)
            self.assertIn("OPENCODE_CONFIG_CONTENT", r.stderr)

    def test_state_is_private_per_seat(self):
        out = self.allowed('printf "%s %s" "$XDG_DATA_HOME" "$TMPDIR"')
        state = self.ws / "band-work" / "private" / "builder" / ".seat"
        self.assertEqual(out, f"{state}/data {state}/tmp")

    # allowed

    def test_workspace_kit_kickoff_and_tmp(self):
        self.allowed(f"echo ok > {self.ws}/band-work/note && cat {self.ws}/band-work/note")
        self.allowed(f"echo ok > {self.ws}/band-work/private/builder/own && echo ok > $TMPDIR/t")
        self.assertIn("argparse", self.allowed(f"cat {KIT}/handoff.py"))
        self.assertEqual(self.allowed(f"cat {self.kick}/spec.md"), "spec\n")
        probe = Path(f"/tmp/factory5-sandbox-{os.getpid()}")
        self.addCleanup(lambda: probe.unlink(missing_ok=True))
        self.assertEqual(self.allowed(f"echo body > {probe} && cat {probe}"), "body\n")

    def test_tools_run(self):
        self.assertEqual(self.allowed("/usr/local/bin/python3.12 -c 'print(1)'" if
                                      os.path.exists("/usr/local/bin/python3.12") else
                                      "python3 -c 'print(1)'"), "1\n")
        self.assertIn("git version", self.allowed("git --version"))
        self.allowed(f"cd {self.ws}/band-work && git init -q r && cd r && echo a > a && git add a"
                     " && git -c user.name=t -c user.email=t@t -c commit.gpgsign=false commit -qm m"
                     " && git log --oneline")
        if shutil.which("band", path=PATH):
            self.assertIn("band", self.allowed("band --version"))

    def test_band_daemon_through_socket(self):
        if not shutil.which("band", path=PATH) or not (HOME / ".jam" / "jam.sock").exists():
            self.skipTest("Band not installed or its daemon is not running")
        outside = subprocess.run(["band", "doctor"], capture_output=True, text=True, env=self.env())
        if "daemon reachable" not in outside.stdout:
            self.skipTest("Band daemon not reachable outside the sandbox either")
        self.assertIn("daemon reachable", self.allowed("band doctor"))

    @unittest.skipUnless(os.environ.get("FACTORY5_CHROMIUM") == "1",
                         "opt-in: set FACTORY5_CHROMIUM=1 (needs Playwright Chromium and the kickoff venv)")
    def test_headless_chromium_screenshot(self):
        kickoff = Path(os.environ.get("FACTORY5_KICKOFF")
                       or KIT.parent.parent / "starfield-buildathon-2026").resolve()
        py = kickoff / ".venv" / "bin" / "python"
        if not py.exists():
            self.skipTest(f"no kickoff venv at {py} (set FACTORY5_KICKOFF)")
        shot = self.ws / "band-work" / "private" / "probe" / "shot.png"
        script = self.ws / "band-work" / "probe.py"
        script.write_text(
            "import sys\nfrom playwright.sync_api import sync_playwright\n"
            "with sync_playwright() as p:\n"
            "    b = p.chromium.launch(headless=True)\n"
            "    pg = b.new_page()\n    pg.goto('about:blank')\n"
            "    pg.set_viewport_size({'width': 360, 'height': 640})\n"
            "    pg.screenshot(path=sys.argv[1])\n    b.close()\nprint('ok')\n")
        (self.ws / "band-work" / "private" / "probe").mkdir(exist_ok=True)
        r = subprocess.run(["sh", str(SEAT), "probe", str(self.ws), str(kickoff), "-c",
                            f"\"$FACTORY5_BROWSER\" {script} {shot}"], stdin=subprocess.DEVNULL, capture_output=True,
                           text=True, timeout=120, env=self.env(FACTORY5_OPENCODE="/bin/sh"))
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        self.assertIn("ok", r.stdout)
        self.assertGreater(shot.stat().st_size, 100)

    def test_docker_denied_by_default_and_allowed_on_request(self):
        sock = HOME / ".docker" / "run" / "docker.sock"
        if not sock.exists():
            self.skipTest("no Docker Desktop socket")
        probe = ("/usr/bin/python3 -c 'import socket,sys; s=socket.socket(socket.AF_UNIX);"
                 f" s.connect(sys.argv[1]); print(\"connected\")' {sock}")
        self.denied(probe)
        self.denied(probe, FACTORY5_DOCKER="1", FACTORY5_NO_DOCKER="1")
        self.assertIn("connected", self.allowed(probe, FACTORY5_DOCKER="1"))
        r = subprocess.run(["sh", str(SEAT), "--docker", "builder", str(self.ws), str(self.kick),
                            "-c", probe], capture_output=True, text=True,
                           env=self.env(FACTORY5_OPENCODE="/bin/sh"))
        self.assertIn("connected", r.stdout, r.stderr)
        r = subprocess.run(["sh", str(SEAT), "--no-docker", "builder", str(self.ws), str(self.kick),
                            "-c", probe], capture_output=True, text=True,
                           env=self.env(FACTORY5_OPENCODE="/bin/sh", FACTORY5_DOCKER="1"))
        self.assertIn(DENIED, r.stderr)
        if shutil.which("docker", path=PATH):
            r = subprocess.run(["docker", "version"], capture_output=True, env=self.env())
            if r.returncode == 0:
                self.assertNotEqual(self.sh("docker version").returncode, 0)
                self.allowed("docker version", FACTORY5_DOCKER="1")

    # denied

    def test_personal_files_unreadable(self):
        # no Documents/Desktop/Downloads probes: they raise macOS permission prompts
        checked, absent = [], []
        for d in (".ssh", ".aws", ".gnupg", ".config/gh", "Library/Keychains",
                  "Library/Application Support", ".local/share/opencode", ".jam"):
            if (HOME / d).is_dir():
                self.denied(f'ls "{HOME / d}"')
                checked.append(d)
            else:
                absent.append(d)
        for f in (".zsh_history", ".bash_history", ".gitconfig.local"):
            if (HOME / f).is_file():
                self.denied(f'cat "{HOME / f}" > /dev/null')
                checked.append(f)
        if absent:
            print(f"\n  personal folders absent, not probed: {', '.join(absent)}", file=sys.stderr)
        self.assertTrue(checked, "no personal folder existed to probe")
        self.assertIn("Library/Keychains", checked)  # every Mac account has it
        self.denied(f'ls "{KIT.parent}"')  # the rest of the repository

    def test_writes_outside_workspace_denied(self):
        home_probe = HOME / f"sandbox-probe-{os.getpid()}"
        r = self.sh(f'echo x > "{home_probe}"')
        if home_probe.exists():
            home_probe.unlink()
            self.fail("wrote into the home folder")
        self.assertIn(DENIED, r.stderr)
        self.denied(f'echo x > "{self.outside}/f"')
        self.assertFalse((self.outside / "f").exists())
        self.denied(f'echo x > "{KIT}/sandbox/probe"')
        self.denied(f'echo x > "{self.kick}/spec.md"')

    def test_other_seat_private_folder_denied(self):
        self.denied(f"cat {self.ws}/band-work/private/verifier/held.txt")
        self.denied(f"echo x > {self.ws}/band-work/private/verifier/new")
        private = self.ws / "band-work" / "private"
        self.denied(f"mv {private} {private.parent}/privx")
        self.assertTrue((private / "verifier" / "held.txt").exists())
        self.denied(f"mv {private}/verifier {private}/x")
        self.denied(f"mkdir {private}/other")
        self.assertIn("verifier", self.allowed(f"ls {private}"))

    def test_tmp_files_only(self):
        self.denied("ls /tmp")
        d = Path(f"/tmp/factory5-dir-{os.getpid()}")
        d.mkdir()
        self.addCleanup(shutil.rmtree, d, True)
        (d / "f").write_text("x\n")
        self.denied(f"ls {d}")
        self.denied(f"cat {d}/f")
        self.denied(f"mkdir /tmp/factory5-mk-{os.getpid()}")
        self.assertFalse(Path(f"/tmp/factory5-mk-{os.getpid()}").exists())

    def test_terminals_denied(self):
        ttys = sorted(str(p) for p in Path("/dev").glob("ttys*"))
        probe = ("/usr/bin/python3 -c 'import os,sys; os.close(os.open(sys.argv[1],"
                 " os.O_RDONLY|os.O_NONBLOCK|os.O_NOCTTY))' ")
        mine = [t for t in ttys if subprocess.run(["sh", "-c", probe + t]).returncode == 0]
        if not mine:
            self.skipTest("no /dev/ttys* this user can open")
        self.denied(probe + mine[0])
        self.denied(f"echo x > {mine[0]}")

    def test_preferences_denied(self):
        if subprocess.run(["defaults", "read", "com.apple.finder"], capture_output=True).returncode:
            self.skipTest("Finder preferences unreadable outside the sandbox too")
        r = self.sh("defaults read com.apple.finder > /dev/null")
        self.assertNotEqual(r.returncode, 0, "Finder preferences readable")

    def test_xcrun_cache_not_writable(self):
        tmpdir = subprocess.run(["getconf", "DARWIN_USER_TEMP_DIR"], capture_output=True,
                                text=True, check=True).stdout.strip()
        probe = Path(tmpdir).resolve() / "xcrun_db-probe"
        self.addCleanup(lambda: probe.unlink(missing_ok=True))
        r = self.sh(f'echo x > "{probe}"')
        self.assertFalse(probe.exists(), "wrote next to xcrun_db")
        self.assertIn(DENIED, r.stderr)

    def test_no_escape_through_other_processes(self):
        # a launchd job would run outside the sandbox
        label = f"factory5.sandbox-probe.{os.getpid()}"
        r = self.sh(f"launchctl submit -l {label} -- /usr/bin/true")
        if subprocess.run(["launchctl", "list", label], capture_output=True).returncode == 0:
            subprocess.run(["launchctl", "remove", label])
            self.fail("submitted a launchd job")
        self.assertNotEqual(r.returncode, 0)
        # AppleEvents and the pasteboard are not probed here: the probes raise
        # macOS permission prompts; the profile grants no Mach service for them
        agent = os.environ.get("SSH_AUTH_SOCK")
        if agent and os.path.exists(agent):
            self.denied("/usr/bin/python3 -c 'import socket,sys; s=socket.socket(socket.AF_UNIX);"
                        f" s.connect(sys.argv[1])' {agent}")

    # the real runtime

    def opencode(self):
        if not os.access(OPENCODE, os.X_OK):
            self.skipTest(f"no OpenCode at {OPENCODE}")

    def test_opencode_starts(self):
        self.opencode()
        r = self.seat("--version")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertRegex(r.stdout, r"\d+\.\d+")

    def test_acp_speaks_over_stdio(self):
        self.opencode()
        p = subprocess.Popen(["sh", str(SEAT), "builder", str(self.ws), str(self.kick), "acp"],
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL, env=self.env())
        self.addCleanup(p.wait, 10)
        self.addCleanup(p.kill)

        def call(i, method, params):
            p.stdin.write((json.dumps({"jsonrpc": "2.0", "id": i, "method": method,
                                       "params": params}) + "\n").encode())
            p.stdin.flush()
            end = time.time() + 60
            while time.time() < end:
                if not select.select([p.stdout], [], [], 1)[0]:
                    continue
                line = p.stdout.readline()
                self.assertTrue(line, "runtime closed stdout")
                msg = json.loads(line)  # stdout carries JSON-RPC only
                if msg.get("id") == i:
                    return msg
            self.fail(f"no reply to {method}")

        self.assertIn("result", call(1, "initialize", {"protocolVersion": 1, "clientCapabilities": {}}))
        result = self.ws / "band-work" / "result"
        result.mkdir()
        self.assertIn("sessionId", call(2, "session/new", {"cwd": str(result), "mcpServers": []})["result"])

    @unittest.skipUnless(os.environ.get("FACTORY5_LIVE") == "1", "live model call: set FACTORY5_LIVE=1")
    def test_live_model_call(self):
        self.opencode()
        state = self.ws / "band-work" / "private" / "builder" / ".seat"
        dirs = {f"XDG_{k}_HOME": str(state / v) for k, v in
                (("CONFIG", "config"), ("DATA", "data"), ("STATE", "state"), ("CACHE", "cache"))}
        # copy the operator's OpenCode credential into the seat; never printed
        exp = subprocess.Popen([str(OPENCODE), "auth", "export"], stdout=subprocess.PIPE,
                               stderr=subprocess.DEVNULL, env=self.env())
        imp = subprocess.run([str(OPENCODE), "auth", "import", "--standalone"], stdin=exp.stdout,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=self.env(**dirs))
        exp.stdout.close()
        self.assertEqual((exp.wait(), imp.returncode), (0, 0))
        r = self.seat("run", "--standalone", "-m", "opencode-go/deepseek-v4.1-flash", "Reply with PONG")
        self.assertIn("PONG", r.stdout, r.stderr[-500:])


if __name__ == "__main__":
    unittest.main()
