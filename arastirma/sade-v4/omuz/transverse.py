"""Four equal-luma colour pairs in parallel, horizontal travel at two pixels per frame."""
import argparse,hashlib,json,sys
from pathlib import Path
sys.dont_write_bytecode=True
import filament as f
import numpy as np
HERE=Path(__file__).resolve().parent
PAIRS={'near17':[[27,10,59],[10,20,10]],'near20':[[58,10,10],[10,17,82]],
       'bright86':[[177,65,33],[30,109,30]],'bright146':[[226,119,178],[28,193,28]]}
RGB=np.array(list(PAIRS.values()))
LUMA=RGB@np.array([2126,7152,722])
ROW=np.array([4,9,14,19,26,31,36,41])
TRACK=ROW+f.SIDE
MID=11+np.arange(4)*21
OFF=np.arange(-4,5,2)
COL=MID[:,None]+OFF
AT=8+f.DY[:,None]*(OFF//2)
WHEN=AT[None]+f.AGES[:,None,None]
T=19

def panel(q):
    j=np.argmin(abs(q.R[...,None]-ROW),axis=-1)
    y=(q.R-ROW[j])*f.SIDE[j];x=(q.C-1)%21-10
    v=17+2.6*np.cos(1.35*x-.5*y)+1.2*np.sin(.85*x+.9*y)
    dark=np.stack((v+5,v-1,v+2*np.sin(x)-4),axis=-1)
    light=np.stack((v+39,v+33,v+11),axis=-1)
    z=np.rint(np.where((f.EDGE[j]&(y>0))[...,None],light,dark))/255.
    assert 0<z.min()<z.max()<1
    probes=z[ROW[:,None,None],COL]
    np.testing.assert_array_equal(probes,np.broadcast_to(probes[0,0],probes.shape))
    return z

def paint(wall,t,c):
    scene=wall.copy()
    if 4<=t<=12:
        pos=MID[None,:]+2*(t-8)*f.DY[:,None]
        scene[TRACK[:,None,None],pos[...,None]+np.arange(-1,2)]=c[:,None,:]/255.
    delta=np.any(scene!=wall,axis=-1)
    assert delta.sum()==(96 if 4<=t<=12 else 0)
    assert not delta[ROW].any()
    assert np.array_equal(delta[TRACK[:,None,None],COL],np.broadcast_to((AT==t)[:,None],(8,4,5)))
    return scene

def run(d,op,phase):
    q=d.q; wall=panel(q); lane=np.isin(q.R,TRACK)
    states=[None]*3; prior=[None]*3; traces=[[] for _ in range(5)]
    for t in range(T):
        frames=[wall,paint(wall,t,RGB[:,0]),paint(wall,t,RGB[:,1])]
        np.testing.assert_allclose(frames[1]@q.L,frames[2]@q.L,atol=4e-16,rtol=0.)
        args=[]
        for j,img in enumerate(frames):
            a,states[j]=d.step(img,op,(t+phase)%2,0.,states[j])
            prior[j]=d.verify_state(a,op,t,phase,prior[j],states[j])
            args.append(a)
        args.extend([f.hold(a,args[0],lane)for a in args[1:]])
        for i,a in enumerate(args):
            if i>=3:
                for k in (0,1,2,5,6):assert np.array_equal(a[k][~lane],args[0][k][~lane])
            z=d.evaluate(a)
            if i==0:far=z[0,[0,-1]]
            np.testing.assert_array_equal(far,z[0,[0,-1]])
            traces[i].append(z[:,ROW[:,None,None],COL])
    out={}
    for j,key in enumerate(PAIRS):
        data=[np.take_along_axis(np.stack(s)[:,:,:,j],WHEN[:,None,:,:,None],axis=0) for s in traces]
        for z in data[1:]:np.testing.assert_array_equal(z[[0,-1],0],data[0][[0,-1],0])
        np.testing.assert_allclose(data[3][:,0],data[4][:,0],atol=1.e-10,rtol=0.)
        np.testing.assert_array_equal(f.rounded(data[3][:,0]),f.rounded(data[4][:,0]))
        out.update({k+'/'+key:v for k,v in f.cases(data,op,phase).items()})
    return out

def main():
    if not __debug__:raise RuntimeError('Assertions required')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=HERE.parent)
    p.add_argument('--candidate',type=Path)
    p.add_argument('--out',type=Path,default=Path('evidence/transverse.json'))
    p.add_argument('--smoke',action='store_true')
    a=p.parse_args()
    f.check()
    assert all(LUMA[:,0]==LUMA[:,1]) and WHEN.min()>=0 and WHEN.max()<T
    root=a.root.resolve()
    files=dict(script=Path(__file__),filament=Path(f.__file__),quiet=root/'koruma/quiet/quiet.py',
               directional=root/'bagimsiz/directional.py')
    d=f.load(files['directional']); d.q=d.load(files['quiet'],'transverse_quiet')
    d.batch=lambda t:{}
    if a.candidate:
        files['candidate']=a.candidate.resolve()
        d.batch=d.load(files['candidate'],'transverse_app').batch
    table={}
    for op in d.q.MODELS[:1] if a.smoke else d.q.MODELS:
        for phase in ((0,) if a.smoke else (0,1)):table.update(run(d,op,phase))
    assert len(table)==(64 if a.smoke else 256)
    def group(table):
        return {tag:f.summary([v for k,v in table.items() if k.startswith(tag+'/')])
                for tag in ('normal/inside','normal/edge','isolated/inside','isolated/edge')}
    by_pair={k:group({tag:v for tag,v in table.items() if tag.endswith('/'+k)}) for k in PAIRS}
    result=dict(names=d.NAMES,smoke=a.smoke,frames=T,ages=f.AGES.tolist(),points_per_case=len(OFF),
                colours=PAIRS,luma=dict(zip(PAIRS,(LUMA[:,0]/1.e4).tolist())),cases=table,
                groups=group(table),by_pair=by_pair,
                hash={k:hashlib.sha256(v.read_bytes()).hexdigest()for k,v in files.items()})
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(result,allow_nan=False,separators=(',',':'))+'\n')
    print(d.NAMES,len(table),'cases')
    for k,data in by_pair.items():
        print(k,result['luma'][k],{t:np.round(v['fp16_rgb8']['hue']['step'],5).tolist() for t,v in data.items()})
if __name__=='__main__':main()
