"""17. seri. Altı sabit banka ve küçük katkılar için kısmi güven bankası."""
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
import spectrumparity as old
from parity import F32,HERE,ROOT,SEED,LIMIT,sha,compare
from residualparity import evaluate

NAMES=("cairn","talus","mica","shale")
BANKS=(*old.BANKS,old.EXTRA)
EXTRA="micro_gap"
STRATA=("tiny","limiter","reversal","halfway")
MICRO_SEED=1796831
COUNT=4096
PREVIOUS="be1e729adb5274cb834bb61331c4cffc39fb350f6bad2be76939dfb118a79b88"
PIN="bf3db37d6d348f4e59d4a322d219d36cd6fdea21eedc14cb9bed415fe7131d78"
OUT=HERE/"evidence/parity_support.json"


def neighbours(x):
    x=F32(x)
    return (np.nextafter(x,F32(0.)),x,np.nextafter(x,F32(1.)))


GAPS=np.array([2.**-24,2.**-14,.001,.125,*neighbours(.25),*neighbours(.5),*neighbours(.75),
               .999,1.-2.**-14,1.-2.**-24],dtype=F32)


def halfway():
    # FP16 komşuları farklı RGB8 kodlarına giden 255 orta nokta.
    k=(np.arange(255,dtype=np.float64)+.5)/255.
    half=k.astype(np.float16)
    adj=np.nextafter(half,np.where(half.astype(float)<k,1.,0.).astype(np.float16))
    assert np.all(abs(np.rint(half.astype(float)*255.)-np.rint(adj.astype(float)*255.))==1.)
    return (half.astype(F32)+adj.astype(F32))*.5


def micro_samples():
    rng=np.random.default_rng(MICRO_SEED)
    n=COUNT//len(STRATA)
    j=np.arange(n)
    rgb=np.zeros((COUNT,3,3),dtype=F32)
    tiny,limiter,reversal,half=np.split(rgb,4)
    def small(shape):
        return (rng.choice([-1.,1.],size=shape)*rng.choice(
            [2.**-14,2.**-12,2.**-10,2.**-8,2.**-6,2.**-4,.125],size=shape)/255.).astype(F32)

    # Çok koyu ve çok açık kanallarda iki küçük katkı.
    base=rng.integers(0,65,size=(n,1,3))/16.
    tiny[:]=np.where(rng.integers(0,2,(n,1,3)),base,255.-base)/255.+small((n,3,3))
    # .60 kodluk pay ile 14 kodluk tavanın etkin sınırları, her iki uçta.
    edges=np.asarray([v for x in (.6,14.6,240.4,254.4)for v in neighbours(x/255.)])
    limiter[:,2]=edges[(j[:,None]+np.array([0,3,9]))%len(edges)]
    limiter[:,:2]=limiter[:,2:3]+rng.uniform(-32.,32.,(n,2,3))/255.
    # P uzaklaşır, Q yeniden X'in çok yakınına gelir.
    reversal[:,0]=rng.integers(19,237,size=(n,3))/255.
    reversal[:,1]=reversal[:,0]+rng.choice([-1.,1.],(n,3))*rng.choice([.5,1.,2.,3.,6.,14.,18.],(n,3))/255.
    reversal[:,2]=reversal[:,0]+small((n,3))
    # Her dördüncü satır durağan. Diğerlerinde yalnız X ve P az oynar.
    half[:,2]=halfway()[(j[:,None]+np.array([0,53,131]))%255]
    half[:,:2]=half[:,2:3]+small((n,2,3))
    half[::4,:2]=half[::4,2:3]
    np.clip(rgb,0.,1.,out=rgb)
    rows=np.zeros((2,COUNT,len(GAPS),2,8,4),dtype=F32)
    rows[:,:,:,:,:3,:3]=rgb[None,:,None,None]
    rows[:,:,:,:,3,:]=np.nan
    rows[:,:,:,:,1,3]=GAPS[None,None,:,None]
    rows[:,:,:,:,6,3]=[-1.,1.]
    change=np.array([-1.,0.,*neighbours(.5/255.),1.75/255.,*neighbours(3./255.)],dtype=F32)
    rows[:,:,:,:,7,0]=change[np.arange(COUNT)%len(change)][None,:,None,None]
    rows[:,:,:,:,2,3]=rng.choice([0.,0.,.125,.5,1.-2.**-24,1.],COUNT)[None,:,None,None]
    for s,r in enumerate(rows):
        r[:,:,:,0,3]=s
        now=(rgb[:,s+1]-rgb[:,s]).astype(np.float16).astype(F32)
        delta=rng.choice([.499,.5,.501,1.,1.999,2.,2.001,4.],(COUNT,1))/255.
        before=now+rng.choice([-1.,1.],now.shape)*delta
        r[:,:,:,4,:3]=now[:,None,None]
        r[:,:,:,5,:3]=np.clip(before,-1.,1.).astype(np.float16)[:,None,None]
    return rows.reshape(2,-1,8,4)


