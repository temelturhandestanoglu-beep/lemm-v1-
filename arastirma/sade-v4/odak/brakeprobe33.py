"""Harbor shade/fps24 alt. Dünya (68,107) çevresinde iki gösterim izini eşleştir."""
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

D = Path(__file__).resolve().parent
where = list(sys.path)
try:
    sys.path.insert(0, str(D))
    import harborrun29 as H
finally:
    sys.path[:] = where
B = H.B  # np.fmod ile C++ maskesine eşlenen Harbor
J = SimpleNamespace(**runpy.run_path(str(D/"spike32.py")))
S, A, P, require = J.S, J.A, J.P, J.require
TEMP = Path("/workspace/scratch/brakeprobe33")
OUT = D/"evidence/brakeprobe33.json"
BASE = Path("/workspace/scratch")
ROOTS = {"shuttle": BASE/"harbor28a/run", "pinion": BASE/"harbor31a/run"}
SRC = {"shuttle": BASE/"shuttle28/shuttle", "pinion": BASE/"pinion31/pinion"}
CASE, MOTION = "shade/fps24", "fps24"
CENTER = (68,107)
TIMES = (3,4,5,6)
POINTS = [CENTER]+[(x,y) for y in range(106,109) for x in range(67,70) if (x,y) != CENTER]
SCREENS = sorted({(B.screen_x(MOTION,x,t),y) for x,y in POINTS for t in TIMES})
ROWS, START = len(SCREENS)//3, 8
EXTRA = J.EXTRA
PINS = {k: h for k,h in J.PINS.items() if not k.startswith("evidence/")}
PINS.update({
    "harborrun29.py": "5ff99f0157a9caae53668ad2e8254e59869a7e2c39370841c9bf48206327e47d",
    "spike32.py": "f8d880785d26257204eb7c53b3925e8be4bd2c940022bfe45e4ae5996fc3cad1",
    "evidence/harbor28_input.json": H.BASE["input"],
    "evidence/harbor28_score.json": "532a5caa9861817ecf7bdafa8eeb4ecd17c947b4b5e64d19d04f4e11c56e4b94",
    "evidence/harbor28_record.json": "637c77db1361982db95ac1774121e738ed347bfde8712dc0b04f34a8160ac192",
    "evidence/harbor31a_score.json": "f0ae76df222f13055932d0750b54de987d3a1fad1a5857aea71d3bb08c47917b",
    "evidence/harbor31a_record.json": "38448055e853323f4a92bd0e2092f3afc44112e137fb9cfd5ebd453801b03070"
})


def block_sha(a):
    return sha256(np.ascontiguousarray(a)).hexdigest()


def bank():
    for k,h in PINS.items():
        require(P.digest(D/k)==h,k)
    H.sources()
    spec = json.loads(H.INPUT.read_text())["cases"][CASE]
    xyz = B.coordinates(CASE)
    x,y,start = xyz.T
    tracked = np.stack([B.screen_x(MOTION,x,t) for t in range(B.LENGTH)])
    at = tracked[start+np.arange(B.AGES)[:,None],np.arange(len(start))]
    require(block_sha(at.astype("<i4")) == spec["tracked_screen_x_sha256"]
            and block_sha(xyz) == spec["address_sha256"] and min(y) >= START+2*ROWS, "adres")
    pairs, meta = {}, {}
    for key,root in ROOTS.items():
        tag="harbor28" if key=="shuttle" else "harbor31a"
        score=json.loads((D/f"evidence/{tag}_score.json").read_text())
        rec=meta[key]=json.loads((root/"record.json").read_text())
        require(score["strength"]==3. and rec["files"]==score["files"]
                and P.digest(root/"record.json")==score["record_sha256"]==PINS[f"evidence/{tag}_record.json"]
                and P.digest(root/"alt.bin")==rec["files"]["alt"]["trace"],tag)
        for f,h in rec["generated"].items():
            if f.startswith("methods/"+key+"/"):
                require(P.digest(SRC[key]/Path(f).name)==h, f)
            elif "/" not in f:
                require(P.digest(root/f)==h, f)
        methods=score.get("live",score["names"])
        for case,block in B.blocks(root/"alt.bin", methods):
            if case != CASE:
                continue
            for m,a in zip(methods,block,strict=True):
                require(block_sha(a)==score["records"]["alt/"+case]["sha"][m]
                        == rec["files"]["alt"]["cases"][case][m],m)
                if m=="V3" and m in pairs:
                    require(np.array_equal(a,pairs[m]),"V3")
                if m in ("V3",key):
                    pairs[m]=a
    for k in ("surface.cpp","lab.inc","stage.inc","reversal.inc","fast217_fixture.inc","alt.spv","input.json"):
        require(meta["pinion"]["generated"][k]==meta["shuttle"]["generated"][k],k)
    inputs = {}
    for side in ("event","control"):
        h=sha256()
        inputs[side]={}
        for t in range(B.LENGTH):
            planes=B.planes(CASE,t,side=="event")
            for v in planes:
                h.update(v)
            if t in TIMES or t==2:
                inputs[side][t]=planes
        require(h.hexdigest()==spec["frames_sha256"][side],side)
    return xyz,pairs,meta,inputs


