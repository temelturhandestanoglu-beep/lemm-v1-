"""Streaming adapter from explicit external metadata to the native LNR1 contract."""

import numpy as np
from tools.bench import HEADER, MAGIC
from tools.common import read
from tools.play import convert, guides


def require(valid, field):
    if not valid:
        raise ValueError("LNR-D1: " + field)


def unpack(manifest):
    desc = read(manifest)
    require(desc["version"] == "LNR-D1" and desc["session"] and desc["frames"], "stream")
    last, last_flags = None, 0
    for f in desc["frames"]:
        file = manifest.parent / f["file"]
        require(
            file.parent.resolve() == manifest.parent.resolve()
            and not file.is_symlink()
            and file.suffix == ".npz"
            and file.is_file(),
            "local npz frame",
        )
        for k in ("id", "present", "scene"):
            require(type(f[k]) is int and 0 <= f[k] < 2**32, k)
        x, y, w, h = f["rect"]
        aw, ah = f["allocation"]
        require(
            0 < w <= 4096
            and 0 < h <= 4096
            and w * h <= 4096 * 2160
            and x >= 0
            and y >= 0
            and x + w <= aw
            and y + h <= ah
            and f["network"] == [w, h],
            "active rectangle",
        )
        require(
            f["alpha"] == "none"
            and f["primaries"] == "709"
            and f["range"] == "full"
            and f["pre_exposure"] == 1
            and f["white_nits"] == 80,
            "color",
        )
        require(
            np.isfinite([f["time_s"], f["dt_s"]]).all() and f["dt_s"] > 0 and f["time_s"] >= 0, "time"
        )
        valid = f["valid"]
        require(all(type(valid[k]) is bool for k in ("mv", "depth", "hud", "exposure")), "guide flags")
        ex = f["exposure"] if valid["exposure"] else 1.0
        require(np.isfinite(ex) and ex > 0, "exposure")
        flags = int(
            bool(f["reset"])
            or last is None
            or any(last[k] != f[k] for k in ("rect", "allocation", "valid", "format"))
        )
        if last and (last["scene"], last["id"]) == (f["scene"], f["id"]):
            require(all(f[k] == last[k] for k in f if k != "present"), "duplicate metadata")
            flags = last_flags
        a = np.zeros((h, w, 7), "<f4")
        with np.load(file, allow_pickle=False) as src:
            image = src["x"]
            require(
                image.shape == (ah, aw, 3)
                and image.flags.c_contiguous
                and image.strides[0] == f["pitch"],
                "pitch",
            )
            a[:, :, :3] = convert(image[y : y + h, x : x + w], f["format"])
            mv = z = None
            scale, jitter = (1, 1), (0, 0)
            if valid["mv"]:
                mw, mh = f["motion_size"]
                mv = src["mv"]
                scale, jitter = f["scale"], f["jitter_delta"]
                require(
                    f["motion"] == "current_to_previous"
                    and mv.shape == (mh, mw, 2)
                    and min(mw, mh) > 0
                    and len(scale) == len(jitter) == 2
                    and np.isfinite([scale, jitter]).all(),
                    "motion",
                )
                flags |= 2
            if valid["depth"]:
                dw, dh = f["depth_size"]
                z = src["depth"]
                require(
                    f["depth_type"] in ("linear", "linear_reversed")
                    and z.shape == (dh, dw)
                    and min(dw, dh) > 0,
                    "depth",
                )
                flags |= 4
            flow, depth = guides(mv, z, h, w, scale, jitter, f.get("depth_type") == "linear_reversed")
            if flow is not None:
                a[:, :, 3:5] = flow
            if depth is not None:
                a[:, :, 5] = depth
            if valid["hud"]:
                mask = src["hud"]
                require(mask.shape == (h, w) and np.isin(mask, [0, 1]).all(), "HUD")
                a[:, :, 6] = mask
                flags |= 8
        require(np.isfinite(a).all(), "finite guides")
        last, last_flags = f, flags & 1
        yield HEADER.pack(MAGIC, w, h, f["id"], f["scene"], flags, 0, 0, f["time_s"], ex, 0, 0), a
