"""Fixed 4-arm comparison against paired independent real-two-pass targets. No training."""
import sys,os,json,time,hashlib
from pathlib import Path
import numpy as np,torch,cv2
from alternating.scenes import scene,warp
from alternating.shared_inputs import history,clips
from alternating.input_gate import Motion
from alternating.sade_run import backward
from alternating.capture import Masked,reference
from alternating.gate_run import save_private,SILVER
from alternating import blocked
root=Path(os.getenv("TEST_ROOT",".")).resolve()
cla=root/"claude"
cache=root/"cache"
source=Path(__file__).resolve().parent
names=['witcher3','satranc','kar','alien']
ids=[27,20,21,24,22,23,25,26,28,29]
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert digest(cla/'model/sade.py')=='d5349fb9cb04eaf189ef7c2030c512fb49e3abd5606df97fba7b5313e0a37e0d'
assert digest(cla/'model/yeni_yuzey.py')=='d59c429fe37f9a60417476f3720e10725fc0ddb88cd485129136386d34bb6e71'
assert digest(source/'large/gain.json')=='9f4c00664a5484a7859b62d619ed5f6346269a953e356f865b14d4ebed8e4d5b'
sys.path.insert(0,str(cla/'model'))
import sade, yeni_yuzey as yy
cv2.setNumThreads(1)
gain=yy.kazanc57(json.loads((source/'large/gain.json').read_text()))
def prior(s,gecis):
    if s.t==0: return None
    v=s.x+s.y[0]
    if gecis==2: v=v+s.y[1]
    return np.clip(v,0,255)
def stream(net,f,tag,shared):
    obj=sade.Sade() if tag=='Sade' else yy.YeniYuzey(tahmin=tag,kazanc=gain)
    count=[0,0]
    for t,x in enumerate(f.x):
        mv=backward(f,t)
        calls=[]
        def ag(girdi,gecis,gecmis):
            j=gecis-1
            assert (gecmis is None)==(t==0)
            calls.append((gecis,count[j]))
            assert girdi.dtype==np.float32 and girdi.shape==x.shape
            if gecmis is None: h=None
            else:
                assert gecmis.dtype==np.float32 and gecmis.shape==x.shape
                assert np.all((gecmis>=0)&(gecmis<=255))
                h=warp(gecmis/255,f.local,t,t-1) if f.local is not None else history(gecmis/255,mv)
            key=(t,gecis)
            if t==0 and key in shared:
                assert np.array_equal(shared[key][0],girdi)
                result=shared[key][1]
            else:
                result=net(girdi/255,h,count[j])*255
                if t==0: shared[key]=(girdi.copy(),result)
            count[j]+=1
            return result
        if tag=='Sade':
            out=obj.kare(x*255,mv,lambda g,p:ag(g,p,prior(obj,p)))
        else:
            out=obj.kare(x*255,mv,ag)
        assert calls==([(1,0),(2,0)] if not t else [(1+t%2,(t+1)//2)])
        assert out.dtype==np.float32 and np.isfinite(out).all() and 0<=out.min()<=out.max()<=255
        yield out/255
    assert count==[5,6]
def eval_case(name,flow,net):
    st=time.monotonic()
    dest=cache/(name+'.npz')
    if dest.is_file():return
    shared={};data={}
    for tag in ['Sade','F','G','H']:
        data[tag]=np.stack(list(stream(net,flow,tag,shared)))
        assert np.array_equal(data[tag][0],data['Sade'][0])
        print(time.strftime('%T'),name,tag,round(time.monotonic()-st,1),flush=True)
    data.update(xhash=hashlib.sha256(flow.x.tobytes()).hexdigest(),mvhash=hashlib.sha256(np.stack([backward(flow,i) for i in range(10)]).tobytes()).hexdigest())
    save_private(dest,**data)
def local(k,empty):
    c=scene(k,repo=root,empty=empty)
    name=('paired_' if empty else 'test_')+str(k)
    old=root/'local'/('paired' if empty else 'test')/f'{k}.npz'
    if old.exists():
        with np.load(old,allow_pickle=False) as z:
            assert all(np.array_equal(c[a],z[a]) for a in c)
            assert str(z['teacher'])==SILVER and z['mask_on'] and list(z['seeds'])==[0,1009,2027]
    return name,Motion(c['x'],local=c)
def main():
    torch.set_num_threads(4)
    torch.set_num_interop_threads(1)
    blocked.install(64)
    net=Masked(root/'dlssnr.bin')
    assert net.sha==SILVER
    shard=int(sys.argv[1])
    for i,k in enumerate(ids):
        if i%2!=shard:continue
        for empty in [False,True]:
            name,flow=local(k,empty)
            eval_case(name,flow,net)
    for i,(name,x,m,h) in enumerate(clips(cla,root/'clips',names)):
        if i%2==shard:eval_case(name,Motion(x,m),net)
    for i,k in enumerate([27,22,23,25,26,28,29]):
        if i%2!=shard:continue
        name,flow=local(k,True)
        path=cache/('ref_'+name+'.npz')
        if path.is_file():continue
        r={}
        for off in [1009,2027]:
            a,b=reference(net,flow.local,off)
            r[str(off)]=b
            print(time.strftime('%T'),name,off,flush=True)
        save_private(path,**r)
    print('done',shard,flush=True)
if __name__=="__main__":main()
