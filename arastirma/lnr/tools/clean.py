"""Rebuild and run an isolated source copy without any product files."""

import os
import shutil
import subprocess
import sys

from tools.common import ROOT, digest, run, read


def clean():
    with run("clean", {}) as (path, m):
        root = path / "standalone"
        root.mkdir()
        for folder in ("runtime", "model", "data", "configs", "tests", "tools"):
            shutil.copytree(
                ROOT / folder, root / folder, ignore=shutil.ignore_patterns("__pycache__", "*.lnm")
            )
        for file in ("requirements.txt", "lnr.py", "ON-KAYIT.md"):
            shutil.copyfile(ROOT / file, root / file)
        env = {
            **os.environ,
            "TMPDIR": str(root / ".work"),
            "GIT_CEILING_DIRECTORIES": str(path),
            "PYTHONPATH": "",
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        subprocess.run([sys.executable, "lnr.py", "pilot"], cwd=root, env=env, check=True)
        child = next((root / ".work/runs").glob("*-pilot-*"))
        m["child"] = read(child / "run.json")
        m["weights"] = digest(child / "train/best.lnm")
        if m["weights"] != digest(ROOT / "model/pilot.lnm"):
            raise ArithmeticError("Non-deterministic pilot")
        if sys.platform.startswith("linux"):
            m["libraries"] = subprocess.check_output(
                ["ldd", root / ".work/build/lnrcpu"], text=True
            ).splitlines()
        print("clean", m["weights"])
