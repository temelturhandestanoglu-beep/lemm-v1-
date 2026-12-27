"""Tonal ret kaydına dokunmadan aynı girdilerle iki işlem sırası deneyi."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.dont_write_bytecode=True
for v in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[v]="1"
import numpy as np
import tonalparity as test
from parity import HERE,ROOT,LIMIT,SEED,F32,sha

BASE=HERE/"evidence/parity_tonal.json"
ORIGINAL="ed0156e8c2f41c0c9811d0d981fe45464cc05ae5fad9daad3542292b4cc8cc44"
CASES=("original","mean_v","mean_v_relief")


def variants(source,name):
    yield source
    before="dot(v,vec3(1./3.))"
    after="(((v.r+v.g)+v.b)/3.)"
    assert source.count(before)>0 and source.count(before)==source.count("tone+=vec3(")
    source=source.replace(before,after)
    yield source
    if name in ("vellum","agate"):
        start=source.index("    d+=1.*",source.index("vec3 v4_picture("))
        end=source.index("    float lum=",start)
        assert source[start:end].count("    d+=")==6
        weights=test.model.base
        assert len(weights)==12
        body=[]
        for i,term in enumerate(("s","t","day*s","day*t","h","day*h")):
            a,b=weights[2*i:2*i+2]
            body.append(f"    {{ vec3 v={term}; d+={a}*v; d+=vec3({b}*{after}); }}\n")
        source=source[:start]+"".join(body)+source[end:]
    yield source


def encode(x):
    return np.rint(x.astype(np.float16).astype(float)*255.)


def run(tmp):
    assert sha(BASE)==ORIGINAL
    prior=json.loads(BASE.read_text())
    assert test.inputs()=={k:v for k,v in prior["sha256"].items() if k not in test.BANKS}
    assert LIMIT==prior["limit_rgb8"]==.0001 and SEED==prior["seed"]
    hashes=dict(test=sha(Path(__file__)),original=ORIGINAL,**{"tonalparity.py":sha(HERE/"tonalparity.py")})
    subprocess.run([sys.executable,"-B",HERE/"tonalshader.py",tmp],cwd=ROOT,check=True)
    inc=os.environ.get("LEMMYLEVNI_VULKAN_HEADERS","/usr/include")
    exe=tmp/"parity"
    subprocess.run(["g++","-std=c++20","-I",inc,HERE/"parity.cpp","-l:libvulkan.so.1","-o",exe],check=True)
    compiler=subprocess.check_output(["glslangValidator","--version"],text=True).splitlines()[0]
    assert compiler==prior["compiler"]
    results={k:{} for k in CASES}
    for n in test.NAMES:
        clean=tmp/(n+"_clean.comp")
        assert sha(clean)==prior["results"][n]["clean"]
        for k,src in zip(CASES,variants(clean.read_text(),n),strict=True):
            raw,glsl,spv=(tmp/(k+n+ending) for ending in (".full.comp",".comp",".spv"))
            raw.write_text(src)
            glsl.write_text(test.joint.extract(src))
            subprocess.run(["glslangValidator","-V","--target-env","vulkan1.3",glsl,"-o",spv],check=True)
            subprocess.run(["spirv-val","--target-env","vulkan1.3",spv],check=True)
            row=results[k][n]=dict(clean=sha(raw),kernel=sha(glsl),spirv=sha(spv))
            if k=="original":
                assert all(v==prior["results"][n][key]for key,v in row.items())
            if k=="mean_v_relief" and n in ("timbre","ochre"):
                assert row==results["mean_v"][n]
    for tag,(key,rows) in zip(test.BANKS,test.joint.banks(),strict=True):
        assert tag==key
        file=tmp/"data.bin"
        rows.tofile(file)
        hashes[key]=sha(file)
        assert hashes[key]==prior["sha256"][key]
        expected=[test.reference(key,s,r)for s,r in enumerate(rows)]
        for n in test.NAMES:
            for k in CASES:
                path=tmp/"out.bin"
                slots,driver=test.evaluate(exe,tmp/(k+n+".spv"),file,path,rows,[v[n]for v in expected])
                assert driver==prior["driver"]
                actual=np.fromfile(path,dtype=F32).reshape(rows.shape)[:,:,3,:3]
                if k=="original":base=encode(actual)
                for s,v in enumerate(slots):
                    error=abs(actual[s].astype(float)-expected[s][n])*255.
                    v["failed_channels"]=np.argwhere(error>LIMIT).tolist()
                    if k=="original":
                        old=prior["results"][n][key][s]
                        assert all(value==old[field]for field,value in v.items()if field!="worst")
                        assert all(value==old["worst"][field]for field,value in v["worst"].items())
                    step=abs(encode(actual[s])-base[s])
                    v["rgb8_vs_original"]=dict(changed=int(np.count_nonzero(step)),maximum=int(step.max()))
                results[k][n][key]=slots
        print(key,"done",flush=True)
    summary={}
    for k,methods in results.items():
        summary[k]={}
        for n,r in methods.items():
            all_slots=[v for key in test.BANKS for v in r[key]]
            summary[k][n]=dict(channels=sum(v["channels"]for v in all_slots),
                max_rgb8=max(v["max_rgb8"]for v in all_slots),
                over_limit=sum(v["over_limit"]for v in all_slots),
                fp16_changed=sum(v["fp16"]["changed"]for v in all_slots),
                rgb8_changed=sum(v["fp16"]["rounded_rgb8_changed"]for v in all_slots),
                rgb8_max=max(v["fp16"]["rounded_rgb8_max"]for v in all_slots),
                rgb8_vs_original=sum(v["rgb8_vs_original"]["changed"]for v in all_slots))
        print(k,summary[k],flush=True)
    assert sha(BASE)==ORIGINAL and sha(Path(__file__))==hashes["test"]
    assert all(prior["sha256"][key]==value for key,value in test.inputs().items())
    return dict(scope="Arithmetic diagnostics only, original rejection preserved",seed=SEED,
                extra_seed=prior["extra_seed"],strength=3.,grouped=True,limit_rgb8=LIMIT,
                driver=prior["driver"],compiler=compiler,numpy=np.__version__,sha256=hashes,
                summary=summary,results=results)


if __name__=="__main__":
    if not __debug__:raise RuntimeError("Denetimler açık olmalı")
    with tempfile.TemporaryDirectory() as tmp:
        result=run(Path(tmp))
    (HERE/"evidence/tonalarithmetic.json").write_text(json.dumps(result,indent=1,allow_nan=False)+"\n")
