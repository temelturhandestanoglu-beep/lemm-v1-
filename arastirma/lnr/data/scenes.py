"""Deterministic, linear SDR matched renders. No textures or files are imported."""
import hashlib
import json
from pathlib import Path

import numpy as np

VERSION = "ortho-1"
# Each family owns one background generator. All variants, twins and cameras stay together.
FAMILIES = {"train": ("loom", "slate", "cedar", "canopy"),
            "dev": ("braid", "quarry"), "exam": ("lacquer", "trellis")}
ALL = sum(FAMILIES.values(), ())
EFFECTS = ("exposure", "flash", "blast", "damage+smoke")
COLORS = np.array([[1., .045, .012], [.95, .95, .92], [.01, .006, .004], [.035, .24, 1.]])


def recipes(split, small):
    for variant in range(1 if small else 4):
        for family in FAMILIES[split]:
            i = ALL.index(family)
            seed = 47500 + 10 * i + variant
            yield dict(split=split, family=family, seed=seed, asset=f"{family}-{variant}",
                       variant=variant, camera=f"path-{seed}", size=48 if small else 64,
                       frames=12 if small else 20, renderer="ortho3d" if i % 2 else "layers",
                       event=EFFECTS[variant], generator=VERSION, mask="analytic geometry",
                       rights="Original procedural render, no third party assets")


def _texture(i, x, y, phi):
    # Seamless material coordinates in the camera's world space.
    p, q = x + phi, y - phi
    if i == 0:  # woven cloth
        return np.sin(2.1*p) * np.sin(1.7*q)
    if i == 1:  # striated stone
        return np.sin(.5*p + np.cos(q*.4) + .4*np.cos(2*q))
    if i == 2:  # wood
        return np.sin(.9*q + 2*np.sin(.25*p) + np.cos(.55*p))
    if i == 3:  # high-contrast foliage
        return np.sign(np.cos(p) + .6*np.sin(1.5*q+p*.3))
    if i == 4:  # fine swept hair
        return np.cos(2*p + 4*np.sin(.12*q))
    if i == 5:  # chipped tiles
        return np.where((p % 13 < 1) | (q % 9 < 1), -1, .3*np.sin(2*p-1.2*q))
    if i == 6:  # painted concentric inlay
        return np.sin(1.3*np.hypot(p, q))
    return np.where(np.minimum((p+q) % 11, (p-q) % 15) < 1.2, 1, -.55)


def _shade(albedo, illumination, bounce, highlight, key, cheap_light=None, cheap_surface=None):
    # Both paths use one geometry sample and identical linear SDR clipping.
    if cheap_light is None:
        cheap_light = illumination
    if cheap_surface is None:
        cheap_surface = albedo
    fast = cheap_surface * (.22 + .60*cheap_light[..., None]) + .5*highlight[..., None]
    fine = albedo * (.165 + .78*illumination[..., None] + bounce[..., None] *
                     np.array([1., .86, .7])) + highlight[..., None]
    return tuple(np.clip(c * key, 0., 1.) for c in (fast, fine))


