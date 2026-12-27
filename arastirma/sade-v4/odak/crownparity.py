"""20. seri. On bankada grup içi piksel hesabını aynı girdilerle karşılaştır."""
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
import groveparity as grove
import lockparity as old
import supportparity as support
import spectrumparity as spectrum
from spectrumparity import band
from parity import F32,HERE,ROOT,SEED,LIMIT,sha,compare
from residualparity import evaluate

NAMES=("elm","cedar","pine","spruce")
BANKS=(*grove.BANKS,grove.EXTRA)
EXTRA="crown"
CROWN_SEED=2008021
LEVELS=(3,9,24,56)
AGES=np.array([0.,.5,1.],F32)
CHANGES=np.array([-255.,0.,.125,.499,.5,.501,2.999,3.,3.001],F32)/F32(255.)
COUNT=3072
PREVIOUS="1b40d2b9780ccf6dbd27a21695a64f3efa0025583b7dd6a1eadbc20d7f1ffe20"
PIN="8ef31b2677e62ebcef56b834ead75daf4ce88a707ec571ae6b57857ca6194863"
TRAIN="d7692cde53ad18c44cff0ccc1d068fbb5852d7e4df0ee943d4967d15aa944339"
DEVICE="llvmpipe (LLVM 20.1.2, 256 bits)"
OUT=HERE/"evidence/parity_crown.json"


