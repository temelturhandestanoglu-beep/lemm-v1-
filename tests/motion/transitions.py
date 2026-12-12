"""Additional checks on the actual WARP output. No scene geometry is passed to the shader."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import measure as test

def brightness(cur, prev, raw, adjusted, changes):
    # Independent bilinear reference in 8-bit code values, after half precision rounding.
    y,x = np.nonzero(changes)
    if not len(y):
        return np.zeros(5)
    def residual(flow, dx, dy):
        u,v = x+dx+flow[y,x,0],y+dy+flow[y,x,1]
        i,j = u.astype(int),v.astype(int)
        assert ((i>=0)&(j>=0)&(i+1<cur.shape[1])&(j+1<cur.shape[0])).all()
        a,b = u-i,v-j
        warped = ((1-a)*prev[j,i]+a*prev[j,i+1])*(1-b)+((1-a)*prev[j+1,i]+a*prev[j+1,i+1])*b
        return np.abs(warped-cur[y+dy,x+dx])
    offsets = ((0,0), (2,0), (-2,0), (0,2), (0,-2), (1,1), (1,-1), (-1,1), (-1,-1))
    before,after = [np.stack([residual(f,dx,dy) for dx,dy in offsets]) for f in (raw,adjusted)]
    return np.array([len(x),before[0].sum(),after[0].sum(),(after[0]>before[0]).sum(),
                     (after.mean(0)>before.mean(0)).sum()])


def compare(name, pairs, truth, frames):
    total = np.zeros(14, dtype=np.int64)
    samples = np.zeros(5)
    last = None
    for i, (raw, adjusted) in enumerate(pairs):
        if i == 0:
            assert np.array_equal(raw, adjusted)
            continue
        gt, vis, obj = truth[i-1]
        y, x = np.indices(vis.shape)
        changes = np.any(raw != adjusted, axis=-1)
        samples += brightness(frames[i],frames[i-1],raw,adjusted,changes)
        valid = changes & vis
        v, w = raw - gt, adjusted - gt
        a, b = test.norm(v), test.norm(w)
        total[:8] += [vis.sum(), valid.sum(), (changes & ~vis).sum(), (valid & (obj == 8)).sum(),
                      (valid & (a > b)).sum(), (valid & (a < b)).sum(),
                      (vis & (a > 4)).sum(), (vis & (b > 4)).sum()]
        if last is not None:
            before, after, mask = last
            u = np.clip(np.rint(np.nan_to_num(x+gt[:,:,0])).astype(int),0,x.shape[1]-1)
            t = np.clip(np.rint(np.nan_to_num(y+gt[:,:,1])).astype(int),0,y.shape[0]-1)
            common = vis & mask[t,u]
            ref = test.norm(v-before[t,u])[common]
            both = test.norm(w-after[t,u])[common]
            enter = test.norm(w-before[t,u])[common]
            leave = test.norm(v-after[t,u])[common]
            if np.any((ref<=1)&(enter>1)) or np.any((ref<=1)&(leave>1)):
                for label,cost in (("on",both),("enter",enter),("leave",leave)):
                    ix=np.flatnonzero((ref<=1)&(cost>1))[:3]
                    if not len(ix):
                        continue
                    by,bx=np.where(common)
                    for n in ix:
                        row,col=by[n],bx[n]
                        print("transition",name,label,i,row,col,"object",obj[row,col],
                              "error-1",before[t[row,col],u[row,col]],"error",v[row,col],
                              "true",gt[row,col],"base",raw[row,col],"alt",adjusted[row,col],
                              "jump",ref[n],cost[n],flush=True)
            total[8:] += [len(ref),(ref>1).sum(),(both>1).sum(), *[
                ((ref<=1)&(candidate>1)).sum() for candidate in (both,enter,leave)]]
        last = v,w,vis
    print("H1",name,"visible changed unknown object better worse old4 new4 tracked old1 new1 added(on/enter/leave)",
          *total,flush=True)
    print("PATCH",name,"changed centre_sum_before centre_sum_after centre_worse patch_worse",*samples.round(3),flush=True)
    assert samples[3] == 0 and samples[4] == 0
    return total

def room(angles, motion=.11, pitch=.15, speed=.01, lateral=0, seed=0):
    scene = test.scene
    room = scene.oda(hareketli=(8, (motion,0,0)))
    rng = np.random.default_rng(seed)
    frames, truth = [], []
    for t, angle in enumerate(angles):
        pose = (np.array([lateral*t, 1.6, -5+speed*t]), scene.rot(np.deg2rad(angle), np.deg2rad(-5+pitch*t)))
        luma,z,points,obj = scene.ciz(room,t,pose)
        luminance = np.rint(luma*255)
        if seed:
            luminance = np.clip(luminance+rng.integers(-2,3,luma.shape),0,255)
        frames.append(luminance.astype("u1"))
        if t:
            gt,vis = scene.gercek_hareket(room,t,pose,prev_pose,points,obj,prev_z)
            truth.append((gt,vis,obj))
        prev_pose,prev_z = pose,z
    return frames, truth

def cases():
    yield "fast",room([-20+4*t for t in range(12)])
    yield "reversal",room([0,2,4,8,14,16,12,6,0,-6,-8,-8,-5,-2])
    yield "slow",room([-5+1.15*t for t in range(12)])
    yield "layers",test.layers()
    yield "strafe",room([14-2.25*t for t in range(16)],-.19,-.3,.09,.07)
    yield "noisy",room([-7,-4,0,5,10,15,11,6,2,-1,-3,-3,-3,-1,3,9],.21,.35,.15,-.035,617)
    yield "pitch",room([.38*t for t in range(14)],-.13,1.9,.06,.04)

if __name__=="__main__":
    outputs=[]
    with TemporaryDirectory() as temp:
        folder=Path(temp)
        for name,(frames,truth) in cases():
            outputs.append(compare(name,test.render(folder,frames,True),truth,frames))
    for values in outputs:
        assert values[5] == 0 and values[11:].sum() == 0
        assert values[6] >= values[7] and values[9] >= values[10]
    for values in outputs[:4]:
        assert values[4] > 0 and values[2] == 0
    assert sum(v[4] for v in outputs[4:]) > 0
    assert outputs[3][3] > 0
