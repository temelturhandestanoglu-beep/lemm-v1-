"""Read-only first-generation regression. Run all A1 commands in a clean snapshot."""
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

import numpy as np

A1 = "2b92ae57395e234bce435fd1881e79f4f3779360"
PINS = {
    "model/A1.lnm": "ffce5e0da7689ad92ac1eb67cee2903ff3f2fdb801d7ac1104848b66a87226bb",
    "model/A1.json": "f524df7f599f9827d331db4d4ba379508f7a1286b5e10d0563cb5e83c143bd5d",
    "data/example.lnr": "9f38fe782748c90d561f84a692fec67ead4ddafbdb0f3c192b6b8d295b3b3eea",
}
EXAMPLE = "e959c3201cea380f6734988d61cdbbb835b9b36859a28950bdb9149d7263c16e"


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _tree(raw):
    entries = {}
    for line in raw.rstrip(b"\0").split(b"\0"):
        info, name = line.decode().split("\t", 1)
        mode, kind, oid = info.split()
        path = Path(name)
        if (mode != "100644" or kind != "blob" or name in entries or path.is_absolute()
                or ".." in path.parts or ".work" in path.parts or path.as_posix() != name):
            raise ValueError("unexpected path or file mode: "+name)
        entries[name] = oid
    return entries


