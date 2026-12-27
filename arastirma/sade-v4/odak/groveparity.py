"""19. seri. Dokuz bankada grup içi piksel hesabını aynı girdilerle karşılaştır."""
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
import lockparity as old
import supportparity as support
import spectrumparity as spectrum
from spectrumparity import band
from parity import F32,HERE,ROOT,SEED,LIMIT,sha,compare
from residualparity import evaluate

NAMES=("reed","willow","larch","alder")
BANKS=(*old.BANKS,old.EXTRA)
EXTRA="grove"
STRATA=("root4","clip64","median","transport","micro")
GROVE_SEED=1908019
COUNT=5120
PREVIOUS="b175948c26b035b8f874b5cf29e2542ab36b9c8e0eb6f559534d98f684bd4031"
PIN="dc7fec3b9d6acca52cd1d43165b64b67d8bd0fcf0bd739baf037e1f7a0f8ee6e"
TRAIN="e2409a49cc85f8172ec7a9a3160536105559a7b78ed5914de20f67c77cce414a"
OUT=HERE/"evidence/parity_grove.json"
GAPS=np.array([0.,2.**-24,2.**-20,2.**-14,.001,.125,.25,*support.neighbours(.5),.75,.875,
               .999,1.-2.**-14,1.-2.**-24,1.],dtype=F32)


def grove_samples():
    rng=np.random.default_rng(GROVE_SEED)
    n=COUNT//len(STRATA)
    j=np.arange(n)
    rgb=np.zeros((COUNT,3,3),dtype=F32)
    root,clip,median,transport,micro=np.split(rgb,len(STRATA))
    # s ve b kök girdileri. 4z = ±1 geçişleri ve aralığın iki ucu.
    levels=np.array([0.,2.**-14,.125,*support.neighbours(.25),.5,.75,1.],F32)
    root[:,2]=levels[(j[:,None]+np.array([0,3,7]))%len(levels)]
    root[1::2]=1.-root[1::2]
    root[::3,1]=1.-root[::3,0]
    # s_clip64'te her iki eşik ve bitişik FP32 değerleri tam üretilir.
    z=np.array(support.neighbours(1./64.),F32)
    clip[:,2]=z[(j[:,None]+np.arange(3))%3]
    clip[1::2]=clip[1::2,::-1].copy()
    clip[:,1]=rng.random((n,3),dtype=F32)
    # s ortancası tekrar eden iki kanala eşit. İkinci katkıdaki minimumlar da eşitlenir.
    base=rng.integers(96,161,(n,3))/256.
    a=rng.integers(-31,32,(n,1))/256.
    b=rng.integers(1,31,(n,1))/256.
    s=a+np.column_stack((np.zeros(n),np.zeros(n),np.where(j%2,-.125,.125)))
    median[:,0]=base
    median[:,2]=base+s
    median[:,1]=median[:,2]-b*np.array([1.,-1.,1.])
    median[::8,1:]=median[::8,:1]
    order=np.array([[0,1,2],[1,2,0],[2,0,1],[2,1,0],[1,0,2],[0,2,1]])
    median[:]=np.take_along_axis(median,order[j%6,None,:],axis=-1)
    # İki katkı ters renk yönlerinde. Uçlarda onarılmış çiftin ortak kırpma payı daralır.
    transport[:,0]=rng.integers(48,209,(n,3))/256.
    transport[:,1]=transport[:,0]+rng.integers(1,46,(n,3))*np.array([1.,-1.,1.])/256.
    transport[:,2]=transport[:,1]-rng.integers(1,46,(n,3))*np.array([1.,-1.,1.])/256.
    transport[::2,2]=[0.,1.,0.]
    transport[:]=np.take_along_axis(transport,order[j%6,None,:],axis=-1)
    # Çok küçük katkılar. X=P=Q tanıklarında tüm faz ve güven değerlerinde özdeşlik sınanır.
    h=support.halfway()[(j[:,None]+np.array([0,85,170]))%255]
    micro[:,2]=h
    micro[:,:2]=h[:,None]+rng.choice([-1.,1.],(n,2,3))*rng.choice(
        [2.**-24,2.**-20,2.**-16,2.**-12,2.**-10],(n,2,3))
    micro[::4,:2]=h[::4,None]
    assert np.isfinite(rgb).all() and rgb.min()==0. and rgb.max()==1.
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
        delta=rng.choice([.499,.5,.501,1.,1.999,2.,2.001,6.],(COUNT,1))/255.
        past=now-rng.choice([-1.,1.],now.shape)*delta
        r[:,:,:,4,:3]=now[:,None,None]
        r[:,:,:,5,:3]=np.clip(past,-1.,1.).astype(np.float16)[:,None,None]
    return rows.reshape(2,-1,8,4)


def partitions():
    grid=np.arange(COUNT*len(GAPS)*2).reshape(COUNT,len(GAPS),2)
    return dict(gap={str(g):grid[:,i,:].ravel() for i,g in enumerate(GAPS)},
                history={k:grid[:,:,i].ravel() for i,k in enumerate(("disabled","enabled"))},
                regime={k:b.ravel()for k,b in zip(STRATA,np.split(grid,len(STRATA)),strict=True)})


def banks():
    yield from old.banks()
    yield EXTRA,grove_samples()


