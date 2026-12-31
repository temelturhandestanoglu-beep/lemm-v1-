"""S32 Silver appearance protocol. Only the frozen A1 reader sees external streams."""
import argparse
import hashlib
import json
import os
from pathlib import Path

if __name__ == "__main__":
    for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"):
        os.environ[key] = "1"

import numpy as np
import measure2

ROOT = Path(measure2.__file__).resolve().parent
DEFAULT = ROOT/"models/s32.g2"
NONE,UNKNOWN,PASS,FAIL = "ÖLÇÜLMEDİ","BELİRSİZ","GEÇTİ","KALDI"
FILES = ("capture.json","r.json","repeat.json","x.npy","r.npy","repeat.npy",
         "valid.npy","hud.npy","skin.npy","mv.npy")
DISTANCES = ("mae","luma","scale2","scale4","contrast","gradient","texture","shadow","chroma")
BOUNDS = dict(gain=(.90,1.10),energy=(.81,1.21),cos=(.95,None),
              orthogonal=(None,.005),protect=(None,.002))
GUIDE = ("İzinli yerel X dizisini Original, Quality optimized_layers=0, ACO açık, fallback kapalı, "
         "Sade V3 2.00, FG kapalı iki ayrı temiz oturumda kaydet. Aynı zaman, jitter, aşama ve "
         "pozlama gerekir. Etkin optimized=1, info_size>=376, pass_path=7, depth_path ve frame_calls "
         "günlüklerini, görüntüleri ve bağımsız maskeleri LNR-R1 olarak hazırla. Bkz. docs/silver32.md.")


def sha(path):
    with Path(path).open("rb") as file:
        return hashlib.file_digest(file,"sha256").hexdigest()


def check(cond,reason):
    if not cond:
        raise ValueError(reason)


def metadata(folder):
    def read(name):
        return json.loads((folder/name).read_bytes())
    meta = read("capture.json")
    check(meta.get("synthetic") is False,"sentetik veya köken işareti eksik")
    check(meta["authorized"] is True and meta["format"]=="LNR-R1","izin veya sürüm eksik")
    pair = meta["pair"]
    for text in (pair["scene"],meta["scene_family"],meta["provenance"],meta["mask_source"]):
        check(isinstance(text,str) and text.strip() and not any(
            word in text.lower() for word in ("schema_only","fixture","synthetic","sentetik")),
            "test kaydı veya eksik kaynak")
    check(pair["mv_scale"]==[1,1] and pair["mv_direction"]=="current_to_previous_px","hareket sözleşmesi")
    jitter = np.asarray(pair["jitter_xy"],dtype=float)
    check(jitter.shape==(pair["frames"],2) and np.isfinite(jitter).all(),"kare jitter bilgisi")
    check(meta["split"] in ("dev","exam"),"yanlış veri bölümü")
    check(not (folder/"r.npy").samefile(folder/"repeat.npy"),"aynı dosya")
    logs = [read(k) for k in ("r.json","repeat.json")]
    for log in logs:
        check(log.get("synthetic") is False and log["clean_start"] is True,
              "bağımsız gerçek oturum kanıtı eksik")
        check(type(log["started_ns"]) is int and log["started_ns"]>0,"oturum saati")
        check(isinstance(log["session"],str) and log["session"].strip(),"oturum kimliği")
        for row in log["rows"]:
            check(all(type(row[k]) is int for k in ("depth_path","frame_calls","info_size",
                  "pass_path","optimized","id","time_us")) and row["depth_path"]>=0,
                  "geçersiz çalışma bilgisi")
    check(logs[0]["started_ns"]!=logs[1]["started_ns"],"tekrarlanan oturum saati")
    check(logs[0]["session"]!=logs[1]["session"],"tekrarlanan oturum")
    return meta,tuple(log["session"] for log in logs)


def prepare(folder):
    """Compute capture.json hashes from independently recorded local files. No writes."""
    folder = Path(folder)
    check(all((folder/k).is_file() and not (folder/k).is_symlink() for k in FILES[1:]),
          "dokuz kaynak dosyası gerekli")
    return {"sha256":{name:sha(folder/name) for name in FILES[1:]}}


def aggregate_stats(values):
    a = np.asarray(values,dtype=float)
    if not a.size:
        return dict(n=0,mean=None,p95=None,ci=None)
    draws = np.random.default_rng(2027).choice(a,(4000,len(a))).mean(1)
    return dict(n=len(a),mean=float(a.mean()),p95=float(np.percentile(a,95)),
                ci=np.percentile(draws,[2.5,97.5]).tolist())


