#!/usr/bin/env python3
"""R9 native backbuffer pixel provenance + R7 lifecycle oracle (no screen claims)."""
import argparse,copy,hashlib,importlib.util,json
from pathlib import Path
BASE=Path(__file__).resolve().parents[1]/"lifecycle-churn"/"verify.py"
spec=importlib.util.spec_from_file_location("r7_oracle",BASE)
r7=importlib.util.module_from_spec(spec);spec.loader.exec_module(r7)
def need(ok,msg):
    if not ok:raise ValueError(msg)
def validate(summary,rows):
    need(type(summary)==dict and summary.get("schema")=="Lemmylevni.BackbufferR9.1","schema")
    mode=summary.get("mode");need(mode in ("smoke","soak") and summary.get("pass") is True,"mode/pass")
    for k,v in {"actualSwapchainBackbuffer":True,"fullFrameReadback":True,"onScreenDisplayed":False,"privateModel":False,
                "rx9070xt":False,"actualGame":False,"dxgiFilterApplied":True,
                "d3d12FilterApplied":True,"d3d12Callback":True,"d3d12DebugEnabled":True}.items():
        need(summary.get(k) is v,"scope "+k)
    for k in ("dxgiStored","d3d12Stored","dxgiDiscarded","d3d12Discarded","d3d12LiveSerious","dxgiErrors"):
        need(type(summary.get(k)) is int and summary[k]==0,"diagnostic "+k)
    for k in ("cycles","durationMs","backbufferPixels","verifiedPixels","presents","events","resizes","bAfterA"):
        need(type(summary.get(k)) is int and summary[k]>=0,"integer "+k)
    need(type(rows) is list and rows and summary["events"]==len(rows),"extent")
    removed={};normalized=[];pixels=0;pixelArea=0
    for i,row in enumerate(rows):
        need(type(row) is dict and set(row)==r7.FIELDS,"event keys")
        need(type(row["seq"]) is int and row["seq"]==i+1,"source serial")
        key=(row["chain"],row["gen"])
        if row["op"]=="open":removed[key]=0
        need(key in removed,"missing live generation")
        # R9 owns exactly one completed DIRECT rendering fence and one pixel
        # readback from the actual buffer before *each* native DXGI Present.
        if row["op"]=="fence" and i+1<len(rows) and rows[i+1]["op"]=="backbuffer-pixel":
            p=rows[i+1]
            need(all(row.get(k)==p.get(k) for k in ("chain","gen","queue","cycle","width","height","submitted")),
                 "pixel must follow its own native render fence")
            need(row["completed"]>=row["submitted"]>0,"GPU pixel fence incomplete")
            need(i+2<len(rows) and rows[i+2]["op"]=="present" and all(
                 p.get(k)==rows[i+2].get(k) for k in ("chain","gen","queue","cycle","width","height","submitted")),
                 "pixel did not come from next Present's same swapchain buffer")
            removed[key]+=1
            continue
        if row["op"]=="backbuffer-pixel":
            need(i>0 and rows[i-1]["op"]=="fence" and i+1<len(rows) and rows[i+1]["op"]=="present",
                 "unpaired pixel record")
            pixels+=1
            pixelArea+=row["width"]*row["height"]
            continue
        need(row["op"] in r7.OPS,"unknown original lifecycle op")
        record=dict(row);record["seq"]=len(normalized)+1
        record["submitted"]=row["submitted"]-removed[key]
        record["completed"]=row["completed"]-removed[key]
        need(record["submitted"]>=0 and record["completed"]>=0,"subtracted render fence underflow")
        normalized.append(record)
    need(pixels==summary["backbufferPixels"]==summary["presents"],"frame count differs from Present")
    need(pixelArea==summary["verifiedPixels"] and pixelArea>0,"full-frame pixel area mismatch")
    need(pixels==sum(x["op"]=="present" for x in normalized),"unpaired native Present")
    counts={key:0 for key in ("opensA","opensB","retiresA","retiresB","presentsA","presentsB",
                              "resizeA","resizeB","waits","afterA","gpuChecks")}
    mapping={"open":"opens","retire":"retires","present":"presents","resize":"resize"}
    for row in normalized:
        k=mapping.get(row["op"])
        if k:counts[k+row["chain"]]+=1
        if row["op"]=="fence":counts["waits"]+=1
        if row["op"]=="gpu-verified":counts["gpuChecks"]+=1
        if row["op"]=="b-after-a-retire":counts["afterA"]+=1
    r7summary={"schema":r7.SCHEMA,"mode":mode,"pass":True,
                "realWindows":True,"warp":True,"privateHost":False,"actualGame":False,"physicalGpu":False,
                "dxgiFilterApplied":True,"d3d12FilterApplied":True,"d3d12Callback":True,
                "d3d12DebugEnabled":True,
                "dxgiStored":summary["dxgiStored"],"d3d12Stored":summary["d3d12Stored"],
                "dxgiDiscarded":summary["dxgiDiscarded"],"d3d12Discarded":summary["d3d12Discarded"],
                "dxgiErrors":summary["dxgiErrors"],"d3d12LiveSerious":summary["d3d12LiveSerious"],
                "cycles":summary["cycles"],"durationMs":summary["durationMs"],
                "events":len(normalized),**counts}
    r7.validate(r7summary,normalized,mode)
    need(summary["resizes"]==counts["resizeA"]+counts["resizeB"],"resize summary")
    need(summary["bAfterA"]==counts["afterA"],"continuation summary")
    return {"passed":True,"cycles":summary["cycles"],"backbufferPixels":pixels,"verifiedPixels":pixelArea,
            "presents":counts["presentsA"]+counts["presentsB"],
            "r7LifecycleEvents":len(normalized),"r9Events":len(rows)}
