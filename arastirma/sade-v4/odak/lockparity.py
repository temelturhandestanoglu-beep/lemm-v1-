"""18. seri. Yedi eski banka ile yarım kod ve ayrık RGB aralıklarında grup içi parite."""
import argparse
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
import supportparity as old
from parity import F32,HERE,ROOT,SEED,LIMIT,sha,compare
from residualparity import evaluate
from rgbprojection import bounds

NAMES=("flint","slate","jasper","chert")
BANKS=(*old.BANKS,old.EXTRA)
EXTRA="lock_box"
STRATA=("half_code","half_fp16","opposite","near_opposite")
LOCK_SEED=1825031
COUNT=4096
PREVIOUS="4530054d328a93fb19036f5c4a819fdde053ec4939f90e93624d09e332e56e30"
PIN="1256278ac662042271adcffb705a6530de5bb2ea46c038a30df02c36bfe2f79b"
OUT=HERE/"evidence/parity_lock.json"
GAPS=np.array([0.,2.**-24,.125,*old.neighbours(.25),*old.neighbours(.5),*old.neighbours(.75),
               .875,.999,1.-2.**-24,1.],dtype=F32)


def lock_samples():
    rng=np.random.default_rng(LOCK_SEED)
    n=COUNT//4
    j=np.arange(n)
    rgb=np.zeros((COUNT,3,3),dtype=F32)
    # İlk iki kesitte her 255 sınırın iki yanındaki FP32 komşularına da yer ver.
    for part,levels in enumerate((((np.arange(255)+.5)/255.).astype(F32),old.halfway())):
        seq=rgb[n*part:n*(part+1)]
        q=levels[(j[:,None]+np.array([0,73,186]))%255]
        mode=(j//255)%3
        q=np.where(mode[:,None]==1,np.nextafter(q,F32(0.)),
                   np.where(mode[:,None]==2,np.nextafter(q,F32(1.)),q))
        seq[:,2]=q
        delta=rng.choice([-.501,-.5,-.499,-.125,.125,.499,.5,.501],(n,2,3))
        seq[:,:2]=np.clip(q[:,None]+delta/255.,0.,1.)
        seq[::4,:2]=q[::4,None]
    # Q−X yönünde ilk iki kanalın ortak kaydırma aralıkları ayrı kalmalı.
    for part in (2,3):
        seq=rgb[n*part:n*(part+1)]
        q=rng.integers(0,256,(n,3)).astype(F32)
        edge=rng.choice([.125,.5,.6,1.5,2.5,4.5,7.5],(n,2)) if part==3 else np.zeros((n,2))
        q[:,0],q[:,1]=edge[:,0],255.-edge[:,1]
        x=q.copy()
        x[:,0]+=rng.integers(18,57,n)
        x[:,1]-=rng.integers(18,57,n)
        x[:,2]=np.clip(q[:,2]+rng.integers(-14,15,n),0.,255.)
        p=x+rng.choice([.25,.5,.75],(n,1))*(q-x)
        colour=np.stack([x,p,q],axis=1)/255.
        order=np.array([[0,1,2],[1,2,0],[2,0,1],[2,1,0],[1,0,2],[0,2,1]])
        seq[:]=np.take_along_axis(colour,order[j%6,None,:],axis=-1)
    rows=np.zeros((2,COUNT,len(GAPS),2,8,4),dtype=F32)
    rows[:,:,:,:,:3,:3]=rgb[None,:,None,None]
    rows[:,:,:,:,3]=np.nan
    rows[:,:,:,:,1,3]=GAPS[None,None,:,None]
    rows[:,:,:,:,6,3]=[-1.,1.]
    rows[:,:,:,:,2,3]=rng.choice([0.,0.,0.,.25,.5,1.],COUNT)[None,:,None,None]
    rows[:,:,:,:,7,0]=rng.choice([-255.,0.,.499,.5,.501,1.75,2.999,3.,3.001],COUNT)[None,:,None,None]/255.
    for slot,r in enumerate(rows):
        r[:,:,:,0,3]=slot
        now=(rgb[:,slot+1]-rgb[:,slot]).astype(np.float16).astype(F32)
        change=rng.choice([.499,.5,.501,1.,1.999,2.,2.001,6.],(COUNT,1))/255.
        past=now-rng.choice([-1.,1.],now.shape)*change
        r[:,:,:,4,:3]=now[:,None,None]
        r[:,:,:,5,:3]=np.clip(past,-1.,1.).astype(np.float16)[:,None,None]
    return rows.reshape(2,-1,8,4)


def partitions():
    grid=np.arange(COUNT*len(GAPS)*2).reshape(COUNT,len(GAPS),2)
    return dict(gap={str(g):grid[:,i,:].ravel() for i,g in enumerate(GAPS)},
                history={k:grid[:,:,i].ravel()for i,k in enumerate(("disabled","enabled"))},
                regime={k:b.ravel()for k,b in zip(STRATA,np.split(grid,len(STRATA)),strict=True)})


def banks():
    yield from old.banks()
    yield EXTRA,lock_samples()


def prior_record():
    assert sha(old.OUT)==PREVIOUS
    assert sha(HERE/"supportparity.py")=="599447fd71a7a651dd6dcd6c24fb8e58728468a25eedc2b86f0ee41a1877768d"
    assert sha(HERE/"test_supportparity.py")=="b946e169c772f3c6887369ff519958a9faa6fe29175f0c1e02a4fe7b09509c55"
    doc=json.loads(old.OUT.read_text())
    assert doc["phase"]=="support" and doc["sha256"][old.EXTRA]==old.PIN
    assert doc["micro_seed"]==old.MICRO_SEED and doc["micro_gaps"]==old.GAPS.tolist()
    assert doc["limit_rgb8"]==LIMIT==.0001 and doc["strength"]==3. and doc["grouped"] is True
    assert all(doc["sha256"][k]==h for k,h in old.inputs().items())
    return doc


def inputs():
    previous=prior_record()
    hashes=old.inputs()
    for k in ("test","candidate","shader"):
        del hashes[k]
    hashes["support_record"]=PREVIOUS
    for key in ("lockmodel.py","lockplan.py","lockshader.py","lockparity.py","test_lockparity.py"):
        hashes[key]=sha(HERE/key)
    for k,key in (("test","lockparity.py"),("candidate","lockmodel.py"),("shader","lockshader.py")):
        hashes[k]=hashes[key]
    assert all(hashes[k]==previous["sha256"][k]for k in ("runner","base","reader","jointparity","bandparity"))
    return hashes

def compile_all(tmp):
    subprocess.run([sys.executable,"-B",HERE/"lockshader.py",tmp],cwd=ROOT,check=True)
    exe=tmp/"parity"
    inc=os.environ.get("LEMMYLEVNI_VULKAN_HEADERS","/usr/include")
    subprocess.run(["g++","-std=c++20","-I",inc,HERE/"parity.cpp","-l:libvulkan.so.1","-o",exe],check=True)
    kernels={}
    for n in NAMES:
        clean=tmp/(n+"_clean.comp")
        shader,spv=tmp/(n+".comp"),tmp/(n+".spv")
        shader.write_text(old.old.band.joint.extract(clean.read_text()))
        subprocess.run(["glslangValidator","-V","--target-env","vulkan1.3",shader,"-o",spv],check=True)
        subprocess.run(["spirv-val","--target-env","vulkan1.3",spv],check=True)
        kernels[n]=dict(clean=sha(clean),kernel=sha(shader),spirv=sha(spv))
    assert len({r["spirv"]for r in kernels.values()})==4
    return exe,kernels


def reference(model,key,slot,r):
    x,p,q=(r[:,i,:3]for i in range(3))
    params=dict(slot=slot,raw=r[:,4,:3],past=r[:,5,:3],gap=r[:,1,3:4],age=r[:,2,3:4],
                usable=r[:,6,3:4]>=0.,change=r[:,7,:1])
    values=model.pic(x,p,q,**params)
    assert tuple(values)==NAMES and all(z.dtype==F32 and z.shape==x.shape for z in values.values())
    if key=="measured":
        unknown=model.pic(x,p,q,**{**params,"change":-1.})
        for name in NAMES:
            assert not np.array_equal(values[name],unknown[name]),(name,slot)
    if key=="disabled":
        neutral=model.pic(x,p,q,**{**params,"past":params["raw"],"usable":True})
        for name in NAMES:
            np.testing.assert_array_equal(values[name],neutral[name])
    return values


def annotate(key,r,expected,actual,score):
    old.annotate(key,r,expected,actual,score)
    if key==EXTRA:
        for tag,sections in partitions().items():
            parts=score[tag]={}
            counts=[]
            for label,ids in sections.items():
                sub=compare(r[ids],expected[ids],actual[ids])
                parts[label]=old.old.band.subtotals([sub])
                counts.append(sub)
            assert old.old.band.subtotals(counts)==old.old.band.subtotals([score])


def summarize(row):
    return dict(**old.summarize(row),lock_box=old.old.band.subtotals(row[EXTRA]),
                total=old.old.band.subtotals([s for k in (*BANKS,EXTRA) for s in row[k]]))


def run(tmp):
    hashes=inputs()
    previous=prior_record()
    import lockmodel as model
    exe,results=compile_all(tmp)
    drivers=set()
    for key,rows in banks():
        rows.setflags(write=False)
        path=tmp/"samples.bin"
        rows.tofile(path)
        hashes[key]=sha(path)
        assert hashes[key]==(PIN if key==EXTRA else previous["sha256"][key]),key
        expected=[reference(model,key,s,r)for s,r in enumerate(rows)]
        for n in NAMES:
            out=tmp/"out.bin"
            slots,driver=evaluate(exe,tmp/(n+".spv"),path,out,rows,[p[n]for p in expected])
            drivers.add(driver)
            actual=np.fromfile(out,dtype=F32).reshape(rows.shape)
            for s,score in enumerate(slots):
                annotate(key,rows[s],expected[s][n],actual[s,:,3,:3],score)
            results[n][key]=slots
            print(key,n,[(v["max_rgb8"],v["over_limit"],v["fp16"]["rounded_rgb8_changed"])
                         for v in slots],flush=True)
    assert len(drivers)==1 and all(hashes[k]==v for k,v in inputs().items())
    return dict(phase="lock",seed=SEED,extra_seed=previous["extra_seed"],strength=3.,grouped=True,
                limit_rgb8=LIMIT,dark_seed=old.old.band.DARK_SEED,directions=old.old.band.DARK_GROUPS,
                histories=old.old.band.DARK_MODES,edge_seed=old.old.EDGE_SEED,edge_gaps=old.old.GAPS.tolist(),
                edge_centres=old.old.COUNT,micro_seed=old.MICRO_SEED,micro_gaps=old.GAPS.tolist(),micro_centres=old.COUNT,
                lock_seed=LOCK_SEED,lock_gaps=GAPS.tolist(),lock_centres=COUNT,
                numpy=np.__version__,driver=drivers.pop(),compiler=subprocess.check_output(
                ["glslangValidator","--version"],text=True).splitlines()[0],sha256=hashes,
                results=results,summary={n:summarize(row)for n,row in results.items()})


if __name__=="__main__":
    if not __debug__:raise RuntimeError("Denetimler açık olmalı")
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--phase",choices=["lock"],default="lock")
    cli.parse_args()
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    with tempfile.TemporaryDirectory() as tmp:
        report=run(Path(tmp))
    OUT.write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    if any(row["total"]["over_limit"]for row in report["summary"].values()):
        sys.exit("Kanal hatası 0,0001 RGB8 sınırını aştı")
