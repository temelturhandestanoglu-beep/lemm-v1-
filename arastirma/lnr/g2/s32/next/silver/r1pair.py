"""File hand-off for an independent, authorized recorder. Never launches a product."""
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import time
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
WORK = ROOT/".work"
BASE = ("x.npy","valid.npy","hud.npy","mv.npy","skin.npy")
R1 = (*BASE,"r.npy","r.json","repeat.npy","repeat.json")
FIXED = dict(family="CC_SILVER_AARDWOLD_OPTIMIZED", optimized_layers=0,
             reno_passes_mode=1, reno_fast_method=4, reno_fast_interleaved_passes=2,
             reno_fast_interleaved_preset=2, reno_fast_sade=3, power=2., profile="Original")


def need(value, reason):
    if not value:
        raise ValueError(reason)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def encoded(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,allow_nan=False,
                      separators=(",",":")).encode()


def digest(value):
    return hashlib.sha256(encoded(value)).hexdigest()


def read(file):
    def unique(pairs):
        out=dict(pairs)
        need(len(out)==len(pairs),"duplicate JSON key")
        return out
    need(not file.is_symlink() and file.is_file(),"missing or linked JSON")
    value=json.loads(file.read_bytes(),object_pairs_hook=unique)
    encoded(value)
    return value


def private(path):
    p=Path(path).absolute()
    need(p.is_relative_to(WORK) and ".." not in p.parts and p!=WORK,"use private g2/.work only")
    q=WORK
    for part in ("",*p.relative_to(WORK).parts):
        q=q/part
        need(not q.is_symlink(),"linked input")
    need(p.resolve().is_relative_to(WORK.resolve()),"non-local input")
    return p


def write_once(path,value):
    path=private(path)
    need(not path.exists(),"existing document")
    tmp=path.with_name(path.name+"."+secrets.token_hex(8)+".tmp")
    with tmp.open("xb") as file:
        file.write(encoded(value)+b"\n")
        file.flush()
        os.fsync(file.fileno())
    # Exclusive publication. An interrupted write never looks like a complete manifest.
    os.link(tmp,path)
    tmp.unlink()


def hashes(folder,names):
    out={}
    for name in names:
        p=private(folder/name)
        need(p.is_file() and p.stat().st_nlink==1,"missing, linked or reused stream")
        out[name]=sha(p)
    return out


def text(x):
    return isinstance(x,str) and x==x.strip() and bool(x)


def checksum(x):
    return text(x) and re.fullmatch("[0-9a-f]{64}",x) is not None


def integer(x,n=0):
    return type(x) is int and x>=n


def nonfake(meta):
    need(meta.get("synthetic") is False and meta.get("authorized") is True,"real authorized data required")
    for key in (meta["scene_family"],meta["pair"]["scene"],meta["mask_source"],meta["provenance"]):
        need(text(key) and not any(t in key.casefold() for t in
             ("schema_only","fixture","sentetik","synthetic","simulation","mock")),"unverified source")


