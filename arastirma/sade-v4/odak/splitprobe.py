"""Separate phase sensitivity from subcode perturbations on unseen RGB pairs."""
import json,os,subprocess,sys,re,tempfile
from pathlib import Path
import numpy as np
import parity
from summary import D,ROOT,read,sha
from series import groups
SEED=950313
N=65536

def rgb(v):return np.rint(np.clip(v,0.,1.).astype(np.float16).astype(np.float64)*255.).astype(np.int16)
def chroma(v):return v[...,[0,2]]-v[...,1:2]
def sample():
    rng=np.random.default_rng(SEED)
    x=rng.integers(0,256,(N,3))
    x[:N//2]%=49
    q=np.clip(x+rng.integers(-18,19,x.shape),1,254)
    # Independent offsets fit the same RGB8 cell even after rounding to half.
    noise=rng.uniform(-.425,.425,(2,N,3))
    obs=[(q+v)/255. for v in noise]
    rows=np.full((5,N,4,4),np.nan,np.float32)
    rows[:,:,0,:3]=x/255.
    rows[:,:,0,3]=0.
    rows[:,:,1,:3]=(x+q)/510.
    rows[:,:,1,3]=0.
    rows[:,:,2,:3]=obs[0]
    rows[:,:,2,3]=0.
    rows[1:3,:,1,:3]=np.clip(rows[1:3,:,1,:3]+rng.uniform(-.1,.1,(2,N,3)),0.,1.)
    rows[2,:,0,3]=1.
    rows[2,:,1,3]=rng.random(N)
    rows[3,:,2,:3]=obs[1]
    rows[4,:,2,:3]=np.clip(rows[0,:,2,:3]+rng.uniform(-1.3,1.3,(N,1))/255.,0.,1.)
    for i in range(4):np.testing.assert_array_equal(rgb(rows[i,:,2,:3]),q)
    return rows

def stat(data,inp,i):
    original=inp[0,:,2,:3]
    eligible=np.all(chroma(rgb(original))==chroma(rgb(inp[i,:,2,:3])),axis=1)
    out=rgb(data)
    step=np.max(abs(chroma(out[i])-chroma(out[0])),axis=-1)
    jump=(step>1)&eligible
    idx=int(np.argmax(np.where(eligible,step,-1)))
    raw=np.max(abs(data[i]-data[0]),axis=1)
    return dict(n=int(eligible.sum()),raw_changed=int(np.sum((raw!=0)&eligible)),
        new=int(jump.sum()),dark=int(jump[:N//2].sum()),peak=int(step[idx]),
        max_raw=float(raw[eligible].max()*255.),row=idx,
        worst=dict(x=inp[0,idx,0,:3].tolist(),q=inp[[0,i],idx,2,:3].tolist(),out=out[[0,i],idx].tolist()))

def run(tmp):
    files=['invariantmodel.py','invariantshader.py','invarianttrain.py','parity.cpp','parity.py',
           'evidence/invariantweights.json','splitprobe.py']
    rows=sample()
    inp=tmp/'in.bin'
    rows.tofile(inp)
    report=dict(inputs={k:sha(D/k) for k in files},seed=SEED,size=N,bank=sha(inp),results={})
    subprocess.run([sys.executable,'-B',D/'invariantshader.py',tmp],check=True,cwd=ROOT)
    exe=tmp/'parity'
    subprocess.run(['g++','-std=c++20','-I',os.getenv('LEMMYLEVNI_VULKAN_HEADERS','/usr/include'),
                    D/'parity.cpp','-l:libvulkan.so.1','-o',exe],check=True)
    for name in groups['invariant'][1].split():
        src=tmp/(name+'_clean.comp')
        reference=read('parity_invariant')['results'][name]
        assert sha(src)==reference['clean']
        text=parity.extract(src.read_text())
        assert text.count('float pair_detail(')==1
        comp=tmp/'one.comp'
        comp.write_text(text.replace('float pair_detail(','float v4_edge('))
        spv=tmp/'one.spv'
        out=tmp/'out.bin'
        subprocess.run(['glslangValidator','-V','--target-env','vulkan1.3',comp,'-o',spv],check=True)
        subprocess.run(['spirv-val','--target-env','vulkan1.3',spv],check=True)
        assert sha(comp)==reference['kernel'] and sha(spv)==reference['spirv']
        proc=subprocess.run([exe,spv,inp,out],capture_output=True,text=True,check=True)
        assert not re.search('Validation Error|SYNC-HAZARD|VUID-| ERROR',proc.stdout+proc.stderr)
        arr=np.fromfile(out,dtype=np.float32).reshape(rows.shape)
        np.testing.assert_array_equal(arr[:,:,:3],rows[:,:,:3])
        assert (arr[:,:,3,3]==1.).all() and np.isfinite(arr).all()
        data=arr[:,:,3,:3]
        assert data.min()>=0. and data.max()<=1.
        row=report['results'][name]={}
        for i,label in enumerate(('redistribute','slot_and_gap','same_code','common'),1):
            row[label]=stat(data,rows,i)
            if i<3:np.testing.assert_array_equal(data[0].view(np.uint32),data[i].view(np.uint32))
        print(name,[(s['n'],s['raw_changed'],s['new'],s['peak'])for s in row.values()])
    return report
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    with tempfile.TemporaryDirectory() as tmp:r=run(Path(tmp))
    (D/'evidence/splitprobe.json').write_text(json.dumps(r,indent=1,allow_nan=False)+'\n')
