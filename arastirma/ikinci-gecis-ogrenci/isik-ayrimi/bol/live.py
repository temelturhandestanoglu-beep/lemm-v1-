"""Real il.comp and il_pp.comp on SwiftShader, CPU Silver. No train/tuning."""
from collect import *
if os.getenv('CANONICAL')=='1':
    from bol.vk.driver import Vulkan
else:
    from bol.fastvk.slot.driver import Vulkan
from cpu import weight
def q(x):return x.astype('f2').astype('f')
def live(vs,f,ph,net,initial):
    count=[1,1]
    rows=[np.stack([v.reset(f.x[0],*initial) for v in vs])]
    ages=[np.full((256,256),12,'u1')]
    assert np.array_equal(rows[0][0],rows[0][1]) and np.array_equal(rows[0][2],rows[0][1])
    gchecks=[];offtotal=0;offdiff=0
    raw=[*initial]
    for t in range(1,len(f.x)):
        j=(t+ph)%2
        mv=backward(f,t)
        io=[v.pre(f.x[t],mv,j) for v in vs]
        g,h=io[0]
        for gi,hi in io[1:]:
            assert np.array_equal(g,gi) and np.array_equal(h,hi),('network input mismatch',ph,t,np.max(abs(g-gi)),np.max(abs(h-hi)))
        if not j:assert np.array_equal(g,q(f.x[t]))
        assert all(np.array_equal(v.trust(),vs[0].trust()) for v in vs[1:])
        assert all(np.array_equal(v.other(),vs[0].other()) for v in vs[1:])
        gchecks.append(hashlib.sha256(g.tobytes()+h.tobytes()).hexdigest())
        y=net(g,warp(h,f.local,t,t-1),count[j]);count[j]+=1
        raw.append(y)
        out=np.stack([v.post(y) for v in vs])
        ages.append(vs[2].age().astype('u1'))
        off=weight(ages[-1],j)==0
        offtotal+=int(off.sum())
        offdiff+=int(np.any(out[2]!=out[1],-1)[off].sum())
        assert np.isfinite(out).all() and np.min(out)>=0 and np.max(out)<=1
        rows.append(out)
    assert count==[7,7]
    return np.stack(rows,axis=1).astype('f2'),np.stack(ages),gchecks,offtotal,offdiff,np.stack(raw).astype('f2')
def main():
    torch.set_num_threads(4);torch.set_num_interop_threads(1);blocked.install(64)
    net=Masked(root/'dlssnr.bin')
    assert net.sha==SILVER
    directory=root/'bol'/'live';directory.mkdir(exist_ok=True)
    vs=[Vulkan(n) for n in ('ortak','sade','bolgesel')]
    ids=list(range(20,30))[int(sys.argv[1])::2]
    for kinds in [('obj','empty'),('twin',)]:
        for k in ids:
            for kind in kinds:
                dest=directory/f'{kind}{k}.npz'
                if dest.exists():continue
                start=time.time()
                print(time.strftime('%T'),k,kind,'start',flush=True)
                f=inputs(k,kind)
                a=net(q(f.x[0]),None,0)
                b=net(a,None,0)
                m=[live(vs,f,ph,net,(a,b)) for ph in (0,1)]
                z=dict(zip(['frames','ages','hashes','off','offdiff','answers'],[np.stack(t) for t in zip(*m)]))
                assert np.array_equal(z['ages'][0],z['ages'][1])
                z['ages']=z['ages'][0]
                z['compiler_mode']=('kStep' if os.getenv('CANONICAL')=='1' else 'slot')
                save_private(dest,**z)
                print(time.strftime('%T'),k,kind,'done',round(time.time()-start,2),z['off'],z['offdiff'],flush=True)
    for v in vs:v.close()
if __name__=='__main__':main()
