"""One second of deterministic, synthetic source frames. No frame generation."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

FPS = (24, 30, 45, 48, 60, 90)
HZ, SIDE, Q = 720, 320, 16
HERE = Path(__file__).resolve().parent
PINS = HERE / "inputs.json"
SURFACES = ("dark_wall", "dark_texture", "wire_field", "bright_field")
MOTIONS = ("correct", "wrong", "zeroed")
Y, X = np.ogrid[:SIDE, :SIDE]
SAFE = (X >= 5) & (X < SIDE-5) & (Y >= 5) & (Y < SIDE-5)
# Repeat the same three guide treatments across every material.
GUIDE = np.where((Y % 80 >= 24) & (Y % 80 < 40), 1,
                 np.where((Y % 80 >= 56) & (Y % 80 < 72), 2, 0))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def ticks(fps):
    require(type(fps) is int and fps in FPS, "Unsupported native source rate")
    return range(0, HZ, HZ // fps)


def camera(k):
    """Camera position in sixteenths of a pixel. Motion on the wall is horizontal."""
    if k < 144:
        return 2*k
    if k < 288:
        r = k-144
        return 288+2*r-(r*r+72)//144
    if k < 432:
        return 432
    if k < 576:
        return 432-(8*(k-432)+1)//3
    return 48


def phase(k):
    return ("pan" if k < 144 else "brake" if k < 288 else "rest" if k < 432
            else "reverse" if k < 576 else "halt")


def texture():
    """Integer values at the pixel centers of the wall's world grid."""
    y, x = np.ogrid[:SIDE, :SIDE+29]
    weave = ((x//3 + y//4) & 1)*21 + ((x*17 ^ y*31) & 7)
    wire = ((x*2+y) % 26 < 2) | ((x*2-y) % 26 < 2)
    edge = ((x+((y//9) & 1)*5) % 24 < 3)
    rgb = np.empty((SIDE, SIDE+29, 3), np.int16)
    rgb[:80] = np.array((15, 19, 24)) + (x//57)[..., None]
    rgb[80:160] = np.array((9, 14, 18)) + weave[80:160, :, None]
    rgb[160:240] = np.where(wire[160:240, :, None], (164, 175, 169), (18, 27, 35))
    rgb[240:] = np.where(edge[240:, :, None], (251, 229, 175), (24, 17, 28))
    features = np.where((y >= 160) & (y < 240), wire, (y >= 240) & edge)
    return rgb, features


def wall(k, cam, atlas):
    tex, features = atlas
    x, frac = divmod(cam, Q)
    rgb = ((Q-frac)*tex[:, x:x+SIDE] + frac*tex[:, x+1:x+1+SIDE] + 8) // Q
    line = features[:, x:x+SIDE].copy()
    if frac:
        line |= features[:, x+1:x+1+SIDE]
    lit = SAFE & (336 <= k < 384) & (X*Q+cam >= 105*Q) & (X*Q+cam < 219*Q)
    if lit.any():
        rgb[lit] += np.array((53, 32, 18), np.int16)
        np.minimum(rgb, 255, out=rgb)
    return rgb, line, lit


def bodies(k):
    """Head, jacket, swinging arms and legs. A component translates along its row."""
    rows = np.arange(160, dtype=np.int32)
    upper = rows < 23
    head = np.array([0, 3, 5, 7, 8, 9, 10, 10, 11, 11, 11, 11, 11,
                     11, 11, 10, 10, 9, 8, 7, 6, 5, 5], np.int32)
    for runner in (False, True):
        origin = 10+160*runner
        center = 332*Q-(352*Q*k+360)//HZ if runner else 35*Q+(209*Q*k+360)//HZ
        phase = (k*(3 if runner else 2)+90) % HZ
        swing = (180-abs(phase-360)) * (34 if runner else 21)*Q // 180
        trunk = np.where(upper, head[np.minimum(rows, 22)],
                         np.where(rows < 84, 15-(rows-23)//18, 0))
        local = rows[:140]
        slant = (local-83) * (3 if runner else -1)
        base = center + slant
        jacket = (106, 53, 37) if runner else (38, 70, 102)
        yield origin, base, trunk[:140]*Q, jacket
        for sign in (-1, 1):
            for lo, hi, radius, pivot, offset, tint in (
                (27, 81, 4, 12, -swing*2//3, (144, 89, 59)),
                (82, 140, 5, 6, swing, (19, 28, 45) if sign < 0 else (34, 48, 66))):
                axis = base[lo:hi] + sign*(pivot*Q + offset*(local[lo:hi]-lo)//(hi-lo))
                yield origin+lo, axis, np.full_like(axis, radius*Q), tint


def overlay(k, prev, cam):
    """Project both instants on the current wall, independently of the submitted MV."""
    alpha = np.zeros((SIDE, SIDE), np.int16)
    old = np.zeros_like(alpha)
    colour = np.zeros((*alpha.shape, 3), np.int16)
    flow = np.zeros_like(alpha)
    for (top, center, radius, tint), (_, before, _, _) in zip(bodies(k), bodies(prev), strict=True):
        # Each center is a world coordinate in Q units. Limit work to its swept rectangle.
        x0 = max(0, (min(center.min(), before.min())-radius.max()-cam)//Q-1)
        x1 = min(SIDE, (max(center.max(), before.max())+radius.max()-cam)//Q+2)
        if x0 >= x1:
            continue
        box = np.s_[top:top+len(center), x0:x1]
        x = np.arange(x0, x1, dtype=np.int32)*Q+cam
        for axes, layer in ((before, old), (center, alpha)):
            cov = np.clip(radius[:, None]+Q//2-abs(x-axes[:, None]), 0, Q)
            cov[radius == 0] = 0
            if layer is alpha:
                choose = (cov > 0) & (cov >= layer[box])
                colour[box][choose] = tint
                np.copyto(flow[box], (before-center)[:, None], where=choose, casting="unsafe")
            np.maximum(layer[box], cov, out=layer[box], casting="unsafe")
    return alpha, old, colour, flow


def pack(rgb, dx):
    frame = np.empty((2, SIDE, SIDE, 4), dtype=np.uint8)
    frame[0, :, :, :3] = rgb
    frame[0, :, :, 3] = 255
    mv = frame[1].view("<f2")
    mv[..., 0] = dx * np.float32(1/Q)
    mv[..., 1] = 0
    return frame


def frames(fps):
    atlas = texture()
    prev = 0
    for k in ticks(fps):
        cam = camera(k)
        bg, detail, lit = wall(k, cam, atlas)
        alpha, old, fg, shift = overlay(k, prev, cam)
        scene = (fg*alpha[..., None] + bg*(Q-alpha[..., None]) + 8)//Q
        wall_dx = cam-camera(prev)
        actor_dx = np.where(alpha >= 8, shift, 0) + wall_dx
        policy = GUIDE if k else np.zeros_like(GUIDE)
        def disturbed(dx):
            # Add 6.5 px or erase the vector. At reset every true and supplied vector is zero.
            return np.where(policy == 1, dx + 104, np.where(policy == 2, 0, dx))
        event_dx, bare_dx = disturbed(actor_dx), disturbed(wall_dx)
        event = pack(scene, event_dx)
        bare = pack(bg, bare_dx)
        visible = SAFE & (alpha == 0)
        opened = visible & (old == Q)
        masks = {name: SAFE & (Y//80 == i) for i, name in enumerate(SURFACES)}
        masks.update({name: SAFE & (policy == i) for i, name in enumerate(MOTIONS)})
        masks.update(visible=visible, opened=opened, edge_open=visible & (old > 0) & (old < Q),
                     walker=SAFE & (Y < 160), runner=SAFE & (Y >= 160),
                     fine=SAFE & detail, occluded=SAFE & (alpha == Q),
                     mixed=SAFE & (alpha > 0) & (alpha < Q), flash=lit,
                     bad_event=SAFE & (event_dx != actor_dx),
                     bad_bare=SAFE & (bare_dx != wall_dx))
        yield event, bare, masks
        prev = k


def scan(fps, write=None):
    """Hash the streams in file order. Keep only a frame pair in working memory."""
    counts, openings, phases = {}, {}, {}
    hashes = [sha256(), sha256()]
    framesums = []
    prev = 0
    for k, (event, bare, masks) in zip(ticks(fps), frames(fps), strict=True):
        visible, opened = masks["visible"], masks["opened"]
        differs = (event.view("<u4") != bare.view("<u4"))[..., 0]
        require(not (differs & visible).any(), "Twin mismatch on exposed wall")
        require(not k or not (masks["zeroed"] & np.any(event[1], axis=2)).any(), "Motion erase")
        if not k:
            require(not event[1].any() and not bare[1].any() and not opened.any(), "Bad reset")
        tag = phase(k)
        phases[tag] = phases.get(tag, 0)+1
        for name, field in masks.items():
            counts[name] = counts.get(name, 0)+int(np.count_nonzero(field))
            openings[name] = openings.get(name, 0)+int(np.count_nonzero(field & opened))
        framesums.append([k, camera(k), camera(k)-camera(prev), int(opened.sum()),
                          sha256(event).hexdigest(), sha256(bare).hexdigest()])
        for i, frame in enumerate((event, bare)):
            hashes[i].update(frame)
            if write is not None:
                write[i].write(memoryview(frame).cast("B"))
        prev = k
    return {"event": hashes[0].hexdigest(), "bare": hashes[1].hexdigest(),
            "bytes_each": fps*2*SIDE*SIDE*4, "phase_frames": phases, "pixels": counts,
            "opened_intersections": openings, "frames": framesums}


def manifest():
    return {"schema": "cadence-native-1", "synthetic": True, "hz": HZ,
            "generator": sha256(Path(__file__).read_bytes()).hexdigest(),
            "fields": ["tick", "camera_q16", "wall_mv_q16", "opened", "event_sha256", "bare_sha256"],
            "rates": {str(fps): scan(fps) for fps in FPS}}


def export(fps, target):
    pins = json.loads(PINS.read_text())
    require(pins["generator"] == sha256(Path(__file__).read_bytes()).hexdigest(), "Generator changed")
    require(not target.resolve().is_relative_to(HERE.parents[3]), "Keep frames outside repository")
    target.mkdir(mode=0o700, parents=True, exist_ok=False)
    with (target/"event.raw").open("xb") as ev, (target/"bare.raw").open("xb") as ba:
        result = scan(fps, (ev, ba))
    require(result == pins["rates"][str(fps)], "Fixture mismatch")
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--pin", type=Path, help="new JSON file")
    mode.add_argument("--verify", action="store_true")
    mode.add_argument("--export", type=int, choices=FPS, metavar="FPS")
    p.add_argument("--out", type=Path, help="new, private directory for one pair")
    a = p.parse_args()
    if a.export:
        require(a.out is not None, "--out required to export")
        rows = {str(a.export): export(a.export, a.out)}
    else:
        require(a.out is None, "Use --out only with --export")
        doc = manifest()
        if a.pin:
            with a.pin.open("x") as f:
                f.write(json.dumps(doc, indent=2) + "\n")
        else:
            require(doc == json.loads(PINS.read_text()), "Inputs changed")
        rows = doc["rates"]
    for rate, row in rows.items():
        print(rate, row["event"], row["bare"], row["pixels"]["opened"])


if __name__ == "__main__":
    main()