def partitions():
    grid=np.arange(COUNT*len(GAPS)*2).reshape(COUNT,len(GAPS),2)
    return dict(gap={str(g):grid[:,i,:].ravel() for i,g in enumerate(GAPS)},
                history={k:grid[:,:,i].ravel()for i,k in enumerate(("disabled","enabled"))},
                regime={k:b.ravel()for k,b in zip(STRATA,np.split(grid,len(STRATA)),strict=True)})


def banks():
    yield from old.banks()
    yield EXTRA,micro_samples()


def prior_record():
    assert sha(old.OUT)==PREVIOUS
    assert sha(HERE/"spectrumparity.py")=="796ca0ee793c7ecc33e1656d2d35f338b0065878083c60b4baaaec3cd7db31ab"
    assert sha(HERE/"test_spectrumparity.py")=="54820f2286995b7e366228aa12a71c2437fd53849512e3e43a2226bc91c64327"
    doc=json.loads(old.OUT.read_text())
    assert doc["seed"]==SEED and doc["extra_seed"]==17753 and doc["dark_seed"]==old.band.DARK_SEED
    assert doc["edge_seed"]==old.EDGE_SEED and doc["edge_gaps"]==old.GAPS.tolist()
    assert doc["edge_centres"]==old.COUNT and doc["sha256"][old.EXTRA]==old.PIN
    assert doc["limit_rgb8"]==LIMIT==.0001 and doc["strength"]==3. and doc["grouped"] is True
    assert all(doc["sha256"][k]==h for k,h in old.inputs().items())
    return doc


def inputs():
    previous=prior_record()
    hashes=old.inputs()
    for k,label in [("test","spectrumparity"),("candidate","spectrummodel"),("shader","spectrumshader")]:
        hashes[label]=hashes.pop(k)
    hashes["spectrum_record"]=PREVIOUS
    for key in ("supportmodel.py","supportplan.py","supportfit.py","supportshader.py",
                "supportparity.py","test_supportparity.py","evidence/supportfit.json",
                "test_spectrumparity.py","nullplan.py","bandbasis.py","rgbprojection.py","echomodel.py"):
        h=sha(HERE/key)
        assert hashes.setdefault(key,h)==h
    for k,key in (("test","supportparity.py"),("candidate","supportmodel.py"),("shader","supportshader.py")):
        hashes[k]=hashes[key]
    fit=json.loads((HERE/"evidence/supportfit.json").read_text())
    assert fit["phase"]==0 and fit["tiles"]==96
    for key,h in fit["sources"].items():
        assert sha(HERE/key)==h,key
        assert hashes.setdefault(key,h)==h,key
    assert all(hashes[k]==previous["sha256"][k]for k in ("runner","base","reader","jointparity","bandparity"))
    return hashes


def compile_all(tmp):
    subprocess.run([sys.executable,"-B",HERE/"supportshader.py",tmp],cwd=ROOT,check=True)
    exe=tmp/"parity"
    inc=os.environ.get("LEMMYLEVNI_VULKAN_HEADERS","/usr/include")
    subprocess.run(["g++","-std=c++20","-I",inc,HERE/"parity.cpp","-l:libvulkan.so.1","-o",exe],check=True)
    kernels={}
    for n in NAMES:
        clean=tmp/(n+"_clean.comp")
        shader,spv=tmp/(n+".comp"),tmp/(n+".spv")
        shader.write_text(old.band.joint.extract(clean.read_text()))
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
                parts[label]=old.band.subtotals([sub])
                counts.append(sub)
            assert old.band.subtotals(counts)==old.band.subtotals([score])


def summarize(row):
    return dict(**old.summarize(row),micro_gap=old.band.subtotals(row[EXTRA]),
                combined=old.band.subtotals([s for k in (*BANKS,EXTRA) for s in row[k]]))


def run(tmp):
    hashes=inputs()
    previous=prior_record()
    import supportmodel as model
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
    return dict(phase="support",seed=SEED,extra_seed=previous["extra_seed"],strength=3.,grouped=True,
                limit_rgb8=LIMIT,dark_seed=old.band.DARK_SEED,directions=old.band.DARK_GROUPS,
                histories=old.band.DARK_MODES,edge_seed=old.EDGE_SEED,edge_gaps=old.GAPS.tolist(),
                edge_centres=old.COUNT,micro_seed=MICRO_SEED,micro_gaps=GAPS.tolist(),micro_centres=COUNT,
                numpy=np.__version__,driver=drivers.pop(),compiler=subprocess.check_output(
                ["glslangValidator","--version"],text=True).splitlines()[0],sha256=hashes,
                results=results,summary={n:summarize(row)for n,row in results.items()})


if __name__=="__main__":
    if not __debug__:raise RuntimeError("Denetimler açık olmalı")
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--phase",choices=["support"],default="support")
    cli.parse_args()
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    with tempfile.TemporaryDirectory() as tmp:
        report=run(Path(tmp))
    OUT.write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    if any(row["combined"]["over_limit"]for row in report["summary"].values()):
        sys.exit("Kanal hatası 0,0001 RGB8 sınırını aştı")