def _world(i, variant, x, y, n, phi, tint, key):
    """Wall at z=.93. Orthographic rays hit a second, opaque sphere when i is odd."""
    u, v = x/n, y/n
    tex = _texture(i, x, y, phi)
    light = .50 + .29*np.cos(4*u + .13*phi)*np.sin(5*v)
    gloss = .035*np.maximum(np.cos(.28*x + .5*np.sin(y*.3)), 0.)**12
    alb = tint * (1 + .28*tex[..., None])
    floor = (v > .19) & (v < .79)
    band = (.018, .003, .94, .10)[variant]
    alb = np.where(floor[..., None], band, alb)
    light = np.where(floor, .9 if variant == 2 else .38, light)
    gloss = np.where(floor, 0., gloss)
    cheap_light = light
    cheap_surface = np.where(floor[..., None], band, tint*(1 + .22*tex[..., None]))
    bounce = np.where(floor, .014, .105*(1-v).clip(0., 1.))
    depth = np.full_like(x, .93)
    ident = np.ones_like(x, dtype=np.uint8)
    material = np.where(floor, 1, 10+i)
    if i % 2:
        # Camera at negative Z. Unit normal z below denotes the camera-facing component.
        sx, sy = (u-.61)/.224, (v-.49)/.224
        zz = 1 - sx*sx - sy*sy
        hit = zz >= 0
        nz = np.sqrt(zz.clip(0.))
        diffuse = np.maximum(0., -.48*sx - .64*sy + .60*nz)
        rough = (.12, .48, .82, .26)[variant]
        spec = np.maximum(0., -.26833*sx - .35777*sy + .89443*nz)**(10/rough)
        # Nine light samples projected through sphere onto wall (soft penumbra).
        shadow = np.mean([(sx-.57+a)**2 + (sy-.75+b)**2 < 1
                          for a in (-.16, 0, .16) for b in (-.16, 0, .16)], axis=0)
        hard = (sx-.57)**2 + (sy-.75)**2 < 1.
        cheap_light = np.where(hit, diffuse, light*(1-.61*hard))
        cheap_surface = np.where(hit[..., None], tint*(1+.07*tex[..., None]), cheap_surface)
        light = np.where(hit, diffuse, light*(1-.61*shadow))
        bounce = np.where(hit, .14*(.5+.5*sy), bounce)
        gloss = np.where(hit, (.8-.45*rough)*spec, gloss)
        alb = np.where(hit[..., None], tint*(1+.09*tex[..., None]), alb)
        depth = np.where(hit, .63-.224*nz, depth)
        ident[hit], material[hit] = 2, 20+variant
    a, b = _shade(alb, light, bounce, gloss, key, cheap_light, cheap_surface)
    return a, b, ident, depth, material, light


