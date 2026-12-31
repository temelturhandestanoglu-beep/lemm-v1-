"""All generated state lives under a private, untracked directory."""

import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / ".work"
BASE = "63312fbb6eed0e4ce8f803119dc171c88f5ac9be"


def safe(p, root=WORK):
    root = Path(root)
    p = Path(p)
    if not p.resolve().is_relative_to(root.resolve()) or root.is_symlink():
        raise ValueError(f"outside {root.name}")
    return p


def read(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def save(p, value):
    p = safe(p)
    tmp = p.with_suffix("." + uuid.uuid4().hex)
    tmp.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    tmp.replace(p)


def digest(p):
    with Path(p).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def git(*args):
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    return r.stdout.strip() if not r.returncode else None


def machine():
    cpu = Path("/proc/cpuinfo")
    return dict(
        platform=platform.platform(),
        python=platform.python_version(),
        cpu=next(
            (
                s.split(":")[-1].strip()
                for s in cpu.read_text().splitlines()
                if s.startswith("model name")
            ),
            "",
        )
        if cpu.exists()
        else platform.processor(),
        threads=os.getenv("OMP_NUM_THREADS"),
        precision="FP32",
    )


def sources():
    return {
        p.relative_to(ROOT).as_posix(): digest(p)
        for pattern in (
            "lnr.py",
            "requirements.txt",
            "tools/*.py",
            "data/*.py",
            "model/*.py",
            "runtime/**/*.cpp",
            "runtime/**/*.h",
            "runtime/**/*.comp",
            "runtime/**/CMakeLists.txt",
            "runtime/**/*.cmake",
            "configs/*.json",
            "ON-KAYIT.md",
            "docs/olcum.md",
        )
        for p in sorted(ROOT.glob(pattern))
    }


@contextmanager
def run(name, config):
    rid = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()) + "-" + name + "-" + uuid.uuid4().hex[:8]
    path = safe(WORK / "runs" / rid)
    path.mkdir(parents=True)
    meta = dict(
        id=rid,
        commit=git("rev-parse", "HEAD"),
        changes=git("status", "--porcelain", "-uall", "."),
        command=sys.argv[1:],
        config=config,
        data="ortho-1",
        source=sources(),
        machine=machine(),
        state="incomplete",
        error=None,
    )
    start = time.perf_counter()
    save(path / "run.json", meta)
    print(rid, flush=True)
    try:
        yield path, meta
        meta["state"] = "complete"
    except BaseException as e:
        meta.update(state="failed", error=str(e) or type(e).__name__)
        raise
    finally:
        meta["seconds"] = time.perf_counter() - start
        save(path / "run.json", meta)


def build(vk=False):
    out = safe(WORK / ("vkbuild" if vk else "build"))
    params = ["cmake", "-S", "runtime", "-B", str(out), "-DCMAKE_BUILD_TYPE=Release"]
    if vk:
        params += ["-DLNR_VULKAN=ON"]
        if os.getenv("LNR_VK_HEADERS"):
            params += [
                "-DVulkan_INCLUDE_DIR=" + os.environ["LNR_VK_HEADERS"],
                "-DVulkan_LIBRARY=" + os.environ["LNR_VK_LIB"],
            ]
    subprocess.run(params, check=True)
    subprocess.run(["cmake", "--build", str(out), "--config", "Release", "-j2"], check=True)
    return out


def doctor():
    import torch
    import numpy
    import PIL

    t = torch.tensor([1.0, 2.0], requires_grad=True)
    (t * t).sum().backward()
    assert t.grad.tolist() == [2.0, 4.0]

    def info(p):
        return Path(p).read_text().strip() if Path(p).is_file() else None

    return dict(
        **machine(),
        torch=torch.__version__,
        numpy=numpy.__version__,
        pillow=PIL.__version__,
        gradients=t.grad.tolist(),
        cuda=torch.cuda.is_available(),
        drm=[p.name for p in Path("/dev/dri").glob("render*")],
        icd=[p.name for p in Path("/usr/share/vulkan/icd.d").glob("*.json")],
        cpu_limit=info("/sys/fs/cgroup/cpu.max"),
        memory_limit=info("/sys/fs/cgroup/memory.max"),
        free_disk=shutil.disk_usage(WORK).free,
        tools={
            c: subprocess.check_output([c, "--version"], text=True).splitlines()[0]
            if shutil.which(c)
            else None
            for c in ["cmake", "g++", "glslangValidator", "glslang"]
        },
    )
