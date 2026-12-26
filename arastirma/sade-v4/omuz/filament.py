"""Blind CPU control. A one-column coloured stroke passes beside untouched dark texels."""
from pathlib import Path
import argparse,hashlib,importlib.util,json,os,sys
sys.dont_write_bytecode=True
for k in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'):os.environ[k]='1'
import numpy as np
HERE=Path(__file__).resolve().parent
# Every combination of interior/edge, left/right, up/down has its own lane.
X=9+10*np.arange(8)
EDGE=np.tile([0,1],4).astype(bool)
SIDE=np.tile([-1,-1,1,1],2)
DY=np.repeat([1,-1],4)
Y=np.arange(12,34)
AT=np.where(DY[:,None]==1,Y-3,42-Y)
AGES=np.arange(-4,9)
TIMES=AT[None]+AGES[:,None,None]
T=39
RGB=np.array([[176,32,12],[15,63,179]])
MODE=('normal','isolated')

def load(path):
    spec=importlib.util.spec_from_file_location('filament_directional',path)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    return mod

def panel(q):
    # Identical local textures across lanes. The bright side exists only at the rim.
    lane=np.clip((q.C-4)//10,0,7)
    dx=(q.C-X[lane])*SIDE[lane]
    y=q.R
    grain=2*np.sin(.76*y+.81*dx)+2.5*np.cos(.21*y-.94*dx)
    a=16+grain+4*((2*dx+y)%7==0)
    dark=np.stack((a+7,a,a-3+2*np.sin(y*.35)),axis=-1)
    bright=np.stack((a+23,a+36,a+42),axis=-1)
    wall=np.rint(np.where((EDGE[lane]&(dx>0))[...,None],bright,dark))/255.
    assert 0<wall.min()<wall.max()<1
    np.testing.assert_array_equal(wall[Y[:,None],X],np.broadcast_to(wall[Y,9][:,None],(len(Y),len(X),3)))
    return wall

def paint(wall,t,rgb):
    scene=wall.copy()
    center=np.where(DY==1,3+t,42-t)
    y=center[:,None]+np.arange(-1,2)
    scene[y,(X+SIDE)[:,None]]=rgb/255.
    return scene

def hold(args,clean,lane):
    # A controlled intervention, not an estimate of the runtime's true history.
    # Only the one-column tracks, including their histories, can differ from empty.
    def keep(x,v):
        if not isinstance(x,np.ndarray):return x
        z=np.where(lane[...,None] if x.ndim==3 else lane,x,v)
        z.flags.writeable=False
        return z
    return tuple(map(keep,args,clean))

def sample(img,cols):
    return img[:,Y[None],cols[:,None],:]

def window(frames):
    z=np.stack(frames)
    return np.take_along_axis(z,TIMES[:,None,:,:,None],axis=0)

def run(d,op,phase):
    q=d.q; wall=panel(q); lane=np.isin(q.C,X+SIDE)
    assert np.all(~lane[Y[:,None],X]) and np.all(lane[Y[:,None],X+SIDE])
    states=[None]*3;prior=[None]*3
    traces=[[] for _ in range(5)]
    for t in range(T):
        frames=[wall,*[paint(wall,t,c) for c in RGB]]
        np.testing.assert_allclose(frames[1]@q.L,frames[2]@q.L,rtol=0,atol=2e-16)
        for img in frames[1:]:
            delta=np.any(img!=wall,axis=-1)
            assert delta.sum()==24 and not np.any(delta&~lane)
            assert np.array_equal(delta[Y,X[:,None]+SIDE[:,None]],abs(AT-t)<=1)
        datasets=[]
        for j,img in enumerate(frames):
            a,states[j]=d.step(img,op,(t+phase)%2,0.,states[j])
            prior[j]=d.verify_state(a,op,t,phase,prior[j],states[j])
            datasets.append(a)
        datasets.extend([hold(a,datasets[0],lane) for a in datasets[1:]])
        for i,a in enumerate(datasets):
            if i>=3:
                for k in (0,1,2,5,6):
                    assert np.array_equal(a[k][~lane],datasets[0][k][~lane])
            z=d.evaluate(a)
            far=sample(z,X-3*SIDE)
            if not i:baseline=far
            # Negative control at four columns from the wire for the reference.
            np.testing.assert_array_equal(far[0],baseline[0])
            traces[i].append(sample(z,X))
    data=[window(t) for t in traces]
    for z in data[1:]:
        np.testing.assert_array_equal(z[[0,-1],0],data[0][[0,-1],0])
    # At equal luminance, V3 must ignore the hue of the neighbour in isolation.
    np.testing.assert_allclose(data[3][:,0],data[4][:,0],rtol=0,atol=1.e-10)
    return data

def rounded(z):
    return np.rint((z/255.).astype(np.float16).astype(np.float64)*255.)

def measures(z):
    # Time, method, point, RGB. Opponent channels reject equal changes to all 3.
    c=z[...,[0,2]]-z[...,1:2]
    s=np.diff(c,axis=0)
    rms=lambda a:np.sqrt(np.mean(a*a,axis=(0,2,3))).tolist()
    peak=lambda a:np.max(abs(a),axis=(0,2,3)).tolist()
    large=np.max(abs(s),axis=-1)>1.+1e-10
    quiet=np.max(abs(s[:,0:1]),axis=-1)<1e-10
    return dict(rgb=rms(z),colour=rms(c),step=rms(s),peak_step=peak(s),
                tail=rms(c[(AGES>=3)&(AGES<=6)]),last=peak(c[-1:]),
                over1=large.sum(axis=(0,2)).tolist(),
                new_over1=(large&quiet).sum(axis=(0,2)).tolist())

def cases(data,op,phase):
    out={}
    for mode,j in zip(MODE,(1,3)):
        for edge in (False,True):
            for side in (-1,1):
                for dy in (-1,1):
                    i,=np.flatnonzero((EDGE==edge)&(SIDE==side)&(DY==dy))
                    region='edge' if edge else 'inside'
                    key=f'{mode}/{region}/{side}/{dy}/{op}/{phase}'
                    entry=out[key]={}
                    for code,fn in [('raw',lambda x:x),('fp16_rgb8',rounded)]:
                        clean,hot,cold=[fn(data[k][:,:,i]) for k in (0,j,j+1)]
                        # "hue" is the full equal-luminance difference, not a single-wire amplitude.
                        entry[code]=dict(hue=measures(hot-cold),
                               empty=measures(np.concatenate((hot-clean,cold-clean),axis=2)))
    return out

def summary(rows):
    out={'n':len(rows)}
    for code in ('raw','fp16_rgb8'):
        out[code]={}
        for ref in ('hue','empty'):
            entry=out[code][ref]={}
            for k in rows[0][code][ref]:
                vals=np.array([r[code][ref][k]for r in rows])
                op=np.sum if k in ('over1','new_over1') else np.max if k in ('peak_step','last') else np.mean
                entry[k]=op(vals,axis=0).tolist()
                entry[k+'_worse']=(vals>vals[:,:1]+1.e-10).sum(axis=0).tolist()
    return out

def check():
    assert TIMES.min()>=0 and TIMES.max()<T
    assert np.ptp(RGB@np.array([2126,7152,722]))==0
    z=np.zeros((len(AGES),2,1,3));z[4,0]=2;z[4,1,0,0]=2
    m=measures(z)
    assert m['new_over1']==[0,2] and m['peak_step']==[0.,2.]
    np.testing.assert_allclose(m['step'],[0.,np.sqrt(8/24)])
    assert np.array_equal(rounded(np.array([0.,254.49,255.])),[0.,255.,255.])

def main():
    if not __debug__:raise RuntimeError('Assertions required')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=HERE.parent)
    p.add_argument('--candidate',type=Path)
    p.add_argument('--out',type=Path,default=Path('evidence/filament.json'))
    p.add_argument('--smoke',action='store_true')
    a=p.parse_args()
    check()
    root=a.root.resolve()
    files=dict(script=Path(__file__),quiet=root/'koruma/quiet/quiet.py',directional=root/'bagimsiz/directional.py')
    d=load(files['directional']); d.q=d.load(files['quiet'],'filament_quiet')
    d.batch=lambda t:{}
    if a.candidate:
        files['candidate']=a.candidate.resolve()
        d.batch=d.load(files['candidate'],'filament_app').batch
    table={}
    for op in d.q.MODELS[:1] if a.smoke else d.q.MODELS:
        for phase in ((0,) if a.smoke else (0,1)):
            table.update(cases(run(d,op,phase),op,phase))
    assert len(table)==(16 if a.smoke else 64)
    groups={}
    for mode in MODE:
        for region in ('inside','edge'):
            tag=f'{mode}/{region}'
            groups[tag]=summary([v for k,v in table.items() if k.startswith(tag+'/')])
            print(tag,'hue_step',np.round(groups[tag]['fp16_rgb8']['hue']['step'],5))
    result=dict(names=d.NAMES,smoke=a.smoke,frames=T,ages=AGES.tolist(),points_per_case=len(Y),
            colours=RGB.tolist(),cases=table,groups=groups,
            hash={k:hashlib.sha256(v.read_bytes()).hexdigest() for k,v in files.items()})
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(result,allow_nan=False,separators=(',',':'))+'\n')
    print(d.NAMES,len(table),'cases')

if __name__=='__main__':main()