def _pose(i, variant, k, total, n):
    s = k/(total-1)
    # Initial pause, fractional pan, whip, reversal or hard cut. Distinct amplitudes per path.
    amp = .36 + .042*i + .014*variant
    pan = (max(0., s-.55)*.31, .16*np.sin(s*5), min(s*2, 1.)-max(0., s-.6)*1.7,
           .24*s + .49*(k >= total//2))[variant]
    cam = np.array([pan, pan*.18*np.sin(i)])*n*amp
    center = n*np.array([-.06 + s*(1.13+.018*i), .39+s*.20+.035*np.cos(i)])
    return cam, center


def _ui(x, y, n, k, variant):
    cross = ((x == n//2) & (abs(y-n//2) < 4)) | ((y == n//2) & (abs(x-n//2) < 4))
    caption = (y >= n-7) & (y < n-2) & (abs(x-n//2) < n*.25) & (
        (x % 4 == 0) | ((y == n-7) & (x % 4 < 3)))
    chart = ((x-7)**2+(y-7)**2 < 30) & (variant > 0)
    menu = (x > .7*n) & (y < .38*n) & (k in (4, 5, 6)) & (variant == 3)
    return np.where(cross | caption, 1., np.where(chart | menu, .49, 0.))


def _support(prev, current, mv, x, y, n):
    coord = mv + np.stack([x, y], -1)
    ok = ((coord >= 0.) & (coord <= n-1)).all(-1)
    lo, hi = (f(coord).clip(0, n-1).astype(int) for f in (np.floor, np.ceil))
    for a in (lo, hi):
        for b in (lo, hi):
            ok &= prev[b[..., 1], a[..., 0]] == current
    return ok


def _render(spec):
    i, v = ALL.index(spec["family"]), spec["variant"]
    f, n = spec["frames"], spec["size"]
    rng = np.random.default_rng(spec["seed"])
    phi, tint = rng.uniform(0, 24), rng.uniform(.17, .86, 3)
    y, x = np.indices((n, n), dtype=float)
    frames, age, old = [], np.zeros_like(x), np.zeros((n, n, 3))
    for k in range(f):
        cut = k == 0 or (v == 3 and k == f//2)
        cam, center = _pose(i, v, k, f, n)
        flash = k == f//3
        key = (1.7, 2.9, np.array([2.4, 1.3, .76]), np.array([1.7, .68, .64]))[v] if flash else 1.
        bx, bt, ident, depth, mat, light = _world(i, v, x+cam[0], y+cam[1], n, phi, tint, key)
        # A fixed near-field prop (weapon) occludes the moving insert and is NOT UI.
        prop = (y > n*.72) & (abs(x-.72*n-.36*(y-n*.72)) < n*.049)
        bx[prop], bt[prop] = [.21, .20, .19], [.23, .22, .21]
        depth[prop], ident[prop], mat[prop], light[prop] = .08, 3, 3, .8
        bmv = np.broadcast_to(np.zeros(2) if cut else cam-last_cam, (n, n, 2)).copy()
        bmv[prop] = 0.
        # The foreground is composited independently, so it casts no shadow on the twin.
        dx, dy = (x-center[0])/(n*.14), (y-center[1])/(n*.195)
        mask = ((dx**2+dy**2 <= 1.) if i % 2 else
                (abs(dx)**(2+i) + abs(dy)**(2+i) <= 1.)) & ~prop
        z = np.sqrt(np.maximum(0., 1.-dx*dx-dy*dy)) if i % 2 else np.ones_like(x)
        lambert = np.maximum(0., -.48*dx-.64*dy+.60*z) if i % 2 else np.full_like(x, .86)
        paint = np.broadcast_to(COLORS[v], (*x.shape, 3)).copy()
        skin = mask & (dy < -.32) & (v != 2)
        paint[skin] = [.76, .414, .261]
        ox, ot = _shade(paint, lambert, .06*(1-z), .052*z**12, key)
        mv, bd = bmv.copy(), depth.copy()
        mv[mask] = 0. if cut else last_center-center
        depth[mask], ident[mask], mat[mask], light[mask] = .31-.14*z[mask], 4, 4, lambert[mask]
        mat[skin] = 5
        if v == 3:
            smoke = .29*np.exp(-((x-n*.4-k)**2+(y-n*.66)**2)/(.084*n*n))[..., None]
            bx, bt, ox, ot = (a*(1-smoke) + .6*smoke for a in (bx, bt, ox, ot))
        if v == 2:
            # Matched stylized defocus and shutter kernels, only within each respective layer.
            def soften(a, axis):
                return .6*a + .2*np.take(a, np.arange(n)-1, axis, mode="clip") + \
                       .2*np.take(a, np.arange(n)+1, axis, mode="clip")
            bx, bt, ox, ot = soften(bx, 0), soften(bt, 0), soften(ox, 1), soften(ot, 1)
        alpha = _ui(x, y, n, k, v)[..., None]
        hud = alpha[..., 0] > 0.
        a = np.where(mask[..., None], ox, bx)
        b = np.where(mask[..., None], ot, bt)
        a, bx = (c*(1-alpha) + alpha*.94 for c in (a, bx))
        b, bt = np.where(hud[..., None], a, b), np.where(hud[..., None], bx, bt)
        event = flash or k == f//3+1
        valid = np.zeros_like(mask)
        if cut:
            age.fill(0)
            old.fill(0)
        else:
            prev = frames[-1]
            clear = ~(hud | prev["hud"] | mask)
            reveal = clear & prev["obj"]
            age = np.where(reveal, 1, np.where(clear & (age > 0), age+1, 0))
            old = np.where(reveal[..., None], prev["x"], old)
            if not (event or prev["event"] or v == 3):
                ids = np.where(prev["hud"], 0, prev["ident"])
                valid = _support(ids, ident, mv, x, y, n) & ~hud & ~reveal
        frames.append(dict(x=a, t=b, bx=bx, bt=bt, mv=mv, bmv=bmv, depth=depth,
                           bdepth=bd, hud=hud, skin=skin & ~hud, obj=mask, age=age.copy(),
                           ident=ident, material=mat, light=light, dark=(bt.max(-1)<.04) & ~mask & ~hud,
                           cut=cut, event=event, flash=flash, valid=valid, old=old.copy(), camera=cam))
        last_cam, last_center = cam, center
    return {k: np.asarray([r[k] for r in frames], dtype=np.float32) for k in frames[0]}


def _digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _check(d, spec):
    f, n = spec["frames"], spec["size"]
    for name, a in d.items():
        ext = (3,) if name in ("x", "t", "bx", "bt", "old") else (2,) if name in ("mv","bmv") else ()
        shape = (f, n, n, *ext)
        if name in ("cut", "event", "flash", "camera"):
            shape = (f, 2) if name == "camera" else (f,)
        if a.shape != shape or a.dtype != np.float32 or not np.isfinite(a).all():
            raise ValueError(f"Invalid array {name}")
    for name in ("x", "t", "bx", "bt"):
        if d[name].min() < 0 or d[name].max() > 1:
            raise ValueError("Nonlinear or out of range")
    outside = d["obj"] == 0
    if not (np.array_equal(d["x"][outside], d["bx"][outside]) and
            np.array_equal(d["t"][outside], d["bt"][outside])):
        raise ValueError("Twin registration")
    if d["age"][d["cut"] > 0].any() or d["age"].max() < 2:
        raise ValueError("Exposure age")
    # Independent registration check: high-contrast moving front must peak at zero shift.
    a, b = d["x"] - d["bx"], d["t"] - d["bt"]
    score = np.mean(a*b)
    if score <= 0 or any(np.mean(np.roll(a, step, axis)*b) >= score
                         for axis in (1, 2) for step in (-1, 1)):
        raise ValueError("Occluder misregistration")
    gap = float(np.mean(np.abs(d["x"]-d["t"])))
    if gap < 1e-5:
        raise ValueError("No distinct target")
    return gap


def verify(root):
    """Fail closed on stale, extra, corrupted, mixed or re-labelled scene data."""
    root = Path(root)
    seen = set()
    counts = {}
    for split in FAMILIES:
        folder = root/split
        if folder.is_symlink():
            raise ValueError("Symlink in dataset")
        if not folder.exists():
            continue
        manifest = json.loads((folder/"manifest.json").read_text())
        specs = list(recipes(split, manifest["small"]))
        if len(specs) != len(manifest["scenes"]) or set(folder.glob("*.npz")) != {
                folder/(spec["asset"]+".npz") for spec in specs}:
            raise ValueError("Missing or extra scene")
        for spec, row in zip(specs, manifest["scenes"]):
            if any(row[k] != value for k, value in spec.items()):
                raise ValueError("Scene split mismatch")
            file = folder/(spec["asset"]+".npz")
            if file.is_symlink() or row["sha256"] != _digest(file):
                raise ValueError("Scene file integrity")
            for key in ("asset", "seed", "camera", "sha256"):
                if (key, row[key]) in seen:
                    raise ValueError(f"Split leaked {key}")
                seen.add((key, row[key]))
        counts[split] = len(specs)
    if not counts:
        raise ValueError("No manifests")
    return counts


def generate(root, split, small=False):
    folder = Path(root)/split
    specs = list(recipes(split, small))
    if folder.is_symlink():
        raise ValueError("Symlink in dataset")
    if folder.exists() and (folder/"manifest.json").is_file():
        verify(root)
        if json.loads((folder/"manifest.json").read_text())["small"] != small:
            raise ValueError("Use separate roots for pilot and full")
        return sorted(folder.glob("*.npz"))
    folder.mkdir(parents=True, exist_ok=True)
    for spec in specs:
        arrays = _render(spec)
        gap = _check(arrays, spec)
        file = folder/(spec["asset"]+".npz")
        with file.open("xb") as handle:
            np.savez_compressed(handle, **arrays)
        spec.update(sha256=_digest(file), x_t_mae=gap)
    with (folder/"manifest.json").open("x") as handle:
        json.dump(dict(small=small, scenes=specs), handle, indent=2)
    verify(root)
    return sorted(folder.glob("*.npz"))