def plan(meta,split):
    """Public ingestion separately enforces authorization and non-synthetic origin."""
    pair=meta["pair"]
    need(split in ("dev","exam") and meta["split"]==split and meta["format"]=="LNR-R1","split or format")
    need(all(integer(pair[k],1) for k in ("frames","width","height","warmup"))
         and integer(pair["first_id"]),"dimensions or frame identifiers")
    need(pair["color"]=="linear709-full" and pair["stage"] in ("pre_sr","post_sr")
         and pair["fg"] is False and type(pair["hud_included"]) is bool,"signal or FG")
    need(len(pair["model_size"])==2 and all(integer(i,1) for i in pair["model_size"]),"internal size")
    need(pair["mv_scale"]==[1,1] and pair["mv_direction"]=="current_to_previous_px","motion convention")
    jitter=np.asarray(pair["jitter_xy"])
    need(jitter.shape==(pair["frames"],2) and jitter.dtype.kind in "fiu"
         and np.isfinite(jitter).all(),"jitter")
    settings=pair["settings"]
    for key,expected in FIXED.items():
        need(settings[key]==expected and type(settings[key]) is not bool,"wrong Silver profile")
    for key in "tone person skin exposure sharpness protection boiling filter503 frame_reuse scale other".split():
        need(settings[key] is not None,"incomplete settings")
    need(len(meta["timeline"])==pair["frames"] and checksum(pair["x_sha256"]),"timeline or X")
    last=-1
    steady=age=0
    for i,r in enumerate(meta["timeline"]):
        need(integer(r["id"]) and r["id"]==pair["first_id"]+i and integer(r["time_us"])
             and r["time_us"]>last,"frame order")
        need(r["jitter_xy"]==pair["jitter_xy"][i] and r["exposure"] is not None,"input alignment")
        phase=r["phase"]
        need(phase in ("startup","reset","warmup","skipped","steady")
             and (phase=="startup")== (i==0),"invalid phase")
        if phase in ("startup","skipped","reset"):
            age=0
        if phase=="steady":
            need(age>=pair["warmup"],"missing warmup")
            steady+=1
        age+=int(phase!="skipped")
        last=r["time_us"]
    need(steady,"no steady samples")
    for k in ("recipe_sha256","runtime_sha256","recorder_sha256"):
        need(checksum(meta[k]),"missing source identity")
    if "inspection" in meta:
        study=meta["inspection"]
        need(study["independent"] is True and text(study["source"]),"independent defect review")
        for box in study["defect_boxes"]:
            i,x,y,w,h=box
            need(all(integer(v) for v in box) and min(w,h)>0 and i<pair["frames"]
                 and x+w<=pair["width"] and y+h<=pair["height"],"invalid defect region")


def input_data(folder,meta):
    pair=meta["pair"]
    dimensions=(pair["frames"],pair["height"],pair["width"])
    need(hashes(folder,BASE)=={k:meta["sha256"][k] for k in BASE}
         and pair["x_sha256"]==meta["sha256"]["x.npy"],"input digest")
    for name in BASE:
        data=np.load(folder/name,allow_pickle=False,mmap_mode="r")
        dims={"x.npy":(3,),"mv.npy":(2,)}.get(name,())
        need(data.shape==dimensions+dims and data.dtype==np.float32,"input format")
        for frame in data:
            if dims:
                need(np.isfinite(frame).all() and (name=="mv.npy" or (frame.min()>=0 and frame.max()<=1)),
                     "invalid input")
            else:
                need(((frame==0)|(frame==1)).all(),"nonbinary mask")
                if name=="hud.npy" and not pair["hud_included"]:
                    need(not frame.any(),"unexpected HUD")


def session(meta,log,request,stream_sha):
    pair=meta["pair"]
    need(log["synthetic"] is meta["synthetic"] and log["clean_start"] is True
         and text(log["session"]),"session origin")
    need(integer(log["started_ns"],1) and integer(log["finished_ns"],1)
         and request["issued_ns"]<=log["started_ns"]<log["finished_ns"],"session time")
    need(log["request_sha256"]==digest(request) and log["rgb_sha256"]==stream_sha,
         "request or output mismatch")
    need(encoded(log["pair"])==encoded(pair) and log["effective_family"]==FIXED["family"]
         and log["runtime_sha256"]==meta["runtime_sha256"]
         and log["recorder_sha256"]==meta["recorder_sha256"],"runtime or pair mismatch")
    need(len(log["rows"])==len(meta["timeline"]),"incomplete log")
    for expected,row in zip(meta["timeline"],log["rows"]):
        for key in ("id","phase","time_us","jitter_xy","exposure"):
            need(encoded(row[key])==encoded(expected[key]),"shifted frame, exposure or jitter")
        need(all(integer(row[k]) for k in ("optimized","info_size","pass_path","frame_calls","depth_path"))
             and row["info_size"]>=376 and row["optimized"]==1
             and row["aco"] is True and row["fallback"] is False,"effective path or ABI")
        need(row["model_size"]==pair["model_size"] and type(row["history"]) is bool,"active model or history")
        phase=row["phase"]
        need((row["frame_calls"]==0)==(phase=="skipped"),"frame calls")
        if phase=="steady":
            need(row["pass_path"]==7 and row["history"],"wrong steady path")
        if phase in ("startup","skipped","reset"):
            need(not row["history"],"stale history")


