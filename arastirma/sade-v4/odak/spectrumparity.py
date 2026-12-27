"""16. seri için gruptaki piksel hesabını beş ortak ve bir ek bankada karşılaştır."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
sys.dont_write_bytecode=True
for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","LP_NUM_THREADS"):
    os.environ[key]="1"

import numpy as np
import bandparity as band
import gapparity as previous
from parity import F32,HERE,ROOT,SEED,LIMIT,sha,compare
from residualparity import evaluate

NAMES=("prizm","amber","iris","topaz")
BANKS=band.BANKS
EXTRA="edge_gap"
EDGE_SEED=1609357
COUNT=8192
STRATA=("endpoint","margin","cap","near_endpoint")
GAPS=np.array([0.,1./1024.,.125,.25,.5,.75,np.nextafter(F32(1.),F32(0.)),1.],F32)
PREVIOUS="1a89cad9e93756929b9b39e3daa4df61217b92fc728f8f7bd1d43f6fe03d31b2"
PIN="2cc6cfee4dbf4be5476926e42b841c61fdaa18336c15c56a0a8d5f7a43504179"
OUT=HERE/"evidence/parity_spectrum.json"


def edge_samples():
    """X/P/Q aynı kalırken boşluk ve kullanılabilirlik çaprazlanır."""
    rng=np.random.default_rng(EDGE_SEED)
    n=COUNT//4
    t=np.arange(COUNT)
    c=t%3
    # Her örnekte Q'nun tek kanalı belirli bir sınırdadır. Geri kalan kanallar serbesttir.
    rgb=rng.random((COUNT,3,3),dtype=F32)
    shift=np.arange(n)
    complement=shift%2==1
    up=(shift//2)%3
    for j,code in enumerate((0.,.6,14.,.125)):
        value=np.where(complement,255.-code,code).astype(F32)/F32(255.)
        if j in (1,2):
            value=np.where(up==0,np.nextafter(value,F32(0.)),
                           np.where(up==1,np.nextafter(value,F32(1.)),value))
        ids=shift+j*n
        rgb[ids,2,c[ids]]=value
    # İlk üç dilimde ayrıca bazı X veya P kanallarını köşeye taşı.
    ids=t[:3*n:2]
    rgb[ids,(ids//2)%2,(c[ids]+1)%3]=(ids//4)%2
    # Son dilimde iki gözlem de Q'ya yakın. X ve P geçerli aralıkta tutulur.
    change=rng.integers(-16,17,(n,2,3)).astype(F32)/(8.*255.)
    rgb[-n:,:2]=np.clip(rgb[-n:,2:3]+change,0.,1.)
    assert np.isfinite(rgb).all() and rgb.min()==0. and rgb.max()==1.
    rows=np.zeros((2,COUNT,len(GAPS),2,8,4),F32)
    rows[:,:,:,:,:3,:3]=rgb[None,:,None,None]
    rows[:,:,:,:,3,:]=np.nan
    rows[:,:,:,:,1,3]=GAPS[None,None,:,None]
    rows[:,:,:,:,6,3]=[-1.,1.]
    rows[:,:,:,:,2,3]=rng.choice([0.,0.,.125,.5,.875,1.],size=COUNT)[None,:,None,None]
    rows[:,:,:,:,7,0]=rng.choice([-255.,0.,.5,1.,1.5,2.,3.,255.],size=COUNT)[None,:,None,None]/255.
    for slot,r in enumerate(rows):
        r[:,:,:,0,3]=slot
        now=(rgb[:,slot+1]-rgb[:,slot]).astype(np.float16).astype(F32)
        delta=rng.uniform(-1.,1.,now.shape)*rng.choice([.5,1.,2.,5.,16.],size=(COUNT,1))/255.
        r[:,:,:,4,:3]=now[:,None,None]
        r[:,:,:,5,:3]=np.clip(now-delta,-1.,1.).astype(np.float16)[:,None,None]
    return rows.reshape(2,-1,8,4)


def edge_digest():
    return hashlib.sha256(edge_samples().tobytes()).hexdigest()


def inputs():
    hashes=previous.inputs()
    path=HERE/"evidence/parity_gap.json"
    assert sha(path)==PREVIOUS
    prior=json.loads(path.read_text())
    for k,v in hashes.items():
        assert prior["sha256"][k]==v,k
    for k,label in [("test","gapparity"),("candidate","gapmodel"),("shader","gapshader")]:
        hashes[label]=hashes.pop(k)
    files=dict(test=Path(__file__),candidate=HERE/"spectrummodel.py",shader=HERE/"spectrumshader.py",
               gap_record=path)
    for name in ("spectrumbasis.py","spectrumfit.py","test_spectrumfit.py","evidence/spectrumfit.json"):
        files[name]=HERE/name
    if (HERE/"spectrumplan.py").exists():
        files["spectrumplan"]=HERE/"spectrumplan.py"
    assert not set(hashes)&set(files)
    hashes.update({k:sha(v)for k,v in files.items()})
    fit=json.loads(files["evidence/spectrumfit.json"].read_text())
    assert fit["phase"]==0 and fit["tiles"]==96
    for name,h in fit["inputs"].items():
        assert sha(HERE/name)==h,name
        assert hashes.setdefault(name,h)==h
    return hashes


def prior_record():
    source=HERE/"evidence/parity_gap.json"
    assert sha(source)==PREVIOUS
    old=json.loads(source.read_text())
    assert old["seed"]==SEED and old["extra_seed"]==17753 and old["dark_seed"]==band.DARK_SEED
    assert old["limit_rgb8"]==LIMIT==.0001 and old["strength"]==3. and old["grouped"] is True
    assert previous.BANKS==BANKS and old["sha256"]["dark_motion"]==band.DARK_HASH
    return old


def banks():
    yield from band.banks()
    yield EXTRA,edge_samples()


def reference(model,key,slot,r):
    x,p,q=(r[:,i,:3]for i in range(3))
    params=dict(slot=slot,raw=r[:,4,:3],past=r[:,5,:3],gap=r[:,1,3:4],age=r[:,2,3:4],
                usable=r[:,6,3:4]>=0.,change=r[:,7,:1])
    values=model.pic(x,p,q,**params)
    assert tuple(values)==NAMES
    assert all(z.dtype==F32 and z.shape==x.shape for z in values.values())
    if key=="measured":
        other=model.pic(x,p,q,**{**params,"change":-1.})
        for name in NAMES:
            assert not np.array_equal(values[name],other[name]),(name,slot)
    if key=="disabled":
        neutral=model.pic(x,p,q,**{**params,"past":params["raw"],"usable":True})
        for name in NAMES:
            np.testing.assert_array_equal(values[name],neutral[name])
    return values


def compile_all(tmp):
    subprocess.run([sys.executable,"-B",HERE/"spectrumshader.py",tmp],cwd=ROOT,check=True)
    exe=tmp/"parity"
    inc=os.environ.get("LEMMYLEVNI_VULKAN_HEADERS","/usr/include")
    subprocess.run(["g++","-std=c++20","-I",inc,HERE/"parity.cpp","-l:libvulkan.so.1","-o",exe],check=True)
    results={}
    for name in NAMES:
        clean=tmp/(name+"_clean.comp")
        shader,spv=tmp/(name+".comp"),tmp/(name+".spv")
        shader.write_text(band.joint.extract(clean.read_text()))
        subprocess.run(["glslangValidator","-V","--target-env","vulkan1.3",shader,"-o",spv],check=True)
        subprocess.run(["spirv-val","--target-env","vulkan1.3",spv],check=True)
        results[name]=dict(clean=sha(clean),kernel=sha(shader),spirv=sha(spv))
    assert len({r["spirv"]for r in results.values()})==len(NAMES)
    return exe,results


def partitions():
    grid=np.arange(COUNT*len(GAPS)*2).reshape(COUNT,len(GAPS),2)
    return dict(gap={str(g):grid[:,i,:].ravel() for i,g in enumerate(GAPS)},
                history={k:grid[:,:,i].ravel() for i,k in enumerate(("disabled","enabled"))},
                boundary={k:b.ravel()for k,b in zip(STRATA,np.split(grid,4),strict=True)})


def extra_scores(r,expected,actual,score):
    for key,sections in partitions().items():
        table=score[key]={}
        subs=[]
        for label,ids in sections.items():
            s=compare(r[ids],expected[ids],actual[ids])
            table[label]=band.subtotals([s])
            subs.append(s)
        assert band.subtotals(subs)==band.subtotals([score])
    for z in (expected,actual):
        v=z.reshape(COUNT,len(GAPS),2,3)
        np.testing.assert_array_equal(v[:,-1,0],v[:,-1,1])


def annotate(key,r,expected,actual,score):
    worst=score["worst"]
    w=r[worst["index"]]
    worst.update(raw=w[4,:3].tolist(),past=w[5,:3].tolist(),age=float(w[2,3]),
                 change=float(w[7,0]),usable=bool(w[6,3]>=0.))
    diff=abs(actual.astype(float)-expected)*255.
    assert np.count_nonzero(diff>LIMIT)==score["over_limit"]
    score["failed_channels"]=np.argwhere(diff>LIMIT).tolist()
    def code(x):
        return np.rint(255.*x.astype(np.float16).astype(float)).astype(np.int16)
    a,b=code(expected),code(actual)
    events=np.argwhere(a!=b)
    assert len(events)==score["fp16"]["rounded_rgb8_changed"]
    score["rounded_channels"]=[[int(i),int(c),int(a[i,c]),int(b[i,c])]for i,c in events]
    if key=="dark_motion":
        band.by_group(r,expected,actual,score)
    if key==EXTRA:
        extra_scores(r,expected,actual,score)


def summarize(row):
    common=[s for k in BANKS[:4]for s in row[k]]
    dark=row["dark_motion"]
    edge=row[EXTRA]
    return dict(common=band.subtotals(common),dark_motion=band.subtotals(dark),
                all=band.subtotals(common+dark),edge_gap=band.subtotals(edge),
                expanded=band.subtotals(common+dark+edge))


def run(tmp):
    hashes=inputs()
    old=prior_record()
    import spectrummodel as model
    exe,results=compile_all(tmp)
    drivers=set()
    for key,rows in banks():
        rows.setflags(write=False)
        path=tmp/"samples.bin"
        rows.tofile(path)
        hashes[key]=sha(path)
        assert hashes[key]==(PIN if key==EXTRA else old["sha256"][key]),key
        expected=[reference(model,key,s,r)for s,r in enumerate(rows)]
        for name in NAMES:
            out=tmp/"out.bin"
            slots,driver=evaluate(exe,tmp/(name+".spv"),path,out,rows,[p[name]for p in expected])
            drivers.add(driver)
            actual=np.fromfile(out,dtype=F32).reshape(rows.shape)
            for s,score in enumerate(slots):
                annotate(key,rows[s],expected[s][name],actual[s,:,3,:3],score)
            results[name][key]=slots
            print(key,name,[(v["max_rgb8"],v["over_limit"],v["fp16"]["rounded_rgb8_changed"])
                            for v in slots],flush=True)
    assert len(drivers)==1 and all(hashes[k]==v for k,v in inputs().items())
    summary={n:summarize(row)for n,row in results.items()}
    return dict(phase="spectrum",seed=SEED,extra_seed=old["extra_seed"],strength=3.,grouped=True,
                limit_rgb8=LIMIT,dark_seed=band.DARK_SEED,directions=band.DARK_GROUPS,histories=band.DARK_MODES,
                edge_seed=EDGE_SEED,edge_gaps=GAPS.tolist(),edge_centres=COUNT,
                numpy=np.__version__,driver=drivers.pop(),compiler=subprocess.check_output(
                ["glslangValidator","--version"],text=True).splitlines()[0],
                sha256=hashes,results=results,summary=summary)


if __name__=="__main__":
    if not __debug__:raise RuntimeError("Denetimler açık olmalı")
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--phase",choices=["spectrum"],default="spectrum")
    ap.parse_args()
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    with tempfile.TemporaryDirectory() as tmp:
        report=run(Path(tmp))
    OUT.write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    if any(r["expanded"]["over_limit"] for r in report["summary"].values()):
        sys.exit("Kanal hatası 0,0001 RGB8 sınırını aştı")