def _snapshot(g2, dest):
    src = g2.parent

    def git(*args, data=None):
        return subprocess.check_output(["git", *args], input=data, cwd=src,
            env=dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1"))

    if g2.name != "g2" or git("branch", "--show-current").strip() != b"arastirma/lnr":
        raise ValueError("requires the LNR research checkout")
    head = git("rev-parse", "HEAD").decode().strip()
    git("merge-base", "--is-ancestor", A1, head)
    old = _tree(git("ls-tree", "-rz", A1, "--", "."))
    now = _tree(git("ls-tree", "-rz", head, "--", "."))
    outside = {k:v for k,v in now.items() if not k.startswith("g2/")}
    if len(old) != 189 or old != outside or len(old) == len(now):
        raise ValueError("A1 tree or G2 presence")
    stream = io.BytesIO(git("cat-file", "--batch", data="".join(
        oid+"\n" for oid in now.values()).encode()))
    checks = {}
    for name, oid in now.items():
        blob, kind, size = stream.readline().decode().split()
        content = stream.read(int(size))
        if blob != oid or kind != "blob" or stream.read(1) != b"\n":
            raise ValueError("incomplete Git snapshot")
        if name in old:
            local = src/name
            if (not local.is_file() or local.resolve() != local or local.stat().st_mode & 0o111
                    or _sha(content) != _sha(local.read_bytes())):
                raise ValueError("A1 file changed: "+name)
            checks[name] = _sha(content)
        dst = dest/name
        dst.parent.mkdir(parents=True, exist_ok=True)
        with dst.open("xb") as out:
            out.write(content)
    if any(checks[k] != digest for k,digest in PINS.items()):
        raise ValueError("A1 identity")
    return dict(base=A1, head=head, original_count=len(old), g2_files=len(now)-len(old),
                pins=PINS, checked_sha256=checks)


def _matrix(values):
    a = np.asarray(values, dtype="<f8")
    if a.shape != (4,3) or not np.isfinite(a).all():
        raise ValueError("color matrix")
    return _sha(a.tobytes(order="C"))


def _statistics(rows):
    values = np.asarray(rows, dtype="d")
    if values.shape != (8,3) or not np.isfinite(values).all():
        raise ValueError("expected eight historical diagnostics")
    means = values.mean(0)
    if not np.allclose(means, [.03606417,.01306807,.01195261], rtol=0, atol=1e-7):
        raise ValueError("A1 historical errors")
    raw, color, learned = means
    wins = int((values[:,2] < values[:,1]).sum())
    share = 100*(raw-color)/(raw-learned)
    improvement = 100*(color-learned)/color
    if wins != 7 or abs(share-95.37) > .005 or abs(improvement-8.54) > .005:
        raise ValueError("A1 historical comparisons")
    return dict(mean=means.tolist(), wins=wins, share_pct=float(share), advantage_pct=float(improvement))


def _example():
    from tools.common import ROOT, WORK
    from tools.play import execute
    model, src = ROOT/"model/A1.lnm", ROOT/"data/example.lnr"
    out = WORK/"example-check.rgb"
    perf = execute(model, src, out, 0)
    if len(perf["frames"]) != 4 or out.stat().st_size != 4*32*24*12:
        raise ValueError("four RGB frames expected")
    digest = _sha(out.read_bytes())
    result = dict(sha256=digest, exact=digest==EXAMPLE, expected=EXAMPLE, frames=4)
    if digest != EXAMPLE:
        # Compare a different compiler's result to the frozen framework, with
        # the original FP32 bounds, without weakening any file identity pin.
        from model.net import Net, SHAPES
        import torch
        net = Net()
        values = np.fromfile(model, "<f4", offset=16)
        state = net.state_dict()
        i = 0
        for name, shape in SHAPES.items():
            if name != "blend":
                n = int(np.prod(shape))
                state[name] = torch.from_numpy(values[i:i+n].reshape(shape))
                i += n
        net.load_state_dict(state)
        records = np.fromfile(src, dtype=[("header","V48"), ("pixels","<f4",(24,32,7))])
        x = torch.from_numpy(records["pixels"][...,:3].copy()).permute(0,3,1,2)
        with torch.no_grad():
            ref = (x+net(x)).clamp(0,1).permute(0,2,3,1).numpy()
        diff = np.abs(np.fromfile(out, "<f4").reshape(ref.shape)-ref)
        if not np.isfinite(diff).all() or np.percentile(diff,99)>1e-5 or diff.max()>5e-5:
            raise ValueError("FP32 mismatch")
        result.update(p99=float(np.percentile(diff,99)), maximum=float(diff.max()))
    return result


def _old_color():
    from data.scenes import recipes, _render
    from tools.common import ROOT, WORK
    from tools.play import replay
    # Independent direct least squares: no scene-wise adjustment, no G2
    # frames. The old lacquer and trellis set is an already public diagnostic.
    train = list(recipes("train", False))
    if len(train) != 16:
        raise ValueError("expected 16 historical training scenes")
    rows = []
    for spec in train:
        d = _render(spec)
        valid = ~d["hud"].astype(bool)
        rows.append(np.concatenate([d["x"][valid], d["t"][valid]], 1))
    pairs = np.vstack(rows).astype("d")
    design = np.c_[pairs[:,:3], np.ones(len(pairs))]
    matrix, _, rank, _ = np.linalg.lstsq(design, pairs[:,3:], rcond=None)
    if rank != 4:
        raise ValueError("rank-deficient color calibration")
    new = json.loads((ROOT/"g2/models/color.json").read_text())
    if _matrix(matrix) == _matrix(new["coef"]):
        raise ValueError("G2 used historical matrix")
    scores = {}
    for spec in recipes("exam", False):
        if spec["family"] not in ("lacquer", "trellis") or spec["generator"] != "ortho-1":
            raise ValueError("only the disclosed A1 diagnostic is allowed")
        d = _render(spec)
        valid = ~d["hud"].astype(bool)
        y = replay(WORK, ROOT/"model/A1.lnm", dict(x=d["x"],cut=d["cut"]), 0, "legacy")
        x, target = d["x"][valid].astype("d"), d["t"][valid].astype("d")
        color = (x@matrix[:3]+matrix[3]).clip(0,1)
        scores[spec["asset"]] = [float(np.abs(a-target).mean()) for a in (x, color, y[valid])]
    return dict(**_statistics(list(scores.values())), rows=scores, train_scenes=16,
                train_pixels=len(pairs), layout="ortho-1 [RGB,1] @ C, 4x3 little-endian float64",
                coef=matrix.tolist(), matrix_sha256=_matrix(matrix),
                g2_matrix_sha256=_matrix(new["coef"]), g2_data_id=new["data_id"])


def check(root_of_g2, vk=False):
    root = Path(root_of_g2).resolve()
    work = root/".work"
    if work.is_symlink():
        raise ValueError("unexpected workspace symlink")
    work.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="a1-clean-", dir=work) as tmp:
        dest = Path(tmp)/"lnr"
        result = _snapshot(root, dest)
        cache = dest/".work"
        cache.mkdir(mode=0o700)
        env = dict(os.environ, GIT_CEILING_DIRECTORIES=tmp, GIT_OPTIONAL_LOCKS="0", PYTHONPATH="",
                   LNR_A1_SNAPSHOT=str(dest),
                   PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1",
                   MESA_SHADER_CACHE_DIR=str(cache), XDG_CACHE_HOME=str(cache), TMPDIR=str(cache),
                   PATH=str(Path(sys.executable).parent)+os.pathsep+os.environ["PATH"])
        env.pop("LNR_VK_EXE", None)

        def run(*cmd):
            p = subprocess.run([sys.executable, "-B", *cmd], env=env, cwd=dest,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            if p.returncode:
                raise RuntimeError(p.stdout[-2000:].replace(tmp,"<snapshot>"))
            return p.stdout

        run("lnr.py", "verify")
        if vk:
            # The optional CMake target is in vkbuild, while the fixed A1
            # CPU tests always expect the separate default build folder.
            run("lnr.py", "replay", "--input", "data/example.lnr")
        tests = run("lnr.py", "test", *(["--vk"] if vk else []))
        ran = re.search(r"Ran (\d+) tests", tests)
        skipped = re.search(r"skipped=(\d+)", tests)
        count, skip = int(ran[1]) if ran else 0, int(skipped[1]) if skipped else 0
        if count != 43 or skip != (0 if vk else 5):
            raise ValueError("A1 suite incomplete")
        result.update(verify=True, ctest=True, vk=vk, tests=count, skipped=skip)
        result.update(json.loads(run(str(Path(__file__).resolve()), "--snapshot-worker")))
        return result


if __name__ == "__main__":
    if sys.argv[1:] == ["--snapshot-worker"]:
        if (os.environ.get("LNR_A1_SNAPSHOT") != str(Path.cwd())
                or not Path.cwd().parent.name.startswith("a1-clean-")):
            raise ValueError("expected isolated A1 snapshot")
        sys.path.insert(0, str(Path.cwd()))
        print(json.dumps(dict(example=_example(), historical_color=_old_color()), allow_nan=False))
    else:
        print(json.dumps(check(Path(__file__).resolve().parent, "--vk" in sys.argv), indent=2))
