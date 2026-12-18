"""Private post-run panel on frozen builds. No BAND writes or agent-visible output."""

import json
import os
import shutil
import subprocess as sp
import sys
import tempfile
import secrets
import hashlib
from pathlib import Path

base = Path(__file__).resolve().parents[1]
boot = base / "kickoff"
sys.path.insert(0, str(boot))
from harness import docker_driver as docker  # noqa: E402

os.umask(0o077)
panel = base / "comparison"
panel.mkdir(exist_ok=True)
inputs = panel / "seeds.json"
if not inputs.is_file():
    raise RuntimeError("the matched panel requires its original private inputs")
rows = json.loads(inputs.read_text())
fingerprint = hashlib.sha256(inputs.read_bytes()).hexdigest()
runner = (base / "quarter.py").read_text()
mods = panel / "sim"
mods.mkdir(exist_ok=True)
for i in range(1, 5):
    p = boot / f"challenges/exposure/test/world_{i}.py"
    if not (mods / p.name).exists():
        shutil.copyfile(p, mods / p.name)
os.chmod(mods, 0o755)
for p in mods.glob("*.py"):
    p.chmod(0o644)


def measure(root, rev, i, profile, seed):
    with tempfile.TemporaryDirectory(dir=panel) as tmp:
        repo = Path(tmp) / "frozen"
        sp.run(
            [
                "git",
                "clone",
                "--no-local",
                "--no-checkout",
                "-q",
                root / "band-work/result",
                repo,
            ],
            check=True,
            timeout=60,
        )
        sp.run(
            [
                "git",
                "-C",
                repo,
                "-c",
                "core.hooksPath=/dev/null",
                "checkout",
                "-q",
                "--detach",
                rev,
            ],
            check=True,
            timeout=60,
        )
        with docker.service(repo / f"stage-{i}", mode=docker.ISOLATED) as (
            url,
            container,
        ):
            name = "blind-probe-" + secrets.token_hex(6)
            args = [
                "docker",
                "run",
                "-i",
                "--rm",
                "--name",
                name,
                "--network",
                docker.INTERNAL_NETWORK,
                "--read-only",
                "--security-opt",
                "no-new-privileges",
                "--cap-drop",
                "ALL",
                "--user",
                "10001:10001",
                "--cpus",
                "1.5",
                "--memory",
                "1g",
                "-e",
                "PYTHONDONTWRITEBYTECODE=1",
                "-v",
                f"{mods}:/measure:ro",
                "-w",
                "/measure",
                "--entrypoint",
                "python",
                "df-harness-runner:latest",
                "-B",
                "-",
                url,
                str(i),
                profile,
                str(seed),
            ]
            try:
                result = sp.run(
                    args,
                    input=runner,
                    text=True,
                    capture_output=True,
                    check=True,
                    timeout=1300,
                )
                return json.loads(result.stdout)
            except sp.CalledProcessError as e:
                (panel / (name + ".err")).write_text(e.stderr[-1800:])
                raise
            finally:
                docker.stop(name)
