"""Fit the same methods from scratch. Require original Silver triplets."""

from pathlib import Path
import argparse
import hashlib
import subprocess
import sys
import numpy as np
from dataset import stills
from weights import SILVER_SHA
from fit import dump
from gain import train, glsl
from shader import shader
from student import load

HERE = Path(__file__).resolve().parent


def check_row(path, key, src):
    with np.load(path, allow_pickle=False) as row:
        if str(row["teacher_sha"]) != SILVER_SHA or str(row["key"]) != key:
            raise ValueError("foreign teacher or ID: " + key)
        if not np.array_equal(src, row["src"]):
            raise ValueError("unexpected source pixels: " + key)
        h = hashlib.sha256()
        for k in ("src", "p1", "p2"):
            a = row[k]
            if (
                a.shape != src.shape
                or a.dtype != np.float32
                or not (0 <= a.min() <= a.max() <= 1)
            ):
                raise ValueError("invalid array: " + key)
            h.update(a.tobytes())
        return h.hexdigest()


def audit(root):
    manifest = {}
    for split in ("train", "valid"):
        folder = root / split
        expected = {}
        for key, src, _ in stills(split, None):
            expected[key] = check_row(folder / (key + ".npz"), key, src)
        if {p.stem for p in folder.glob("*.npz")} != set(expected):
            raise ValueError("unexpected triplets in " + split)
        manifest[split] = expected
    return manifest


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("data", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    if args.out.resolve() == HERE:
        raise ValueError("use a separate output folder")
    hashes = audit(args.data)
    subprocess.run([sys.executable, HERE / "fit.py", args.data, args.out], check=True)
    out = args.out
    k = load(out / "fit.json")["scalar"]
    net = train(args.data, prior=k)
    dump(out / "gain.json", net)
    (out / "gain.comp").write_text(glsl(net))
    (out / "scalar.comp").write_text(glsl(k))
    (out / "student.comp").write_text(shader(load(out / "model.json")))
    names = [
        "fit.json",
        "model.json",
        "gain.json",
        "student.comp",
        "scalar.comp",
        "gain.comp",
    ]
    names.extend(n + ".json" for n in load(out / "fit.json")["validation"])
    files = {n: hashlib.sha256((out / n).read_bytes()).hexdigest() for n in names}
    dump(
        out / "protocol.json",
        dict(teacher_sha=SILVER_SHA, triplets_sha256=hashes, artifacts_sha256=files),
    )


if __name__ == "__main__":
    main()
