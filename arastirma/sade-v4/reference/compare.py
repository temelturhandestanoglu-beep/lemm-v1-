"""Read-only comparator for single SDR output pairs. Does not rate temporal artifacts."""
import argparse
import hashlib
import io
import json
import math
from pathlib import Path
import re
import sys

import numpy as np
from PIL import Image

VERSIONS = {"Small": "310.9.16", "Silver": "310.8.0"}
# Original RGB8 PNG files, not the browser comparison images.
PINS = {
    "HDSilverAMD": "0e62cad68cc2358a76aceb29e017d5b827cb7311c31b94210970ff0059218abd",
    "HDSilverNV": "8d5cb3cc1f3c5e47f8191a155c7c94e3eee1111739c403a54aae2a54f7f477b2",
    "HDSmallAMD": "7c6a2720e0743a834e18f00be08febabd57e464d03aa3f9d3160691ce4079cde",
    "HDSmallNV": "8fdaf826def6beacdd9de4da4bff00ee8a8c682a31a0fad6dac5775f30fc58b2",
    "SilverAMD": "e1e4cfe8a7d42ee0b4f6ae3034e3b71a429b5e0e8006bf5bc6bbc19faf7b42b0",
    "SilverNV": "a0d55e69f7af46c45aac8ba2939d2e020dfd1e5b9f08a2a0ce0b07c2c8b52baa",
    "SmallAMD": "2296e38c9ad2dd7d9aa133c5fa2f8cc8148d082166313f33a968a67a57f0d2b9",
    "SmallNV": "6a5884cd5ad2651854b6569860be15fbe4e50ae4ca7879cf293bfa4a8f1c8e48",
}
# ROI origin is top left. Sizes here are for 2560x1440, scaled by 3/4 at 1080p.
REGIONS = {
    "face_surround": [1120, 630, 384, 216],
    "dark_wood": [1780, 866, 640, 360],
    "rail": [680, 464, 640, 360],
    "sky": [1024, 120, 640, 360],
}
MATCH = ("scene", "frame", "input_sha256", "history", "guides", "settings",
         "family", "width", "height", "stage")
FIELDS = set(MATCH) | {"png", "png_sha256", "network", "method"}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def read_png(path, size, digest):
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == digest, "PNG digest mismatch")
    # Pillow can silently expose RGB16 as RGB8. Check bit depth and color type first.
    require(raw[12:16] == b"IHDR" and raw[24:26] == bytes((8, 2)), "expected RGB8")
    with Image.open(io.BytesIO(raw), formats=["PNG"]) as im:
        require(im.mode == "RGB" and im.size == size and im.n_frames == 1, "PNG format/size")
        require(not {"transparency", "gamma", "icc_profile", "chromaticity"}.intersection(im.info),
                "expected untransformed SDR codes without custom color metadata")
        return np.asarray(im)


def validate_descriptor(obj):
    require(isinstance(obj, dict) and set(obj) == FIELDS, "descriptor fields")
    for k in FIELDS:
        if k in ("frame", "width", "height"):
            require(type(obj[k]) is int and obj[k] >= 0, k)
        else:
            require(isinstance(obj[k], str) and obj[k].strip(), k)
    for k in ("input_sha256", "png_sha256"):
        require(re.fullmatch("[0-9a-f]{64}", obj[k]), k)
    require(obj["family"] in VERSIONS, "family")
    require(obj["network"] in ("ngx", "standard", "optimized"), "network")
    require(obj["method"] in ("single", "real2", "v3-1", "v4-1", "v3-2", "v3-3", "v4-2", "v4-3"), "method")
    require(obj["stage"] in ("nr", "display"), "stage")
    require(obj["network"] != "ngx" or obj["method"] == "single", "NGX single reference")
    require(min(obj["width"], obj["height"]) >= 32, "minimum size")


def comparable(a, b):
    validate_descriptor(a)
    validate_descriptor(b)
    for k in MATCH:
        require(a[k] == b[k], "mismatch " + k)
    require(a["network"] == b["network"] or a["method"] == b["method"],
            "network and method both changed")
    if a["method"].startswith("v") and b["method"].startswith("v"):
        require(a["method"][-1] == b["method"][-1], "strength mismatch")


def luma(p):
    return p[..., 0]*0.2126 + p[..., 1]*0.7152 + p[..., 2]*0.0722


def registration(a, b):
    require(a.shape == b.shape, "alignment size")
    # Estimate only. Never move pixels to improve a score.
    y = luma(a[2:-2:4, 2:-2:4].astype(np.float32))
    h, w = a.shape[:2]
    def error(dx, dy):
        q = b[2+dy:h-2+dy:4, 2+dx:w-2+dx:4]
        return float(np.mean(abs(y - luma(q.astype(np.float32))), dtype=np.float64))
    base = error(0, 0)
    best, dx, dy = min((error(x, y), x, y) for x in range(-2, 3) for y in range(-2, 3))
    require(not (best < .8*base and base-best > .5),
            f"possible misregistration ({dx},{dy})")


