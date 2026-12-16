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

    def test_docker_allowed_by_default_and_denied_on_request(self):
        sock = HOME / ".docker" / "run" / "docker.sock"
        if not sock.exists():
            self.skipTest("no Docker Desktop socket")
        probe = ("/usr/bin/python3 -c 'import socket,sys; s=socket.socket(socket.AF_UNIX);"
                 f" s.connect(sys.argv[1]); print(\"connected\")' {sock}")
        self.assertIn("connected", self.allowed(probe))
        self.denied(probe, FACTORY5_NO_DOCKER="1")
        r = subprocess.run(["sh", str(SEAT), "--no-docker", "builder", str(self.ws), str(self.kick),
                            "-c", probe], capture_output=True, text=True,
                           env=self.env(FACTORY5_OPENCODE="/bin/sh"))
        self.assertIn(DENIED, r.stderr)
        if shutil.which("docker", path=PATH):
            r = subprocess.run(["docker", "ps", "-q"], capture_output=True, env=self.env())
            if r.returncode == 0:
                self.allowed("docker version && docker ps -q")

    # denied

    def test_personal_files_unreadable(self):
        for d in (".ssh", ".aws", ".gnupg", ".config/gh", "Library/Keychains", "Documents",
                  "Desktop", "Downloads", "Library/Application Support"):
            if (HOME / d).is_dir():
                self.denied(f'ls "{HOME / d}"')
        hist = [HOME / f for f in (".zsh_history", ".bash_history") if (HOME / f).exists()]
        for f in hist:
            self.denied(f'cat "{f}" > /dev/null')
        # the operator's own OpenCode state (credential, every past session)
        if (HOME / ".local" / "share" / "opencode").is_dir():
            self.denied(f'ls "{HOME}/.local/share/opencode"')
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
        self.denied("ls /tmp")

    def test_no_escape_through_other_processes(self):
        # a launchd job would run outside the sandbox
        label = f"factory5.sandbox-probe.{os.getpid()}"
        r = self.sh(f"launchctl submit -l {label} -- /usr/bin/true")
        if subprocess.run(["launchctl", "list", label], capture_output=True).returncode == 0:
            subprocess.run(["launchctl", "remove", label])
            self.fail("submitted a launchd job")
        self.assertNotEqual(r.returncode, 0)
        # AppleEvents (another app acting for the seat) and the pasteboard
        r = self.sh("osascript -e 'tell application \"Finder\" to count windows'")
        self.assertNotEqual(r.returncode, 0, r.stdout)
        if subprocess.run(["pbpaste"], capture_output=True).stdout:
            self.assertTrue(self.sh("pbpaste").stdout == "", "pasteboard readable")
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
