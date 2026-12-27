"""Geçici Vulkan kopyaları ile terim sırasının etkisi. Özgün model değişmez."""
from pathlib import Path
import os
import sys
import json
import re
import tempfile
import subprocess
for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","LP_NUM_THREADS"):
    os.environ[key]="1"
import numpy as np
import bandparity as bp
from parity import HERE,ROOT,LIMIT,sha
from bandprecision import SRC,SHA

MODES=("original","paired","balanced")
TERM=re.compile(r"^    \{ vec3 v=(.+?); tone\+=(.+?); tone\+=(.+?); \}$",re.M)


def variant(code,order):
    if order=="original":
        return code
    terms=list(TERM.finditer(code))
    assert len(terms)==22 and code.count("tone+=")==44
    assert all(a.end()+1==b.start() for a,b in zip(terms,terms[1:]))
    prefix=code[:terms[0].start()]
    suffix=code[terms[-1].end():]
    lines=[]
    names=[]
    for i,m in enumerate(terms):
        v,a,b=m.groups()
        if order=="paired":
            lines.append(f"    {{ vec3 v={v}; tone+=({a}+{b}); }}")
        else:
            assert order=="balanced"
            key=f"partB{i}"
            names.append(key)
            lines.append(f"    vec3 {key}; {{ vec3 v={v}; {key}={a}+{b}; }}")
    if order=="balanced":
        def tree(v):
            if len(v)==1:
                return v[0]
            mid=len(v)//2
            return "("+tree(v[:mid])+"+"+tree(v[mid:])+")"
        lines.append("    tone="+tree(names)+";")
    return prefix+"\n".join(lines)+suffix


def compile_all(tmp,old):
    subprocess.run([sys.executable,"-B",HERE/"bandshader.py",tmp],cwd=ROOT,check=True)
    exe=tmp/"runner"
    inc=os.environ.get("LEMMYLEVNI_VULKAN_HEADERS","/usr/include")
    subprocess.run(["g++","-std=c++20","-I",inc,HERE/"parity.cpp","-l:libvulkan.so.1","-o",exe],check=True)
    kernels={}
    for name in bp.NAMES:
        clean=tmp/(name+"_clean.comp")
        original=bp.joint.extract(clean.read_text())
        ref=old["results"][name]
        assert sha(clean)==ref["clean"]
        kernels[name]={}
        for mode in MODES:
            src=tmp/(name+mode+".comp")
            spv=tmp/(name+mode+".spv")
            src.write_text(variant(original,mode))
            subprocess.run(["glslangValidator","-V","--target-env","vulkan1.3",src,"-o",spv],check=True)
            subprocess.run(["spirv-val","--target-env","vulkan1.3",spv],check=True)
            if mode=="original":
                assert sha(src)==ref["kernel"] and sha(spv)==ref["spirv"]
            kernels[name][mode]=dict(kernel=sha(src),spirv=sha(spv))
        assert len({r["spirv"] for r in kernels[name].values()})==3
    return exe,kernels


def cpu(rows,dtype):
    result=[]
    for s,r in enumerate(rows):
        r=r.astype(dtype)
        out=bp.model.pic(*[r[:,i,:3] for i in range(3)],slot=s,raw=r[:,4,:3],past=r[:,5,:3],
            gap=r[:,1,3:4],age=r[:,2,3:4],usable=r[:,6,3:4]>=0.,change=r[:,7,:1])
        assert all(v.dtype==dtype and np.isfinite(v).all() and v.min()>=0. and v.max()<=1.
                   for v in out.values())
        result.append(out)
    return result


def codes(x):
    return np.rint(x.astype(np.float16).astype(float)*255.).astype(np.int16)


def score(ref,actual,orig):
    diff=np.abs(ref.astype(float)-actual)*255.
    i,c=np.unravel_index(np.argmax(diff),diff.shape)
    a,b,o=map(codes,(ref,actual,orig))
    new=b!=a
    old=o!=a
    bad=diff>LIMIT
    was=np.abs(ref.astype(float)-orig)*255.>LIMIT
    count=lambda x:int(np.count_nonzero(x))
    return dict(channels=diff.size,max_rgb8=float(diff.max()),sum_squared=float((diff*diff).sum()),
        worst=[int(i),int(c),float(ref[i,c]),float(actual[i,c])],
        over_limit=count(bad),over_new=count(bad&~was),over_fixed=count(~bad&was),
        failed_channels=np.argwhere(bad).tolist(),rgb8=count(new),rgb8_max=int(abs(b-a).max()),
        rgb8_new=count(new&~old),rgb8_fixed=count(~new&old),rgb8_persist=count(old&new),
        rgb8_events=[[int(j),int(k),int(a[j,k]),int(o[j,k]),int(b[j,k])]
                     for j,k in np.argwhere(new|old)])


