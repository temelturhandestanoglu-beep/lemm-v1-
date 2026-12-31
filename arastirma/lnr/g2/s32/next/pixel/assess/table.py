"""Compact Turkish display of full-frame regression records. Never an exam verdict."""
import argparse
from pathlib import Path
import gzip
import hashlib
import json
import math


KEYS = ("all","moving","static","mat4","mat5")
IDENTITY = ("temporal","geometry")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(gzip.decompress(path.read_bytes()))


def check(data,expected):
    if data.get("model")!=expected or data.get("regression_only") is not True:
        raise ValueError("candidate or domain mismatch")
    for domain in ("ray2","light32"):
        families = set(data["files"][domain])
        if len(families)<8:
            raise ValueError("insufficient families")
        for mode in ("fp32","srgb8"):
            d = data["sets"][domain+"_"+mode]
            if set(d["rows"])!=families:
                raise ValueError("unpaired families")
            for key in (*KEYS,"ghost2","reverse2","ghost3_6","ghost7p"):
                rows = [r["Y"] for r in d["rows"].values()]
                if min(r["n"][key] for r in rows)<64:
                    raise ValueError("insufficient mask")
                total = math.fsum(r["values"][key] for r in rows)/len(rows)
                mean = d["summary"]["Y"]["values"][key]["mean"]
                if not math.isclose(total,mean,rel_tol=1e-14,abs_tol=1e-15):
                    raise ValueError("inconsistent raw average")


def values(data,mode):
    ray = data["sets"]["ray2_"+mode]
    light = data["sets"]["light32_"+mode]
    k = [ray["paired"]["Y"][name]["K"] for name in KEYS]
    k = [100*x if x is not None else None for x in k]
    a,b = (d["summary"]["Y"] for d in (ray,light))
    errors = [b["values"][key]["mean"] for key in ("all","ghost2","reverse2","ghost3_6","ghost7p")]
    bad = [len(d["flags"]["trails"]) for d in (ray,light)]
    return [a["values"]["all"]["mean"],a["direction"]["all"]["gain"]["mean"],
            *k,*errors,*bad]


def fmt(value,places):
    return "∅" if value is None else f"{value:.{places}f}".replace(".",",")


def report(root,models,jobs):
    lines = ["# Tam kare fiziksel gerileme","",
             "Daha önce görülen sekiz ray2 ve sekiz Light32 ailesi. Her aktarımda sabit T ve eşlenmiş X. "
             "K sütunları yüzde, MAE ve izler doğrusal birimde. Veto sayısı iki yön ve dört yaşta "
             "G32 ortalamasını 0,000001'den fazla aşan grup sayısıdır. ∅ tanımsız değer belirtir. "
             "Bu özet bağımsız sınav kararı üretmez.",""]
    documents = {}
    for k in jobs:
        data = read(root/(k+".json.gz"))
        f = models/k/"model.lnr"
        if not f.is_file():
            f = models/(k+".lnr")
        check(data,digest(f))
        documents[k] = data
    for mode in ("fp32","srgb8"):
        lines.extend(["## "+mode,"",
            "|Aday|ray2 MAE|g|K|Hareket|Sabit|Metal|Taş|Light32 MAE|Düz 2|Ters 2|Düz 3–6|Düz 7+|ray2 veto|Light32 veto|",
            "|---|"+"---:|"*14])
        for name,data in documents.items():
            fields = values(data,mode)
            nums = [fmt(x,d) for x,d in zip(fields,[7,5,*([2]*5),*([8]*5),0,0],strict=True)]
            lines.append("|"+name+"|"+"|".join(nums)+"|")
        lines.append("")
    lines.extend(["## Model ve kayıt kimlikleri","","|Aday|Model SHA-256|Gerileme SHA-256|","|---|---|---|"])
    for name,d in documents.items():
        lines.append("|"+name+"|"+d["model"]+"|"+digest(root/(name+".json.gz"))+"|")
    return "\n".join(lines)


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("results",type=Path)
    cli.add_argument("models",type=Path)
    cli.add_argument("jobs",nargs="+")
    args = cli.parse_args()
    print(report(args.results,args.models,args.jobs))