def host(source):
    code=A.bind(S.host, START=START, ROWS=ROWS)(P.once(source,"frames==224*count","frames==160*count"))
    code=P.once(code,"frames==40*count","frames==56*count")
    code=P.once(code,"if(id==1)for(const Played* p:","for(const Played* p:")
    # align28 döndürülen RGB'de iz şeridini de sağa taşıdı.
    return P.once(code,"&p->rgb[t][3*(y*W+x)]","&p->rgb[t][3*(y*W+x+camera28(t))]")


def shader(source):
    code=A.bind(S.shader,ROWS=ROWS,START=START,EXTRA=EXTRA)(source,SCREENS)
    anchor="if(v4_abs(predicted26-obsT)<=.5/255.){"
    return P.once(code,anchor,"shade_neighbour=colourL;shade_prediction=predicted26;"
                  "shade_tested_gain=newGain26;"+anchor)


def capture(tmp):
    cap=ROOTS["pinion"]
    (tmp/"surface.cpp").write_text(host((cap/"surface.cpp").read_text()))
    for name in ("lab.inc","stage.inc","reversal.inc","fast217_fixture.inc"):
        shutil.copyfile(cap/name,tmp/name)
    for key,src in SRC.items():
        d=tmp/key
        d.mkdir()
        for spv in src.glob("*.spv"):
            shutil.copyfile(spv,d/spv.name)
        (d/"v.comp").write_text(shader((src/"v.comp").read_text()))
        for suffix,flags in (("",[]),("_ga",["-DNR_STYLE_GRADE_CLOSED"])):
            target=d/("renodx_il_sade"+suffix+".spv")
            P.invoke("glslangValidator","-V","--target-env","vulkan1.3","-DLEMMY_SADE",*flags,
                     "-I"+str(P.FAST),d/"v.comp","-o",target)
            P.invoke("spirv-val","--target-env","vulkan1.3",target)
    P.invoke(os.environ.get("CXX","g++"),"-std=c++20","-O1","-pthread","-DSADE_LIGHT_AGES",
             "-I"+str(P.CORE),"-I"+str(tmp),"-Itests",
             "-I"+os.environ.get("LEMMYLEVNI_VULKAN_HEADERS","/usr/include"),
             tmp/"surface.cpp",P.CORE/"nr_renodx.cpp","-l:libvulkan.so.1","-o",tmp/"surface")
    require("ACHECK 4" in P.invoke(tmp/"surface","--self-check"),"sahne")
    log=P.invoke(tmp/"surface",cap/"alt.spv",tmp/"shuttle",tmp/"pinion",tmp/"alt.bin")
    (tmp/"alt.txt").write_text(log)
    print(log.splitlines()[0],log.splitlines()[-1],flush=True)


decode=A.bind(S.decode,L=B,ROWS=ROWS,EXTRA=EXTRA)
unpack=A.bind(S.sample,EXTRA=EXTRA)


def carry(method,source,target,f):
    """İki sürümün kanal ve vektör kararlarını aynı girdi üzerinde yeniden hesapla."""
    i,z,d=[np.array(a,np.float32) for a in (source,target,f)]
    den=i*(1-i)+np.float32(1/255**2)
    prior=d/den*(z*(1-z)+np.float32(1/255**2))
    vector=bool(np.any(abs(d)>den))
    edge=(i==0)|(i==1)
    keep=np.full(3,not vector)
    if method=="pinion":
        keep &= ~edge
    else:
        require(method=="shuttle","yöntem")
    return dict(den=den.tolist(),prior=prior.tolist(),vector=vector,edge=edge.tolist(),
                scale=keep.tolist(),result=np.where(keep,prior,d).tolist())