def metric(rows,group,key):
    p = "r_"+group+"_"
    q = "repeat_"+group+"_"
    is_distance = key in DISTANCES
    suffix = ("shadow_" if key=="shadow" else "protect_" if key=="protect"
              else "effect_" if not is_distance else "")+"n"
    records = []
    for i,row in enumerate(rows):
        y,r = row[p+key],row[q+key]
        x = row[p+"x_"+key] if is_distance else None
        n = min(row[p+suffix],row[q+suffix])
        if n<64 or y is None or r is None or (is_distance and x is None):
            continue
        if not all(np.isfinite(a) for a in (y,r) if a is not None):
            continue
        if is_distance:
            limit = min(.01,.25*x)
            margin,noise = limit-y,r
        else:
            lo,hi = BOUNDS[key]
            margin = min(y-lo if lo is not None else np.inf,hi-y if hi is not None else np.inf)
            noise = abs(r-(1. if key in ("gain","energy","cos") else 0.))
        records.append((i,n,y,margin,noise,x))
    values = [v[2] for v in records]
    out = aggregate_stats(values)
    out.update(pixels=sum(v[1] for v in records),eligible=[v[0] for v in records],
               status=UNKNOWN,worst=None,min_margin=None)
    if not values:
        return out
    worst = min(records,key=lambda rec:rec[3])
    out.update(worst=worst[0],min_margin=worst[3],
               margin=aggregate_stats([r[3] for r in records]),
               repeat_noise=aggregate_stats([r[4] for r in records]),
               conservative=aggregate_stats([r[3]-r[4] for r in records]))
    if key=="mae":
        out.update(benefit=aggregate_stats([x-y for _,_,y,_,r,x in records]),
                   benefit_minus_noise=aggregate_stats([x-y-r for _,_,y,_,r,x in records]))
    if len(records)<8 or len(records)!=len(rows):
        return out
    if any(m+noise<0 for _,_,_,m,noise,_ in records):
        out["status"] = FAIL
    elif min(rec[3]-rec[4] for rec in records)>=0:
        out["status"] = PASS
        if key=="mae" and (out["benefit"]["ci"][0]<=.0001
                           or out["benefit_minus_noise"]["ci"][0]<=0):
            out["status"] = UNKNOWN
    return out


def decide(rows):
    if not rows:
        return dict(status=NONE,groups={})
    groups = {g:{k:metric(rows,g,k) for k in (*DISTANCES,*BOUNDS)}
              for g in ("static","moving")}
    flags = {m["status"] for group in groups.values() for m in group.values()}
    status = FAIL if FAIL in flags else UNKNOWN if UNKNOWN in flags else PASS
    return dict(status=status,groups=groups)


class Frames:
    """Expose only candidate RGB. A1 visits one frame twice, then advances."""
    def __init__(self,x,net):
        self.x,self.net,self.shape,self.i = x,net,x.shape,None

    def __getitem__(self,k):
        import spatial
        i = k.start if isinstance(k,slice) else k
        if i!=self.i:
            self.value = spatial.predict(self.net,self.x[i:i+1].copy())
            self.i = i
        return self.value if isinstance(k,slice) else self.value[0]


def batch(paths,model=DEFAULT,split="dev",lock=None):
    import torch
    import spatial
    torch.set_num_threads(1)
    raw = Path(model).read_bytes()
    identity = hashlib.sha256(raw).hexdigest()
    net = spatial.decode(raw)
    check(net.w in (8,32),"S32 veya kayıtlı türev bekleniyor")
    check(split in ("dev","exam"),"yanlış veri bölümü")
    paths = list(map(Path,paths))
    tool = sha(Path(__file__))
    if split=="exam":
        expected = json.loads(Path(lock).read_bytes()) if lock else {}
        check(expected.get("model")==identity and expected.get("tool")==tool
              and expected.get("captures")==[sha(p/"capture.json") for p in paths]
              and expected.get("split")==split,"bağımsız sınav kilidi uyuşmuyor")
    rows,rejected,accepted = [],[],[]
    seen_sessions,seen_inputs,seen_families,seen_scenes = set(),set(),set(),set()
    for index,folder in enumerate(paths):
        missing = [k for k in FILES if not (folder/k).is_file() or (folder/k).is_symlink()]
        if missing:
            rejected.append(dict(index=index,missing=missing,reason="eksik veya bağlı dosya"))
            continue
        try:
            check(not folder.is_symlink(),"bağlantılı klasör")
            meta,sessions = metadata(folder)
            check(meta["split"]==split,"küme uyuşmazlığı")
            pair = meta["pair"]
            check(not seen_sessions.intersection(sessions),"tekrarlanan oturum")
            check(pair["x_sha256"] not in seen_inputs,"tekrarlanan X")
            check(pair["scene"] not in seen_scenes and meta["scene_family"] not in seen_families,
                  "tekrarlanan sahne veya aile")
            item = measure2.reference_inventory(folder,lambda d:Frames(d["x"],net))
            check(item.get("structural_check") and "appearance" in item,item.get("error","LNR-R1"))
            rows.append(item["appearance"])
            accepted.append(dict(index=index,capture_sha256=sha(folder/"capture.json")))
            seen_sessions.update(sessions)
            seen_inputs.add(pair["x_sha256"])
            seen_families.add(meta["scene_family"])
            seen_scenes.add(pair["scene"])
        except (KeyError,ValueError,TypeError,OSError,IndexError,AttributeError,EOFError,
                OverflowError,RuntimeError) as exc:
            rejected.append(dict(index=index,reason=str(exc).replace(str(folder),"<yerel>")))
    decision = decide(rows)
    status = decision["status"]
    if status==PASS and (rejected or split!="exam"):
        status = UNKNOWN
    return dict(status=status,question="11D appearance only",split=split,accepted=accepted,
                rejected=rejected,model=identity,width=net.w,tool=tool,rows=rows,
                missing_files=[] if paths else list(FILES),instructions=GUIDE,
                independent_families=len(rows),appearance=decision)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folders",type=Path,nargs="*")
    parser.add_argument("--model",type=Path,default=DEFAULT)
    parser.add_argument("--split",choices=("dev","exam"),default="dev")
    parser.add_argument("--lock",type=Path)
    parser.add_argument("--prepare",type=Path)
    args = parser.parse_args()
    result = prepare(args.prepare) if args.prepare else batch(args.folders,args.model,args.split,args.lock)
    print(json.dumps(result,allow_nan=False,ensure_ascii=False,indent=2))
