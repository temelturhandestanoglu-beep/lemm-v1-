"""Dört dondurulmuş Jointfit bankasında Flow grup hesabı, güç 3,00."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
for v in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[v]="1"
os.environ["LP_NUM_THREADS"]="1"
import numpy as np
import flowmodel as model
import tonalparity as previous
import jointparity as joint
from parity import F32,HERE,LIMIT,ROOT,SEED,sha
from residualparity import evaluate

NAMES = ("drift","traverse","axial","margin")
BANKS = ("slots","measured","independent_raw","disabled")


def inputs():
    # Önceki aday, test ve üretici ayrı anahtarlarda korunur.
    hashes=previous.inputs()
    for key,name in (("test","tonalparity"),("candidate","tonalmodel"),("shader","tonalshader")):
        hashes[name]=hashes.pop(key)
    files=dict(test=Path(__file__),candidate=HERE/"flowmodel.py",shader=HERE/"flowshader.py",
               agreementfit=HERE/"agreementfit.py",transportfit=HERE/"transportfit.py",
               tonaltrain=HERE/"tonaltrain.py",tonal_record=HERE/"evidence/parity_tonal.json",
               il=ROOT/"third_party/mochizuki/windows/shaders/renodx-fast/il.comp")
    parents={"izlek":"shader","eksen":"ridge flex model center shader",
             "omuz":"combined temporal spatial main","yuvarlak":"fifth fourth third second make",
             "ayrim":"fourth third second make","bagimsiz":"fourth third second make"}
    for folder,stems in parents.items():
        for stem in stems.split():
            name=f"../{folder}/{stem}.py"
            files[name]=HERE/name
    for name in ("../eksen/evidence/fit.json","../eksen/evidence/joint.json",
                 "evidence/agreementfit.json","evidence/transportfit.json"):
        files[name]=HERE/name
    assert not files.keys() & hashes.keys()
    hashes.update({key:sha(path) for key,path in files.items()})
    for label in ("agreementfit","transportfit"):
        fit=json.loads((HERE/"evidence"/(label+".json")).read_text())
        assert fit["phase"]==0 and fit["tiles"]==96
        for path,value in fit["inputs"].items():
            assert sha(HERE/path)==value, path
            hashes.setdefault(path,value)
    assert hashes["shader"]==sha(HERE/"flowshader.py")
    assert hashes["shader_parent"]==sha(HERE/"shader.py")
    return hashes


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
    assert BANKS==previous.BANKS
    assert all(tonal["sha256"][k]==v for k,v in previous.inputs().items())
    prior=json.loads((HERE/"evidence/parity_jointfit.json").read_text())
    assert hashes["prior"]=="9b09e4a173052971e8261980eab7090668c72332e3fef39fda888afe21e49d0f"
    for key,side in (("jointparity","test"),("jointmodel","candidate"),("jointshader","shader"),
                     ("jointfit","features"),("runner","runner"),("base","base"),("reader","reader"),
                     ("limit","limit"),("echo","echo")):
        assert hashes[key]==prior["sha256"][side]
    assert LIMIT==prior["limit_rgb8"]==.0001 and SEED==prior["seed"]
    subprocess.run([sys.executable,"-B",HERE/"flowshader.py",tmp],cwd=ROOT,check=True)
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
    for bank,(key,rows) in zip(BANKS,joint.banks(),strict=True):
        assert key==bank
        data=tmp/"samples.bin"
        rows.tofile(data)
        hashes[key]=sha(data)
        assert hashes[key]==prior["sha256"][key]==tonal["sha256"][key]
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
            print(key,name,[(v["max_rgb8"],v["over_limit"],v["fp16"]["rounded_rgb8_changed"])
                            for v in slots],flush=True)
    assert len(drivers)==1 and all(hashes[k]==v for k,v in inputs().items())
    return dict(seed=SEED,extra_seed=prior["extra_seed"],strength=3.,grouped=True,limit_rgb8=LIMIT,
                numpy=np.__version__,driver=drivers.pop(),compiler=subprocess.check_output(
                ["glslangValidator","--version"],text=True).splitlines()[0],sha256=hashes,results=results)


if __name__=="__main__":
    if not __debug__:raise RuntimeError("Denetimler açık olmalı")
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    with tempfile.TemporaryDirectory() as tmp:
        report=run(Path(tmp))
    (HERE/"evidence/parity_flow.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    if any(s["over_limit"] for r in report["results"].values() for k in BANKS for s in r[k]):
        sys.exit("Kanal hatası 0,0001 RGB8 sınırını aştı")