def split_wall(d):
    """Son mix'in aritmetik ayrımı. Kırpma veya yeniden gösterim yapmaz."""
    if d["goT"] or d["g_new"]<=0 or not 0<d["blend"]<1:
        return None
    blend=d["blend"]
    out=[]
    for i in (0,1):
        old=np.array(d["g_shown"+str(i)])*255
        final=np.array(d["shown"+str(i)])*255
        wall=np.array(d["wall_own" if d["slot"]==i else "wall_its"])*255
        before=(final-blend*wall)/(1-blend)
        out.append(dict(source=old.tolist(),pre_mix=before.tolist(),wall=wall.tolist(),
                        delta_pre=(before-old).tolist(),delta_mix=(final-before).tolist(),
                        final=final.tolist()))
    return out


def inspect_point(method, trace, rgb, t, frame):
    d=unpack(trace[0],trace[1],rgb,t)
    require(A.as_rgb8(d["x"])==frame,"ekran konumu")
    d["test_max_code"]=None
    if d["available"]:
        d["test_max_code"]=float(np.max(abs(np.array(d["prediction"])-d["g_fresh"]))*255)
        require((d["test_max_code"]<=.5)==bool(d["accepted"]),"komşu")
    else:
        d["prediction"]=d["tested_gain"]=d["neighbour"]=None
    if d["goT"]:
        if d["slot"]:
            before=carry(method,d["inputT"],d["x"],d["obsT"])
            require(np.allclose(before["result"],d["dT_raw"],rtol=2e-6,atol=2e-7),"ilk taşıma")
            d["first_transport"]=before
        after=carry(method,d["src26"],d["first"],d["value26"])
        require(np.allclose(after["result"],d["nextT_raw"],rtol=2e-6,atol=2e-7),"ikinci taşıma")
        d["second_transport"]=after
    d["split_code"]=split_wall(d)
    return d


def timeline(x,y,inputs):
    rows=[]
    for t in (2,*TIMES):
        left=B.camera(MOTION,t-1)
        right=B.camera(MOTION,t)
        sx=B.screen_x(MOTION,x,t)
        item=dict(frame=t,age=t-2,view=right,shift=right-left,screen_x=sx,screen_y=y,
                  shade=int(B.light(B.tick(MOTION,t))[y,x]))
        for key,bank in inputs.items():
            rgb,mv,z=bank[t]
            item[key]=dict(x=rgb[y,sx,:3].tolist(),mv=mv[y,sx].tolist(),depth=float(z[y,sx]))
        if t>=3:
            require(item["event"]==item["control"] and item["event"]["mv"]==[right-left,0],"ortak girdi")
        rows.append(item)
    return rows


def observe(xyz,pairs,inputs,traces):
    grid={(x,y):i for i,(x,y,t) in enumerate(xyz) if t==3}
    results=[]
    for x,y in POINTS:
        i=grid[x,y]
        counts={k:S.measure(a[:,:,i]) for k,a in pairs.items()}
        frames=timeline(x,y,inputs)
        for u,row in enumerate(frames[1:]):
            j=SCREENS.index((row["screen_x"],y))
            t=row["frame"]
            for n,side in enumerate(("event","control")):
                src=row[side]
                for k,q in traces.items():
                    rgb=counts[k][side][u]
                    src[k]=inspect_point(k,q[n,t,:,j],rgb,t,src["x"])
                a,b=src["shuttle"],src["pinion"]
                for field in ("x","input","g_fresh","g_shown0","g_shown1","confidence","g_used",
                              "old_own","old_other","flat","goT","reuse","trust","paired","v4_gap"):
                    require(a[field]==b[field],"ortak veri "+field)
        local={}
        for probe in ("guard_first","guard_second","guard"):
            pair=pairs["shuttle"][:,:2,i].copy()
            pair[:,0]=[A.as_rgb8(frames[1][k]["shuttle"][probe]) for k in ("event","control")]
            local[probe]=S.measure(pair)
        for method in SRC:
            pair=pairs[method][:,:len(TIMES),i].copy()
            # Yalnız 4 ve 5. karelerde duvar öncesi çifti göster. Sonra asıl akışa dön.
            for u in (1,2):
                pair[:,u]=[A.as_rgb8(frames[1+u][k][method]["v4_before"]) for k in ("event","control")]
            local[method+"_centres45"]=S.measure(pair)
        results.append(dict(x=x,y=y,index=i,counts=counts,frames=frames,local=local))
    return results


