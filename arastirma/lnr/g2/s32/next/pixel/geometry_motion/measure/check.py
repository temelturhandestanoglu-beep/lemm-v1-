"""Recompute public development diagnostics. Public rows can veto, never certify."""
from pathlib import Path
from benefit import base, measure as meter
from identity import sha,encode
from assess import power as original
import gmnet
from . import baseline, borders, fault, inputs, motion, regress


def verified(path,digest):
    r = base.load(path)
    if r["model"]!=digest or r["regression_only"] is not True:
        raise ValueError("foreign result")
    if "sources" in r:
        sources = r["sources"]
        if sources.get("gmnet",sources.get("gmnet.py"))!=sha(gmnet.__file__):
            raise ValueError("executor changed")
    return r


def replay(path,model):
    raw = verified(path/"open.json.gz",model)
    if (raw["sources"]["geometry"]!=sha(inputs.__file__) or
            raw["sources"]["replay"]!=sha(regress.__file__)):
        raise ValueError("changed source")
    rows = regress.review(raw)
    metrics = {}
    for k,panel in rows.items():
        if any(encode(val)!=encode(raw["sets"][k][field]) for field,val in panel.items()):
            raise ValueError("summary contradicts family evidence")
        scores = panel["summary"]["Y"]["values"]
        groups = ("all","moving","static","shadow","mat4","mat5","ghost1","ghost2","ghost3_6",
                  "ghost7p","reverse1","reverse2","reverse3_6","reverse7p")
        flags = panel["flags"]
        metrics[k]=dict(mean={g:scores[g]["mean"] for g in groups},
                        K={g:panel["paired"]["Y"][g]["K"] for g in regress.quick.GROUPS},
                        flags={g:len(z) for g,z in flags.items()},joint=flags["joint"],
                        g32_veto=flags["trails"],worst_reverse2=panel["contrast"]["G32"]["reverse2"]["worst"])
    return raw,metrics


def strength(path,model):
    record = verified(path/"power.json.gz",model)
    if (record["companion"]!=sha(path/"open.json.gz") or
            record["legacy_source"]!=sha(original.__file__)):
        raise ValueError("strength companion")
    output = {}
    for key,r in record["sets"].items():
        mode = key.split("_")[-1]
        summary=original.summarize(r["rows"],mode,record["alignment"])
        if len(r["rows"])!=8 or encode(r["summary"])!=encode(summary):
            raise ValueError("strength mismatch")
        output[key]={k:summary[k+"match"]["same_power"] for k in original.NAMES}
    if set(output)!={d+"_"+m for d in base.DOMAINS for m in meter.MODES}:
        raise ValueError("strength panel")
    return output


def review(root,model):
    """root = geometry_motion directory, model = exported file SHA256 string."""
    path=Path(root)/"measure"
    raw,metrics = replay(path,model)
    shape = verified(path/"borders.json.gz",model)
    time = verified(path/"motion.json.gz",model)
    ref = base.load(path/"plain.json.gz")
    for file,steps in (("plain",400),("plain1200",1200)):
        source = ref if file=="plain" else base.load(path/"plain1200.json.gz")
        training = source["training"]
        if (source["regression_only"] is not True or source["files"]!=raw["files"] or
                training["config"]["steps"]!=steps or training["logs"][-1]["step"]!=steps or
                training["parameters"]!=1823 or sha(path/(file+".f32"))!=training["sha"] or
                source["sources"]["baseline.py"]!=sha(baseline.__file__) or
                training["sources"]["gmbank.py"]!=sha(baseline.gmbank.__file__) or
                training["sources"]["gmtrain.py"]!=sha(baseline.gmtrain.__file__) or
                training["sources"]["gmnet.py"]!=sha(gmnet.__file__) or
                any(training[k]!=ref["training"][k] for k in ("train","dev"))):
            raise ValueError("learned reference mismatch")
        for key,panel in source["sets"].items():
            if set(panel["rows"])!=set(raw["sets"][key]["rows"]):
                raise ValueError("control family mismatch")
            for name in ("geo","plain","blur"):
                summary=baseline.paired.score(panel["rows"],name,"all")
                if summary!=panel["summary"][name]["all"] or summary["n"]!=8:
                    raise ValueError("control summary mismatch")
    controls=baseline.compare(raw,ref)
    levels=borders.review(shape)
    timeline=motion.review(time)
    if time["summary"]!=timeline or any(shape[k]["summary"]!=r for k,r in levels.items()):
        raise ValueError("changed preservation evidence")
    return dict(regression_only=True,model=model,panels=metrics,
                same_power=strength(path,model),
                control_gain={k:{label:row["all"]["mean"] for label,row in r.items()}
                              for k,r in controls.items()},
                geometry={k:{m:dict(ordered=r["ordered"],checks=r["checks"],passed=r["passed"])
                               for m,r in panel.items()} for k,panel in levels.items()},
                dark=sum(r["unresolved_dark"] for r in timeline.values()),
                time={m:dict(nonzero=len(r["zero_failures"]),unresolved=r["unresolved"],
                             camera=r["camera"]["peak"],passed=r["passed"]) for m,r in timeline.items()})