def prior_record():
    assert sha(old.OUT)==PREVIOUS
    assert sha(HERE/"lockparity.py")=="8e4d500da952682878e5a5a4a08a4d3769313680cb97e0dde13f2cd9a8bdccf5"
    assert sha(HERE/"test_lockparity.py")=="7bf22a8129f7b24d24ef3753dd62bb50744afdf0b0d2c6dc2f63f3da6076c5b4"
    doc=json.loads(old.OUT.read_text())
    assert doc["phase"]=="lock" and doc["sha256"][old.EXTRA]==old.PIN
    assert doc["lock_seed"]==old.LOCK_SEED and doc["lock_gaps"]==old.GAPS.tolist()
    assert doc["limit_rgb8"]==LIMIT==.0001 and doc["strength"]==3. and doc["grouped"] is True
    assert all(doc["sha256"][k]==h for k,h in old.inputs().items())
    return doc


def inputs():
    previous=prior_record()
    hashes=old.inputs()
    for k in ("test","candidate","shader"):
        del hashes[k]
    hashes["lock_record"]=PREVIOUS
    for key in ("grovemodel.py","groveplan.py","groveshader.py","groveparity.py","test_groveparity.py",
                "GROVE-PLAN.md","evidence/sparsegrey.json","evidence/lockfit.json"):
        hashes[key]=sha(HERE/key)
    assert hashes["evidence/sparsegrey.json"]==TRAIN
    fit=json.loads((HERE/"evidence/sparsegrey.json").read_text())
    assert fit["phase"]==0 and fit["tiles"]==96
    for k,h in fit["source"].items():
        assert sha(HERE/k)==h and hashes.setdefault(k,h)==h,k
    for k,key in (("test","groveparity.py"),("candidate","grovemodel.py"),("shader","groveshader.py")):
        hashes[k]=hashes[key]
    assert all(hashes[k]==previous["sha256"][k]for k in ("runner","base","reader","jointparity","bandparity"))
    return hashes

def compile_all(tmp):
    subprocess.run([sys.executable,"-B",HERE/"groveshader.py",tmp],cwd=ROOT,check=True)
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
    old.annotate(key,r,expected,actual,score)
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
    return dict(**old.summarize(row),grove=band.subtotals(row[EXTRA]),
                overall=band.subtotals([s for k in (*BANKS,EXTRA) for s in row[k]]))


def run(tmp):
    hashes=inputs()
    previous=prior_record()
    import grovemodel as model
    exe,results=compile_all(tmp)
    drivers=set()
    for key,rows in banks():
        rows.setflags(write=False)
        path=tmp/"samples.bin"
        rows.tofile(path)
        hashes[key]=sha(path)
        assert hashes[key]==(PIN if key==EXTRA else previous["sha256"][key]),key
        expected=[reference(model,key,s,r)for s,r in enumerate(rows)]
        zero=rows[:,:,1,3]==0.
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
                if key==EXTRA:
                    grid=vk.reshape(COUNT,len(GAPS),2,3)
                    cpugrid=cpu.reshape(grid.shape)
                    for tag,arr in (("numpy",cpugrid),("vulkan",grid)):
                        entry["no_trust_"+tag]=int(np.count_nonzero(arr[:,-1,0]!=arr[:,-1,1]))
                if n in NAMES[::2]:
                    pairs[s]=(cpu[zero[s]],vk[zero[s]])
                else:
                    ref_a,ref_b=pairs[s]
                    entry.update(full_channels=ref_a.size,
                                 full_numpy=int(np.count_nonzero(cpu[zero[s]]!=ref_a)),
                                 full_vulkan=int(np.count_nonzero(vk[zero[s]]!=ref_b)))
            results[n][key]=slots
            print(key,n,[(v["max_rgb8"],v["over_limit"],v["fp16"]["rounded_rgb8_changed"])
                         for v in slots],flush=True)
    assert len(drivers)==1 and all(hashes[k]==v for k,v in inputs().items())
    return dict(phase="grove",seed=SEED,extra_seed=previous["extra_seed"],strength=3.,grouped=True,
                limit_rgb8=LIMIT,dark_seed=band.DARK_SEED,directions=band.DARK_GROUPS,
                histories=band.DARK_MODES,edge_seed=spectrum.EDGE_SEED,edge_gaps=spectrum.GAPS.tolist(),
                edge_centres=spectrum.COUNT,micro_seed=support.MICRO_SEED,micro_gaps=support.GAPS.tolist(),micro_centres=support.COUNT,
                lock_seed=old.LOCK_SEED,lock_gaps=old.GAPS.tolist(),lock_centres=old.COUNT,
                grove_seed=GROVE_SEED,grove_gaps=GAPS.tolist(),grove_centres=COUNT,
                numpy=np.__version__,driver=drivers.pop(),compiler=subprocess.check_output(
                ["glslangValidator","--version"],text=True).splitlines()[0],sha256=hashes,
                results=results,summary={n:summarize(row)for n,row in results.items()})


if __name__=="__main__":
    if not __debug__:raise RuntimeError("Denetimler açık olmalı")
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--phase",choices=["grove"],default="grove")
    cli.parse_args()
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    with tempfile.TemporaryDirectory() as tmp:
        report=run(Path(tmp))
    OUT.write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    if any(row["overall"]["over_limit"]for row in report["summary"].values()):
        sys.exit("Kanal hatası 0,0001 RGB8 sınırını aştı")
    if any(num for record in report["results"].values() for key in (*BANKS,EXTRA)
           for slot in record[key] for label,num in slot["invariants"].items() if not label.endswith("channels")):
        sys.exit("Özdeşlik veya güven uçları koşulu sağlanmadı")
