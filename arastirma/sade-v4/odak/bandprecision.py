"""Ellipse sınır aşımı. Tek gri örnek, sabit katsayılar, gösterim dışı tanı."""
from pathlib import Path
import os
import sys
import json
import subprocess
import ctypes
import tempfile
import re
for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","LP_NUM_THREADS"):
    os.environ[key]="1"
import numpy as np
import bandparity as test
from parity import HERE, ROOT, sha
import bandmodel as m

SRC=HERE/"evidence/parity_band.json"
SHA="98610dd5a08343ac5e4ccc97aa3f614239b3e4e0de905d1184cb1ae93123964a"
SIGNALS=("s","t","bend*s","shear","noise*s","noise*t","gain*s","gain*t","density*s",
         "density*t","fraction*s","fraction*t","chroma*s","chroma*t","same*s","same*t",
         "abs(s)","abs(t)","density*abs(s)","gain*abs(s)","cone","s*support*support")
WEIGHTS=m.plans["ellipse"]["weights"]
fmaf=ctypes.CDLL("libm.so.6").fmaf
fmaf.restype=ctypes.c_float
fmaf.argtypes=(ctypes.c_float,)*3


def scalar(a):
    return float(np.asarray(a).flat[0])


def sample():
    # İlk kayıtta hata veren gerçek tampon satırı, ikinci faz.
    for key,r in test.banks():
        if key=="disabled":
            return r[1,72558].copy()
    raise ValueError("Örnek bulunamadı")


def trace_cpu(r,dtype,mode):
    x,p,q=(r[i,:3][None].astype(dtype) for i in range(3))
    gap=dtype(r[1,3])
    s,t=q-x,(q-p)-(p-x)
    values=list(m.basis["features"](x,s,t))
    g,base=m.basis["anchors"](x,s,t)["hue"]
    running=dtype(0.)
    pairs=[]
    for j,(w,v) in enumerate(zip(WEIGHTS,values,strict=True)):
        if mode=="fma":
            running=dtype(fmaf(w,scalar(v),float(running)))
        elif mode=="pair":
            if j%2:
                running=running+(WEIGHTS[j-1]*values[j-1]+w*v)
        else:
            running=running+w*v
        if j%2:
            pairs.append([scalar(values[j-1]),scalar(v),scalar(running)])
    z=(1.-g)*running+g*base
    f=q-p
    light=(np.clip(.55*f,-14/255.,14/255.)+.30*f+
           9.5*(1.-m.smooth(30/255.,60/255.,np.mean(x,-1,keepdims=True)))*np.clip(f,-18/255.,18/255.)**2)
    before=z+gap*(light-z)
    limited=m.limit(q,before)
    final=q+limited
    if mode=="serial":
        native=m.pic(x,p,q,slot=1,gap=gap,usable=False,raw=r[4,:3][None].astype(dtype),
                     past=r[5,:3][None].astype(dtype),age=dtype(r[2,3]),change=dtype(r[7,0]))["ellipse"]
        np.testing.assert_array_equal(native,final)
    return dict(pairs=pairs,anchor=scalar(g),forward=scalar(base),combined=scalar(z),light=scalar(light),
                before_limit=scalar(before),after_limit=scalar(limited),final=scalar(final),
                cap=scalar(np.minimum(np.minimum(q,1.-q),14./255.)),
                room=scalar(np.maximum(np.where(before>0.,1.-q,q)-.60/255.,0.)))


