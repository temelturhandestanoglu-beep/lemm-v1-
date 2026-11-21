#!/usr/bin/env python3
"""Independent strict R6 native-WARP churn trace verifier; no vendor/AMD inference."""
import argparse
import copy
import hashlib
import json
from pathlib import Path

SCHEMA="Lemmylevni.LifecycleR7.1"
FIELDS={"seq","op","chain","gen","queue","cycle","width","height","submitted","completed"}
OPS={"open","present","fence","gpu-verified","resize","retire","b-after-a-retire"}
def need(ok,why):
    if not ok: raise ValueError(why)

def validate(summary,events,mode):
    need(type(summary) is dict and summary.get("schema")==SCHEMA,"schema")
    need(summary.get("mode")==mode and summary.get("pass") is True,"mode or pass")
    for key,value in {"realWindows":True,"warp":True,"privateHost":False,
                      "actualGame":False,"physicalGpu":False,
                      "dxgiFilterApplied":True,"d3d12FilterApplied":True,
                      "d3d12Callback":True,"d3d12DebugEnabled":True}.items():
        need(summary.get(key) is value,"scope or instrument "+key)
    for key in ("dxgiDiscarded","dxgiErrors","d3d12Discarded","d3d12LiveSerious","dxgiStored","d3d12Stored"):
        need(type(summary.get(key)) is int and summary[key]==0,"serious diagnostics "+key)
    need(type(summary.get("durationMs")) is int,"duration type")
    if mode=="soak":need(300000<=summary["durationMs"]<=420000,"soak duration")
    else:need(0<=summary["durationMs"]<=300000,"smoke duration")
    cycles=summary.get("cycles")
    need(type(cycles) is int and (cycles==12 if mode=="smoke" else cycles>=12),"cycle count")
    need(type(events) is list and len(events)==summary.get("events") and events,"trace extent")
    state={"A":None,"B":None}
    lastgen={"A":-1,"B":-1}
    counts={name:0 for name in ("opensA","opensB","retiresA","retiresB","presentsA","presentsB","resizeA","resizeB","waits","afterA","gpuChecks")}
    lastcycle=0
    pendingA=False
    bSinceA=False
    pendingCycles=[]
    for pos,row in enumerate(events,1):
        need(type(row) is dict and set(row)==FIELDS,"event keys")
        need(type(row["seq"]) is int and row["seq"]==pos,"serial")
        name=row["op"];id=row["chain"]
        need(name in OPS and id in ("A","B"),"op or chain")
        for k in ("gen","queue","cycle","width","height","submitted","completed"):
            need(type(row[k]) is int and row[k]>=0,"event numeric "+k)
        q=row["queue"];g=row["gen"];cy=row["cycle"];op=name
        need(q>0 and row["width"]>0 and row["height"]>0,"queue or dimensions")
        if op=="open":
            need(state[id] is None,"overlapping open")
            need(g==lastgen[id]+1,"generation sequence")
            need(id=="A" or g==0,"B unexpectedly reopened")
            need(row["submitted"]==0 and row["completed"]==0,"initial fence")
            if id=="A" and g>0:
                need(not pendingA and counts["afterA"]==g,"A opened before B progress proof")
            if state["B"] and id=="A":need(q!=state["B"]["queue"],"queue A/B alias")
            if state["A"] and id=="B":need(q!=state["A"]["queue"],"queue B/A alias")
            state[id]={"gen":g,"queue":q,"submitted":0,"size":(row["width"],row["height"]),
                       "last":"open","cycle":0,"framePending":False,"frameFences":0}
            lastgen[id]=g
            counts["opens"+id]+=1
            continue
        s=state[id]
        need(s is not None and g==s["gen"] and q==s["queue"],"stale chain or queue")
        need(cy>=s["cycle"] and cy<=cycles,"cycle monotonic")
        need(row["submitted"]>=s["submitted"],"fence regressed")
        if op in ("present","fence","gpu-verified","retire","b-after-a-retire"):
            need((row["width"],row["height"])==s["size"],"unexpected frame size")
        if op=="present":
            need(not s["framePending"],"new Present without GPU readback")
            need(row["submitted"]==s["submitted"],"present incorrectly signals")
            s["framePending"]=True;s["frameFences"]=0
            counts["presents"+id]+=1
            if id=="B" and pendingA:bSinceA=True
        elif op=="fence":
            need(row["submitted"]==s["submitted"]+1,"nonconsecutive fence signal")
            need(row["completed"]>=row["submitted"],"incomplete GPU fence")
            s["submitted"]=row["submitted"]
            if s["framePending"]:s["frameFences"]+=1
            counts["waits"]+=1
        elif op=="gpu-verified":
            need(s["framePending"] and s["frameFences"]==2 and s["last"]=="fence",
                 "GPU readback without complete Present+GPU submission fences")
            need(row["submitted"]==s["submitted"] and row["completed"]>=row["submitted"],
                 "GPU readback before fence completion")
            s["framePending"]=False
            counts["gpuChecks"]+=1
        elif op=="resize":
            need(not s["framePending"] and s["last"]=="fence" and row["submitted"]==s["submitted"],"unretired resize")
            s["size"]=(row["width"],row["height"])
            counts["resize"+id]+=1
        elif op=="retire":
            need(not s["framePending"] and s["last"]=="fence" and row["completed"]>=s["submitted"],"release before drain")
            counts["retires"+id]+=1
            if id=="A":pendingA=True;bSinceA=False;pendingCycles.append(cy)
            else:need(id=="B" and pos==len(events),"B retired before final operation")
            state[id]=None
        elif op=="b-after-a-retire":
            need(id=="B" and pendingA and bSinceA and not s["framePending"] and s["last"]=="gpu-verified","missing B post-A verified GPU progress")
            need(cy==pendingCycles[-1],"B continued in wrong cycle")
            need(row["submitted"]==s["submitted"] and row["completed"]>=row["submitted"],"B unresolved fence")
            counts["afterA"]+=1;pendingA=False;bSinceA=False
        if state[id] is not None:
            s["last"]=op;s["cycle"]=cy
    need(state=={"A":None,"B":None},"leaked open chain")
    need(pendingA and len(pendingCycles)==cycles//4+1,"final retire / A recycle progression")
    expected={
      "opensA":cycles//4+1,"retiresA":cycles//4+1,"opensB":1,"retiresB":1,
      "presentsA":cycles+cycles//4,"presentsB":cycles+cycles//4,
      "resizeA":cycles,"resizeB":cycles//3,"afterA":cycles//4,
      "gpuChecks":2*(cycles+cycles//4)
    }
    for key,value in expected.items():
        need(counts[key]==value and summary.get(key)==value,"incorrect counted "+key)
    need(counts["waits"]==summary.get("waits") and summary["waits"]>0,"wait totals")
    need(summary["events"]==len(events),"event count")
    return {"cycles":cycles,"events":len(events),"counts":counts,"durationMs":summary["durationMs"]}

def synthetic():
    rows=[];state={"A":{"gen":0,"queue":101,"w":320,"h":180,"f":0},
                   "B":{"gen":0,"queue":202,"w":320,"h":180,"f":0}}
    def log(op,id,cycle):
        s=state[id];rows.append(dict(seq=len(rows)+1,op=op,chain=id,gen=s["gen"],
             queue=s["queue"],cycle=cycle,width=s["w"],height=s["h"],
             submitted=s["f"],completed=s["f"]))
    def present(id,cycle):
        log("present",id,cycle)
        state[id]["f"]+=1;log("fence",id,cycle)  # native Present retired
        state[id]["f"]+=1;log("fence",id,cycle)  # real GPU COPY list retired
        log("gpu-verified",id,cycle)              # byte-exact READBACK
    log("open","A",0);log("open","B",0)
    for cy in range(1,13):
        present("A",cy);present("B",cy)
        state["A"]["f"]+=1;log("fence","A",cy)
        state["A"]["w"]=320+64*(cy%3);state["A"]["h"]=180+36*(cy%3);log("resize","A",cy)
        if cy%3==0:
            state["B"]["f"]+=1;log("fence","B",cy)
            state["B"]["w"]=320+32*(cy%2);state["B"]["h"]=180+18*(cy%2);log("resize","B",cy)
        if cy%4==0:
            state["A"]["f"]+=1;log("fence","A",cy);log("retire","A",cy)
            present("B",cy);log("b-after-a-retire","B",cy)
            state["A"]={"gen":state["A"]["gen"]+1,"queue":101+state["A"]["gen"]+1,
                        "w":320,"h":180,"f":0}
            log("open","A",0);present("A",cy)
    for id in ("A","B"):
        state[id]["f"]+=1;log("fence",id,12);log("retire",id,12)
    s=dict(schema=SCHEMA,mode="smoke",pass_=True,cycles=12,durationMs=1000,
           realWindows=True,warp=True,privateHost=False,actualGame=False,physicalGpu=False,
           dxgiFilterApplied=True,d3d12FilterApplied=True,d3d12Callback=True,d3d12DebugEnabled=True,
           dxgiDiscarded=0,dxgiErrors=0,d3d12Discarded=0,d3d12LiveSerious=0,dxgiStored=0,d3d12Stored=0)
    s["pass"]=s.pop("pass_")
    for key,op,id in [("opensA","open","A"),("retiresA","retire","A"),
                      ("opensB","open","B"),("retiresB","retire","B"),
                      ("presentsA","present","A"),("presentsB","present","B"),
                      ("resizeA","resize","A"),("resizeB","resize","B"),
                      ("waits","fence",None),("afterA","b-after-a-retire",None),
                      ("gpuChecks","gpu-verified",None)]:
        s[key]=sum(r["op"]==op and (id is None or r["chain"]==id) for r in rows)
    s["events"]=len(rows)
    return s,rows

def self_test():
    s,rows=synthetic();validate(s,rows,"smoke")
    mutations=[]
    def mut(name,which,fn):mutations.append((name,which,fn))
    mut("bad serial","rows",lambda x:x[5].update(seq=2))
    mut("dropped event","rows",lambda x:x.pop(3))
    mut("fence before GPU","rows",lambda x:next(r for r in x if r["op"]=="fence").update(completed=0))
    mut("shared native queue","rows",lambda x:next(r for r in x if r["op"]=="open" and r["chain"]=="B").update(queue=101))
    mut("stale generation","rows",lambda x:next(r for r in x if r["op"]=="open" and r["chain"]=="A" and r["gen"]>0).update(gen=0))
    mut("missing continuation","rows",lambda x:x.pop(next(i for i,r in enumerate(x) if r["op"]=="b-after-a-retire")))
    mut("missing pre-resize fence","rows",lambda x:x.pop(next(i for i,r in enumerate(x) if r["op"]=="fence" and i+1<len(x) and x[i+1]["op"]=="resize")))
    mut("false present total","summary",lambda x:x.update(presentsA=999))
    mut("discarded graphics error","summary",lambda x:x.update(dxgiDiscarded=1))
    mut("hidden D3D error","summary",lambda x:x.update(d3d12LiveSerious=1))
    mut("missing filter","summary",lambda x:x.update(dxgiFilterApplied=False))
    mut("unavailable callback","summary",lambda x:x.update(d3d12Callback=False))
    mut("false AMD claim","summary",lambda x:x.update(physicalGpu=True))
    mut("missing recorded count","summary",lambda x:x.update(events=0))
    mut("missing gpu proof","rows",lambda x:x.pop(next(i for i,r in enumerate(x) if r["op"]=="gpu-verified")))
    mut("false gpu check total","summary",lambda x:x.update(gpuChecks=999))
    mut("gpu proof before second fence","rows",lambda x:next(r for r in x if r["op"]=="fence").update(op="gpu-verified"))
    for name,which,fn in mutations:
        a,b=copy.deepcopy((s,rows))
        if which=="rows":fn(b)
        else:fn(a)
        try:validate(a,b,"smoke")
        except ValueError:pass
        else:raise AssertionError("accepted corrupted evidence: "+name)
    print(f"PASS positive fixture; {len(mutations)}/{len(mutations)} semantic mutants rejected")

def main():
    p=argparse.ArgumentParser();p.add_argument("--summary",type=Path)
    p.add_argument("--events",type=Path);p.add_argument("--self-test",action="store_true")
    a=p.parse_args()
    if a.self_test:self_test();return
    need(a.summary and a.events,"both evidence paths required")
    raw=a.events.read_bytes()
    events=[json.loads(line) for line in raw.splitlines()]
    s=json.loads(a.summary.read_text(encoding="utf-8-sig"))
    result=validate(s,events,s.get("mode"))
    result["eventsSha256"]=hashlib.sha256(raw).hexdigest()
    result["summarySha256"]=hashlib.sha256(a.summary.read_bytes()).hexdigest()
    print(json.dumps({"passed":True,**result},sort_keys=True))
if __name__=="__main__":
    try:main()
    except Exception as error:
        print("VERIFICATION_FAILED",repr(error))
        raise SystemExit(17)