def num(x):
    return round(float(x), 6)


def detail(y):
    return float(np.mean(abs(np.diff(y, axis=0)), dtype=np.float64)
                 + np.mean(abs(np.diff(y, axis=1)), dtype=np.float64))


def metrics(a, b):
    diff = b.astype(np.int16) - a
    ad = abs(diff)
    peak = ad.max(axis=2)
    rms = math.sqrt(np.mean(np.square(diff, dtype=np.int32), dtype=np.float64))
    ya, yb = luma(a.astype(np.float32)), luma(b.astype(np.float32))
    grad = detail(ya)
    # Residual differences relative to green, in 8-bit code units (not Delta E).
    rg = diff[..., 0] - diff[..., 1]
    bg = diff[..., 2] - diff[..., 1]
    return {
        "mae": num(ad.mean()), "rms": num(rms),
        "psnr_db": num(20*math.log10(255/rms)) if rms else None,
        "bias_rgb": list(map(num, diff.mean(axis=(0, 1)))),
        "mae_rgb": list(map(num, ad.mean(axis=(0, 1)))),
        "mae_rg_bg": [num(abs(rg).mean()), num(abs(bg).mean())],
        "luma_edge_ratio": num(detail(yb)/grad) if grad else None,
        "edge_error": num(detail(yb - ya)),
        "within_1_pct": num((peak <= 1).mean()*100),
        "p99_pixel_max": num(np.percentile(peak, 99)),
    }


def tiles(a, b, side):
    ad = abs(b.astype(np.int16) - a).sum(axis=2)
    h, w = ad.shape
    rows, cols = np.arange(0, h, side), np.arange(0, w, side)
    sums = np.add.reduceat(np.add.reduceat(ad, rows, axis=0), cols, axis=1)
    area = np.minimum(side, h-rows)[:, None] * np.minimum(side, w-cols)
    means = sums/(3*area)
    iy, ix = np.unravel_index(np.argmax(means), means.shape)
    return {"side": side, "count": means.size, "mae_p95": num(np.percentile(means, 95)),
            "mae_max": num(means.max()), "max_xy": [int(cols[ix]), int(rows[iy])]}


def compare(a, b, regions):
    registration(a, b)
    h, w = a.shape[:2]
    result = {"full": metrics(a, b), "tiles": tiles(a, b, 24 if h == 1080 else 32)}
    for name, rect in regions.items():
        x, y, rw, rh = rect
        require(x >= 0 and y >= 0 and min(rw, rh) >= 2 and x+rw <= w and y+rh <= h, "ROI")
        part = np.s_[y:y+rh, x:x+rw]
        result[name] = {"xywh": rect, **metrics(a[part], b[part])}
    return result


def baseline(root):
    out = {"source": "mochizuki0323/DLSSNR-AMD v0.1.2-alpha-hotfix docs/ngx-verification",
           "scene": "Tomb Raider 2013", "method": "single", "reference": "NGX",
           "candidate": "DLSSNR-AMD historical Linux", "pairs": {}}
    for prefix, w, h in (("HD", 1920, 1080), ("", 2560, 1440)):
        rois = {k: [v*w//2560 for v in rect] for k, rect in REGIONS.items()}
        for family, version in VERSIONS.items():
            def read(side, suffix):
                key = prefix + family + side
                path = root / version / "single-frame-outputs" / f"{w}x{h}_{suffix}.png"
                if not path.exists():
                    path = root / (key + ".png")
                return read_png(path, (w, h), PINS[key])
            out["pairs"][family + str(h)] = compare(read("NV", "nvidia"), read("AMD", "dlssnr-amd"), rois)
    return out


def external(ref, other, roi):
    a, b = (json.loads(p.read_text(encoding="utf-8")) for p in (ref, other))
    comparable(a, b)
    def pixels(p, d):
        return read_png(p.parent / d["png"], (d["width"], d["height"]), d["png_sha256"])
    result = compare(pixels(ref, a), pixels(other, b), {"region": roi} if roi else {})
    result["captures"] = [{k: v for k, v in d.items() if k != "png"} for d in (a, b)]
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="task", required=True)
    sub.add_parser("baseline").add_argument("directory", type=Path)
    pair = sub.add_parser("pair")
    pair.add_argument("reference", type=Path)
    pair.add_argument("candidate", type=Path)
    pair.add_argument("--roi", type=int, nargs=4, metavar=("X", "Y", "W", "H"))
    args = ap.parse_args()
    result = baseline(args.directory) if args.task == "baseline" else external(
        args.reference, args.candidate, args.roi)
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as exc:
        print(f"Rejected: {exc}", file=sys.stderr)
        raise SystemExit(1)
