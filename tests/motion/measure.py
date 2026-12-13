"""WARP exercises the actual colour-only F5 path and a separate positive control. No XeFG or screen timing."""
import importlib.util
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import alternatives

spec = importlib.util.spec_from_file_location("scene", Path(__file__).resolve().parents[2] /
                                             "arastirma/n3-hareket/n3_prototip.py")
scene = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scene)


def norm(x):
    return np.sqrt((x*x).sum(axis=-1))


def render(folder, frames, actual):
    h, w = frames[0].shape
    for i, luma in enumerate(frames):
        rgba = np.repeat(luma[:, :, None], 4, axis=2)
        rgba[:, :, 3] = 255
        rgba.tofile(folder / f"giris-{i:03}.rgba")
    subprocess.run([sys.argv[1], str(folder), str(w), str(h), str(len(frames)), str(int(actual))],
                   check=True, timeout=180)
    for i in range(len(frames)):
        original, corrected = np.fromfile(folder / f"pair-{i:03}.f16", "<f2").reshape(2,h,w,2).astype("f")
        assert np.isfinite(corrected).all() and norm(corrected-original).max() < .48
        yield original, corrected


def control(folder):
    h, w = 85, 137
    rng = np.random.default_rng(8426)
    picture = rng.integers(0, 256, (h, w), dtype="u1")
    frames = [np.roll(picture, -6*i, axis=1) for i in range(11)]
    field = np.zeros((h,w,2), "<f2")
    field[:,:,0] = 6
    field[9:-9:13,9:-10:13,0] = 5
    for i in range(len(frames)):
        field.tofile(folder / f"mv-{i:03}.f16")
    changes = []
    for i, (base, alt) in enumerate(render(folder, frames, False)):
        assert np.array_equal(base, field)
        changed = norm(alt-base)>0
        assert np.all(alt[changed,0] > 5) and np.all(alt[changed,0] < 6)
        assert np.all(alt[:,:,1] == 0)
        changes.append(int(changed.sum()))
        assert bool(changes[-1]) == (i in (1,2,5,7,10)), changes
    print("Control, 3x/2x/4x, reset, menu:", changes)


def layers():
    # Opposite-moving layers. The newly exposed background has no observable match.
    rng = np.random.default_rng(13371)
    h, w = 432, 768
    y, x = np.indices((h,w))
    def texture():
        a = rng.integers(0, 256, (h,w)).astype("f")
        return np.rint((a + np.roll(a,1,0) + np.roll(a,1,1))/3).astype("u1")
    far, near = texture(), texture()
    frames, truth = [], []
    for i in range(14):
        left = 160+9*i
        mask = ((x >= left) & (x < left+121) & (y >= 75) & (y < 350))
        for d in (173,218,260):
            mask |= (x >= left+d) & (x < left+d+6) & (y >= 64) & (y < 380)
        frames.append(np.where(mask, np.roll(near,9*i,1), np.roll(far,-5*i,1)))
        if i:
            gt = np.zeros((h,w,2), dtype="f")
            gt[:,:,0] = np.where(mask,-9,5)
            px = x+gt[:,:,0].astype(int)
            valid = (px>=0) & (px<w) & (old[y,np.clip(px,0,w-1)]==mask)
            truth.append((gt,valid,mask*8))
        old = mask
    return frames, truth


def real_flow(folder, name, angles):
    room = scene.oda(hareketli=(8, (.11, 0, 0)))
    frames, truth = [], []
    for t, angle in enumerate(angles):
        pose = (np.array([0, 1.6, -5+.01*t]), scene.rot(np.deg2rad(angle), np.deg2rad(-5+.15*t)))
        luma, z, points, obj = scene.ciz(room, t, pose)
        frames.append(np.rint(luma*255).astype("u1"))
        if t:
            gt, visible = scene.gercek_hareket(room, t, pose, prev_pose, points, obj, prev_z)
            truth.append((gt,visible,obj))
        prev_pose, prev_z = pose, z
    if not angles:
        frames,truth = layers()
    history = None
    sums = {region:np.zeros(6) for region in ("world","object","all")}
    jumps = np.zeros(5)
    y,x = np.indices(frames[0].shape)
    outside = 0
    flows = []
    for i, (base, alt) in enumerate(render(folder, frames, True)):
        flows.append(base)
        if not i:
            assert np.array_equal(base, alt)
            continue
        gt, vis, obj = truth[i-1]
        e0,e1 = norm(base-gt),norm(alt-gt)
        ch = norm(base-alt)>0
        outside += int((~vis & ch).sum())
        for region, mask in (("world",vis & (obj!=8)),("object",vis & (obj==8)),("all",vis)):
            use = mask & ch
            sums[region] += [mask.sum(),use.sum(),e0[use].sum(),e1[use].sum(),
                             (e1[use]<e0[use]).sum(),(e1[use]>e0[use]).sum()]
        if history is not None:
            r,s,valid = history
            oy = np.clip(np.rint(np.nan_to_num(y+gt[:,:,1])).astype(int),0,y.shape[0]-1)
            ox = np.clip(np.rint(np.nan_to_num(x+gt[:,:,0])).astype(int),0,y.shape[1]-1)
            common = vis & valid[oy,ox]
            j0 = norm(base-gt-r[oy,ox])[common]
            j1 = norm(alt-gt-s[oy,ox])[common]
            jumps += [len(j0), (j0>1).sum(), (j1>1).sum(), ((j0<=1)&(j1>1)).sum(), (j1>j0+1).sum()]
        history = base-gt,alt-gt,vis
    print("F5", name, "unscored changes outside visibility", outside)
    for region, result in sums.items():
        print("F5", name, region, "visible changed sumEPE0 sumEPE1 better worse", *np.round(result,4))
    print("F5", name, "temporal pairs >1_before >1_after new_over_1 worse_by_1", *jumps.astype(int))
    assert jumps[4] == 0
    if angles:
        # Measured on WARP with the original colour-only F5. Guard against a vacuous pass.
        assert sums["all"][1] > 0 and sums["all"][5] == 0 and sums["all"][2] > sums["all"][3]
        assert jumps[3] == 0 and jumps[2] <= jumps[1] and outside == 0
    alternatives.compare(name,frames,truth,flows)
    if len(sys.argv)>2:
        output = Path(sys.argv[2])
        output.mkdir(exist_ok=True, parents=True)
        np.savez_compressed(output / (name+".npz"), frames=frames, flow=np.array(flows,"<f2"))


if __name__ == "__main__":
    with TemporaryDirectory() as path:
        folder = Path(path)
        control(folder)
        real_flow(folder, "fast", [-20+4*t for t in range(12)])
        real_flow(folder, "reversal", [0,2,4,8,14,16,12,6,0,-6,-8,-8,-5,-2])
        real_flow(folder, "slow", [-5+1.15*t for t in range(12)])
        real_flow(folder, "layers", [])
        if len(sys.argv) > 2:
            # Export the same unmodified F5 fields for the offline N3 parallax controls.
            sys.path.insert(0, str(Path(scene.__file__).parent))
            import f5_sahneler
            f5_sahneler.archive(scene, render, folder, Path(sys.argv[2]))