def trace_shader(tmp,r,reference):
    subprocess.run([sys.executable,"-B",HERE/"bandshader.py",tmp],cwd=ROOT,check=True)
    clean=tmp/"ellipse_clean.comp"
    assert sha(clean)==reference["clean"]
    shader=tmp/"probe.comp"
    code=test.joint.extract(clean.read_text())
    shader.write_text(code)
    assert sha(shader)==reference["kernel"]
    # Her çağrı aynı pikseli değerlendirir. Birikim çiftlerinden biri veya son
    # değerler, tüketildikten sonra geçici örneğin hareket alanına yazılır.
    code=code.replace("vec3 v4_picture(","vec3 observe;\nvec3 v4_picture(")
    def watch(idx,expr):
        return f" if(gl_GlobalInvocationID.x=={idx}u) observe=vec3({expr});"
    terms=list(re.finditer(r"^    \{ vec3 v=.+?tone\+=.+?\}$",code,re.M))
    assert len(terms)==22
    for i,match in reversed(list(enumerate(terms))):
        at=match.end()-1
        code=code[:at]+watch(i,"v.r,((v.r+v.g)+v.b)/3.,tone.r")+code[at:]
    for old,new in [
        ("    if(in_group() && v4_valid && gap<1.)",watch(22,"wB,((s+t)*(.5+bend)).r,d.r")+"\n"),
        ("    return base+clamp(y,-reach,reach);",watch(23,"wanted.r,d.r,clamp(y,-reach,reach).r")+"\n")]:
        assert code.count(old)==1
        code=code.replace(old,new+old)
    tail=code.rfind("}")
    code=code[:tail]+"    rows[i].motion.xyz=observe;\n"+code[tail:]
    shader.write_text(code)
    spv=tmp/"probe.spv"
    exe=tmp/"runner"
    header=os.environ.get("LEMMYLEVNI_VULKAN_HEADERS","/usr/include")
    for cmd in (["glslangValidator","-V","--target-env","vulkan1.3",shader,"-o",spv],
                ["spirv-val","--target-env","vulkan1.3",spv],
                ["g++","-std=c++20","-I",header,HERE/"parity.cpp","-l:libvulkan.so.1","-o",exe]):
        subprocess.run(cmd,check=True)
    data,out=tmp/"in.bin",tmp/"out.bin"
    np.repeat(r[None],24,axis=0).tofile(data)
    p=subprocess.run([exe,spv,data,out],text=True,capture_output=True,check=True)
    assert not re.search("Validation Error|SYNC-HAZARD|VUID-| ERROR",p.stdout+p.stderr)
    buf=np.fromfile(out,dtype=np.float32).reshape(24,8,4)
    assert np.all(buf[:,3,3]==1.) and np.all(buf[:,3,:3]==buf[0,3,0])
    values=buf[:,7,:3].tolist()
    g,f,z=values[22]
    light,a,b=values[23]
    return dict(pairs=values[:22],anchor=g,forward=f,combined=z,light=light,before_limit=a,after_limit=b,
                final=float(buf[0,3,0]),driver=p.stdout.strip(),kernel=sha(shader),spirv=sha(spv))


def run(tmp):
    assert sha(SRC)==SHA
    old=json.loads(SRC.read_text())
    sources=test.inputs()
    assert all(old["sha256"][k]==v for k,v in sources.items())
    ref=old["results"]["ellipse"]
    assert all(ref[key][1]["failed_channels"]==[[72558,k]for k in range(3)]for key in test.BANKS[:4])
    r=sample()
    assert r[6,3]<0 and r[1,3]==.25 and r[0,3]==1.
    data=dict(fp64=trace_cpu(r,np.float64,"serial"),fp32=trace_cpu(r,np.float32,"serial"),
              fma=trace_cpu(r,np.float32,"fma"),pair=trace_cpu(r,np.float32,"pair"),
              probe=trace_shader(tmp,r,ref))
    worst=ref["disabled"][1]["worst"]
    assert data["fp32"]["final"]==worst["numpy"]
    assert data["probe"]["final"]==worst["vulkan"] and data["probe"]["driver"]==old["driver"]
    for name,row in data.items():
        row["delta64_codes"]=255.*(row["final"]-data["fp64"]["final"])
        row["delta32_codes"]=255.*(row["final"]-data["fp32"]["final"])
        row["delta_vulkan_codes"]=255.*(row["final"]-worst["vulkan"])
        print(name,{k:v for k,v in row.items() if k!="pairs"})
    assert sha(SRC)==SHA and test.inputs()==sources
    return dict(scope="Tanı, ikinci faz, geçmiş kapalı",index=72558,bank="disabled",sample=worst,
                signals=SIGNALS,pair_fields=["signal","mean","running_tone"],weights=WEIGHTS,
                sha256=dict(test=sha(Path(__file__)),parity_band=SHA,**{"candidate_inputs":sources}),
                numpy=np.__version__,traces=data)


if __name__=="__main__":
    if not __debug__:raise RuntimeError("Denetimler açık olmalı")
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    with tempfile.TemporaryDirectory() as tmp:
        report=run(Path(tmp))
    (HERE/"evidence/precision_band.json").write_text(json.dumps(report,indent=1,allow_nan=False)+"\n")
