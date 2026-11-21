#!/usr/bin/env python3
"""R11 D3D12 compute-produced scene gate. Reuses R10/R9/R7 oracle unmodified."""
import argparse,copy,hashlib,importlib.util,json
from pathlib import Path
BASE=Path(__file__).resolve().parents[1]/"backbuffer-r10"/"verify.py"
spec=importlib.util.spec_from_file_location("r10_oracle",BASE)
r10=importlib.util.module_from_spec(spec);spec.loader.exec_module(r10)
def need(ok,why):
    if not ok:raise ValueError(why)
def validate(summary,rows):
    need(type(summary) is dict and summary.get("schema")=="Lemmylevni.BackbufferR11.1","schema")
    for k,v in {"d3d12ComputeGenerated":True,"realTextureUpload":False,
                "movingSpriteOcclusionHUD":True,"onScreenDisplayed":False,
                "privateModel":False,"rx9070xt":False,"actualGame":False}.items():
        need(summary.get(k) is v,"scope "+k)
    for k in ("gpuDispatches","gpuComputedPixels"):
        need(type(summary.get(k)) is int and summary[k]>0,"compute count "+k)
    need(summary["gpuDispatches"]==summary.get("sceneFrames")==summary.get("presents"),"dispatch/present")
    need(summary["gpuComputedPixels"]==summary.get("verifiedPixels"),"compute/verified pixel extent")
    base=[];dispatches=0;pixels=0
    for i,row in enumerate(rows):
        if row.get("op")=="compute-dispatch":
            need(0<i<len(rows)-2 and rows[i-1].get("op")=="fence" and
                 rows[i+1].get("op")=="backbuffer-pixel" and
                 rows[i+2].get("op")=="present","compute must follow GPU completion and precede readback/present")
            for other in (rows[i-1],rows[i+1],rows[i+2]):
                need(all(row.get(k)==other.get(k) for k in
                         ("chain","gen","queue","cycle","width","height","submitted")),
                     "compute and Present must name the same chain and completed fence")
            need(row.get("completed",0)>=row.get("submitted",0)>0,"compute not complete")
            need(type(row.get("width")) is int and type(row.get("height")) is int,
                 "compute dimensions")
            dispatches+=1;pixels+=row["width"]*row["height"]
        else:
            base.append(dict(row))
    need(dispatches==summary["gpuDispatches"] and pixels==summary["gpuComputedPixels"],
         "compute record extent")
    for i,row in enumerate(base,1):row["seq"]=i
    inherited=dict(summary)
    inherited.update(schema="Lemmylevni.BackbufferR10.1",events=len(base),
                     realTextureUpload=True,uploadedVerifiedPixels=summary["gpuComputedPixels"])
    accepted=r10.validate(inherited,base)
    accepted.update(gpuDispatches=dispatches,gpuComputeVerifiedPixels=pixels,
                    d3d12ComputeGenerated=True,onScreenDisplayed=False)
    return accepted
def fixture():
    s,rows=r10.fixture();out=[]
    for i,row in enumerate(rows):
        out.append(dict(row))
        if row["op"]=="fence" and i+1<len(rows) and rows[i+1]["op"]=="backbuffer-pixel":
            x=dict(row);x["op"]="compute-dispatch";out.append(x)
    for i,row in enumerate(out,1):row["seq"]=i
    s.update(schema="Lemmylevni.BackbufferR11.1",d3d12ComputeGenerated=True,
             realTextureUpload=False,gpuDispatches=s["sceneFrames"],
             gpuComputedPixels=s["verifiedPixels"],events=len(out))
    return s,out
def selftest():
    r10.selftest()
    s,rows=fixture();validate(s,rows)
    mutations=[
      ("forged compute flag","summary",lambda x:x.update(d3d12ComputeGenerated=False)),
      ("fabricated upload","summary",lambda x:x.update(realTextureUpload=True)),
      ("wrong dispatch count","summary",lambda x:x.update(gpuDispatches=x["gpuDispatches"]+1)),
      ("wrong computed pixels","summary",lambda x:x.update(gpuComputedPixels=x["gpuComputedPixels"]-1)),
      ("missing dispatch","rows",lambda x:x.pop(next(i for i,e in enumerate(x) if e["op"]=="compute-dispatch"))),
      ("duplicated dispatch","rows",lambda x:x.insert(next(i for i,e in enumerate(x) if e["op"]=="compute-dispatch"),dict(next(e for e in x if e["op"]=="compute-dispatch")))),
      ("stale compute generation","rows",lambda x:next(e for e in x if e["op"]=="compute-dispatch").update(gen=99)),
      ("uncompleted compute fence","rows",lambda x:next(e for e in x if e["op"]=="compute-dispatch").update(completed=0)),
      ("wrong compute queue","rows",lambda x:next(e for e in x if e["op"]=="compute-dispatch").update(queue=999)),
      ("fabricated monitor","summary",lambda x:x.update(onScreenDisplayed=True)),
      ("wrong compute cycle","rows",lambda x:next(e for e in x if e["op"]=="compute-dispatch").update(cycle=999))
    ]
    for name,place,fn in mutations:
        a,b=copy.deepcopy((s,rows));fn(a if place=="summary" else b)
        try:validate(a,b)
        except (ValueError,KeyError,IndexError):pass
        else:raise AssertionError("accepted malformed R11 evidence "+name)
    print("R11 positive + %d/%d adversarial mutations rejected; inherited R10/R9/R7"%
          (len(mutations),len(mutations)))
def main():
    p=argparse.ArgumentParser();p.add_argument("--self-test",action="store_true")
    p.add_argument("--summary",type=Path);p.add_argument("--events",type=Path)
    a=p.parse_args()
    if a.self_test:return selftest()
    need(a.summary and a.events,"missing input")
    raw=a.events.read_bytes()
    s=json.loads(a.summary.read_text(encoding="utf-8-sig"))
    rows=[json.loads(x) for x in raw.splitlines()]
    accepted=validate(s,rows);accepted["events_sha256"]=hashlib.sha256(raw).hexdigest()
    print(json.dumps(accepted,sort_keys=True))
if __name__=="__main__":
    try:main()
    except Exception as e:
        print("R11_VERIFY_REJECTED",repr(e));raise SystemExit(17)
