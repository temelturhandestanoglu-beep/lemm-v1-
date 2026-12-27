"""Açılmış Drift · yalnız Pinion, alt/exact/early gösterim izi, 3,00."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import shutil
import sys
import tempfile
from types import SimpleNamespace

import numpy as np

D=Path(__file__).resolve().parent
before=list(sys.path)
try:
    sys.path.insert(0,str(D))
    import driftrun31 as r
finally:
    sys.path[:]=before

S=SimpleNamespace(**runpy.run_path(str(D/"shadeprobe30.py")))
A,P,require,B=S.A,S.P,S.require,r.B
CAP=Path("/workspace/scratch/drift31a/run")
SRC=Path("/workspace/scratch/pinion31/pinion")
TEMP=Path("/workspace/scratch/wiretrace35")
OUT=D/"evidence/wiretrace35.json"
CASE="exact/early"
PATH="early"
CENTER=(221,159)
START,ROWS=6,14
EXTRA=S.EXTRA+("match_count","best_info","best_diff")
PINS={
    "drift30.py":"6af05b169591b60339bda5b7e22e2c304102e0121e4554d28eec35edd4a64a3a",
    "driftrun31.py":"c83d9c9d87e9a508f24f405d89d1189e4f500e9b616eceac45ea34ab32c3ec58",
    "evidence/drift31_input.json":"73ea0359b569833662d79199f6fc35d240cc8974b884e848feed0c55ec4411d8",
    "evidence/drift31_record.json":"79f06d58f5b7bc632d0060e5b992ada38a3f2b1fa667b2a61de7db43d87bd523",
    "evidence/drift31_score.json":"757998ec3294090cc71d3b250991e7b44ecde266d117d8a5f7453d594fd85cc9",
    "shadeprobe30.py":"1b0757225dcb8a975eba3b10898e091ec7b8449c1f239dd46d0eaeeeae71b6d1",
    **{k:h for k,h in S.PINS.items() if k in ("probe26.py","wireprobe26.py","dyeprobe29.py","phaseveil.py")}
}


def bank():
    for k,h in PINS.items():
        require(P.digest(D/k)==h,k)
    doc=r.R.read(D/"evidence/drift31_score.json")
    rec=r.R.read(CAP/"record.json")
    require(doc["record_sha256"]==P.digest(CAP/"record.json")==PINS["evidence/drift31_record.json"]
            and doc["input_sha256"]==PINS["evidence/drift31_input.json"] and doc["plan_sha256"]==r.PLAN_PIN
            and doc["files"]==rec["files"] and doc["methods"]==rec["methods"] and doc["strength"]==3.
            and doc["names"][-1]=="pinion" and P.digest(CAP/"alt.bin")==rec["files"]["alt"]["trace"],"kayıt")
    for k,h in rec["generated"].items():
        if k.startswith("methods/pinion/"):
            require(P.digest(SRC/Path(k).name)==h,k)
        elif "/" not in k:
            require(P.digest(CAP/k)==h,k)
    case,block=next(B.blocks(CAP/"alt.bin",doc["names"]))
    require(case==CASE,"sıra")
    row=doc["records"]["alt/"+case]
    raw=dict(zip(doc["names"],block,strict=True))
    for k,v in raw.items():
        require(sha256(v).hexdigest()==row["sha"][k]==rec["files"]["alt"]["cases"][case][k],k)
        require(P.movement(v).sum(1).tolist()==row["scores"][k]["all"]["movement"],"enerji")
    spec=r.R.read(D/"evidence/drift31_input.json")["cases"][case]
    xyz,groups=r.alignment(case,spec)
    require(min(xyz[:,1])>=START+2*ROWS,"şerit")
    inputs={}
    for side in ("event","control"):
        planes=[]
        h=sha256()
        for t in range(B.LENGTH):
            f=B.planes(case,t,side=="event")
            for p in f:
                h.update(p)
            planes.append(f)
        require(h.hexdigest()==spec["frames_sha256"][side],side)
        inputs[side]=planes
    return rec,raw,xyz,groups,inputs


def choose(raw,xyz,g):
    # Kamera durduktan sonra açılan sıcak çizgiler. 11. karenin tamamı ve iki fazın yüksek hareketleri.
    motion=P.movement(raw["pinion"])[0]
    x,y,t=xyz.T
    ids=np.flatnonzero(g["line"]&g["after"])
    order=ids[np.argsort(-motion[ids],kind="stable")]
    target=np.flatnonzero((x==CENTER[0])&(y==CENTER[1])).item()
    all11=[int(i) for i in ids if t[i]==11 and i!=target]
    topodd=[int(i) for i in order if t[i]!=11 and t[i]%2][:12]
    topeven=[int(i) for i in order if t[i]%2==0][:16]
    chosen=[target,*all11,*topodd,*topeven]
    require(len(chosen)==3*ROWS and t[target]==11,"merkezler")
    return chosen


def screens(xyz,chosen):
    return [(int(B.screen_x(PATH,x,t)),int(y)) for x,y,t in xyz[chosen]]


def host(src):
    head,main=src.split("int main(",1)
    main=P.once(main,"for(int s=0;s<3;s++)for(int e=0;e<2;e++)","for(int s=0;s<1;s++)for(int e=0;e<1;e++)")
    anchor="savePair(out,mask,a,b);"
    main=P.once(main,anchor,anchor+f"""
            for(const Played* p:{{&a,&b}})for(int t=0;t<int(Length);t++)
                for(int y={START};y<{START+2*ROWS};y++)for(int x=0;x<360;x++)
                    out.write((const char*)&p->rgb[t][3*(y*W+x+camera30(t))],3);""")
    main=P.once(main,"frames==288*count","count==1 && frames==48*count")
    return head+"int main("+P.once(main,"frames 6 scenes 0 locked","frames 1 scene 0 locked")


def shader(src,points):
    code=A.bind(S.shader,ROWS=ROWS,START=START,EXTRA=EXTRA)(src,points)
    # Yalnız iz şeridinde hesaplanan karşı örneklerde kırmızı taşıması yerine doğrudan F.
    code=P.once(code,"goT && pc.slot==1u && flatR26 && !probeTrust && !paired28 && !probeAccepted",
                     "goT && pc.slot==1u && probeCrest && !probeTrust && !paired28 && !probeAccepted")
    code=P.once(code,"bvec3 atLimit=equal(shade_inputT*(1.-shade_inputT),vec3(0.));",
                     "bvec3 atLimit=bvec3(true,false,false);")
    code=P.once(code,"float best28=2.;","float best28=2.;shade_best_info.z=2.;")
    code=P.once(code,"if(any(notEqual(x28,b.rgb)))continue;",
                "if(any(notEqual(x28,b.rgb)))continue; shade_match_count.x+=1.;")
    code=P.once(code,"if(v28.a<.999 || own_at(at28).a>2./3.)continue;",
                "if(v28.a>=.999)shade_match_count.y+=1.;"
                "if(v28.a<.999 || own_at(at28).a>2./3.)continue;shade_match_count.z+=1.;")
    return P.once(code,"float cost28=v4_abs(err28);","""float cost28=v4_abs(err28);
              if(cost28<shade_best_info.z){
                  shade_best_info=vec3(vec2(offset28),cost28);
                  shade_best_diff=err28;
              }""")


def capture(tmp,points):
    (tmp/"surface.cpp").write_text(host((CAP/"surface.cpp").read_text()))
    for f in ("stage.inc","lab.inc","reversal.inc","fast217_fixture.inc"):
        shutil.copyfile(CAP/f,tmp/f)
    d=tmp/"wire"
    d.mkdir()
    for spv in SRC.glob("*.spv"):
        shutil.copyfile(spv,d/spv.name)
    (d/"v.comp").write_text(shader((SRC/"v.comp").read_text(),points))
    for suffix,flags in (("",[]),("_ga",["-DNR_STYLE_GRADE_CLOSED"])):
        target=d/("renodx_il_sade"+suffix+".spv")
        P.invoke("glslangValidator","-V","--target-env","vulkan1.3","-DLEMMY_SADE",*flags,
                 "-I"+str(P.FAST),d/"v.comp","-o",target)
        P.invoke("spirv-val","--target-env","vulkan1.3",target)
    P.invoke(os.environ.get("CXX","g++"),"-std=c++20","-O1","-pthread","-DSADE_LIGHT_AGES",
             "-I"+str(P.CORE),"-I"+str(tmp),"-Itests",
             "-I"+os.environ.get("LEMMYLEVNI_VULKAN_HEADERS","/usr/include"),
             tmp/"surface.cpp",P.CORE/"nr_renodx.cpp","-l:libvulkan.so.1","-o",tmp/"surface")
    require("ACHECK 6" in P.invoke(tmp/"surface","--self-check"),"sahne")
    log=P.invoke(tmp/"surface",CAP/"alt.spv",d,tmp/"alt.bin")
    (tmp/"alt.txt").write_text(log)
    print(log.splitlines()[0],log.splitlines()[-1],flush=True)


decode=A.bind(S.decode,L=B,ROWS=ROWS,EXTRA=EXTRA)
unpack=A.bind(S.sample,EXTRA=EXTRA)


def carry(source,target,f):
    i,x,d=[np.array(v,np.float32) for v in (source,target,f)]
    eps=np.float32(1/255**2)
    den=i*(1-i)+eps
    factor=(x*(1-x)+eps)/den
    disabled=bool(np.any(abs(d)>den))
    lower=np.minimum(i,1-i)
    keep=(lower>0)&(not disabled)
    return dict(bound=den.tolist(),factor=factor.tolist(),disabled=disabled,keep=keep.tolist(),
                expected=np.where(keep,factor*d,d).tolist())


def sample(bits,expected,t,x):
    d=unpack(bits[0],bits[1],expected,t)
    require(A.as_rgb8(d["x"])==x,"merkez")
    n=[int(v) for v in d["match_count"]]
    require(0<=n[2]<=n[1]<=n[0]<=16,"komşu sayısı")
    d["match_count"]=n
    d["searched"]=d["best_info"][2]>0 or bool(n[2])
    if n[2]:
        require(bool(d["paired"])==(d["best_info"][2]<=.5/255)
                and max(map(abs,d["best_diff"]))==d["best_info"][2],"en iyi komşu")
    else:
        require(not d["paired"],"komşu yok")
        d["best_info"]=d["best_diff"]=None
    if d["goT"]:
        checks=[("second","src26","first","value26","nextT_raw")]
        if d["slot"]:
            checks.append(("first","inputT","x","obsT","dT_raw"))
        for label,i,z,f,y in checks:
            test=carry(d[i],d[z],d[f])
            require(np.allclose(test["expected"],d[y],rtol=2e-6,atol=2e-7),label+" taşıma")
            d[label+"_transport"]=test
    return d


def observe(q,raw,xyz,chosen,inputs):
    rows=[]
    for j,i in enumerate(chosen):
        x,y,start=xyz[i].tolist()
        sx=B.screen_x(PATH,x,start)
        counts={k:S.measure(a[:,:,i]) for k,a in raw.items()}
        frames=[]
        for age in range(3):
            t=start+age
            require(B.screen_x(PATH,x,t)==sx,"duruş")
            row=dict(frame=t,age=age+1)
            for n,k in enumerate(("event","control")):
                rgb,mv,depth=inputs[k][t]
                require(mv[y,sx].tolist()==[0,0] and depth[y,sx]==.875,"zemin hareketi")
                row[k]=sample(q[n,t,:,j],counts["pinion"][k][age],t,rgb[y,sx,:3].tolist())
            require(row["event"]["x"]==row["control"]["x"],"ortak merkez")
            frames.append(row)
        local={}
        for probe in ("guard_first","guard_second","guard","v4_before","v4_twice"):
            # Yalnız ilk yaşın gösterim hesabı. İki akışın da özgün geçmişini ve diğer yaşları tut.
            pair=raw["pinion"][:,:3,i].copy()
            pair[:,0]=[A.as_rgb8(frames[0][k][probe]) for k in ("event","control")]
            local[probe]=S.measure(pair)
        history={}
        for k,planes in inputs.items():
            rgb,mv,depth=planes[start-1]
            history[k]=dict(rgb=rgb[y,sx,:3].tolist(),mv=mv[y,sx].tolist(),depth=float(depth[y,sx]))
        rows.append(dict(index=i,x=x,y=y,screen_x=sx,start=start,previous=history,
                         counts=counts,frames=frames,local=local))
    return rows


def summary(rows):
    keys=("V3","pinion","echo","guard_first","guard_second","guard","v4_before")
    out={}
    for key in keys:
        tests=[row["counts" if key in row["counts"] else "local"][key] for row in rows]
        delta=[q["movement"][0]-row["counts"]["pinion"]["movement"][0] for q,row in zip(tests,rows)]
        out[key]=dict(step=sum(t["movement"][0] for t in tests),better=sum(v<0 for v in delta),
                      worse=sum(v>0 for v in delta),equal=sum(v==0 for v in delta),
                      first_chroma=sum(t["chroma"][0] for t in tests),
                      first_absolute=sum(sum(map(abs,t["residual"][0])) for t in tests),
                      first_clean_changed=sum(t["control"][0]!=r["counts"]["pinion"]["control"][0]
                                             for t,r in zip(tests,rows)))
    return out


def reference(raw,g,xyz):
    masks={"line":g["line"],"after":g["line"]&g["after"],
           "after_odd":g["line"]&g["after"]&g["odd"],"after_even":g["line"]&g["after"]&g["even"]}
    out={}
    for tag,mask in masks.items():
        out[tag]=dict(n=int(mask.sum()),movement={k:P.movement(a)[:,mask].sum(1).tolist() for k,a in raw.items()})
    more=P.movement(raw["pinion"])-P.movement(raw["V3"])
    age,i=np.unravel_index(np.where(masks["line"],more,-10**9).argmax(),more.shape)
    require(tuple(xyz[i])==(*CENTER,11) and age==0 and more[age,i]==272,"çizgi kaybı")
    return out


def summarize(tmp,bank_data,chosen):
    rec,raw,xyz,g,inputs=bank_data
    require((tmp/"surface.cpp").read_text()==host((CAP/"surface.cpp").read_text()),"host")
    require((tmp/"wire/v.comp").read_text()==shader((SRC/"v.comp").read_text(),screens(xyz,chosen)),"iz")
    bins=("renodx_il_sade.spv","renodx_il_sade_ga.spv")
    for k,h in rec["generated"].items():
        if k.endswith(".inc"):
            require(P.digest(tmp/k)==h,k)
        if k.startswith("methods/pinion/") and k.endswith(".spv") and Path(k).name not in bins:
            require(P.digest(tmp/"wire"/Path(k).name)==h,k)
    pins={**PINS,"wiretrace35.py":P.digest(Path(__file__)),"surface.cpp":P.digest(tmp/"surface.cpp")}
    for f in ("v.comp",*bins):
        pins["pinion/"+f]=P.digest(SRC/f)
        pins["wire/"+f]=P.digest(tmp/"wire"/f)
    log=(tmp/"alt.txt").read_text().splitlines()
    require(log[0]==rec["device"] and "LLVM 20.1.2" in log[0] and log[-1]=="ADONE 48 frames 1 scene 0 locked"
            and all("Validation Error" not in line for line in log),"aygıt")
    data=(tmp/"alt.bin").read_bytes()
    a=raw["pinion"]
    require(data[:a.nbytes]==a.tobytes(),"ilk kayıt")
    q=decode(data[a.nbytes:])
    rows=observe(q,raw,xyz,chosen,inputs)
    return dict(case=CASE,net="alt",strength=3.,device=rec["device"],frames=48,pins=pins,
                trace=sha256(data).hexdigest(),captured=sha256(a).hexdigest(),equal_bytes=a.nbytes,
                reference=reference(raw,g,xyz),records=rows,
                summary=dict(frame11=summary(rows[:14]),high_odd=summary(rows[14:26]),high_even=summary(rows[26:])))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reuse",type=Path)
    parser.add_argument("--out",type=Path)
    args=parser.parse_args()
    bank_data=bank()
    rec,raw,xyz,g,_=bank_data
    chosen=choose(raw,xyz,g)
    tmp=args.reuse
    if tmp is None:
        TEMP.mkdir(exist_ok=True)
        tmp=Path(tempfile.mkdtemp(dir=TEMP))
        print(tmp,flush=True)
        capture(tmp,screens(xyz,chosen))
    report=summarize(tmp,bank_data,chosen)
    if args.out:
        with args.out.open("x") as f:
            json.dump(report,f,separators=(",",":"),allow_nan=False)
            f.write("\n")
    else:
        require(json.loads(OUT.read_text())==report,"kanıt eşliği")
    print("Özgün iz eşleşti",report["equal_bytes"],"bayt")


if __name__=="__main__":
    main()