def crown_samples():
    # Her büyüklük ve üç komşu seviye için 256 farklı RGB.
    rng=np.random.default_rng(CROWN_SEED)
    j=np.arange(COUNT)
    amplitude=np.repeat(np.array(LEVELS),COUNT//4)+np.tile(np.repeat([-.0625,0.,.0625],256),4)
    directions=np.array([[1.,-1.,0.],[1.,0.,-1.],[0.,1.,-1.],[1.,-.5,-.25],
                         [.5,1.,-.25],[1.,-.75,.5],[-.5,.125,1.],[1.,-.25,-.5]])
    vector=directions[(j//2)%8]*np.where(j%2,1.,-1.)[:,None]*amplitude[:,None]/255.
    x=rng.integers(60,196,(COUNT,3))/255.
    fraction=np.array([.125,.375,.625,.875])[(j//16)%4,None]
    # İki ölçüm karşı yönde. a-b ve raw-past tepe genliği hedefin çevresinde.
    p=x+fraction*vector
    q=p-(1.-fraction)*vector
    rgb=np.stack((x,p,q),axis=1).astype(F32)
    rows=np.zeros((2,COUNT,len(AGES),len(CHANGES),2,8,4),dtype=F32)
    rows[...,0,:3]=rgb[None,:,None,None,None,0]
    rows[...,1,:3]=rgb[None,:,None,None,None,1]
    rows[...,2,:3]=rgb[None,:,None,None,None,2]
    rows[...,3,:]=np.nan
    rows[...,2,3]=AGES[None,None,:,None,None]
    rows[...,6,3]=[-1.,1.]
    rows[...,7,0]=CHANGES[None,None,None,:,None]
    for slot,r in enumerate(rows):
        r[...,0,3]=slot
        for field,i in ((4,slot),(5,1-slot)):
            z=(rgb[:,i+1]-rgb[:,i]).astype(np.float16).astype(F32)
            r[...,field,:3]=z[:,None,None,None,:]
    return rows.reshape(2,-1,8,4)


def partitions():
    grid=np.arange(COUNT*len(AGES)*len(CHANGES)*2).reshape(COUNT,len(AGES),len(CHANGES),2)
    return dict(age={str(t):grid[:,k,:,:].ravel()for k,t in enumerate(AGES)},
                centre={str(t):grid[:,:,k,:].ravel()for k,t in enumerate(CHANGES)},
                history={k:grid[:,:,:,i].ravel()for i,k in enumerate(("disabled","enabled"))},
                magnitude={str(k):m.ravel()for k,m in zip(LEVELS,np.split(grid,4),strict=True)})


def banks():
    yield from grove.banks()
    yield EXTRA,crown_samples()


def prior_record():
    assert sha(grove.OUT)==PREVIOUS
    assert sha(HERE/"groveparity.py")=="ab505969b9bf9bc3816af5740e4bb765f1d987c8b05df128b66b420d63ee723f"
    assert sha(HERE/"test_groveparity.py")=="7236b5cccab08f339d6f27ca261276763c08f10ba0e11f47a6c2f63f26e8322b"
    doc=json.loads(grove.OUT.read_text())
    assert doc["phase"]=="grove" and doc["sha256"][grove.EXTRA]==grove.PIN
    assert doc["limit_rgb8"]==LIMIT==.0001 and doc["strength"]==3. and doc["grouped"] is True
    assert all(doc["sha256"][k]==h for k,h in grove.inputs().items())
    return doc


def inputs():
    previous=prior_record()
    hashes=grove.inputs()
    for k in ("test","candidate","shader"):
        del hashes[k]
    hashes["grove_record"]=PREVIOUS
    for key in ("crownmodel.py","crownplan.py","crownshader.py","crownparity.py","test_crownparity.py",
                "crownfit.py","evidence/crownfit.json","CROWN-PLAN.md","groveplan.py","grovemodel.py",
                "groveshader.py","supportplan.py"):
        if key in hashes:assert hashes[key]==sha(HERE/key)
        hashes[key]=sha(HERE/key)
    assert hashes["evidence/crownfit.json"]==TRAIN
    for k,key in (("test","crownparity.py"),("candidate","crownmodel.py"),("shader","crownshader.py")):
        hashes[k]=hashes[key]
    assert all(hashes[k]==previous["sha256"][k]for k in ("runner","base","reader","jointparity","bandparity"))
    return hashes


def compile_all(tmp):
    subprocess.run([sys.executable,"-B",HERE/"crownshader.py",tmp],cwd=ROOT,check=True)
    exe=tmp/"parity"
    inc=os.environ.get("LEMMYLEVNI_VULKAN_HEADERS","/usr/include")
    subprocess.run(["g++","-std=c++20","-I",inc,HERE/"parity.cpp","-l:libvulkan.so.1","-o",exe],check=True)
    kernels={}
    for n in NAMES:
        clean=tmp/(n+"_clean.comp")
        shader,spv=tmp/(n+".comp"),tmp/(n+".spv")
        shader.write_text(band.joint.extract(clean.read_text()))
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


def witness(r,expected,actual,i,c):
    z=r[i]
    return dict(index=int(i),channel="RGB"[c],x_p_q=z[:3,:3].tolist(),slot=int(z[0,3]),
                gap=float(z[1,3]),age=float(z[2,3]),raw=z[4,:3].tolist(),past=z[5,:3].tolist(),
                usable=bool(z[6,3]>=0.),change=float(z[7,0]),numpy=float(expected[i,c]),
                vulkan=float(actual[i,c]),error=float(abs(float(expected[i,c])-float(actual[i,c]))*255.))


def annotate(key,r,expected,actual,score):
    grove.annotate(key,r,expected,actual,score)
    score["first_error"]=None
    if score["failed_channels"]:
        score["first_error"]=witness(r,expected,actual,*score["failed_channels"][0])
    score["first_rounded"]=None
    if score["rounded_channels"]:
        score["first_rounded"]=witness(r,expected,actual,*score["rounded_channels"][0][:2])
    if key==EXTRA:
        for tag,sections in partitions().items():
            parts=score[tag]={}
            counts=[]
            for label,ids in sections.items():
                sub=compare(r[ids],expected[ids],actual[ids])
                parts[label]=band.subtotals([sub])
                counts.append(sub)
            assert band.subtotals(counts)==band.subtotals([score])


def summarize(row):
    previous=grove.summarize(row)
    previous["first_nine"]=previous.pop("overall")
    return dict(**previous,crown=band.subtotals(row[EXTRA]),
                overall=band.subtotals([s for k in (*BANKS,EXTRA) for s in row[k]]))


def pair_changes(ref,actual):
    # Bu iki vektör farklı yöntemlere ait. Burada parite eşiği uygulanmaz.
    a,b=ref.astype(np.float16),actual.astype(np.float16)
    qa,qb=(np.rint(t.astype(float)*255.)for t in (a,b))
    return dict(channels=int(ref.size),equal=int(np.count_nonzero(ref==actual)),different=int(np.count_nonzero(ref!=actual)),
                raw_peak=float(abs(ref.astype(float)-actual).max(initial=0.)*255.),
                fp16=int(np.count_nonzero(a!=b)),rgb8=int(np.count_nonzero(qa!=qb)),
                rgb8_peak=int(abs(qa-qb).max(initial=0.)))


def run(tmp):
    hashes=inputs()
    previous=prior_record()
    import crownmodel as model
    exe,results=compile_all(tmp)
    drivers=set()
    for key,rows in banks():
        rows.setflags(write=False)
        path=tmp/"samples.bin"
        rows.tofile(path)
        hashes[key]=sha(path)
        assert hashes[key]==(PIN if key==EXTRA else previous["sha256"][key]),key
        expected=[reference(model,key,s,r)for s,r in enumerate(rows)]
        zero=(rows[:,:,1,3]==0.)&(rows[:,:,2,3]==0.)
        identity=np.all(rows[:,:,:3,:3]==rows[:,:,0:1,:3],axis=(2,3))
        pairs={}
        for n in NAMES:
            out=tmp/"out.bin"
            slots,driver=evaluate(exe,tmp/(n+".spv"),path,out,rows,[p[n]for p in expected])
            drivers.add(driver)
            actual=np.fromfile(out,dtype=F32).reshape(rows.shape)
            for s,score in enumerate(slots):
                annotate(key,rows[s],expected[s][n],actual[s,:,3,:3],score)
            for s,(r,slot) in enumerate(zip(rows,slots,strict=True)):
                vk=actual[s,:,3,:3]
                cpu=expected[s][n]
                fixed=identity[s]
                entry=slot["invariants"]=dict(identity_channels=3*int(fixed.sum()),
                    identity_numpy=int(np.count_nonzero(cpu[fixed]!=r[fixed,0,:3])),
                    identity_vulkan=int(np.count_nonzero(vk[fixed]!=r[fixed,0,:3])))
                if key==grove.EXTRA:
                    grid=vk.reshape(grove.COUNT,len(grove.GAPS),2,3)
                    cpugrid=cpu.reshape(grid.shape)
                    for tag,arr in (("numpy",cpugrid),("vulkan",grid)):
                        entry["no_trust_"+tag]=int(np.count_nonzero(arr[:,-1,0]!=arr[:,-1,1]))
                if n in NAMES[::2]:
                    pairs[s]=(cpu,vk)
                else:
                    ref_a,ref_b=pairs[s]
                    full=zero[s]
                    entry.update(full_channels=3*int(full.sum()),
                                 full_numpy=int(np.count_nonzero(cpu[full]!=ref_a[full])),
                                 full_vulkan=int(np.count_nonzero(vk[full]!=ref_b[full])))
                    new=(r[:,1,3]==0.)&(r[:,2,3]>0.)
                    slot["surface_pairs"]={}
                    for label,mask in (("gap0",r[:,1,3]==0.),("fresh",new),("gap1",r[:,1,3]==1.)):
                        slot["surface_pairs"][label]=dict(numpy=pair_changes(ref_a[mask],cpu[mask]),
                                                          vulkan=pair_changes(ref_b[mask],vk[mask]))
            results[n][key]=slots
            print(key,n,[(v["max_rgb8"],v["over_limit"],v["fp16"]["rounded_rgb8_changed"])
                         for v in slots],flush=True)
    assert len(drivers)==1 and all(hashes[k]==v for k,v in inputs().items())
    return dict(phase="crown",seed=SEED,extra_seed=previous["extra_seed"],strength=3.,grouped=True,
                limit_rgb8=LIMIT,dark_seed=band.DARK_SEED,directions=band.DARK_GROUPS,
                histories=band.DARK_MODES,edge_seed=spectrum.EDGE_SEED,edge_gaps=spectrum.GAPS.tolist(),
                edge_centres=spectrum.COUNT,micro_seed=support.MICRO_SEED,micro_gaps=support.GAPS.tolist(),micro_centres=support.COUNT,
                lock_seed=old.LOCK_SEED,lock_gaps=old.GAPS.tolist(),lock_centres=old.COUNT,
                grove_seed=grove.GROVE_SEED,grove_gaps=grove.GAPS.tolist(),grove_centres=grove.COUNT,
                crown_seed=CROWN_SEED,crown_centres=COUNT,crown_levels=list(LEVELS),
                crown_ages=AGES.tolist(),crown_changes=CHANGES.tolist(),
                numpy=np.__version__,driver=drivers.pop(),compiler=subprocess.check_output(
                ["glslangValidator","--version"],text=True).splitlines()[0],sha256=hashes,
                results=results,summary={n:summarize(row)for n,row in results.items()})


if __name__=="__main__":
    if not __debug__:raise RuntimeError("Denetimler açık olmalı")
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--phase",choices=["crown"],default="crown")
    cli.parse_args()
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    with tempfile.TemporaryDirectory() as tmp:
        report=run(Path(tmp))
    OUT.write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    if report["driver"]!=DEVICE:sys.exit("Beklenen aygıt "+DEVICE)
    if any(row["overall"]["over_limit"]for row in report["summary"].values()):
        sys.exit("Kanal hatası 0,0001 RGB8 sınırını aştı")
    if any(num for record in report["results"].values() for key in (*BANKS,EXTRA)
           for slot in record[key] for label,num in slot["invariants"].items() if not label.endswith("channels")):
        sys.exit("Özdeşlik veya güven uçları koşulu sağlanmadı")
