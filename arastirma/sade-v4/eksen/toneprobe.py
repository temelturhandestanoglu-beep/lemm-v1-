"""Static CPU control for equal-luminance neighbourhood swaps. No temporal feedback."""
from pathlib import Path
import argparse, hashlib, importlib.util, json, os, sys
sys.dont_write_bytecode=True
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
import numpy as np

HERE=Path(__file__).resolve().parent
TONES=np.array([[0,0,0],[-8,3,2],[9,-4,-1],[3,2,-7]])
PAIRS=np.array([[[152,45,36],[39,69,131]],[[152,88,66],[87,105,89]],
                [[207,132,38],[46,163,205]],[[210,185,132],[162,192,204]]])
Y=np.arange(12,231)
DAY=Y[:,None,None]
TOL=1.e-10

def load(path,name):
    spec=importlib.util.spec_from_file_location(name,path)
    obj=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj

def tile(z,n):return np.repeat(np.repeat(z,n,axis=0),n,axis=1)

def panel():
    assert np.all(TONES@np.array([1,2,1])==0)
    assert np.all(np.diff(PAIRS@np.array([2126,7152,722]),axis=1)==0)
    centre=Y[:,None,None]+np.repeat(TONES,len(PAIRS),axis=0)[None]
    assert centre.min()>0 and centre.max()<255
    assert np.all(centre@np.array([1,2,1])==4*Y[:,None])
    return centre/255.

def measure(q,axis,op,labels):
    x=panel()
    # Two radius-one model applications see a completely uniform 5x5 tile at its centre.
    z=tile(x,5)
    one=q.model(z,op)
    two=q.model(one,op)
    a=tile(one[2::5,2::5]-x,3)
    b=tile(two[2::5,2::5]-one[2::5,2::5],3)
    blank=tile(x,3)
    valid=np.ones(blank.shape[:2])
    mv=np.zeros((*valid.shape,2))
    def evaluate(img):
        # A and B increments remain fixed even at the changed neighbouring pixels.
        p=img+a
        r=p+b
        assert 0<=p.min()<=p.max()<=1 and 0<=r.min()<=r.max()<=1
        np.testing.assert_array_equal(img[1::3,1::3],x)
        np.testing.assert_allclose(p-img,a,atol=2.e-16,rtol=0)
        args=(img,p,r,None,0,b,a,valid,1.-valid,mv)
        for v in args:
            if isinstance(v,np.ndarray):v.flags.writeable=False
        out=axis.batch(args)
        names=['V3',*out]
        if not labels:labels.extend(names)
        assert names==labels and len(set(names))==len(names)
        base=r+q.boost(img,p,r)
        result=np.stack([base[1::3,1::3],*[v[1::3,1::3] for v in out.values()]],axis=-2)
        assert np.isfinite(result).all() and result.min()>=0. and result.max()<=1.
        return result.reshape(len(Y),len(TONES),len(PAIRS),len(names),3)
    clean=evaluate(blank)
    out=[]
    for num in (1,2):
        variants=[]
        for j in range(2):
            img=blank.copy()
            patch=np.tile(PAIRS[:,j],(len(TONES),1))/255.
            img[1::3,2::3]=patch
            if num==2:img[2::3,1::3]=patch
            if j==0:light=img@q.L
            else:np.testing.assert_allclose(light,img@q.L,rtol=0,atol=3.e-16)
            variants.append(evaluate(img))
        # The opposite neighbour on each axis is unmodified. V3's luma ridge is zero.
        for v in variants:np.testing.assert_array_equal(v[...,0,:],clean[...,0,:])
        out.append(np.stack([clean,*variants]))
    return np.stack(out)

def summary(values):
    # Comparisons x models x levels x tones x pairs x methods x RGB.
    dif=values[...,[0,2]]-values[...,1:2]
    peak=np.max(abs(dif),axis=-1)
    raw=peak.reshape(-1,peak.shape[-1])
    assert raw[:,0].max()<=TOL
    return dict(n=len(raw),rms=np.sqrt(np.mean(dif**2,axis=tuple(range(dif.ndim-2))+(-1,))).tolist(),
                peak=raw.max(0).tolist(),changed=(raw>TOL).sum(0).tolist(),over1=(raw>1+TOL).sum(0).tolist())

def main():
    if not __debug__:raise RuntimeError('Assertions required')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=HERE.parent)
    p.add_argument('--candidate',type=Path)
    p.add_argument('--out',type=Path,default=Path('evidence/toneprobe.json'))
    a=p.parse_args()
    root=a.root.resolve()
    src=(a.candidate or root/'eksen/axis.py').resolve()
    files=dict(script=Path(__file__),quiet=root/'koruma/quiet/quiet.py',candidate=src,
               math=root/'omuz/candidates.py',fit=src.parent/'evidence/fit.json',joint=src.parent/'evidence/joint.json')
    q=load(files['quiet'],'probe_quiet')
    sys.path.insert(0,str(src.parent))
    axis=load(src,'probe_axis')
    names=[]
    data=np.stack([measure(q,axis,m,names) for m in q.MODELS],axis=2)
    print('names',names)
    groups={}
    for tag,raw in zip(('single','double'),data):
        bins={'dark':Y<=28,'transition':(Y>28)&(Y<64),'bright':Y>=64,'all':Y>=12}
        for code,mat in [('raw',raw*255.),('fp16_rgb8',np.rint(raw.astype(np.float16).astype(float)*255.))]:
            for name,diff in [('hue',mat[1:2]-mat[2:3]),('empty',mat[1:]-mat[:1])]:
                for band,idx in bins.items():
                    g=summary(diff[:,:,idx])
                    groups.setdefault(tag+'/'+band,{}).setdefault(code,{})[name]=g
                    if code=='fp16_rgb8' and name=='hue':
                        print(tag,band,g['n'],'changed',g['changed'],'over1',g['over1'],'peak',g['peak'])
                if name=='hue' and code=='raw' and 'equal' in names:
                    i=names.index('equal')
                    v=diff[0,...,i,:]
                    c=v[...,[0,2]]-v[...,1:2]
                    model,y,tone,j,ch=np.unravel_index(np.argmax(abs(c)),c.shape)
                    print('equal peak',tag,q.MODELS[model],Y[y],TONES[tone],j,'RG BG',c[model,y,tone,j])
    result=dict(names=names,groups=groups,models=q.MODELS,levels=[12,230],offsets=TONES.tolist(),
                colours=PAIRS.tolist(),hash={k:hashlib.sha256(v.read_bytes()).hexdigest() for k,v in files.items() if v.is_file()})
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(result,allow_nan=False,separators=(',',':'))+'\n')

if __name__=='__main__':main()