def total(items):
    agg={k:sum(x[k]for x in items)for k in ("channels","over_limit","over_new","over_fixed",
                                               "rgb8","rgb8_new","rgb8_fixed","rgb8_persist")}
    agg.update(max_rgb8=max(x["max_rgb8"]for x in items),rgb8_max=max(x["rgb8_max"]for x in items),
               rms_rgb8=(sum(x["sum_squared"]for x in items)/agg["channels"])**.5)
    return agg


def run(tmp):
    assert sha(SRC)==SHA
    record=json.loads(SRC.read_text())
    hashes=bp.inputs()
    assert all(record["sha256"][k]==v for k,v in hashes.items())
    assert record["limit_rgb8"]==LIMIT==.0001
    exe,kernels=compile_all(tmp,record)
    results={name:{} for name in bp.NAMES}
    for key,rows in bp.banks():
        data,out=tmp/"in.bin",tmp/"out.bin"
        rows.tofile(data)
        assert sha(data)==record["sha256"][key]
        hashes[key]=sha(data)
        cpu32=cpu(rows,np.float32)
        cpu64=cpu(rows,np.float64)
        for name in bp.NAMES:
            samples=results[name][key]={}
            expected=[v[name] for v in cpu32]
            for mode in MODES:
                slots,driver=bp.evaluate(exe,tmp/(name+mode+".spv"),data,out,rows,expected)
                assert driver==record["driver"]
                vk=np.fromfile(out,dtype=np.float32).reshape(rows.shape)[:,:,3,:3].copy()
                if mode=="original":
                    original=vk
                table=samples[mode]={}
                for s,check in enumerate(slots):
                    if mode=="original":
                        ref=record["results"][name][key][s]
                        for k in ("channels","pixels","max_rgb8","over_limit","fp16"):
                            assert check[k]==ref[k]
                        assert all(ref["worst"][k]==v for k,v in check["worst"].items())
                    refs=dict(numpy32=expected[s],numpy64=cpu64[s][name],original=original[s])
                    for label,ref in refs.items():
                        row=score(ref,vk[s],original[s])
                        table.setdefault(label,[]).append(row)
                        if label=="numpy32":
                            assert row["over_limit"]==check["over_limit"] and row["max_rgb8"]==check["max_rgb8"]
                            assert row["rgb8"]==check["fp16"]["rounded_rgb8_changed"]
                            if mode=="original":
                                assert row["failed_channels"]==record["results"][name][key][s]["failed_channels"]
                if mode=="original":
                    table["cpu32_vs_cpu64"]=[score(cpu64[s][name],expected[s],expected[s])for s in (0,1)]
            print(key,name,flush=True)
    summary={}
    for name,group in results.items():
        assert tuple(group)==bp.BANKS
        summary[name]={mode:{label:total([slot for bank in group.values() for slot in bank[mode][label]])
                                 for label in group["slots"][mode]}for mode in MODES}
        for mode,tab in summary[name].items():
            for label,score1 in tab.items():
                score0=summary[name]["original"][label]
                for field in ("over","rgb8"):
                    k="over_limit" if field=="over" else field
                    assert score1[k]==score0[k]+score1[field+"_new"]-score1[field+"_fixed"]
    assert sha(SRC)==SHA and all(hashes[k]==v for k,v in bp.inputs().items())
    return dict(scope="Geçici toplama sırası tanısı, asıl kabulü değiştirmez",driver=driver,
        numpy=np.__version__,compiler=subprocess.check_output(["glslangValidator","--version"],text=True).splitlines()[0],
        strength=3.,limit_rgb8=LIMIT,sha256=dict(test=sha(Path(__file__)),bandprecision=sha(HERE/"bandprecision.py"),
        parity_band=SHA,inputs=hashes),kernels=kernels,summary=summary,results=results)


if __name__=="__main__":
    if not __debug__:raise RuntimeError("Denetimler açık olmalı")
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    with tempfile.TemporaryDirectory() as tmp:
        report=run(Path(tmp))
    (HERE/"evidence/order_band.json").write_text(json.dumps(report,indent=1,allow_nan=False)+"\n")
