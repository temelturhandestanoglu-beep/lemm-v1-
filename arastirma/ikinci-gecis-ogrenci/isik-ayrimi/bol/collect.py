"""One network recording for all screen methods, both starting phases and a freeze tail."""
from experiment import *
from alternating.scenes import shift
from pathlib import Path
def inputs(k,kind,n=13):
    _,f=local(k,kind=='empty')
    c={a:y.copy() for a,y in f.local.items()}
    if kind=='twin':
        _,nothing=local(k,True)
        for t in range(3):
            v=c['path'][t,0]-c['path'][3,0]
            c['path'][t,1]=c['path'][3,1]+v
            c['fg'][t]=shift(c['fg'][3],*v)
            c['x'][t]=np.where(c['fg'][t,...,None],shift(c['x'][3],*v),nothing.x[t])
            assert np.array_equal(c['x'][t],shift(c['x'][3],*v))
            assert not np.any(c['fg'][t]&shift(c['exposed'][3],*v))
    if n>10:
        c={a:np.concatenate([y,np.repeat(y[-1:],n-10,axis=0)]) for a,y in c.items()}
    return Motion(c['x'],local=c)
def recording(net,k,kind,phase,prev=None):
    f=inputs(k,kind)
    obj=sade.Sade()
    count=[0,0];raw=[];frames=[]; past=[]
    for t,x in enumerate(f.x):
        if phase and t==1:obj.t+=1
        def call(g,p):
            y=prior(obj,p)
            h=warp(y/255,f.local,t,t-1) if t else None
            if t==0 and prev is not None:o=prev[p-1].astype('f')
            else:o=net(g/255,h,count[p-1])
            count[p-1]+=1;raw.append(o.astype('f2'))
            return o*255
        o=obj.kare(x*255,backward(f,t),call)
        frames.append(o/255)
    assert count==[7,7]
    if phase==0 and kind!='twin':
        with np.load(cache/((('test_' if kind=='obj' else 'paired_')+str(k))+'.npz')) as z:
            assert np.array_equal(np.stack(frames[:10]),z['Sade'])
    if kind=='twin' and phase==0:
        with np.load('twin/'+str(k)+'.npz') as z:assert np.array_equal(np.stack(frames[:10]),z['old'][1])
    return np.stack(raw)
def main():
    torch.set_num_threads(4);torch.set_num_interop_threads(1);blocked.install(64)
    net=Masked(root/'dlssnr.bin')
    assert net.sha==SILVER
    ids=list(range(20,30))[int(sys.argv[1])::2]
    for kindgroup in [('obj','empty'),('twin',)]:
        for k in ids:
            for kind in kindgroup:
                p=Path('bol/cache')/f'{kind}{k}.npz'
                if p.exists():continue
                print(time.strftime('%T'),k,kind,flush=True)
                a=recording(net,k,kind,0)
                b=recording(net,k,kind,1,a)
                save_private(p,answers=np.stack([a,b]))
if __name__=='__main__':main()