def separate(a,b):
    need(a["session"]!=b["session"] and a["finished_ns"]<=b["started_ns"]
         and a["request_sha256"]!=b["request_sha256"],"not separate sessions")
    for first,second in zip(a["rows"],b["rows"],strict=True):
        need(all(first[k]==second[k] for k in ("depth_path","frame_calls","history","pass_path")),
             "different processing timeline")


def request_data(meta,role):
    return dict(role=role,pair=meta["pair"],timeline=meta["timeline"],split=meta["split"],
                inputs={k:meta["sha256"][k] for k in BASE},runtime_sha256=meta["runtime_sha256"],
                recorder_sha256=meta["recorder_sha256"],recipe_sha256=meta["recipe_sha256"])


def request_check(meta,key,request):
    need(integer(request["issued_ns"],1) and checksum(request["nonce"]),"invalid hand-off")
    expected=dict(request_data(meta,key),issued_ns=request["issued_ns"],nonce=request["nonce"])
    need(encoded(request)==encoded(expected),"wrong session request")


def validate(folder,split):
    import measure2
    import silver32
    folder=private(folder)
    meta=read(folder/"capture.json")
    nonfake(meta)
    plan(meta,split)
    need(hashes(folder,R1)==meta["sha256"],"capture digest mismatch")
    _,sessions=silver32.metadata(folder)
    requests=meta["requests"]
    logs=[]
    for key in ("r","repeat"):
        request_check(meta,key,requests[key])
        log=read(folder/(key+".json"))
        session(meta,log,requests[key],meta["sha256"][key+".npy"])
        logs.append(log)
    separate(*logs)
    need(requests["r"]["nonce"]!=requests["repeat"]["nonce"]
         and logs[0]["finished_ns"]<=requests["repeat"]["issued_ns"],"reused request or concurrent runs")
    verified=measure2.reference_inventory(folder)
    need(verified.get("structural_check"),"frozen A1 capture validation failed")
    return meta,sessions


def prepare(source,out,split):
    """Stage a verified, lossless source. All private files remain in .work."""
    source,out=private(source),private(out)
    meta=read(source/"source.json")
    nonfake(meta)
    plan(meta,split)
    need(set(meta["sha256"])==set(BASE) and "requests" not in meta,"source manifest")
    input_data(source,meta)
    if not out.exists():
        out.mkdir(mode=0o700)
        for name in BASE:
            with (source/name).open("rb") as a,(out/name).open("xb") as b:
                shutil.copyfileobj(a,b)
        write_once(out/"source.json",meta)
    need(read(out/"source.json")==meta and hashes(out,BASE)==meta["sha256"],"source changed during hand-off")
    return meta


def collect(source,out,split,wait):
    """Wait only for explicit deliveries. No invented runtime executable or command line."""
    out=private(out)
    meta=prepare(source,out,split)
    if (out/"capture.json").exists():
        verified,_=validate(out,split)
        need(all(verified[k]==v for k,v in meta.items() if k!="sha256"),"different completed capture")
        return None
    requests={}
    logs=[]
    for role in ("r","repeat"):
        dest=private(out/role)
        dest.mkdir(mode=0o700,exist_ok=True)
        req=dest/"request.json"
        if not req.exists():
            need(not any(dest.iterdir()),"output before session request")
            write_once(req,dict(request_data(meta,role),issued_ns=time.time_ns(),nonce=secrets.token_hex(32)))
        request=requests[role]=read(req)
        request_check(meta,role,request)
        # The recorder finalizes the JSON after closing the session and the NPY file.
        end=time.monotonic()+wait
        while not (dest/(role+".json")).is_file():
            if time.monotonic()>=end:
                return role
            time.sleep(.25)
        names=[role+ext for ext in (".npy",".json")]
        checks=hashes(dest,names)
        log=read(dest/names[1])
        session(meta,log,request,checks[names[0]])
        need(log["finished_ns"]<=time.time_ns(),"future session")
        logs.append(log)
        if len(logs)==2:
            separate(*logs)
        for k in names:
            if not (out/k).exists():
                with (dest/k).open("rb") as a,(out/k).open("xb") as b:
                    shutil.copyfileobj(a,b)
        need(hashes(out,names)==checks and hashes(out,BASE)==meta["sha256"],"handoff changed")
    write_once(out/"capture.json",dict(meta,requests=requests,sha256=hashes(out,R1)))
    validate(out,split)
    return None
