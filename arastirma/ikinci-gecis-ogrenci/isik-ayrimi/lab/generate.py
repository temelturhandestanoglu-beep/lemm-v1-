"""Collect fixed baseline outputs only. No gate or scoring code is used here."""
import sys, time, hashlib
from pathlib import Path
import numpy as np
import torch, cv2
from alternating.capture import Masked, reference
from alternating.scenes import warp
from alternating.gate_run import save_private, SILVER
from alternating import blocked
from bol.fastvk.slot.driver import Vulkan
from holdout import scene, KEYS

def vectors(c):
    """Synthesize the renderer's backward flow in full-resolution pixels."""
    steps = np.diff(c['path'],axis=0,prepend=c['path'][:1])
    return np.where(c['fg'][...,None],-steps[:,1,None,None],-steps[:,0,None,None]).astype('f')

def record(net, vs, c):
    x = c['x']
    mv = vectors(c)
    a = net(x[0].astype('f2').astype('f'),None,0)
    b = net(a,None,0)
    frames = np.empty((2,3,len(x),*x.shape[1:]),'f2')
    ages = np.full(x.shape[:-1],12,'u1')
    checks = []
    for ph in (0,1):
        frames[ph,:,0] = np.stack([v.reset(x[0],a,b) for v in vs])
        assert np.all(frames[ph,:,0] == frames[ph,0,0])
        count = [1,1]
        for t in range(1,len(x)):
            j = (t+ph)%2
            io = [v.pre(x[t],mv[t],j) for v in vs]
            g,h = io[0]
            for v, (gi,hi) in zip(vs[1:],io[1:]):
                assert np.array_equal(g,gi) and np.array_equal(h,hi)
                assert np.array_equal(v.trust(),vs[0].trust())
                assert np.array_equal(v.other(),vs[0].other())
            checks.append(hashlib.sha256(g.tobytes()+h.tobytes()).hexdigest())
            y = net(g,warp(h,c,t,t-1),count[j])
            count[j] += 1
            frames[ph,:,t] = np.stack([v.post(y) for v in vs])
            if ph: assert np.array_equal(ages[t],vs[2].age())
            else: ages[t] = vs[2].age()
        assert sorted(count) == [5,6]
    assert np.isfinite(frames).all() and frames.min()>=0 and frames.max()<=1
    return dict(frames=frames,ages=ages,hashes=checks)

def main(shard):
    torch.set_num_threads(4)
    torch.set_num_interop_threads(1)
    cv2.setNumThreads(1)
    blocked.install(64)
    net = Masked(Path('dlssnr.bin'))
    assert net.sha == SILVER
    directory = Path('lab/cache')
    directory.mkdir(exist_ok=True)
    vs = [Vulkan(n) for n in ('ortak','sade','bolgesel')]
    for k in KEYS[shard::2]:
        for mode in ('obj','empty','twin','ref','blank','ref_twin'):
            dest = directory/f'{mode}{k}.npz'
            if dest.exists(): continue
            c = scene(k,empty=mode in ('empty','blank'),twin='twin' in mode)
            start = time.monotonic()
            print(time.strftime('%T'),k,mode,'start',flush=True)
            if mode in ('obj','empty','twin'):
                z = record(net,vs,c)
            else:
                a,b = reference(net,c,1009)
                z = dict(p1=a.astype('f2'),r1=b.astype('f2'))
                if mode!='ref_twin':
                    _,b = reference(net,c,2027)
                    z['r2'] = b.astype('f2')
            save_private(dest,**z)
            print(time.strftime('%T'),k,mode,'ok',round(time.monotonic()-start,2),flush=True)
    for v in vs:v.close()
if __name__=='__main__':main(int(sys.argv[1]))
