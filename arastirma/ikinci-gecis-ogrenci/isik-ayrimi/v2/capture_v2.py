"""Sade only on the existing software Vulkan harness. Independent full A and two target seeds."""
import time,sys,hashlib
from pathlib import Path
import numpy as np,cv2,torch
from alternating.capture import Masked,reference
from alternating.gate_run import save_private,SILVER
from alternating.scenes import warp
from alternating.shared_inputs import history
from alternating import blocked
from bol.fastvk.slot.driver import Vulkan
from inputs import vector

def record(v,net,c,k,case):
    x=c['x'];mv=vector(c,k,case)
    a=net(x[0].astype('f2').astype('f'),None,0)
    b=net(a,None,0)
    baseline=np.empty((2,*x.shape),'f2')
    def align(f,t):
        if case=='exact':return warp(f,c,t,t-1)
        return history(f,mv[t])
    hashes=[]
    for ph in [0,1]:
        baseline[ph,0]=v.reset(x[0],a,b)
        count=[1,1]
        for t in range(1,len(x)):
            j=(ph+t)%2
            g,h=v.pre(x[t],mv[t],j)
            hashes.append(hashlib.sha256(g.tobytes()+h.tobytes()).hexdigest())
            y=net(g,align(h,t),count[j]);count[j]+=1
            baseline[ph,t]=v.post(y)
        assert sorted(count)==[5,6]
    assert np.isfinite(baseline).all() and 0<=baseline.min()<=baseline.max()<=1
    first=[]
    for t,frame in enumerate(x):
        first.append(net(frame,align(first[-1],t) if t else None,t))
    return {'sade':baseline,'p1':np.stack(first).astype('f2'),'hashes':hashes}
def main(shard):
    from unseen import KEYS,scene
    torch.set_num_threads(4);torch.set_num_interop_threads(1);blocked.install(64)
    cv2.setNumThreads(1)
    net=Masked(Path('dlssnr.bin'));assert net.sha==SILVER
    v=Vulkan('sade')
    folder=Path('v2/cache');folder.mkdir(exist_ok=True)
    if shard==0:
        from holdout import scene as previous
        c=previous(40)
        print(time.strftime('%T'),'control 40',flush=True)
        z=record(v,net,c,40,'exact')
        with np.load('lab/cache/obj40.npz') as old:
            assert np.array_equal(old['frames'][:,1],z['sade'])
            assert np.array_equal(old['hashes'],z['hashes'])
        with np.load('lab/cache/zero_obj40.npz') as old:
            assert np.array_equal(old['p1'],z['p1'])
        print(time.strftime('%T'),'control passed',flush=True)
    for case,subset in [('exact',KEYS),('noise',(60,61)),('half',(64,65))]:
        for k in subset[shard::2]:
            for mode in ('obj','twin','empty'):
                dest=folder/f'{case}_{mode}{k}.npz'
                if dest.exists():continue
                print(time.strftime('%T'),case,k,mode,flush=True)
                c=scene(k,empty=mode=='empty',twin=mode=='twin')
                z=record(v,net,c,k,case)
                if case=='exact' and mode=='obj':
                    for i in (1009,2027):z[f'r{i}']=reference(net,c,i)[1].astype('f2')
                save_private(dest,**z)
    v.close()
    print(time.strftime('%T'),'done',flush=True)
if __name__=='__main__':main(int(sys.argv[1]))
