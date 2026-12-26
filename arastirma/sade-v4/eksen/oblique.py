"""CPU-only diagonal contact test. A moving stroke touches two neighbours at once."""
import argparse, hashlib, importlib.util, json, os, sys
from pathlib import Path
sys.dont_write_bytecode=True
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[key]='1'
import numpy as np

HERE=Path(__file__).resolve().parent
# Each trajectory is confined to a 23x22 tile. No tile boundary enters the probe support.
Y=np.repeat([11,34],4)
X=np.tile([11,33,55,77],2)
RGB=np.array([[132,13,17],[19,37,112]])
OFFSET=np.arange(-3,3)
T=22

def layout(q,f):
    tile=(q.R//23)*4+q.C//22
    y=q.R-Y[tile]
    x=(q.C-X[tile])*f.SIDE[tile]
    lane=(x==y)&(abs(y)<=7)
    v=19+2.2*np.cos(.71*y+.47*x)+1.5*np.sin(1.09*x-.86*y)
    dark=np.stack([v+4+2*np.sin(.53*y),v-3,v+1],axis=-1)
    bright=np.stack([v+19,v+38,v+27],axis=-1)
    wall=np.rint(np.where((f.EDGE[tile]&(x<=y))[...,None],bright,dark))/255.
    assert 0.<wall.min()<wall.max()<1.
    row=Y[:,None]+OFFSET
    col=X[:,None]+f.SIDE[:,None]*(OFFSET+1)
    assert not lane[row,col].any()
    assert lane[row,col-f.SIDE[:,None]].all() and lane[row+1,col].all()
    np.testing.assert_array_equal(wall[row,col],np.broadcast_to(wall[row[0],col[0]],(8,len(OFFSET),3)))
    # Middle contact is the unique frame in which BOTH orthogonal neighbours are painted.
    at=10+f.DY[:,None]*(OFFSET+(f.DY[:,None]<0))
    windows=at[None]+f.AGES[:,None,None]
    assert windows.min()>=0 and windows.max()<T
    return wall,lane,row,col,at,windows

def run(d,f,op,phase):
    wall,lane,row,col,at,windows=layout(d.q,f)
    states=[None]*3
    prior=[None]*3
    traces=[[] for _ in range(5)]
    for t in range(T):
        mark=np.zeros_like(lane)
        if 4<=t<=16:
            u=f.DY[:,None]*(t-10+np.arange(2))
            mark[Y[:,None]+u,X[:,None]+f.SIDE[:,None]*u]=True
        assert mark.sum()==(16 if 4<=t<=16 else 0)
        assert not np.any(mark&~lane) and not mark[row,col].any()
        hits=mark[row,col-f.SIDE[:,None]].astype(int)+mark[row+1,col]
        np.testing.assert_array_equal(hits,np.maximum(0,2-abs(t-at)))
        frames=[wall,*[np.where(mark[...,None],c/255.,wall) for c in RGB]]
        np.testing.assert_allclose(frames[1]@d.q.L,frames[2]@d.q.L,rtol=0,atol=4.e-16)
        args=[]
        for j,img in enumerate(frames):
            np.testing.assert_array_equal(img[row,col],wall[row,col])
            a,states[j]=d.step(img,op,(t+phase)%2,0.,states[j])
            prior[j]=d.verify_state(a,op,t,phase,prior[j],states[j])
            args.append(a)
        args.extend([f.hold(a,args[0],lane) for a in args[1:]])
        for j,a in enumerate(args):
            if j>=3:
                for k in (0,1,2,5,6):
                    np.testing.assert_array_equal(a[k][~lane],args[0][k][~lane])
            z=d.evaluate(a)
            if not j:far=z[0,[0,-1]]
            np.testing.assert_array_equal(far,z[0,[0,-1]])
            traces[j].append(z[:,row,col])
    data=[np.take_along_axis(np.stack(s),windows[:,None,:,:,None],axis=0) for s in traces]
    for z in data[1:]:
        np.testing.assert_array_equal(z[[0,-1],0],data[0][[0,-1],0])
    np.testing.assert_allclose(data[3][:,0],data[4][:,0],atol=1.e-10,rtol=0.)
    np.testing.assert_array_equal(f.rounded(data[3][:,0]),f.rounded(data[4][:,0]))
    assert np.max(abs(data[1][:,0]-data[2][:,0]))>1.e-6
    return f.cases(data,op,phase)

def main():
    if not __debug__:raise RuntimeError('Assertions required')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=HERE.parent)
    p.add_argument('--candidate',type=Path)
    p.add_argument('--out',type=Path,default=Path('evidence/oblique.json'))
    p.add_argument('--smoke',action='store_true')
    a=p.parse_args()
    root=a.root.resolve()
    files=dict(script=Path(__file__),filament=root/'omuz/filament.py',
               quiet=root/'koruma/quiet/quiet.py',directional=root/'bagimsiz/directional.py')
    spec=importlib.util.spec_from_file_location('oblique_filament',files['filament'])
    f=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(f)
    f.check()
    luma=RGB@np.array([2126,7152,722])
    assert luma[0]==luma[1]
    d=f.load(files['directional'])
    d.q=d.load(files['quiet'],'oblique_quiet')
    d.batch=lambda t:{}
    if a.candidate:
        files['candidate']=a.candidate.resolve()
        d.batch=d.load(files['candidate'],'oblique_app').batch
    table={}
    for op in d.q.MODELS[:1] if a.smoke else d.q.MODELS:
        for phase in ((0,) if a.smoke else (0,1)):
            table.update(run(d,f,op,phase))
    assert len(table)==(16 if a.smoke else 64)
    print(d.NAMES,len(table),'cases')
    groups={}
    for tag in ('normal/inside','normal/edge','isolated/inside','isolated/edge'):
        g=groups[tag]=f.summary([v for k,v in table.items() if k.startswith(tag+'/')])
        assert g['n']==len(table)//4
        m=g['fp16_rgb8']['hue']
        if tag.startswith('isolated/'):assert m['step'][0]==0.
        assert m['new_over1'][0]==0
        print(tag,'hue_step',np.round(m['step'],5).tolist(),'new_over1',m['new_over1'])
    result=dict(names=d.NAMES,smoke=a.smoke,frames=T,ages=f.AGES.tolist(),points_per_case=len(OFFSET),
                colours=RGB.tolist(),luma=float(luma[0]/10000),cases=table,groups=groups,
                hash={k:hashlib.sha256(v.read_bytes()).hexdigest() for k,v in files.items()})
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(result,allow_nan=False,separators=(',',':'))+'\n')

if __name__=='__main__':main()
