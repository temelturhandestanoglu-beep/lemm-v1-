"""Dört sabit banka ve bir düşük genlik bankası ile bant hesabı, güç 3,00."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
for v in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","LP_NUM_THREADS"):
    os.environ[v]="1"
import numpy as np
import bandmodel as model
import flowparity as previous
import tonalparity as tonal_test
import jointparity as joint
from parity import F32,HERE,LIMIT,ROOT,SEED,sha,compare
from residualparity import evaluate

NAMES = ("sector","canal","ellipse","quartz")
BANKS = ("slots","measured","independent_raw","disabled","dark_motion")
DARK_SEED=1243709
DARK_GROUPS=("independent","converging","turning")
DARK_MODES=("neutral","open","partial","disabled")
N=8192


def dark_samples():
    """Bütün yöntemlere aynı X, P ve üç ikinci adım. Renk sınırında kırpma yok."""
    rng=np.random.default_rng(DARK_SEED)
    size=8*N
    def unit():
        z=rng.standard_normal((size,3))
        return z/np.linalg.norm(z,axis=1,keepdims=True)
    def distance():
        return rng.choice([1./64.,.125,.25,.5,1.,1.5,2.,3.,4.,6.],size=(size,1))

    x=rng.integers(0,49,size=(size,3))
    direction=unit()
    a=direction*distance()
    p=x+a
    b=unit()*distance()
    small=a*rng.choice([.0625,.25,.5,.75,.9375],size=(size,1))
    orth=np.cross(direction,unit())
    orth/=np.linalg.norm(orth,axis=1,keepdims=True)
    angle=np.deg2rad(rng.choice([100.,120.,150.,180.],size=(size,1)))
    turn=(direction*np.cos(angle)+orth*np.sin(angle))*distance()
    keep=(np.ptp(x,axis=-1)>=8)&((x@[.25,.5,.25])<=.105*255.)
    for image in (p,p+b,p+small,p+turn):
        keep&=(image>=0.).all(-1)&(image<=255.).all(-1)
    ids=np.flatnonzero(keep)[:N]
    assert len(ids)==N
    x,p=x[ids],p[ids]
    q=np.stack([p+v[ids] for v in (b,small,turn)],axis=1)
    # Sıra: ortak başlangıç, yön, geçmiş koşulu. Yön başına dört eşlenik sıra.
    tiles=np.zeros((N,3,4,8,4),dtype=np.float32)
    tiles[:,:,:,0,:3]=x[:,None,None,:]/255.
    tiles[:,:,:,1,:3]=p[:,None,None,:]/255.
    tiles[:,:,:,2,:3]=q[:,:,None,:]/255.
    tiles[:,:,:,3,:]=np.nan
    tiles[:,:,:,7,0]=np.asarray([-1.,3./255.,1.5/255.,-1.])
    tiles[:,:,:,2,3]=[0.,0.,.25,0.]
    tiles[:,:,3,1,3]=np.asarray([0.,.25,.5,1.])[np.arange(N)%4,None]
    tiles[:,:,3,6,3]=-1.
    rows=np.repeat(tiles[None],2,axis=0)
    for s,r in enumerate(rows):
        r[:,:,:,0,3]=s
        raw=r[:,:,:,s+1,:3]-r[:,:,:,s,:3]
        r[:,:,:,4,:3]=raw.astype(np.float16)
        offset=rng.uniform(-1.,1.,size=(N,1,1,3))*rng.choice([.5,1.,2.,4.,6.],size=(N,1,1,1))/255.
        r[:,:,:,5,:3]=(r[:,:,:,4,:3]-offset).astype(np.float16)
        r[:,:,0,5,:3]=r[:,:,0,4,:3]
    a,b=[(tiles[:,:,0,j+1,:3].astype(float)-tiles[:,:,0,j,:3])*255. for j in (0,1)]
    length=lambda v:np.linalg.norm(v,axis=-1)
    assert np.all((length(a)>0)&(length(a)<=6.00001))
    assert np.all((length(b)>0)&(length(b)<=6.00001))
    dot=(a*b).sum(-1)
    assert np.all((dot[:,1]>0)&(length(b)[:,1]<length(a)[:,1]))
    assert np.all(dot[:,2]<0.)
    return rows.reshape(2,-1,8,4)


DARK_HASH="4233c09b5c5fb82dc6d2e9512291a9b4fe333f8530b67d4b1a2b7ea873ea2c63"


def banks():
    yield from joint.banks()
    yield BANKS[-1],dark_samples()


def inputs():
    hashes=previous.inputs()
    for key,name in (("test","flowparity"),("candidate","flowmodel"),("shader","flowshader")):
        hashes[name]=hashes.pop(key)
    assert hashes.pop("features")==hashes["tonaltrain"]
    files=dict(test=Path(__file__),candidate=HERE/"bandmodel.py",shader=HERE/"bandshader.py",
               bandplan=HERE/"bandplan.py",
               bandfit=HERE/"bandfit.py",bandbasis=HERE/"bandbasis.py",features=HERE/"bandbasis.py",
               flow_record=HERE/"evidence/parity_flow.json")
    files["evidence/bandfit.json"]=HERE/"evidence/bandfit.json"
    assert not hashes.keys() & files.keys()
    hashes.update({key:sha(path) for key,path in files.items()})
    fit=json.loads(files["evidence/bandfit.json"].read_text())
    assert fit["phase"]==0 and fit["tiles"]==96
    for path,value in fit["inputs"].items():
        assert sha(HERE/path)==value, path
        assert hashes.setdefault(path,value)==value
    assert hashes["shader"]==sha(HERE/"bandshader.py") and hashes["shader_parent"]==sha(HERE/"shader.py")
    return hashes


def subtotals(scores):
    return dict(channels=sum(s["channels"] for s in scores),
                over_limit=sum(s["over_limit"] for s in scores),
                max_rgb8=max(s["max_rgb8"] for s in scores),
                fp16_changed=sum(s["fp16"]["changed"] for s in scores),
                fp16_tie=sum(s["fp16"]["changed_at_tie"] for s in scores),
                rgb8_changed=sum(s["fp16"]["rounded_rgb8_changed"] for s in scores),
                rgb8_max=max(s["fp16"]["rounded_rgb8_max"] for s in scores))


def by_group(rows,expected,actual,score):
    block=np.arange(len(rows)).reshape(N,3,4)
    for key,labels,indices in (("direction",DARK_GROUPS,block.transpose(1,0,2)),
                               ("history",DARK_MODES,block.transpose(2,0,1))):
        subs=[]
        for part in indices:
            idx=part.ravel()
            subs.append(compare(rows[idx],expected[idx],actual[idx]))
        assert subtotals(subs)==subtotals([score])
        score[key]={name:subtotals([v])for name,v in zip(labels,subs,strict=True)}


def reference(key,slot,r):
    x,p,q = (r[:,i,:3] for i in range(3))
    args = dict(slot=slot,raw=r[:,4,:3],past=r[:,5,:3],gap=r[:,1,3:4],age=r[:,2,3:4],
                usable=r[:,6,3:4]>=0.,change=r[:,7,:1])
    values = model.pic(x,p,q,**args)
    assert tuple(values)==NAMES and all(v.dtype==F32 for v in values.values())
    if key=="measured":
        unknown=model.pic(x,p,q,**{**args,"change":-1.})
        for name in NAMES:
            assert not np.array_equal(values[name],unknown[name]), (name,slot)
    if key=="disabled":
        neutral=model.pic(x,p,q,**{**args,"past":args["raw"],"usable":True})
        for name in NAMES:
            np.testing.assert_array_equal(values[name],neutral[name])
    return values


def run(tmp):
    hashes=inputs()
    assert hashes["tonal_record"]=="ed0156e8c2f41c0c9811d0d981fe45464cc05ae5fad9daad3542292b4cc8cc44"
    tonal=json.loads((HERE/"evidence/parity_tonal.json").read_text())
    assert hashes["flow_record"]=="b0e0b3ce02a3be200fa20267f3099218546c98f4d428537d074da563755ec38b"
    flow=json.loads((HERE/"evidence/parity_flow.json").read_text())
    assert BANKS[:4]==previous.BANKS==tonal_test.BANKS
    assert all(flow["sha256"][k]==v for k,v in previous.inputs().items())
    assert all(tonal["sha256"][k]==v for k,v in tonal_test.inputs().items())
    prior=json.loads((HERE/"evidence/parity_jointfit.json").read_text())
    assert hashes["prior"]=="9b09e4a173052971e8261980eab7090668c72332e3fef39fda888afe21e49d0f"
    for key,side in (("jointparity","test"),("jointmodel","candidate"),("jointshader","shader"),
                     ("jointfit","features"),("runner","runner"),("base","base"),("reader","reader"),
                     ("limit","limit"),("echo","echo")):
        assert hashes[key]==prior["sha256"][side]
    assert LIMIT==prior["limit_rgb8"]==.0001 and SEED==prior["seed"]
    subprocess.run([sys.executable,"-B",HERE/"bandshader.py",tmp],cwd=ROOT,check=True)
    exe=tmp/"parity"
    inc=os.environ.get("LEMMYLEVNI_VULKAN_HEADERS","/usr/include")
    subprocess.run(["g++","-std=c++20","-I",inc,HERE/"parity.cpp","-l:libvulkan.so.1","-o",exe],check=True)
    results={}
    for name in NAMES:
        clean=tmp/(name+"_clean.comp")
        glsl,spv=tmp/(name+".comp"),tmp/(name+".spv")
        glsl.write_text(joint.extract(clean.read_text()))
        subprocess.run(["glslangValidator","-V","--target-env","vulkan1.3",glsl,"-o",spv],check=True)
        subprocess.run(["spirv-val","--target-env","vulkan1.3",spv],check=True)
        results[name]=dict(clean=sha(clean),kernel=sha(glsl),spirv=sha(spv))
    drivers=set()
    for bank,(key,rows) in zip(BANKS,banks(),strict=True):
        assert key==bank
        data=tmp/"samples.bin"
        rows.tofile(data)
        hashes[key]=sha(data)
        if key==BANKS[-1]:
            assert hashes[key]==DARK_HASH
        else:
            assert hashes[key]==prior["sha256"][key]==tonal["sha256"][key]==flow["sha256"][key]
        expected=[reference(key,s,r) for s,r in enumerate(rows)]
        for name in NAMES:
            out=tmp/"out.bin"
            slots,driver=evaluate(exe,tmp/(name+".spv"),data,out,rows,[v[name] for v in expected])
            drivers.add(driver)
            results[name][key]=slots
            actual=np.fromfile(out,dtype=F32).reshape(rows.shape)
            for slot,score in enumerate(slots):
                row=rows[slot,score["worst"]["index"]]
                score["worst"].update(raw=row[4,:3].tolist(),past=row[5,:3].tolist(),
                    age=float(row[2,3]),change=float(row[7,0]),usable=bool(row[6,3]>=0.))
                diff=abs(actual[slot,:,3,:3].astype(float)-expected[slot][name])*255.
                assert np.count_nonzero(diff>LIMIT)==score["over_limit"]
                score["failed_channels"]=np.argwhere(diff>LIMIT).tolist()
                if key==BANKS[-1]:
                    by_group(rows[slot],expected[slot][name],actual[slot,:,3,:3],score)
            print(key,name,[(v["max_rgb8"],v["over_limit"],v["fp16"]["rounded_rgb8_changed"])
                            for v in slots],flush=True)
    assert len(drivers)==1 and all(hashes[k]==v for k,v in inputs().items())
    summary={}
    for name,row in results.items():
        old=[v for key in BANKS[:4] for v in row[key]]
        new=row[BANKS[-1]]
        summary[name]=dict(common=subtotals(old),dark_motion=subtotals(new),all=subtotals(old+new))
    return dict(seed=SEED,extra_seed=prior["extra_seed"],strength=3.,grouped=True,limit_rgb8=LIMIT,
                dark_seed=DARK_SEED,directions=DARK_GROUPS,histories=DARK_MODES,summary=summary,
                numpy=np.__version__,driver=drivers.pop(),compiler=subprocess.check_output(
                ["glslangValidator","--version"],text=True).splitlines()[0],sha256=hashes,results=results)


if __name__=="__main__":
    if not __debug__:raise RuntimeError("Denetimler açık olmalı")
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    with tempfile.TemporaryDirectory() as tmp:
        report=run(Path(tmp))
    (HERE/"evidence/parity_band.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    if any(s["over_limit"] for r in report["results"].values() for k in BANKS for s in r[k]):
        sys.exit("Kanal hatası 0,0001 RGB8 sınırını aştı")