def cohort(xyz,pairs):
    """Koyu zemin ve ilk açık kare 3. Tüm karşılaştırmalar aynı kayıt sırası ile."""
    mask=B.groups(CASE)["dark"] & (xyz[:,2]==3)
    values={k:a[:,:,mask].astype(np.int32) for k,a in pairs.items()}
    energies={k:P.movement(v)[0] for k,v in values.items()}
    delta=energies["pinion"]-energies["shuttle"]
    changed=(values["pinion"]!=values["shuttle"]).any(-1).sum(-1)
    stats={}
    for k,v in energies.items():
        j=int(np.argmax(v))
        x,y,t=xyz[mask][j].tolist()
        scene,control=values[k]
        step=np.diff(scene-control,axis=0)[0]
        stats[k]=dict(energy=int(v.sum()),peak=int(v[j]),x=x,y=y,
                      channels=np.sum(step*step,0).tolist())
    return dict(n=int(mask.sum()),diff_pixels=changed.tolist(),stats=stats,
                better=int((delta<0).sum()),worse=int((delta>0).sum()),equal=int((delta==0).sum()))


def readback(data,raw):
    stride=raw.nbytes
    expected=stride+2*B.LENGTH*2*ROWS*360*3
    require(len(data)==expected and data[:stride]==raw.tobytes(),"ilk kaydın RGB8 baytları")
    return decode(data[stride:])


def summarize(tmp,xyz,pairs,meta,inputs):
    pins={**PINS,"brakeprobe33.py":P.digest(Path(__file__))}
    require((tmp/"surface.cpp").read_text()==host((ROOTS["pinion"]/"surface.cpp").read_text()),"host")
    pins["surface.cpp"]=P.digest(tmp/"surface.cpp")
    log=(tmp/"alt.txt").read_text().splitlines()
    require(log[0]==meta["shuttle"]["device"]==meta["pinion"]["device"] and "LLVM 20.1.2" in log[0]
            and log[-1]=="ADONE 112 frames 1 scene 0 locked" and all("Validation Error" not in s for s in log),
            "aygıt ve kare sayısı")
    data=(tmp/"alt.bin").read_bytes()
    trace={}
    captured={}
    n=len(data)//2
    for no,(key,src) in enumerate(SRC.items()):
        require((tmp/key/"v.comp").read_text()==shader((src/"v.comp").read_text()),key)
        bins=("renodx_il_sade.spv","renodx_il_sade_ga.spv")
        for path,h in meta[key]["generated"].items():
            if path.endswith(".inc"):
                require(P.digest(tmp/path)==h,path)
            if path.startswith("methods/"+key+"/") and path.endswith(".spv") and Path(path).name not in bins:
                require(P.digest(tmp/key/Path(path).name)==h,path)
        for f in ("v.comp",*bins):
            pins[key+"/"+f]=P.digest(tmp/key/f)
            pins["original/"+key+"/"+f]=P.digest(src/f)
        trace[key]=readback(data[no*n:(no+1)*n],pairs[key])
        captured[key]=block_sha(pairs[key])
    rows=observe(xyz,pairs,inputs,trace)
    require([rows[0]["counts"][k]["movement"][0] for k in ("V3","shuttle","pinion")]==[10,329,9],
            "ilk iki yaş")
    return dict(case=CASE,net="alt",strength=3.,pins=pins,device=log[0],frames=112,trace=block_sha(data),
                captured=captured,equal_bytes_each=pairs["pinion"].nbytes,records=rows,cohort=cohort(xyz,pairs))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reuse",type=Path)
    parser.add_argument("--out",type=Path)
    args=parser.parse_args()
    raw=bank()
    tmp=args.reuse
    if tmp is None:
        TEMP.mkdir(exist_ok=True)
        tmp=Path(tempfile.mkdtemp(dir=TEMP))
        print(tmp,flush=True)
        capture(tmp)
    report=summarize(tmp,*raw)
    if args.out:
        with args.out.open("x") as f:
            json.dump(report,f,separators=(",",":"),allow_nan=False)
            f.write("\n")
    else:
        require(report==json.loads(OUT.read_text()),"kanıt eşliği")
    print("Özgün iki yöntemle eşleşen bayt sayısı",2*report["equal_bytes_each"])


if __name__=="__main__":
    main()