def selftest():
    s,rows=r7.synthetic()
    # Insert a completed pixel-render fence immediately before every old
    # Present. Distinct from original R7's synthetic GPU-copy fence.
    # R7 synthetic numbers must be shifted within each chain generation.
    last={};out=[]
    for row in rows:
        key=row["chain"],row["gen"]
        if row["op"]=="open":last[key]=0
        if row["op"]=="present":
            last[key]+=1
            x=dict(row);x["op"]="fence";x["submitted"]+=last[key];x["completed"]=x["submitted"]
            out.append(x)
            y=dict(x);y["op"]="backbuffer-pixel";out.append(y)
        x=dict(row);x["submitted"]+=last[key];x["completed"]+=last[key];out.append(x)
    for i,row in enumerate(out,1):row["seq"]=i
    # Genuine fixture preconditions from R7's synthetic() still apply.
    s.update(schema="Lemmylevni.BackbufferR9.1",actualSwapchainBackbuffer=True,onScreenDisplayed=False,
             privateModel=False,rx9070xt=False,backbufferPixels=s["presentsA"]+s["presentsB"],
             presents=s["presentsA"]+s["presentsB"],verifiedPixels=sum(x["width"]*x["height"] for x in out if x["op"]=="backbuffer-pixel"),
             fullFrameReadback=True,resizes=s["resizeA"]+s["resizeB"],bAfterA=s["afterA"],
             events=len(out))
    validate(s,out)
    tests=[("false full-frame flag","summary",lambda a:a.update(fullFrameReadback=False)),
           ("false full-frame area","summary",lambda a:a.update(verifiedPixels=a["verifiedPixels"]-1)),
           ("lost pixel","rows",lambda a:a.pop(next(i for i,x in enumerate(a) if x["op"]=="backbuffer-pixel"))),
           ("changed present count","summary",lambda a:a.update(presents=999)),
           ("false monitor claim","summary",lambda a:a.update(onScreenDisplayed=True)),
           ("missing same-source fence","rows",lambda a:a.pop(next(i for i,x in enumerate(a) if x["op"]=="fence" and i+1<len(a) and a[i+1]["op"]=="backbuffer-pixel"))),
           ("wrong buffer queue","rows",lambda a:next(x for x in a if x["op"]=="backbuffer-pixel").update(queue=999)),
           ("DXGI discard","summary",lambda a:a.update(dxgiDiscarded=1)),
           ("invalid pixel generation","rows",lambda a:next(x for x in a if x["op"]=="backbuffer-pixel").update(gen=5)),
           ("unproven GPU fence","rows",lambda a:next(x for x in a if x["op"]=="fence").update(completed=0)),
           ("backbuffer provenance lost","summary",lambda a:a.update(actualSwapchainBackbuffer=False)),
           ("drop native present","rows",lambda a:a.pop(next(i for i,x in enumerate(a) if x["op"]=="present")))]
    for name,where,fn in tests:
        a,b=copy.deepcopy((s,out));fn(a if where=="summary" else b)
        try:validate(a,b)
        except (ValueError,KeyError):pass
        else:raise AssertionError("accepted bad evidence "+name)
    print("R9 positive fixture and %d/%d negative cases passed"%(len(tests),len(tests)))
def main():
    p=argparse.ArgumentParser();p.add_argument("--self-test",action="store_true");p.add_argument("--summary",type=Path);p.add_argument("--events",type=Path);a=p.parse_args()
    if a.self_test:return selftest()
    need(a.summary and a.events,"input paths")
    raw=a.events.read_bytes();rows=[json.loads(x) for x in raw.splitlines()]
    s=json.loads(a.summary.read_text(encoding="utf-8-sig"))
    result=validate(s,rows);result["events_sha256"]=hashlib.sha256(raw).hexdigest()
    print(json.dumps(result,sort_keys=True))
if __name__=="__main__":
    try:main()
    except Exception as e:
        print("R9_VERIFY_REJECTED",repr(e));raise SystemExit(17)
